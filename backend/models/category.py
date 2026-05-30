"""
Kategori veritabanı modeli.
Hangi kategorilerin taranacağını, ne zaman tarandığını ve önceliğini saklar.
"""

from datetime import datetime, UTC
from typing import Optional
from sqlalchemy import String, Integer, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from backend.database import Base


class Category(Base):
    """Amazon New Releases kategori kaydı."""

    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Kimlik bilgileri
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)

    # Hiyerarşi — parent_id NULL ise üst kategori
    parent_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("categories.id"), nullable=True, index=True)

    # Tarama kontrolü
    priority: Mapped[int] = mapped_column(Integer, default=3)          # 1=en yüksek, 5=en düşük
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)     # False: hiç taranmaz
    cooldown_days: Mapped[int] = mapped_column(Integer, default=7)     # Tekrar tarama için bekleme süresi

    # İstatistikler
    last_scanned_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    total_products_found: Mapped[int] = mapped_column(Integer, default=0)
    scan_count: Mapped[int] = mapped_column(Integer, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC), nullable=False)

    def is_due(self) -> bool:
        """
        Bu kategorinin taranma zamanı geldi mi?
        Hiç taranmamışsa veya cooldown süresi geçmişse True döner.
        """
        if not self.last_scanned_at:
            return True
        elapsed = (datetime.now(UTC).replace(tzinfo=None) - self.last_scanned_at).days
        return elapsed >= self.cooldown_days

    def __repr__(self) -> str:
        return f"<Category slug={self.slug} priority={self.priority}>"
