"""
Puanlama veritabanı modeli.
6 boyutlu skor + ağırlıklı final skor.
"""

from datetime import datetime, UTC
from sqlalchemy import String, Float, Integer, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column
from backend.database import Base


class Score(Base):
    """Bir ürünün 6 boyutlu puan kartı."""

    __tablename__ = "scores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(Integer, ForeignKey("products.id"), nullable=False, unique=True, index=True)

    # 6 boyutlu skor (her biri 1.0 - 10.0)
    demand_score: Mapped[float | None] = mapped_column(Float, nullable=True)       # Talep gücü
    competition_score: Mapped[float | None] = mapped_column(Float, nullable=True)  # Rekabet seviyesi (düşük rekabet = yüksek skor)
    entry_score: Mapped[float | None] = mapped_column(Float, nullable=True)        # Yeni giriş kolaylığı
    margin_score: Mapped[float | None] = mapped_column(Float, nullable=True)       # Kâr marjı
    sourcing_score: Mapped[float | None] = mapped_column(Float, nullable=True)     # Tedarik kolaylığı
    risk_score: Mapped[float | None] = mapped_column(Float, nullable=True)         # Risk (düşük risk = yüksek skor)

    # Ağırlıklı final skor
    final_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Claude AI analiz özeti
    ai_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    scored_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC), nullable=False)

    def __repr__(self) -> str:
        return f"<Score product_id={self.product_id} final={self.final_score}>"


class FilterSettings(Base):
    """Kullanıcı tarafından ayarlanabilen filtre ve sistem ayarları."""

    __tablename__ = "filter_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    value: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(String(300), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC))

    def __repr__(self) -> str:
        return f"<FilterSettings {self.key}={self.value}>"
