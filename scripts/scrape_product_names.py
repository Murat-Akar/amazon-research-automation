"""
Amazon New Releases sayfalarından ürün isimlerini çeker.

Her onaylı subcategory için:
1. new_releases_categories.json'dan URL al
2. Sayfayı requests+BS4 ile çek
3. Ürün başlıklarını parse et (img alt attribute)
4. Başlıkları kısalt ve temizle → Xray için uygun keyword'e çevir
5. data/product_queue.json'a kaydet (pending status ile)

Kullanım:
    python scripts/scrape_product_names.py --subcategory "Storage & Organization" --category "Home & Kitchen"
    python scripts/scrape_product_names.py --all           # tüm 59 subcategory
    python scripts/scrape_product_names.py --all --limit 5 # ilk 5 subcategory (test)
    python scripts/scrape_product_names.py --queue         # mevcut kuyruğu listele
"""

import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import json
import time
import re
import argparse
import logging
from pathlib import Path
from datetime import datetime

import requests
from bs4 import BeautifulSoup

BASE_DIR = Path(__file__).resolve().parent.parent
CATEGORIES_FILE = BASE_DIR / "data" / "new_releases_categories.json"
TRACKER_JSON = BASE_DIR / "data" / "research_tracker.json"
QUEUE_FILE = BASE_DIR / "data" / "product_queue.json"
LOG_DIR = BASE_DIR / "data" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_DIR / "scrape_product_names.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

# Başlık temizleme için çıkarılacak kalıplar
REMOVE_PATTERNS = [
    r"\(\d+[\s-]?pack\)",         # (2 Pack), (3-Pack)
    r"\(\d+[\s-]?count\)",        # (100 Count)
    r"\(\d+[\s-]?pieces?\)",      # (5 Pieces)
    r"\b\d+[\s-]?(oz|lb|ml|cm|mm|ft|inch|in|fl)\b",  # 16oz, 32ml
    r"\bpack of \d+\b",           # pack of 3
    r"\bset of \d+\b",            # set of 4
    r"\bx\d+\b",                  # x2, x4
    r"[^\x00-\x7F]+",             # non-ASCII karakterler (Çince vs.)
]

# Başlığı kesen ayraçlar (bu karakterden sonrası atılır)
SPLIT_ON = [" - ", " | ", ", For ", " For ", " with "]

# En fazla kaç kelime alınacak
MAX_WORDS = 6


def clean_title(raw_title: str) -> str:
    """
    Amazon ürün başlığını Xray araması için uygun kısa keyword'e çevirir.

    'Acclsoop Balloon Pump Electric with Dual Nozzles & Tying Tool - Portable...'
    → 'balloon pump electric dual nozzles'
    """
    title = raw_title.strip()

    # Regex kalıpları temizle
    for pattern in REMOVE_PATTERNS:
        title = re.sub(pattern, "", title, flags=re.IGNORECASE)

    # Ayraçta kes (ilk parçayı al)
    for sep in SPLIT_ON:
        if sep.lower() in title.lower():
            idx = title.lower().find(sep.lower())
            title = title[:idx]
            break

    # Kelime sayısını sınırla
    words = title.split()
    if len(words) > MAX_WORDS:
        words = words[:MAX_WORDS]
    title = " ".join(words)

    # Küçük harf, gereksiz karakterleri temizle
    title = title.lower()
    title = re.sub(r"[^\w\s&'-]", "", title)
    title = re.sub(r"\s+", " ", title).strip()

    return title


def _extract_titles_from_page(soup: BeautifulSoup) -> list[str]:
    """Tek bir sayfa soup'undan ürün başlıklarını çıkar."""
    titles = []
    for item in soup.select("div.zg-grid-general-faceout"):
        img = item.select_one("img.a-dynamic-image")
        if img and img.get("alt"):
            alt = img["alt"].strip()
            if len(alt) > 10:
                titles.append(alt)
    return titles


def _get_next_url(soup: BeautifulSoup) -> str | None:
    """Sayfadaki 'Next' linkini döndür. Yoksa None."""
    next_link = soup.select_one("li.a-last a")
    if not next_link:
        return None
    href = next_link.get("href", "")
    if not href:
        return None
    if href.startswith("http"):
        return href
    return "https://www.amazon.com" + href


