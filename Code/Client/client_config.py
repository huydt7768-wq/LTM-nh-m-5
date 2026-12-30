import json
import os
from dataclasses import dataclass, asdict

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "client_config.json")


@dataclass
class ClientConfig:
    host: str = "127.0.0.1"
    port: int = 5555
    connect_timeout: float = 5.0
    socket_timeout: float = 10.0
    reconnect_attempts: int = 3
    reconnect_delay: float = 2.0
    heartbeat_interval: float = 10.0

    @classmethod
    def load(cls, path: str = CONFIG_FILE) -> "ClientConfig":
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return cls(
                    host=str(data.get("host", cls.host)),
                    port=int(data.get("port", cls.port)),
                    connect_timeout=float(data.get("connect_timeout", cls.connect_timeout)),
                    socket_timeout=float(data.get("socket_timeout", cls.socket_timeout)),
                    reconnect_attempts=int(data.get("reconnect_attempts", cls.reconnect_attempts)),
                    reconnect_delay=float(data.get("reconnect_delay", cls.reconnect_delay)),
                    heartbeat_interval=float(data.get("heartbeat_interval", cls.heartbeat_interval)),
                )
            except (json.JSONDecodeError, ValueError, OSError):
                pass
        return cls()

    def save(self, path: str = CONFIG_FILE) -> None:
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(asdict(self), f, indent=2, ensure_ascii=False)
        except OSError:
            pass