"""
Veritabanı bağlantısı ve session yönetimi.
SQLAlchemy ORM kullanır. Tüm modeller buradan Base'i miras alır.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session
from typing import Generator
from pathlib import Path
from backend.config import settings
from backend.utils.logger import setup_logger

logger = setup_logger(__name__)

# SQLite için dizin yoksa oluştur
db_path = settings.database_url.replace("sqlite:///", "")
Path(db_path).parent.mkdir(parents=True, exist_ok=True)

# Engine oluştur
# check_same_thread=False: FastAPI'de birden fazla thread kullanabilmek için
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},
    echo=False,
)

# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Tüm SQLAlchemy modelleri bu sınıftan türetilir."""
    pass


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency injection için veritabanı session'ı sağlar.
    Her istek sonunda session otomatik kapanır.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_tables() -> None:
    """
    Veritabanı tablolarını oluşturur (yoksa).
    Uygulama başlarken çağrılır.
    """
    # Modellerin import edilmesi gerekiyor ki Base.metadata bilsin
    from backend.models import product, market_data, supplier, score, category  # noqa: F401

    Base.metadata.create_all(bind=engine)
    logger.info("Veritabanı tabloları hazır.")