def fetch_product_titles(start_url: str, max_pages: int = 3, delay: float = 1.5) -> list[str]:
    """
    Amazon New Releases sayfasından ürün başlıklarını çeker.
    Sayfa sayfa ilerler (max_pages kadar).

    Her sayfada ~30 ürün var → 3 sayfa = ~90 başlık.
    img.a-dynamic-image alt attribute'undan okur, tıklamaya gerek yok.

    Args:
        start_url:  İlk sayfa URL'si
        max_pages:  Kaç sayfa gezilsin (varsayılan 3)
        delay:      Sayfalar arası bekleme (saniye)

    Returns:
        Ham başlık listesi (tekrarsız)
    """
    all_titles = []
    seen = set()
    current_url = start_url

    for page_num in range(1, max_pages + 1):
        try:
            resp = requests.get(current_url, headers=HEADERS, timeout=15)
            resp.raise_for_status()
        except requests.RequestException as e:
            logger.error(f"Sayfa {page_num} HTTP hatası: {e}")
            break

        soup = BeautifulSoup(resp.content, "html.parser")
        page_titles = _extract_titles_from_page(soup)

        new_count = 0
        for t in page_titles:
            if t not in seen:
                seen.add(t)
                all_titles.append(t)
                new_count += 1

        logger.info(f"  Sayfa {page_num}: {new_count} yeni başlık (toplam: {len(all_titles)})")

        # Sonraki sayfa var mı?
        next_url = _get_next_url(soup)
        if not next_url:
            logger.info(f"  Sayfa {page_num}: son sayfa, daha fazla yok.")
            break

        current_url = next_url
        if page_num < max_pages:
            time.sleep(delay)

    return all_titles


