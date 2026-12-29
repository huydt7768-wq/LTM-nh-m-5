"""Quy ước message JSON dùng chung cho Client và Server.

Mỗi message:
    {"type": str, "request_id": str | null, "timestamp": float, "data": object}

- request_id: Client tự sinh; Server gửi lại đúng giá trị đó trong phản hồi.
- Message do Server tự đẩy (broadcast) có request_id = null.
"""
import time

PROTOCOL_VERSION = 1


class MsgType:
    # Kết nối
    WELCOME = "WELCOME"                        # S->C {protocol_version}
    PING = "PING"                              # hai chiều {}
    PONG = "PONG"                              # hai chiều {}
    ERROR = "ERROR"                            # S->C {code, message}
    LOGIN = "LOGIN"                            # C->S {username}
    LOGIN_OK = "LOGIN_OK"                      # S->C {username, session_token}
    LOGOUT = "LOGOUT"                          # C->S {}
    RECONNECT = "RECONNECT"                    # C->S {session_token}
    RECONNECT_OK = "RECONNECT_OK"              # S->C {username, room_id}
    # Sảnh chờ và thách đấu
    LOBBY_LIST = "LOBBY_LIST"                  # C->S {}
    LOBBY_UPDATE = "LOBBY_UPDATE"              # S->C {players: [{username, status}]}
    CHALLENGE_SEND = "CHALLENGE_SEND"          # C->S {opponent}
    CHALLENGE_RECEIVED = "CHALLENGE_RECEIVED"  # S->C {challenge_id, from_user}
    CHALLENGE_ACCEPT = "CHALLENGE_ACCEPT"      # C->S {challenge_id}
    CHALLENGE_REJECT = "CHALLENGE_REJECT"      # C->S {challenge_id}
    CHALLENGE_RESULT = "CHALLENGE_RESULT"      # S->C {challenge_id, accepted}
    # Trận đấu và khán giả
    GAME_START = "GAME_START"                  # S->C {room_id, x_player, o_player, board_size, turn}
    MOVE = "MOVE"                              # C->S {room_id, row, col}
    GAME_STATE = "GAME_STATE"                  # S->C {room_id, board, turn, time_left}
    GAME_END = "GAME_END"                      # S->C {room_id, winner, reason}
    ROOM_LIST = "ROOM_LIST"                    # C->S {}
    ROOM_LIST_RESULT = "ROOM_LIST_RESULT"      # S->C {rooms: [...]}
    SPECTATE_JOIN = "SPECTATE_JOIN"            # C->S {room_id}
    SPECTATE_LEAVE = "SPECTATE_LEAVE"          # C->S {room_id}
    # Lịch sử
    HISTORY_REQUEST = "HISTORY_REQUEST"        # C->S {}
    HISTORY_RESULT = "HISTORY_RESULT"          # S->C {matches: [...]}


ALL_TYPES = frozenset(v for k, v in vars(MsgType).items() if not k.startswith("_"))


class ErrorCode:
    BAD_FRAME = "BAD_FRAME"            # độ dài gói không hợp lệ -> đóng kết nối
    BAD_JSON = "BAD_JSON"
    BAD_MESSAGE = "BAD_MESSAGE"
    UNKNOWN_TYPE = "UNKNOWN_TYPE"
    NOT_SUPPORTED = "NOT_SUPPORTED"
    SERVER_FULL = "SERVER_FULL"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class ProtocolError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def make_message(msg_type, data=None, request_id=None):
    return {
        "type": msg_type,
        "request_id": request_id,
        "timestamp": time.time(),
        "data": data if data is not None else {},
    }


def make_error(code, message, request_id=None):
    return make_message(MsgType.ERROR, {"code": code, "message": message}, request_id)


def validate_envelope(msg):
    """Chỉ kiểm tra khung message. Kiểm tra nội dung data là việc của validator.py."""
    if not isinstance(msg, dict):
        raise ProtocolError(ErrorCode.BAD_MESSAGE, "Message phải là JSON object")
    if not isinstance(msg.get("type"), str):
        raise ProtocolError(ErrorCode.BAD_MESSAGE, "Thiếu trường 'type'")
    if msg["type"] not in ALL_TYPES:
        raise ProtocolError(ErrorCode.UNKNOWN_TYPE, "Loại message không tồn tại")
    if not isinstance(msg.setdefault("data", {}), dict):
        raise ProtocolError(ErrorCode.BAD_MESSAGE, "'data' phải là object")
    request_id = msg.setdefault("request_id", None)
    if request_id is not None and not isinstance(request_id, str):
        raise ProtocolError(ErrorCode.BAD_MESSAGE, "'request_id' phải là chuỗi")
    return msg
