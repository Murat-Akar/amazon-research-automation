"""
Filtreleme motoru.

BUSINESS_RULES.md'ye göre iki katmanlı filtre uygular:

1. HARD FILTER — Kesin eleme
   Food, Grocery, Chemical, Hazmat, Supplements kategorileri.
   Bu ürünler status=REJECTED olur, bir daha işleme girmez.
   Helium10/Keepa tokeni bunlara harcanmaz.

2. SOFT FILTER — Skor etkiler, elemez
   Fiyat aralığı dışı, electronic/complex ürün tipi vb.
   Bu ürünler status=FILTERED olur ama düşük skor alır.
"""

from dataclasses import dataclass
from sqlalchemy.orm import Session

from backend.models.product import Product, ProductStatus
from backend.models.score import FilterSettings
from backend.utils.logger import setup_logger

logger = setup_logger(__name__)


# ── Hard filter anahtar kelimeleri ──────────────────────────────────────────
# Ürün kategorisi veya başlığında bu kelimeler geçiyorsa kesin eleme yapılır.
# BUSINESS_RULES: "Bu kategorilere kullanıcı hiç girmez, token harcama."

HARD_FILTER_KEYWORDS = [
    # Gıda
    "food", "grocery", "gourmet", "snack", "beverage", "drink",
    "coffee", "protein powder", "cereal", "candy", "chocolate",
    # Sağlık / Supplement
    "supplement", "vitamin", "probiotic", "collagen", "omega",
    "whey", "creatine", "melatonin", "capsule", "tablet",
    # Kimyasal / Tehlikeli
    "chemical", "hazmat", "pesticide", "herbicide", "fertilizer",
    "bleach", "solvent", "acid", "aerosol",
    # Temizlik (chemical kategorisine giren türler)
    "detergent", "disinfectant",
]

# ── Soft filter: tercih edilen / kötü ürün tipleri ──────────────────────────
# Bu listeler skoru etkiler, ürünü elemez.
# BUSINESS_RULES 2.3: "Elektronik = kötü" kuralı yanlış — 3 tier ayrımı yapılır.

PREFERRED_PRODUCT_TYPES = ["mechanical", "hardware", "tools", "household", "simple"]

# Orta seviye elektronik: düşük skor ama eleme
SOFT_PENALIZED_PRODUCT_TYPES = ["electronic", "bluetooth", "smart", "wifi", "wireless"]

# Yüksek teknoloji: Faz 5 scoring'de sert ceza (elemeye yakın düşük skor)
# BUSINESS_RULES 2.3: tablet, telefon, laptop, akıllı saat, drone
HARD_PENALIZED_PRODUCT_TYPES = ["tablet", "smartphone", "laptop", "drone", "smartwatch"]


@dataclass
class FilterResult:
    """Tek bir ürün için filtre sonucu."""
    product_id: int
    asin: str
    action: str          # "rejected" | "filtered" | "skipped"
    reason: str = ""     # Neden elendi veya geçti


@dataclass
class FilterSummary:
    """Toplu filtre çalışması özeti."""
    total_processed: int = 0
    hard_rejected: int = 0
    soft_filtered: int = 0
    already_processed: int = 0

    def __str__(self) -> str:
        return (
            f"İşlenen: {self.total_processed} | "
            f"Hard elendi: {self.hard_rejected} | "
            f"Soft geçti: {self.soft_filtered} | "
            f"Zaten işlenmiş: {self.already_processed}"
        )