def load_categories() -> dict:
    """new_releases_categories.json'dan URL haritasını yükle."""
    if not CATEGORIES_FILE.exists():
        raise FileNotFoundError(f"Kategori dosyası bulunamadı: {CATEGORIES_FILE}")
    with open(CATEGORIES_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def load_tracker() -> dict:
    """research_tracker.json'dan onaylı subcategory'leri yükle."""
    if not TRACKER_JSON.exists():
        raise FileNotFoundError(f"Tracker dosyası bulunamadı: {TRACKER_JSON}")
    with open(TRACKER_JSON, "r", encoding="utf-8") as f:
        return json.load(f)


def load_queue() -> dict:
    """product_queue.json'u yükle (yoksa boş oluştur)."""
    if QUEUE_FILE.exists():
        with open(QUEUE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"last_updated": None, "items": []}


def save_queue(queue: dict):
    """product_queue.json'u kaydet."""
    queue["last_updated"] = datetime.now().isoformat()
    QUEUE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(QUEUE_FILE, "w", encoding="utf-8") as f:
        json.dump(queue, f, indent=2, ensure_ascii=False)


def _normalize(text: str) -> str:
    """
    Karşılaştırma için metni normalize eder:
    aksan kaldır, küçük harf, noktalama temizle.
    'Home Décor' → 'home decor', "Kids' Home Store" → 'kids home store'
    """
    import unicodedata
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    text = text.lower()
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def get_subcategory_url(categories_data: dict, category: str, subcategory: str) -> str | None:
    """
    new_releases_categories.json'dan subcategory URL'sini döndür.
    Önce birebir eşleşme, bulamazsa normalize edilmiş fuzzy match dener.
    """
    cats = categories_data.get("categories", {})

    # Kategori bul (normalize ile)
    matched_cat = None
    norm_cat = _normalize(category)
    for key in cats:
        if key == category or _normalize(key) == norm_cat:
            matched_cat = key
            break

    if not matched_cat:
        return None

    subs = cats[matched_cat].get("subcategories", {})

    # Subcategory bul (normalize ile)
    norm_sub = _normalize(subcategory)
    for key, url in subs.items():
        if key == subcategory or _normalize(key) == norm_sub:
            return url

    return None


def scrape_subcategory(
    categories_data: dict,
    category: str,
    subcategory: str,
    max_pages: int = 3,
    page_delay: float = 1.5,
) -> list[dict]:
    """
    Tek bir subcategory için ürün isimlerini çek ve temizle.
    max_pages sayfa gezilir (~30 ürün/sayfa → 3 sayfa = ~90 ham başlık).

    Returns:
        [{"raw_title": "...", "keyword": "...", "category": "...", "subcategory": "..."}]
    """
    url = get_subcategory_url(categories_data, category, subcategory)
    if not url:
        logger.warning(f"URL bulunamadı: {category} > {subcategory}")
        return []

    logger.info(f"Çekiliyor: {category} > {subcategory} ({max_pages} sayfa)")
    raw_titles = fetch_product_titles(url, max_pages=max_pages, delay=page_delay)

    if not raw_titles:
        logger.warning(f"Ürün bulunamadı: {category} > {subcategory}")
        return []

    results = []
    seen_keywords = set()
    for raw in raw_titles:
        keyword = clean_title(raw)
        if not keyword or len(keyword) < 5:
            continue
        if keyword in seen_keywords:
            continue
        seen_keywords.add(keyword)
        results.append({
            "raw_title":   raw[:120],
            "keyword":     keyword,
            "category":    category,
            "subcategory": subcategory,
            "status":      "pending",
            "added_at":    datetime.now().strftime("%Y-%m-%d"),
        })

    logger.info(f"  {len(results)} unique keyword bulundu")
    return results


def add_to_queue(new_items: list[dict]) -> tuple[int, int]:
    """
    Kuyruğa yeni item'lar ekle, tekrar edenleri atla.
    Returns: (eklenen, atlanan)
    """
    queue = load_queue()
    existing_keys = {
        (item["category"], item["subcategory"], item["keyword"])
        for item in queue["items"]
    }

    added = 0
    skipped = 0
    for item in new_items:
        key = (item["category"], item["subcategory"], item["keyword"])
        if key in existing_keys:
            skipped += 1
        else:
            queue["items"].append(item)
            existing_keys.add(key)
            added += 1

    save_queue(queue)
    return added, skipped


def print_queue():
    """Mevcut kuyruğu terminale yazdır."""
    queue = load_queue()
    items = queue.get("items", [])
    if not items:
        print("Kuyruk boş.")
        return

    pending = [i for i in items if i["status"] == "pending"]
    done    = [i for i in items if i["status"] == "done"]

    print(f"\nToplam: {len(items)} keyword  |  Bekleyen: {len(pending)}  |  Tamamlanan: {len(done)}")
    print(f"{'#':<4} {'Kategori > Subkategori':<50} {'Keyword':<40} {'Durum'}")
    print("-" * 110)
    for i, item in enumerate(items, 1):
        label = f"{item['category']} > {item['subcategory']}"
        print(f"{i:<4} {label:<50} {item['keyword']:<40} {item['status']}")


def main():
    parser = argparse.ArgumentParser(description="Amazon New Releases ürün isimlerini çek")
    parser.add_argument("--category",    help="Kategori adı (ör: 'Home & Kitchen')")
    parser.add_argument("--subcategory", help="Alt kategori adı (ör: 'Storage & Organization')")
    parser.add_argument("--all",         action="store_true", help="Tüm onaylı 59 subcategory'yi tara")
    parser.add_argument("--limit",       type=int, default=0, help="--all ile en fazla N subcategory (test için)")
    parser.add_argument("--max-pages",   type=int, default=3,  help="Her subcategory'de kaç sayfa gezilsin (varsayılan: 3, ~90 ürün)")
    parser.add_argument("--queue",       action="store_true", help="Mevcut kuyruğu listele")
    parser.add_argument("--delay",       type=float, default=2.0, help="Requestler arası bekleme (saniye)")
    args = parser.parse_args()

    if args.queue:
        print_queue()
        return

    categories_data = load_categories()
    all_new_items = []

    if args.all:
        tracker = load_tracker()
        subcats = list(tracker["subcategories"].values())
        if args.limit > 0:
            subcats = subcats[:args.limit]

        print(f"{len(subcats)} subcategory taranacak...\n")
        for i, entry in enumerate(subcats, 1):
            cat  = entry["category"]
            sub  = entry["subcategory"]
            print(f"[{i}/{len(subcats)}] {cat} > {sub}")
            items = scrape_subcategory(categories_data, cat, sub, max_pages=args.max_pages, page_delay=args.delay)
            all_new_items.extend(items)
            if i < len(subcats):
                time.sleep(args.delay)

    elif args.category and args.subcategory:
        items = scrape_subcategory(
            categories_data, args.category, args.subcategory, max_pages=args.max_pages, page_delay=args.delay
        )
        all_new_items.extend(items)

        # Terminale göster
        print(f"\n{args.category} > {args.subcategory} — {len(items)} keyword:")
        for item in items:
            print(f"  [{item['status']}] {item['keyword']:<45}  ({item['raw_title'][:60]}...)")

    else:
        parser.print_help()
        return

    if all_new_items:
        added, skipped = add_to_queue(all_new_items)
        print(f"\nKuyruga eklendi  : {added}")
        print(f"Zaten mevcut     : {skipped}")
        print(f"Kuyruk dosyasi   : {QUEUE_FILE}")
        print(f"\nSonraki adim: xray_csv_automation.py bu kuyruktaki keyword'leri otomatik tarayacak.")


if __name__ == "__main__":
    main()
