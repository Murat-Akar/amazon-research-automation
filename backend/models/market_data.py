"""
Pazar analizi veritabanı modeli.
Helium 10 ve Keepa'dan gelen talep/rekabet verilerini saklar.
"""

from datetime import datetime, UTC
from sqlalchemy import String, Float, Integer, DateTime, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column
from backend.database import Base
import enum


class TrendLabel(str, enum.Enum):
    """Arama hacmi trendi."""
    GROWING = "growing"
    STABLE = "stable"
    DECLINING = "declining"
    SEASONAL = "seasonal"
    UNKNOWN = "unknown"


class DataSource(str, enum.Enum):
    """Verinin hangi kaynaktan geldiği."""
    HELIUM10 = "helium10"
    KEEPA = "keepa"
    ESTIMATED = "estimated"


class MarketData(Base):
    """Bir ürün için pazar analizi verisi."""

    __tablename__ = "market_data"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(Integer, ForeignKey("products.id"), nullable=False, index=True)

    # Talep verileri
    main_keyword: Mapped[str | None] = mapped_column(String(200), nullable=True)
    search_volume: Mapped[int | None] = mapped_column(Integer, nullable=True)         # Aylık arama hacmi
    trend_direction: Mapped[str | None] = mapped_column(SAEnum(TrendLabel), nullable=True)
    trend_percentage: Mapped[float | None] = mapped_column(Float, nullable=True)      # % değişim (90 gün)
    seasonality_label: Mapped[str | None] = mapped_column(String(50), nullable=True)  # seasonal / non-seasonal

    # Rekabet verileri (top 10 ürün)
    avg_review_top10: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_revenue_top10: Mapped[float | None] = mapped_column(Float, nullable=True)     # Tahmini aylık gelir
    review_to_revenue_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Yeni giriş göstergesi
    low_review_sellers_count: Mapped[int | None] = mapped_column(Integer, nullable=True)   # 0-40 yorum arası satıcı sayısı
    low_review_sellers_revenue: Mapped[float | None] = mapped_column(Float, nullable=True)  # Bu satıcıların toplam geliri
    new_entrant_success_rate: Mapped[float | None] = mapped_column(Float, nullable=True)   # % oran

    # Meta
    data_source: Mapped[str | None] = mapped_column(SAEnum(DataSource), nullable=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC), nullable=False)

    def __repr__(self) -> str:
        return f"<MarketData product_id={self.product_id} keyword={self.main_keyword}>"
