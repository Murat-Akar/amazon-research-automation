"""
Tam entegrasyon testi.
- Sıradaki kategoriyi DB'den alır
- Scraper'ı çalıştırır
- Sonuçları veritabanına kaydeder
- Özet istatistik basar

Kullanım:
  python scripts/run_full_scan.py                  # Otomatik sonraki kategori
  python scripts/run_full_scan.py tools            # Belirli kategori
  python scripts/run_full_scan.py tools --pages 2  # Sayfa sayısı belirt
"""

import sys
import os
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import logging
from datetime import datetime, UTC
from backend.database import SessionLocal, create_tables
from backend.models.product import Scan, Product, ProductStatus
from backend.models.category import Category
from backend.scrapers.scan_service import run_scan, get_next_category


def main():
    # SQLAlchemy SQL loglarını sustur — terminal çıktısını okunabilir tutar
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)

    parser = argparse.ArgumentParser()
    parser.add_argument("category", nargs="?", default=None, help="Kategori slug (opsiyonel)")
    parser.add_argument("--pages", type=int, default=2, help="Taranacak sayfa sayisi (varsayilan: 2)")
    args = parser.parse_args()

    create_tables()
    db = SessionLocal()

    try:
        # Kategori seç
        if args.category:
            category = db.query(Category).filter(Category.slug == args.category).first()
            if not category:
                print(f"Hata: '{args.category}' kategorisi bulunamadi.")
                print("Gecerli kategoriler icin: python scripts/seed_categories.py")
                sys.exit(1)
        else:
            category = get_next_category(db)
            if not category:
                print("Taranacak kategori yok — tum kategoriler cooldown'da.")
                sys.exit(0)

        print(f"Kategori    : {category.display_name} ({category.slug})")
        print(f"Sayfa sayisi: {args.pages}")
        print(f"Son tarama  : {category.last_scanned_at or 'Hic taranmamis'}")
        print("-" * 50)

        # Scan kaydı oluştur
        scan = Scan(category=category.slug, status="running")
        db.add(scan)
        db.commit()
        db.refresh(scan)

        print(f"Scan ID: {scan.id} — tarayici aciliyor...")
        print()

        # Tarama başlat (senkron — tamamlanana kadar bekler)
        start_time = datetime.now(UTC)
        run_scan(scan_id=scan.id, category_slug=category.slug, max_pages=args.pages)
        elapsed = (datetime.now(UTC) - start_time).seconds

        # Sonuçları oku
        db.expire_all()
        scan = db.query(Scan).filter(Scan.id == scan.id).first()
        total_in_db = db.query(Product).filter(Product.scan_id == scan.id).count()

        print()
        print("=" * 50)
        print(f"TARAMA TAMAMLANDI ({elapsed} saniye)")
        print("=" * 50)
        print(f"Durum           : {scan.status}")
        print(f"Bulunan urun    : {scan.products_found}")
        print(f"DB'ye kaydedilen: {total_in_db}")
        print()

        if total_in_db > 0:
            print("--- Ilk 10 Urun ---")
            products = (
                db.query(Product)
                .filter(Product.scan_id == scan.id)
                .limit(10)
                .all()
            )
            for i, p in enumerate(products, 1):
                price = f"${p.price:.2f}" if p.price else "N/A"
                rating = f"{p.rating}" if p.rating else "N/A"
                reviews = f"{p.review_count}" if p.review_count else "N/A"
                print(f"{i:2}. [{p.asin}] {p.title[:55]}")
                print(f"     {price}  |  {rating} stars  |  {reviews} reviews")

        if scan.error_message:
            print(f"\nHata mesaji: {scan.error_message}")

    finally:
        db.close()


if __name__ == "__main__":
    main()
