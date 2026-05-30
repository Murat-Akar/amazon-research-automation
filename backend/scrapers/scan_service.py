"""
Tarama servisi.
AmazonScraper'ı çalıştırır, sonuçları veritabanına kaydeder,
Scan ve Category kayıtlarını günceller.
"""

from datetime import datetime, UTC
from sqlalchemy.orm import Session
from sqlalchemy import asc, nulls_first

from backend.scrapers.amazon_scraper import AmazonScraper, RawProduct
from backend.models.product import Product, Scan, ProductStatus, ProductSource
from backend.models.category import Category
from backend.database import SessionLocal
from backend.utils.logger import setup_logger

logger = setup_logger(__name__)


def get_next_category(db: Session) -> Category | None:
    """
    Taranmayı bekleyen en yüksek öncelikli kategoriyi döner.

    Sıralama mantığı:
    1. Hiç taranmamışlar önce (last_scanned_at IS NULL)
    2. Cooldown süresi geçmiş olanlar
    3. Priority'ye göre (1 en yüksek)
    4. En uzun süredir taranmamış olan

    Returns:
        Taranacak Category nesnesi, yoksa None
    """
    candidates = (
        db.query(Category)
        .filter(Category.is_active == True)
        .order_by(
            nulls_first(asc(Category.last_scanned_at)),
            asc(Category.priority),
        )
        .all()
    )

    for cat in candidates:
        if cat.is_due():
            return cat

    return None


def run_scan(scan_id: int, category_slug: str, max_pages: int = 5) -> None:
    """
    Arka planda çalışan tarama görevi.
    Scraper'ı başlatır, ürünleri veritabanına yazar,
    Scan ve Category kayıtlarını günceller.

    Args:
        scan_id: Başlatılmış Scan kaydının ID'si
        category_slug: Taranacak kategorinin slug'ı (örn. "tools")
        max_pages: Kaç sayfa taransın
    """
    db: Session = SessionLocal()
    scraper = AmazonScraper()

    try:
        logger.info(f"Tarama servisi başladı: scan_id={scan_id}, kategori={category_slug}")

        # Kategori kaydını DB'den al
        category = db.query(Category).filter(Category.slug == category_slug).first()
        if not category:
            raise ValueError(f"Veritabanında kategori bulunamadı: {category_slug}")

        # URL'yi DB'den al — sabit listeden değil
        scraper_url = category.url

        # Scraper'ı çalıştır (URL ile doğrudan)
        raw_products: list[RawProduct] = scraper.scrape_url(
            url=scraper_url,
            category_slug=category_slug,
            max_pages=max_pages,
        )

        # Ürünleri veritabanına kaydet
        saved_count = 0
        skipped_count = 0

        for raw in raw_products:
            existing = db.query(Product).filter(Product.asin == raw.asin).first()
            if existing:
                skipped_count += 1
                logger.debug(f"ASIN zaten var, atlanıyor: {raw.asin}")
                continue

            product = Product(
                asin=raw.asin,
                title=raw.title,
                price=raw.price,
                category=raw.category,
                rating=raw.rating,
                review_count=raw.review_count,
                bsr=raw.bsr,
                image_url=raw.image_url,
                amazon_url=raw.amazon_url,
                status=ProductStatus.NEW,
                source=ProductSource.NEW_RELEASES,
                scan_id=scan_id,
            )
            db.add(product)
            saved_count += 1

        db.flush()

        # Scan kaydını güncelle
        scan = db.query(Scan).filter(Scan.id == scan_id).first()
        if scan:
            scan.status = "completed"
            scan.completed_at = datetime.now(UTC)
            scan.products_found = saved_count + skipped_count
            scan.products_filtered = saved_count

        # Category kaydını güncelle — cooldown için
        category.last_scanned_at = datetime.now(UTC)
        category.total_products_found += saved_count
        category.scan_count += 1

        db.commit()

        logger.info(
            f"Tarama tamamlandı: scan_id={scan_id} kategori={category_slug} | "
            f"yeni={saved_count}, atlandı={skipped_count}"
        )

    except Exception as e:
        logger.error(f"Tarama hatası: scan_id={scan_id} | {e}", exc_info=True)
        try:
            scan = db.query(Scan).filter(Scan.id == scan_id).first()
            if scan:
                scan.status = "failed"
                scan.completed_at = datetime.now(UTC)
                scan.error_message = str(e)[:500]
                db.commit()
        except Exception:
            pass

    finally:
        db.close()
