"""
Filtreleme scripti.
DB'deki status=NEW ürünlere hard/soft filtre uygular.

Kullanim:
  python scripts/run_filters.py              # Tüm NEW ürünleri filtrele
  python scripts/run_filters.py --scan 4    # Sadece scan_id=4'ün ürünleri
"""

import sys
import os
import argparse
import logging

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)

from backend.database import SessionLocal, create_tables
from backend.models.product import Product, ProductStatus
from backend.engines.filter_engine import FilterEngine


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scan", type=int, default=None, help="Sadece bu scan_id'nin urunlerini filtrele")
    args = parser.parse_args()

    create_tables()
    db = SessionLocal()

    try:
        # Filtreleme öncesi durum
        total_new = db.query(Product).filter(Product.status == ProductStatus.NEW).count()

        if total_new == 0:
            print("Filtrelenecek urun yok (status=NEW olan urun bulunamadi).")
            print("Once tarama yapın: python scripts/run_full_scan.py")
            return

        print(f"Filtrelenecek urun: {total_new}")
        if args.scan:
            print(f"Sadece scan_id={args.scan}")
        print("-" * 50)

        # Filtreyi çalıştır
        engine = FilterEngine(db=db)
        summary = engine.run(scan_id=args.scan)

        # Özet
        print()
        print("=" * 50)
        print("FILTRELEME TAMAMLANDI")
        print("=" * 50)
        print(f"Islenen        : {summary.total_processed}")
        print(f"Hard elendi    : {summary.hard_rejected}")
        print(f"Soft gecti     : {summary.soft_filtered}")
        print()

        # Hard reject örnekleri
        if summary.hard_rejected > 0:
            print("--- Hard Elenen Ornekler (ilk 10) ---")
            rejected = (
                db.query(Product)
                .filter(Product.status == ProductStatus.REJECTED)
                .limit(10)
                .all()
            )
            for p in rejected:
                print(f"  [{p.asin}] {p.title[:50]}")
                print(f"           Sebep: {p.rejection_reason}")
            print()

        # Filtered örnekleri
        if summary.soft_filtered > 0:
            print("--- Filtreyi Gecen Ornekler (ilk 10) ---")
            filtered = (
                db.query(Product)
                .filter(Product.status == ProductStatus.FILTERED)
                .limit(10)
                .all()
            )
            for p in filtered:
                price = f"${p.price:.2f}" if p.price else "N/A"
                print(f"  [{p.asin}] {p.title[:50]}")
                print(f"           {price}  |  {p.rating} stars  |  {p.review_count} reviews")

    finally:
        db.close()


if __name__ == "__main__":
    main()
