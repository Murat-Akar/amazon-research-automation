"""
Ürün ve Tarama veritabanı modelleri.
"""

from datetime import datetime, UTC
from sqlalchemy import String, Float, Integer, DateTime, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column
from backend.database import Base
import enum


class ProductStatus(str, enum.Enum):
    """Ürünün pipeline'daki mevcut durumu."""
    NEW = "new"               # Az önce keşfedildi
    FILTERED = "filtered"     # Filtreden geçti
    ANALYZED = "analyzed"     # Pazar analizi yapıldı
    SCORED = "scored"         # Puanlandı
    REJECTED = "rejected"     # Filtreye takıldı / elendi


class ProductSource(str, enum.Enum):
    """Ürünün nereden bulunduğu."""
    NEW_RELEASES = "new_releases"
    SEARCH = "search"


class Product(Base):
    """Amazon ürün kaydı."""

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    asin: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    category: Mapped[str | None] = mapped_column(String(200), nullable=True)
    rating: Mapped[float | None] = mapped_column(Float, nullable=True)
    review_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bsr: Mapped[int | None] = mapped_column(Integer, nullable=True)  # Best Seller Rank
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    amazon_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # AI sınıflandırma (Faz 2'de doldurulacak)
    product_type: Mapped[str | None] = mapped_column(String(50), nullable=True)   # mechanical / food / chemical / etc.
    complexity: Mapped[str | None] = mapped_column(String(20), nullable=True)     # simple / moderate / complex
    pl_suitability: Mapped[str | None] = mapped_column(String(20), nullable=True) # high / medium / low

    # Pipeline durumu
    status: Mapped[str] = mapped_column(
        SAEnum(ProductStatus), default=ProductStatus.NEW, nullable=False
    )
    source: Mapped[str] = mapped_column(
        SAEnum(ProductSource), default=ProductSource.NEW_RELEASES, nullable=False
    )
    rejection_reason: Mapped[str | None] = mapped_column(String(200), nullable=True)

    # Zaman damgaları
    discovered_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC), nullable=False)
    scan_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)

    def __repr__(self) -> str:
        return f"<Product asin={self.asin} title={self.title[:40]}>"


class Scan(Base):
    """Bir tarama oturumu kaydı."""

    __tablename__ = "scans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="running", nullable=False)  # running / completed / failed

    started_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    products_found: Mapped[int] = mapped_column(Integer, default=0)
    products_filtered: Mapped[int] = mapped_column(Integer, default=0)
    products_rejected: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)

    def __repr__(self) -> str:
        return f"<Scan id={self.id} category={self.category} status={self.status}>"
