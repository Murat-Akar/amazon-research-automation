"""
Research Tracker yardımcı modülü.

Diğer scriptler (score_xray_results.py, xray_csv_automation.py) bu modülü
import ederek ürün kayıtlarını research_tracker.json'a yazabilir.

Kullanım:
    from scripts.tracker_utils import add_product, rebuild_excel

    add_product(
        category="Home & Kitchen",
        subcategory="Storage & Organization",
        product={
            "name": "desk organizer bamboo",
            "score": 72,
            "verdict": "INVESTIGATE",
            "justification": "Büyük pazar, düşük rekabet",
            "total_revenue": 340000,
            "avg_reviews": 89,
            "new_entrant_median": 4200,
            "avg_price": 32.50,
            "scanned_at": "2026-04-05",
            "notes": ""
        }
    )
    rebuild_excel()
"""

import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import json
import subprocess
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent.parent
TRACKER_JSON = BASE_DIR / "data" / "research_tracker.json"
TRACKER_SCRIPT = BASE_DIR / "scripts" / "create_research_tracker.py"


def make_key(category: str, subcategory: str) -> str:
    """JSON key formatı: 'Category > Subcategory'"""
    return f"{category} > {subcategory}"


def load() -> dict:
    """research_tracker.json dosyasını yükle."""
    if not TRACKER_JSON.exists():
        raise FileNotFoundError(
            f"research_tracker.json bulunamadi: {TRACKER_JSON}\n"
            "Önce çalıştır: python scripts/init_tracker_json.py"
        )
    with open(TRACKER_JSON, "r", encoding="utf-8") as f:
        return json.load(f)


def save(data: dict):
    """research_tracker.json dosyasını kaydet."""
    data["last_updated"] = datetime.now().isoformat()
    with open(TRACKER_JSON, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def add_product(category: str, subcategory: str, product: dict) -> bool:
    """
    Bir subcategory'ye ürün kaydı ekle veya güncelle.

    Aynı isimde ürün varsa günceller, yoksa ekler.

    Args:
        category:    "Home & Kitchen"
        subcategory: "Storage & Organization"
        product: {
            "name":              str   — ürün/keyword adı (zorunlu)
            "score":             float — 0-100 arası sistem skoru
            "verdict":           str   — STRONG / INVESTIGATE / SKIP / PENDING
            "justification":     str   — skor gerekçesi
            "total_revenue":     float — toplam aylık gelir ($)
            "avg_reviews":       float — ortalama review sayısı
            "new_entrant_median":float — ≤75 reviewlu satıcı medyan geliri ($)
            "avg_price":         float — ortalama fiyat ($)
            "scanned_at":        str   — tarama tarihi (YYYY-MM-DD)
            "notes":             str   — ek notlar
        }

    Returns:
        True: yeni eklendi, False: güncellendi
    """
    key = make_key(category, subcategory)
    data = load()

    if key not in data["subcategories"]:
        raise ValueError(
            f"Subcategory bulunamadı: '{key}'\n"
            "Geçerli subcategory'ler için init_tracker_json.py çalıştır."
        )

    products = data["subcategories"][key]["products"]
    product_name = product.get("name", "").strip()
    if not product_name:
        raise ValueError("product['name'] boş olamaz")

    # Aynı isimde varsa güncelle
    for i, existing in enumerate(products):
        if existing.get("name", "").lower() == product_name.lower():
            products[i] = product
            save(data)
            return False  # güncellendi

    # Yoksa ekle
    products.append(product)
    save(data)
    return True  # yeni eklendi


def get_products(category: str, subcategory: str) -> list:
    """Bir subcategory'deki tüm ürün kayıtlarını döndür."""
    key = make_key(category, subcategory)
    data = load()
    if key not in data["subcategories"]:
        return []
    return data["subcategories"][key]["products"]


def rebuild_excel():
    """
    research_tracker.json'dan Excel'i yeniden oluştur.
    create_research_tracker.py'ı subprocess olarak çalıştırır.
    """
    result = subprocess.run(
        [sys.executable, str(TRACKER_SCRIPT)],
        capture_output=True, text=True, encoding="utf-8"
    )
    if result.returncode != 0:
        print(f"Excel oluşturma hatası:\n{result.stderr}")
        return False
    print(result.stdout.strip())
    return True


def summary() -> dict:
    """Tracker istatistiklerini döndür."""
    data = load()
    total_products = sum(
        len(v["products"]) for v in data["subcategories"].values()
    )
    scanned = sum(
        1 for v in data["subcategories"].values() if v["products"]
    )
    verdicts = {"STRONG": 0, "INVESTIGATE": 0, "SKIP": 0, "PENDING": 0}
    for v in data["subcategories"].values():
        for p in v["products"]:
            verdict = p.get("verdict", "PENDING")
            if verdict in verdicts:
                verdicts[verdict] += 1

    return {
        "total_subcategories": len(data["subcategories"]),
        "scanned_subcategories": scanned,
        "total_products": total_products,
        "verdicts": verdicts,
        "last_updated": data.get("last_updated"),
    }


if __name__ == "__main__":
    # Hızlı test
    s = summary()
    print(f"Toplam subcategory : {s['total_subcategories']}")
    print(f"Taranan subcategory: {s['scanned_subcategories']}")
    print(f"Toplam ürün        : {s['total_products']}")
    print(f"STRONG             : {s['verdicts']['STRONG']}")
    print(f"INVESTIGATE        : {s['verdicts']['INVESTIGATE']}")
    print(f"SKIP               : {s['verdicts']['SKIP']}")
