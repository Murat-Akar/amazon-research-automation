"""
Tedarikçi (Alibaba) veritabanı modeli.
"""

from datetime import datetime, UTC
from sqlalchemy import String, Float, Integer, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from backend.database import Base


class SupplierData(Base):
    """Bir ürün için Alibaba tedarikçi verisi."""

    __tablename__ = "supplier_data"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(Integer, ForeignKey("products.id"), nullable=False, index=True)

    # Maliyet aralığı
    unit_cost_low: Mapped[float | None] = mapped_column(Float, nullable=True)   # En düşük birim fiyat ($)
    unit_cost_high: Mapped[float | None] = mapped_column(Float, nullable=True)  # En yüksek birim fiyat ($)
    moq: Mapped[int | None] = mapped_column(Integer, nullable=True)             # Minimum sipariş adedi
    supplier_count: Mapped[int | None] = mapped_column(Integer, nullable=True)  # Bulunan tedarikçi sayısı
    alibaba_url: Mapped[str | None] = mapped_column(String(500), nullable=True) # Arama URL'si

    # Meta
    collected_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC), nullable=False)

    def __repr__(self) -> str:
        return f"<SupplierData product_id={self.product_id} cost={self.unit_cost_low}-{self.unit_cost_high}>"
