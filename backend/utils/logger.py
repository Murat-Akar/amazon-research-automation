"""
Merkezi loglama modülü.
Hem dosyaya hem konsola yazar. Tüm modüller buradan logger alır.
"""

import logging
import sys
from pathlib import Path
from backend.config import settings


def setup_logger(name: str) -> logging.Logger:
    """
    Verilen isimde bir logger oluşturur ve yapılandırır.

    Args:
        name: Logger adı (genellikle __name__ kullanılır)

    Returns:
        Yapılandırılmış Logger nesnesi
    """
    logger = logging.getLogger(name)

    # Zaten handler eklenmiş ise tekrar ekleme
    if logger.handlers:
        return logger

    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logger.setLevel(log_level)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Konsol handler — Windows'ta UTF-8 zorla (Türkçe karakter sorunu)
    stream = open(sys.stdout.fileno(), mode="w", encoding="utf-8", buffering=1, closefd=False)
    console_handler = logging.StreamHandler(stream)
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # Dosya handler — log dizini yoksa oluştur
    log_path = Path(settings.log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setLevel(log_level)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger
