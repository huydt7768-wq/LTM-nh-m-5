"""Đóng/đọc gói: [4 byte độ dài, big-endian][JSON UTF-8].

TCP là luồng byte: một lần recv() có thể trả về nửa gói hoặc nhiều gói.
FrameReader giữ phần dư trong buffer và chỉ trả về gói đã nhận ĐỦ.
"""
import json
import struct

from .protocol import ErrorCode, ProtocolError

HEADER = struct.Struct("!I")
DEFAULT_MAX_BYTES = 64 * 1024


def encode(message, max_bytes=DEFAULT_MAX_BYTES):
    body = json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(body) > max_bytes:
        raise ProtocolError(ErrorCode.BAD_FRAME, "Message quá lớn")
    return HEADER.pack(len(body)) + body


def decode(body):
    try:
        return json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError):
        raise ProtocolError(ErrorCode.BAD_JSON, "Nội dung không phải JSON UTF-8 hợp lệ")


def send_message(sock, message, max_bytes=DEFAULT_MAX_BYTES):
    """Nếu nhiều thread cùng gửi trên một socket, bên gọi phải giữ Lock."""
    sock.sendall(encode(message, max_bytes))


class FrameReader:
    def __init__(self, max_bytes=DEFAULT_MAX_BYTES):
        self.max_bytes = max_bytes
        self._buffer = bytearray()

    @property
    def has_partial(self):
        return bool(self._buffer)

    def feed(self, chunk):
        self._buffer.extend(chunk)

    def next_frame(self):
        """Trả về phần thân (bytes) của một gói đủ, hoặc None nếu chưa đủ."""
        if len(self._buffer) < HEADER.size:
            return None
        (length,) = HEADER.unpack_from(self._buffer)
        if length == 0 or length > self.max_bytes:
            raise ProtocolError(ErrorCode.BAD_FRAME, f"Độ dài gói không hợp lệ: {length}")
        end = HEADER.size + length
        if len(self._buffer) < end:
            return None
        body = bytes(self._buffer[HEADER.size:end])
        del self._buffer[:end]
        return body
