"""
Scraper test scripti — scraper'ı doğrudan çalıştırır, veritabanına yazmaz.
Kullanım: python scripts/test_scraper.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.scrapers.amazon_scraper import AmazonScraper


def main():
    scraper = AmazonScraper()
    print("Tarama başlıyor: kategori=tools, max_pages=1")
    print("Tarayıcı açılacak — lütfen bekleyin...\n")

    products = scraper.scrape(category="tools", max_pages=1)

    print(f"\n{'='*60}")
    print(f"Bulunan ürün sayısı: {len(products)}")
    print(f"{'='*60}\n")

    for i, p in enumerate(products[:10], 1):
        print(f"{i:2}. [{p.asin}] {p.title[:60]}")
        print(f"     Fiyat: ${p.price}  |  Rating: {p.rating}  |  Yorumlar: {p.review_count}")
        print()


if __name__ == "__main__":
    main()
