from __future__ import annotations

import asyncio
import json
import re
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, TextIO


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_ms(dt: datetime | None = None) -> int:
    target = dt or utc_now()
    return int(target.timestamp() * 1000)


class PlayerStatus(str, Enum):
    IDLE = "idle"
    IN_GAME = "inGame"
    DISCONNECTED = "disconnected"


class ChallengeStatus(str, Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


@dataclass
class ServerConfig:
    host: str = "0.0.0.0"
    port: int = 5000
    read_timeout_seconds: int = 90
    write_timeout_seconds: int = 10
    heartbeat_interval_seconds: int = 20
    reconnect_grace_seconds: int = 60
    challenge_timeout_seconds: int = 30
    max_message_bytes: int = 16384
    max_connections: int = 200
    log_directory: str = "logs"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ServerConfig:
        valid_fields = cls.__dataclass_fields__.keys()
        filtered = {k: v for k, v in data.items() if k in valid_fields}
        return cls(**filtered)

    def validate(self) -> tuple[bool, str]:
        if not isinstance(self.host, str) or not self.host.strip():
            return False, "host phải là chuỗi địa chỉ IP hợp lệ."
        if isinstance(self.port, bool) or not isinstance(self.port, int) or not (1 <= self.port <= 65535):
            return False, "port phải là số nguyên trong khoảng 1..65535."

        positive_ints = (
            ("read_timeout_seconds", self.read_timeout_seconds),
            ("write_timeout_seconds", self.write_timeout_seconds),
            ("heartbeat_interval_seconds", self.heartbeat_interval_seconds),
            ("reconnect_grace_seconds", self.reconnect_grace_seconds),
            ("challenge_timeout_seconds", self.challenge_timeout_seconds),
            ("max_connections", self.max_connections),
        )
        for name, val in positive_ints:
            if isinstance(val, bool) or not isinstance(val, int) or val <= 0:
                return False, f"{name} phải là số nguyên lớn hơn 0."

        if (
            isinstance(self.max_message_bytes, bool)
            or not isinstance(self.max_message_bytes, int)
            or self.max_message_bytes < 256
        ):
            return False, "max_message_bytes phải là số nguyên >= 256."
        if not isinstance(self.log_directory, str) or not self.log_directory.strip():
            return False, "log_directory không được để trống."

        return True, ""


@dataclass(frozen=True)
class MockAccount:
    """Tài khoản giả lập phục vụ demo — không lưu password, secret hay private key."""
    player_id: str
    username: str
    display_name: str
    rating: int


@dataclass
class PlayerSession:
    player_id: str
    username: str
    display_name: str
    rating: int
    token_hash: str
    status: PlayerStatus = PlayerStatus.IDLE
    current_connection_id: str | None = None
    current_match_id: str | None = None
    disconnected_at: datetime | None = None
    last_seen_at: datetime = field(default_factory=utc_now)

    def to_public_info(self) -> PlayerPublicInfo:
        return PlayerPublicInfo(
            player_id=self.player_id,
            username=self.username,
            display_name=self.display_name,
            rating=self.rating,
            status=self.status,
        )


@dataclass(frozen=True)
class PlayerPublicInfo:
    player_id: str
    username: str
    display_name: str
    rating: int
    status: PlayerStatus

    def to_dto(self) -> dict[str, Any]:
        return {
            "playerId": self.player_id,
            "username": self.username,
            "displayName": self.display_name,
            "rating": self.rating,
            "status": self.status.value,
        }


@dataclass
class ChallengeRecord:
    challenge_id: str
    from_player_id: str
    to_player_id: str
    created_at: datetime
    expires_at: datetime
    status: ChallengeStatus = ChallengeStatus.PENDING

    def to_dto(self) -> dict[str, Any]:
        return {
            "challengeId": self.challenge_id,
            "fromPlayerId": self.from_player_id,
            "toPlayerId": self.to_player_id,
            "createdAt": utc_ms(self.created_at),
            "expiresAt": utc_ms(self.expires_at),
            "status": self.status.value,
        }


@dataclass
class MatchRecord:
    match_id: str
    player_x_id: str
    player_o_id: str
    created_at: datetime
    board_size: int = 15
    is_active: bool = True

    def to_dto(self) -> dict[str, Any]:
        return {
            "matchId": self.match_id,
            "playerXId": self.player_x_id,
            "playerOId": self.player_o_id,
            "boardSize": self.board_size,
            "createdAt": utc_ms(self.created_at),
            "isActive": self.is_active,
        }


@dataclass(frozen=True)
class ClientEnvelope:
    msg_type: str
    request_id: str | None
    payload: dict[str, Any]


@dataclass(frozen=True)
class ValidationResult:
    is_valid: bool
    error_code: str | None = None
    error_message: str | None = None

    @staticmethod
    def ok() -> ValidationResult:
        return ValidationResult(True)

    @staticmethod
    def fail(code: str, message: str) -> ValidationResult:
        return ValidationResult(False, code, message)


def _strip_none(data: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in data.items() if v is not None}


def success_msg(
    msg_type: str,
    data: Any = None,
    request_id: str | None = None,
    message: str | None = None,
) -> dict[str, Any]:
    return _strip_none({
        "type": msg_type,
        "requestId": request_id,
        "ok": True,
        "message": message,
        "data": data,
        "timestamp": utc_ms(),
    })


def error_msg(
    error_code: str,
    message: str,
    request_id: str | None = None,
    msg_type: str = "ERROR",
) -> dict[str, Any]:
    return _strip_none({
        "type": msg_type,
        "requestId": request_id,
        "ok": False,
        "errorCode": error_code,
        "message": message,
        "timestamp": utc_ms(),
    })


def event_msg(
    msg_type: str,
    data: Any = None,
    message: str | None = None,
) -> dict[str, Any]:
    return _strip_none({
        "type": msg_type,
        "ok": True,
        "message": message,
        "data": data,
        "timestamp": utc_ms(),
    })


class ClientConnection:
    def __init__(
        self,
        connection_id: str,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        write_timeout_seconds: int,
    ) -> None:
        self.connection_id = connection_id
        self.reader = reader
        self._writer = writer
        self._write_timeout = float(write_timeout_seconds)
        self._write_lock = asyncio.Lock()
        self._closed = False
        self.player_id: str | None = None

        peer = writer.get_extra_info("peername")
        if isinstance(peer, tuple) and len(peer) >= 2:
            self.remote_endpoint = f"{peer[0]}:{peer[1]}"
        else:
            self.remote_endpoint = str(peer) if peer else "unknown"

    @property
    def is_closed(self) -> bool:
        return self._closed or self._writer.is_closing()

    async def send(self, payload: dict[str, Any]) -> bool:
        if self.is_closed:
            return False

        raw = (json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")

        async def _write_locked() -> bool:
            async with self._write_lock:
                if self.is_closed:
                    return False
                self._writer.write(raw)
                await self._writer.drain()
                return True

        try:
            return await asyncio.wait_for(_write_locked(), timeout=self._write_timeout)
        except (OSError, ConnectionError, RuntimeError, asyncio.TimeoutError, asyncio.CancelledError):
            return False

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            if not self._writer.is_closing():
                self._writer.close()
            await asyncio.wait_for(self._writer.wait_closed(), timeout=2.0)
        except Exception:
            pass


_TOKEN_MASK_RE = re.compile(
    r'"(sessionToken|token|password|secret)"\s*:\s*"[^"]*"',
    re.IGNORECASE,
)


class ServerLogger:
    """Đặt tạm ở models.py để không ghi đè file logger.py có sẵn của nhóm."""

    def __init__(self, log_directory: str) -> None:
        self._log_dir = Path(log_directory)
        self._lock = threading.Lock()
        self._file: TextIO | None = None
        self._current_date = ""
        self._closed = False

        try:
            self._log_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass

    def info(self, event_name: str, details: str) -> None:
        self._write("INFO", event_name, details)

    def warn(self, event_name: str, details: str) -> None:
        self._write("WARN", event_name, details)

    def error(self, event_name: str, details: str) -> None:
        self._write("ERROR", event_name, details)

    def _write(self, level: str, event_name: str, details: str) -> None:
        now = datetime.now(timezone.utc)
        ts = now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z"
        line = f"[{ts}] [{level}] [{self._sanitize(event_name)}] {self._sanitize(details)}"

        with self._lock:
            print(line, flush=True)
            if self._closed:
                return

            try:
                date_key = now.strftime("%Y%m%d")
                if self._file is None or self._current_date != date_key:
                    if self._file is not None:
                        self._file.close()
                    self._log_dir.mkdir(parents=True, exist_ok=True)
                    log_path = self._log_dir / f"server-{date_key}.log"
                    self._file = log_path.open("a", encoding="utf-8", buffering=1)
                    self._current_date = date_key
                self._file.write(line + "\n")
                self._file.flush()
            except OSError:
                pass

    @staticmethod
    def _sanitize(text: str) -> str:
        if not text:
            return ""
        single_line = text.replace("\r", " ").replace("\n", " ")
        return _TOKEN_MASK_RE.sub(r'"\1":"***"', single_line)

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            if self._file is not None:
                try:
                    self._file.close()
                except OSError:
                    pass
                self._file = None