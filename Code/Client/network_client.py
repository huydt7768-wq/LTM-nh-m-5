import json
import queue
import socket
import struct
import threading
import time
from typing import Any, Dict, Optional

from client_config import ClientConfig

HEADER_FORMAT = "!I"  # 4-byte unsigned int (big-endian)
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
MAX_MESSAGE_SIZE = 10 * 1024 * 1024  # 10 MB safety limit


def _recv_exact(sock: socket.socket, num_bytes: int) -> bytes:
    """Đọc đúng num_bytes từ socket. Dữ liệu chưa đủ không được xem là hoàn chỉnh."""
    buf = bytearray()
    while len(buf) < num_bytes:
        chunk = sock.recv(num_bytes - len(buf))
        if not chunk:
            raise ConnectionError("Kết nối đã bị đóng bởi Server.")
        buf.extend(chunk)
    return bytes(buf)


def encode_message(payload: Dict[str, Any]) -> bytes:
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return struct.pack(HEADER_FORMAT, len(raw)) + raw


def decode_message(sock: socket.socket) -> Dict[str, Any]:
    header = _recv_exact(sock, HEADER_SIZE)
    (length,) = struct.unpack(HEADER_FORMAT, header)
    if length == 0 or length > MAX_MESSAGE_SIZE:
        raise ValueError(f"Kích thước gói tin không hợp lệ: {length}")
    body = _recv_exact(sock, length)
    return json.loads(body.decode("utf-8"))


class NetworkClient:
    """
    Quản lý kết nối TCP phía Client trên luồng nền.
    Giao tiếp với GUI thông qua incoming_queue (được GUI poll bằng .after()).
    """

    def __init__(self, config: ClientConfig):
        self.config = config
        self.sock: Optional[socket.socket] = None
        self._send_lock = threading.Lock()
        self._running = threading.Event()
        self._connected = threading.Event()

        self._recv_thread: Optional[threading.Thread] = None
        self._hb_thread: Optional[threading.Thread] = None

        # GUI sẽ đọc event từ queue này qua .after()
        self.incoming_queue: "queue.Queue[Dict[str, Any]]" = queue.Queue()

        # Lưu thông tin phiên để hỗ trợ Reconnect
        self.username: Optional[str] = None
        self.session_token: Optional[str] = None

    @property
    def is_connected(self) -> bool:
        return self._connected.is_set()

    def _emit(self, event_type: str, **kwargs: Any) -> None:
        event = {"_event": event_type, **kwargs}
        self.incoming_queue.put(event)

    def connect(self, host: Optional[str] = None, port: Optional[int] = None) -> None:
        """Kết nối tới Server trên luồng nền để không treo GUI."""
        if host:
            self.config.host = host
        if port:
            self.config.port = int(port)

        self._emit("status", state="processing", message=f"Đang kết nối {self.config.host}:{self.config.port}...")
        t = threading.Thread(target=self._connect_worker, daemon=True)
        t.start()

    def _connect_worker(self) -> None:
        self.disconnect(silent=True)
        sock = None
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(self.config.connect_timeout)
            sock.connect((self.config.host, self.config.port))
            sock.settimeout(self.config.socket_timeout)

            self.sock = sock
            self._running.set()
            self._connected.set()

            self._recv_thread = threading.Thread(target=self._recv_loop, daemon=True)
            self._recv_thread.start()

            self._hb_thread = threading.Thread(target=self._heartbeat_loop, daemon=True)
            self._hb_thread.start()

            self._emit("connected", host=self.config.host, port=self.config.port)
        except OSError as exc:
            if sock:
                try:
                    sock.close()
                except OSError:
                    pass
            self._emit("error", message=f"Không thể kết nối Server: {exc}")
            self._emit("disconnected", reason=str(exc))

    def reconnect(self) -> None:
        """Thử kết nối lại theo cấu hình và gửi lại yêu cầu RECONNECT nếu có phiên."""
        self._emit("status", state="processing", message="Đang thử kết nối lại Server...")
        t = threading.Thread(target=self._reconnect_worker, daemon=True)
        t.start()

    def _reconnect_worker(self) -> None:
        self.disconnect(silent=True)
        last_err = ""
        for attempt in range(1, self.config.reconnect_attempts + 1):
            self._emit(
                "status",
                state="processing",
                message=f"Đang kết nối lại (lần {attempt}/{self.config.reconnect_attempts})...",
            )
            sock = None
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(self.config.connect_timeout)
                sock.connect((self.config.host, self.config.port))
                sock.settimeout(self.config.socket_timeout)

                self.sock = sock
                self._running.set()
                self._connected.set()

                self._recv_thread = threading.Thread(target=self._recv_loop, daemon=True)
                self._recv_thread.start()

                self._hb_thread = threading.Thread(target=self._heartbeat_loop, daemon=True)
                self._hb_thread.start()

                self._emit("reconnected", attempt=attempt)
                if self.username:
                    self.send_message(
                        {
                            "type": "RECONNECT",
                            "username": self.username,
                            "token": self.session_token,
                        }
                    )
                return
            except OSError as exc:
                last_err = str(exc)
                if sock:
                    try:
                        sock.close()
                    except OSError:
                        pass
                time.sleep(self.config.reconnect_delay)

        self._emit("error", message=f"Kết nối lại thất bại sau {self.config.reconnect_attempts} lần: {last_err}")
        self._emit("disconnected", reason=last_err)

    def send_message(self, payload: Dict[str, Any]) -> bool:
        """Gửi gói tin JSON có framing 4 byte (thread-safe)."""
        if not self._connected.is_set() or self.sock is None:
            self._emit("error", message="Chưa kết nối tới Server.")
            return False
        try:
            data = encode_message(payload)
            with self._send_lock:
                self.sock.sendall(data)
            return True
        except OSError as exc:
            self._emit("error", message=f"Gửi dữ liệu thất bại: {exc}")
            self._handle_connection_loss(str(exc))
            return False

    def _recv_loop(self) -> None:
        while self._running.is_set():
            sock = self.sock
            if sock is None:
                break
            try:
                msg = decode_message(sock)
                if msg.get("type") == "PONG":
                    continue
                self._emit("message", data=msg)
            except socket.timeout:
                continue
            except (ConnectionError, OSError, ValueError, json.JSONDecodeError) as exc:
                if self._running.is_set():
                    self._handle_connection_loss(str(exc))
                break

    def _heartbeat_loop(self) -> None:
        while self._running.is_set():
            time.sleep(self.config.heartbeat_interval)
            if not self._running.is_set() or not self._connected.is_set():
                break
            self.send_message({"type": "PING", "ts": time.time()})

    def _handle_connection_loss(self, reason: str) -> None:
        was_connected = self._connected.is_set()
        self.disconnect(silent=True)
        if was_connected:
            self._emit("disconnected", reason=reason)

    def disconnect(self, silent: bool = False) -> None:
        self._running.clear()
        self._connected.clear()
        sock = self.sock
        self.sock = None
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                sock.close()
            except OSError:
                pass
        if not silent:
            self._emit("disconnected", reason="Người dùng ngắt kết nối.")