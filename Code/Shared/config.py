"""Đọc cấu hình từ file JSON.

Thứ tự tìm file: tham số path -> biến môi trường CARO_CONFIG -> Code/config.json.
Không có file mặc định thì dùng giá trị mặc định; file được chỉ định mà thiếu thì báo lỗi.
"""
import json
import os
from dataclasses import dataclass, fields
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "config.json"


@dataclass(frozen=True)
class ServerConfig:
    host: str = "0.0.0.0"
    port: int = 5000
    max_clients: int = 200


@dataclass(frozen=True)
class ClientConfig:
    host: str = "127.0.0.1"
    port: int = 5000


@dataclass(frozen=True)
class NetworkConfig:
    connect_timeout: float = 5.0
    send_timeout: float = 5.0
    heartbeat_interval: float = 10.0
    heartbeat_timeout: float = 30.0
    frame_timeout: float = 15.0
    max_message_bytes: int = 65536


@dataclass(frozen=True)
class GameConfig:
    turn_seconds: int = 30
    reconnect_seconds: int = 60


@dataclass(frozen=True)
class Config:
    server: ServerConfig = ServerConfig()
    client: ClientConfig = ClientConfig()
    network: NetworkConfig = NetworkConfig()
    game: GameConfig = GameConfig()


def load_config(path=None):
    explicit = path or os.environ.get("CARO_CONFIG")
    file = Path(explicit) if explicit else DEFAULT_PATH
    if not explicit and not file.exists():
        return Config()
    with open(file, encoding="utf-8") as f:
        raw = json.load(f)
    sections = {}
    for section in fields(Config):
        sections[section.name] = section.type(**raw.get(section.name, {}))
    config = Config(**sections)
    net = config.network
    if not 0 < net.heartbeat_interval < net.heartbeat_timeout:
        raise ValueError("Cần 0 < heartbeat_interval < heartbeat_timeout")
    return config