class FilterEngine:
    """
    Ürünleri BUSINESS_RULES.md kurallarına göre filtreler.
    Kurallar filter_settings tablosundan okunur — kod değişikliği gerekmez.
    """

    def __init__(self, db: Session):
        self.db = db
        self._settings: dict[str, str] = {}
        self._load_settings()

    # ── Public API ────────────────────────────────────────────────────────

    def run(self, scan_id: int | None = None) -> FilterSummary:
        """
        Status=NEW olan ürünlere filtre uygular.

        Args:
            scan_id: Sadece belirli bir taramanın ürünlerini filtrele.
                     None ise tüm NEW ürünler işlenir.

        Returns:
            FilterSummary — kaç ürün ne oldu
        """
        query = self.db.query(Product).filter(Product.status == ProductStatus.NEW)
        if scan_id is not None:
            query = query.filter(Product.scan_id == scan_id)

        products = query.all()
        summary = FilterSummary(total_processed=len(products))

        logger.info(f"Filtreleme başlıyor: {len(products)} ürün işlenecek (scan_id={scan_id})")

        for product in products:
            result = self._apply_filters(product)

            if result.action == "rejected":
                product.status = ProductStatus.REJECTED
                product.rejection_reason = result.reason
                summary.hard_rejected += 1
                logger.debug(f"HARD REJECT [{product.asin}]: {result.reason}")

            elif result.action == "filtered":
                product.status = ProductStatus.FILTERED
                summary.soft_filtered += 1
                logger.debug(f"FILTERED [{product.asin}]: filtrelerden geçti")

        self.db.commit()

        logger.info(f"Filtreleme tamamlandı: {summary}")
        return summary

    # ── Filtre mantığı ────────────────────────────────────────────────────

    def _apply_filters(self, product: Product) -> FilterResult:
        """
        Önce hard filter, sonra soft filter uygular.
        Hard filter geçerse soft filter'a bakar.
        """
        # 1. Hard filter — kesin eleme
        hard_reason = self._check_hard_filters(product)
        if hard_reason:
            return FilterResult(
                product_id=product.id,
                asin=product.asin,
                action="rejected",
                reason=hard_reason,
            )

        # 2. Soft filter — hepsi geçerse FILTERED
        # Soft filter şu an sadece loglama için kontrol eder.
        # Gerçek skor cezası Faz 5 scoring engine'de uygulanır.
        self._check_soft_filters(product)

        return FilterResult(
            product_id=product.id,
            asin=product.asin,
            action="filtered",
        )

    def _check_hard_filters(self, product: Product) -> str:
        """
        Hard filter kontrolü.
        Elenme sebebi string döner, geçerse boş string döner.
        """
        # Keyword kontrolü sadece category alanında yapılır.
        # Title'da arama false positive üretir ("drinking water safe hose" gibi).
        category_text = (product.category or "").lower()

        if self._is_setting_enabled("filter_category_enabled"):
            excluded = self._get_setting_list("excluded_categories")
            for keyword in excluded + HARD_FILTER_KEYWORDS:
                if keyword.lower() in category_text:
                    return f"hard_filter:category:{keyword}"

        # Fiyat hard limiti — $15 altı kesin eleme
        # BUSINESS_RULES: $15 altı "kötü" — private label için değmez
        if product.price is not None and self._is_setting_enabled("filter_price_enabled"):
            min_price = self._get_setting_float("filter_min_price", 15.0)
            max_price = self._get_setting_float("filter_max_price", 70.0)
            if product.price < min_price:
                return f"hard_filter:price_too_low:{product.price}"
            if product.price > max_price:
                return f"hard_filter:price_too_high:{product.price}"

        return ""

    def _check_soft_filters(self, product: Product) -> list[str]:
        """
        Soft filter kontrolü — ürünü elemez, sadece uyarıları döner.
        Bu uyarılar Faz 5'te scoring engine tarafından kullanılır.
        """
        warnings = []

        if product.price is not None:
            ideal_min = 25.0
            ideal_max = 50.0
            if product.price < ideal_min:
                warnings.append(f"soft:price_below_ideal:{product.price}")
            elif product.price > ideal_max:
                warnings.append(f"soft:price_above_ideal:{product.price}")

        return warnings

    # ── Ayar yardımcıları ─────────────────────────────────────────────────

    def _load_settings(self) -> None:
        """filter_settings tablosunu belleğe yükler."""
        rows = self.db.query(FilterSettings).all()
        self._settings = {row.key: row.value for row in rows}

    def _get_setting(self, key: str, default: str = "") -> str:
        return self._settings.get(key, default)

    def _get_setting_float(self, key: str, default: float) -> float:
        try:
            return float(self._settings.get(key, str(default)))
        except ValueError:
            return default

    def _get_setting_list(self, key: str) -> list[str]:
        """Virgülle ayrılmış ayarı liste olarak döner."""
        value = self._settings.get(key, "")
        return [item.strip().lower() for item in value.split(",") if item.strip()]

    def _is_setting_enabled(self, key: str) -> bool:
        return self._settings.get(key, "true").lower() == "true"
