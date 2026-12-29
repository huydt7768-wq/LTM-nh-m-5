"""Core TCP Server bất đồng bộ (asyncio). Chạy từ thư mục Code:  python -m Server.main_server

Core chỉ lo kết nối, framing, heartbeat và dọn socket. Nghiệp vụ nằm trong
"handler" (dispatcher.py) gồm 3 hàm async:

    on_connect(conn)
    on_message(conn, msg)   # msg đã qua validate_envelope; PING/PONG đã xử lý sẵn
    on_disconnect(conn)     # gọi đúng 1 lần cho mỗi conn đã on_connect
"""
import argparse
import asyncio
import itertools
import logging
import time

from Shared import framing
from Shared.config import load_config
from Shared.protocol import (PROTOCOL_VERSION, ErrorCode, MsgType, ProtocolError,
                             make_error, make_message, validate_envelope)

log = logging.getLogger("caro.server")
POLL_SECONDS = 0.5


class DefaultHandler:
    """Dùng tạm khi chưa có dispatcher.py."""

    async def on_connect(self, conn):
        pass

    async def on_message(self, conn, msg):
        await conn.send(make_error(ErrorCode.NOT_SUPPORTED, "Chức năng chưa được cài đặt",
                                   msg["request_id"]))

    async def on_disconnect(self, conn):
        pass


class ClientConnection:
    def __init__(self, conn_id, reader, writer, network):
        self.id = conn_id
        self.reader = reader
        self.writer = writer
        self.address = writer.get_extra_info("peername")
        self.network = network
        self.closed = False
        self._send_lock = asyncio.Lock()

    async def send(self, message):
        """Không raise lỗi mạng; trả False nếu gửi hỏng."""
        data = framing.encode(message, self.network.max_message_bytes)
        async with self._send_lock:
            if self.closed:
                return False
            try:
                self.writer.write(data)
                await asyncio.wait_for(self.writer.drain(), self.network.send_timeout)
                return True
            except (OSError, asyncio.TimeoutError) as exc:
                log.warning("#%s gửi lỗi: %r", self.id, exc)
                self.kill()
                return False

    def kill(self):
        """Ngắt ngay, bỏ dữ liệu chưa gửi."""
        self.closed = True
        self.writer.transport.abort()


class CaroServer:
    def __init__(self, config, handler=None):
        self.config = config
        self.handler = handler or DefaultHandler()
        self._connections = {}  # conn_id -> (conn, task)
        self._ids = itertools.count(1)
        self._server = None
        self._stop = None
        self.port = None

    async def start(self):
        cfg = self.config.server
        self._stop = asyncio.Event()
        self._server = await asyncio.start_server(self._serve_client, cfg.host, cfg.port)
        self.port = self._server.sockets[0].getsockname()[1]
        log.info("Server lắng nghe tại %s:%s", cfg.host, self.port)

    async def serve_forever(self):
        if self._server is None:
            await self.start()
        try:
            await self._stop.wait()
        finally:
            await self._shutdown()

    def stop(self):
        self._stop.set()

    async def _serve_client(self, reader, writer):
        conn = ClientConnection(next(self._ids), reader, writer, self.config.network)
        connected = False
        try:
            if len(self._connections) >= self.config.server.max_clients:
                await conn.send(make_error(ErrorCode.SERVER_FULL, "Server đã đầy"))
                return
            self._connections[conn.id] = (conn, asyncio.current_task())
            log.info("#%s kết nối từ %s", conn.id, conn.address)
            await conn.send(make_message(MsgType.WELCOME,
                                         {"protocol_version": PROTOCOL_VERSION}))
            await self.handler.on_connect(conn)
            connected = True
            await self._read_loop(conn)
        except ProtocolError as exc:  # lỗi framing: không thể đọc tiếp luồng byte
            log.warning("#%s vi phạm protocol: %s", conn.id, exc.message)
        except OSError as exc:
            log.info("#%s mất kết nối: %s", conn.id, exc)
        except Exception:
            log.exception("#%s lỗi không mong đợi", conn.id)
        finally:
            conn.closed = True
            writer.close()
            if connected:
                try:
                    await self.handler.on_disconnect(conn)
                except Exception:
                    log.exception("#%s on_disconnect lỗi", conn.id)
            self._connections.pop(conn.id, None)
            log.info("#%s đã ngắt kết nối", conn.id)

    async def _read_loop(self, conn):
        net = self.config.network
        frames = framing.FrameReader(net.max_message_bytes)
        last_seen = last_ping = time.monotonic()
        partial_since = None

        while not conn.closed:
            try:
                chunk = await asyncio.wait_for(conn.reader.read(4096), POLL_SECONDS)
            except asyncio.TimeoutError:
                chunk = None  # chưa có dữ liệu
            if chunk == b"":
                return  # client đóng kết nối
            if chunk:
                frames.feed(chunk)
                try:
                    while not conn.closed:
                        body = frames.next_frame()
                        if body is None:
                            break
                        # Chỉ gói đủ mới tính là còn sống
                        last_seen = time.monotonic()
                        partial_since = None
                        await self._handle_frame(conn, body)
                except ProtocolError as exc:
                    await conn.send(make_error(exc.code, exc.message))
                    raise

            now = time.monotonic()
            if not frames.has_partial:
                partial_since = None
            elif partial_since is None:
                partial_since = now
            elif now - partial_since > net.frame_timeout:
                log.warning("#%s gói dở dang quá lâu", conn.id)
                return
            if now - last_seen > net.heartbeat_timeout:
                log.info("#%s quá hạn heartbeat", conn.id)
                return
            if (now - last_seen >= net.heartbeat_interval
                    and now - last_ping >= net.heartbeat_interval):
                await conn.send(make_message(MsgType.PING))
                last_ping = now

    async def _handle_frame(self, conn, body):
        """Lỗi ở một message chỉ trả ERROR, không đóng kết nối."""
        request_id = None
        try:
            msg = framing.decode(body)
            if isinstance(msg, dict) and isinstance(msg.get("request_id"), str):
                request_id = msg["request_id"]
            validate_envelope(msg)
            if msg["type"] == MsgType.PING:
                await conn.send(make_message(MsgType.PONG, request_id=request_id))
            elif msg["type"] != MsgType.PONG:
                await self.handler.on_message(conn, msg)
        except ProtocolError as exc:
            await conn.send(make_error(exc.code, exc.message, request_id))
        except Exception:
            log.exception("#%s lỗi khi xử lý message", conn.id)
            await conn.send(make_error(ErrorCode.INTERNAL_ERROR, "Server gặp lỗi", request_id))

    async def _shutdown(self):
        self._server.close()
        active = list(self._connections.values())
        for conn, _ in active:
            conn.kill()
        if active:
            await asyncio.wait([task for _, task in active], timeout=2)
        await self._server.wait_closed()
        log.info("Server đã tắt")


def main():
    parser = argparse.ArgumentParser(description="Caro TCP Server")
    parser.add_argument("--config", help="đường dẫn file cấu hình JSON")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    server = CaroServer(load_config(args.config))
    try:
        asyncio.run(server.serve_forever())
    except KeyboardInterrupt:
        log.info("Nhận Ctrl+C")


if __name__ == "__main__":
    main()
