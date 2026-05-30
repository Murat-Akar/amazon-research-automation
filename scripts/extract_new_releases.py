"""
Amazon New Releases Kategori ve Subcategory Listesi Çıkarıcı.

requests + BeautifulSoup ile HTML parse eder — Chrome/screenshot gerekmez.

Çıktı: data/new_releases_categories.json
  {
    "extracted_at": "...",
    "categories": {
      "Kitchen & Dining": {
        "url": "https://...",
        "subcategories": {
          "Portable Bidets": "https://...",
          ...
        }
      },
      ...
    }
  }

Kullanım:
    python scripts/extract_new_releases.py
    python scripts/extract_new_releases.py --categories-only
    python scripts/extract_new_releases.py --resume
    python scripts/extract_new_releases.py --limit 5
"""

import sys
import time
import json
import argparse
import logging
from pathlib import Path
from datetime import datetime

import requests
from bs4 import BeautifulSoup

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_FILE = BASE_DIR / "data" / "new_releases_categories.json"
LOG_DIR = BASE_DIR / "data" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_DIR / "extract_new_releases.log", encoding="utf-8"),
    ]
)
logger = logging.getLogger(__name__)

NEW_RELEASES_URL = "https://www.amazon.com/gp/new-releases/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def get_page(url: str, retries: int = 3) -> BeautifulSoup | None:
    """URL'yi çek ve BeautifulSoup objesi döndür."""
    for attempt in range(retries):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=15)
            if resp.status_code == 200:
                return BeautifulSoup(resp.content, "html.parser")
            logger.warning(f"HTTP {resp.status_code}: {url}")
        except Exception as e:
            logger.warning(f"İstek hatası (deneme {attempt+1}): {e}")
        time.sleep(2)
    return None


def extract_sidebar_links(soup: BeautifulSoup) -> dict:
    """
    Sayfanın sol sidebar'ından (#zg-left-col) tüm linkleri çıkar.
    Returns: {"Category/Subcategory Name": "https://...", ...}
    """
    result = {}

    container = soup.select_one("#zg-left-col")
    if not container:
        # Alternatif selector'lar dene
        for sel in [".zg-left-col", "[id*=zg-left]", ".browseBox"]:
            container = soup.select_one(sel)
            if container:
                break

    if not container:
        logger.warning("Sidebar container bulunamadı")
        return result

    for a in container.select("a"):
        name = a.get_text(strip=True)
        href = a.get("href", "")
        if not name or not href:
            continue
        if not href.startswith("http"):
            href = "https://www.amazon.com" + href
        result[name] = href

    return result


def get_categories() -> dict:
    """
    Ana New Releases sayfasından tüm kategorileri çek.
    Returns: {"Category Name": "https://...", ...}
    """
    logger.info(f"Ana sayfa çekiliyor: {NEW_RELEASES_URL}")
    soup = get_page(NEW_RELEASES_URL)
    if not soup:
        logger.error("Ana sayfa çekilemedi!")
        return {}

    links = extract_sidebar_links(soup)

    # "Any Department" gibi genel linkleri filtrele
    skip = {"any department", "see all", "back"}
    filtered = {
        name: url for name, url in links.items()
        if name.lower() not in skip and "new-releases" in url
    }

    logger.info(f"Bulunan kategori sayısı: {len(filtered)}")
    return filtered


def get_subcategories(category_name: str, category_url: str) -> dict:
    """
    Bir kategorinin sayfasından subcategory listesini çek.
    Returns: {"Subcategory Name": "https://...", ...}
    """
    logger.info(f"  Subcategory çekiliyor: {category_name}")
    soup = get_page(category_url)
    if not soup:
        logger.warning(f"  Sayfa çekilemedi: {category_url}")
        return {}

    links = extract_sidebar_links(soup)

    # Üst kategori ve genel linkleri filtrele
    skip = {"any department", "see all", category_name.lower()}
    filtered = {
        name: url for name, url in links.items()
        if name.lower() not in skip
    }

    logger.info(f"  {category_name}: {len(filtered)} subcategory")
    return filtered


def load_existing() -> dict:
    """Mevcut JSON dosyasını yükle."""
    if OUTPUT_FILE.exists():
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"extracted_at": None, "categories": {}}


def save(data: dict):
    """Veriyi JSON dosyasına kaydet."""
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    logger.info(f"Kaydedildi: {OUTPUT_FILE}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--categories-only", action="store_true",
                        help="Sadece ana kategori listesini çıkar")
    parser.add_argument("--resume", action="store_true",
                        help="Kaldığı yerden devam et")
    parser.add_argument("--limit", type=int, default=0,
                        help="Test için kaç kategoriye girilecek (0=hepsi)")
    args = parser.parse_args()

    data = load_existing() if args.resume else {"extracted_at": None, "categories": {}}

    # === Kategorileri çek ===
    if not data["categories"] or not args.resume:
        categories = get_categories()
        if not categories:
            print("Hiç kategori bulunamadi!")
            return

        for name, url in categories.items():
            if name not in data["categories"]:
                data["categories"][name] = {"url": url, "subcategories": {}}

        data["extracted_at"] = datetime.now().isoformat()
        save(data)

    print(f"\n{len(data['categories'])} kategori bulundu:")
    for name in data["categories"]:
        print(f"  - {name}")

    if args.categories_only:
        print(f"\nKaydedildi: {OUTPUT_FILE}")
        return

    # === Her kategorinin subcategory'lerini çek ===
    cats = list(data["categories"].items())
    if args.limit:
        cats = cats[:args.limit]

    print(f"\nSubcategory'ler çekiliyor ({len(cats)} kategori)...")

    for i, (name, cat_data) in enumerate(cats):
        if args.resume and cat_data.get("subcategories"):
            logger.info(f"[{i+1}/{len(cats)}] Atlanıyor: {name}")
            continue

        subcats = get_subcategories(name, cat_data["url"])
        data["categories"][name]["subcategories"] = subcats
        save(data)

        # Rate limiting
        time.sleep(1.5)

    # Özet
    total_subs = sum(len(v["subcategories"]) for v in data["categories"].values())
    print(f"\n{'='*50}")
    print(f"Kategori    : {len(data['categories'])}")
    print(f"Subcategory : {total_subs}")
    print(f"Kaydedildi  : {OUTPUT_FILE}")
    print("Bu dosyayi Opus 4.6'ya vererek oncelik sirasi olusturun.")


if __name__ == "__main__":
    main()
