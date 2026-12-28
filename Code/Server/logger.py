"""Ghi log phía Server: thời gian, mức độ, nội dung. KHÔNG ghi mật khẩu hay token."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_DIR = Path(__file__).resolve().parents[2] / "logs"


def get_logger(name: str = "caro_server", log_dir: Path = LOG_DIR) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:  # đã cấu hình rồi thì không gắn thêm
        return logger

    log_dir.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(threadName)s | %(message)s")

    # File tối đa 1 MB, giữ lại 3 file cũ
    file_handler = RotatingFileHandler(
        log_dir / "server.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    console_handler = logging.StreamHandler()
    for handler in (file_handler, console_handler):
        handler.setFormatter(fmt)
        logger.addHandler(handler)

    logger.setLevel(logging.INFO)
    return logger
