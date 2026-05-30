"""
research_tracker.json dosyasını sıfırdan oluşturur.
Tüm 59 onaylı subcategory için boş kayıt ekler.

Kullanım:
    python scripts/init_tracker_json.py
"""

import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import json
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_FILE = BASE_DIR / "data" / "research_tracker.json"

TIERS = [
    ("TIER 1", [
        ("Home & Kitchen", "Storage & Organization"),
        ("Home & Kitchen", "Home Decor"),
        ("Home & Kitchen", "Bedding"),
        ("Home & Kitchen", "Wall Decor"),
        ("Home & Kitchen", "Bath"),
        ("Home & Kitchen", "Party Supplies"),
        ("Home & Kitchen", "Kids Home Store"),
        ("Home & Kitchen", "Seasonal Decor"),
        ("Kitchen & Dining", "Kitchen Utensils & Gadgets"),
        ("Kitchen & Dining", "Bar Tools & Drinkware"),
        ("Kitchen & Dining", "Bakeware"),
        ("Kitchen & Dining", "Cookware"),
        ("Kitchen & Dining", "Storage & Organization"),
        ("Kitchen & Dining", "Wine Accessories"),
        ("Kitchen & Dining", "Dining & Entertaining"),
        ("Tools & Home Improvement", "Hardware"),
        ("Tools & Home Improvement", "Storage & Home Organization"),
        ("Tools & Home Improvement", "Measuring & Layout Tools"),
        ("Tools & Home Improvement", "Safety & Security"),
        ("Tools & Home Improvement", "Building Supplies"),
        ("Tools & Home Improvement", "Paint, Wall Treatments & Supplies"),
        ("Sports & Outdoors", "Exercise & Fitness"),
        ("Sports & Outdoors", "Outdoor Recreation"),
        ("Sports & Outdoors", "Sports"),
        ("Sports & Outdoors", "Sports Medicine"),
        ("Sports & Outdoors", "Accessories"),
        ("Sports & Outdoors", "Hunting & Fishing"),
        ("Pet Supplies", "Dogs"),
        ("Pet Supplies", "Cats"),
        ("Pet Supplies", "Small Animals"),
        ("Pet Supplies", "Birds"),
        ("Pet Supplies", "Reptiles & Amphibians"),
    ]),
    ("TIER 2", [
        ("Patio, Lawn & Garden", "Outdoor Decor"),
        ("Patio, Lawn & Garden", "Grills & Outdoor Cooking"),
        ("Patio, Lawn & Garden", "Outdoor Storage"),
        ("Patio, Lawn & Garden", "Patio Furniture & Accessories"),
        ("Patio, Lawn & Garden", "Gardening"),
        ("Patio, Lawn & Garden", "Outdoor Heating"),
        ("Office Products", "Office Furniture & Accessories"),
        ("Office Products", "Office Supplies"),
        ("Office Products", "Office Lighting"),
        ("Office Products", "Envelopes, Mailers & Shipping Supplies"),
        ("Automotive", "Interior Accessories"),
        ("Automotive", "Exterior Accessories"),
        ("Automotive", "Tools & Equipment"),
        ("Arts, Crafts & Sewing", "Organization & Storage"),
        ("Arts, Crafts & Sewing", "Craft Supplies"),
        ("Arts, Crafts & Sewing", "Beading & Jewelry Making"),
        ("Arts, Crafts & Sewing", "Knitting & Crochet"),
        ("Toys & Games", "Building & Construction Toys"),
        ("Toys & Games", "Puzzles"),
        ("Toys & Games", "Games"),
        ("Toys & Games", "Novelty & Gag Toys"),
        ("Toys & Games", "Arts & Crafts"),
    ]),
    ("TIER 3", [
        ("Camera & Photo Products", "Bags & Cases"),
        ("Camera & Photo Products", "Accessories"),
        ("Musical Instruments", "Instrument Accessories"),
        ("Clothing, Shoes & Jewelry", "Men Accessories"),
        ("Clothing, Shoes & Jewelry", "Women Accessories"),
    ]),
]


def make_key(category: str, subcategory: str) -> str:
    return f"{category} > {subcategory}"


def init():
    # Mevcut dosyayı koru — sadece eksik subcategory'leri ekle
    if OUTPUT_FILE.exists():
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        print(f"Mevcut dosya bulundu: {OUTPUT_FILE}")
        existing_count = len(data["subcategories"])
    else:
        data = {"last_updated": None, "subcategories": {}}
        existing_count = 0

    added = 0
    for tier_name, subcats in TIERS:
        for category, subcategory in subcats:
            key = make_key(category, subcategory)
            if key not in data["subcategories"]:
                data["subcategories"][key] = {
                    "tier": tier_name,
                    "category": category,
                    "subcategory": subcategory,
                    "products": []
                }
                added += 1

    data["last_updated"] = datetime.now().isoformat()

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print(f"Mevcut kayit: {existing_count}")
    print(f"Yeni eklenen: {added}")
    print(f"Toplam subcategory: {len(data['subcategories'])}")
    print(f"Kaydedildi: {OUTPUT_FILE}")


if __name__ == "__main__":
    init()
