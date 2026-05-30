"""
Kategori seed scripti.
Curated Amazon New Releases kategori listesini veritabanına yazar.
Zaten var olan kategoriler güncellenmez — sadece eksik olanlar eklenir.

Kullanım: python scripts/seed_categories.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.database import SessionLocal, create_tables
from backend.models.category import Category

# -----------------------------------------------------------------------
# Curated kategori listesi
# Yapı: (slug, display_name, url, parent_slug_or_None, priority, cooldown_days)
#
# Priority:
#   1 = En değerli (private label için çok uygun)
#   2 = Değerli
#   3 = Orta
#   4 = Düşük öncelik
#   5 = Nadiren tara
#
# Cooldown:
#   New Releases haftalık döner — 7 gün genelde yeterli
#   Daha niş kategoriler için 14 gün uygundur
# -----------------------------------------------------------------------

CATEGORIES = [
    # ── ÜST KATEGORİLER ────────────────────────────────────────────────
    # slug                          display_name                               url                                                                parent  pri  cooldown
    ("tools",                       "Tools & Home Improvement",                "https://www.amazon.com/gp/new-releases/hi/",                      None,   1,   7),
    ("home-kitchen",                "Home & Kitchen",                          "https://www.amazon.com/gp/new-releases/home-garden/",             None,   1,   7),
    ("sports-outdoors",             "Sports & Outdoors",                       "https://www.amazon.com/gp/new-releases/sporting-goods/",          None,   2,   7),
    ("garden-outdoor",              "Garden & Outdoor",                        "https://www.amazon.com/gp/new-releases/lawn-garden/",             None,   2,   7),
    ("office-products",             "Office Products",                         "https://www.amazon.com/gp/new-releases/office-products/",         None,   2,   7),
    ("pet-supplies",                "Pet Supplies",                            "https://www.amazon.com/gp/new-releases/pet-supplies/",            None,   3,   7),
    ("automotive",                  "Automotive",                              "https://www.amazon.com/gp/new-releases/automotive/",              None,   3,   7),
    ("baby",                        "Baby",                                    "https://www.amazon.com/gp/new-releases/baby-products/",           None,   3,   7),
    ("toys-games",                  "Toys & Games",                            "https://www.amazon.com/gp/new-releases/toys-and-games/",          None,   3,   7),
    ("health-household",            "Health & Household",                      "https://www.amazon.com/gp/new-releases/hpc/",                     None,   3,   7),
    ("arts-crafts",                 "Arts, Crafts & Sewing",                   "https://www.amazon.com/gp/new-releases/arts-and-crafts/",         None,   4,   14),
    ("musical-instruments",         "Musical Instruments",                     "https://www.amazon.com/gp/new-releases/musical-instruments/",     None,   4,   14),
    ("electronics",                 "Electronics",                             "https://www.amazon.com/gp/new-releases/electronics/",             None,   4,   7),

    # ── TOOLS & HOME IMPROVEMENT ALT KATEGORİLERİ ──────────────────────
    ("tools-hand-tools",            "Hand Tools",                              "https://www.amazon.com/gp/new-releases/hi/507846/",               "tools",          1,  7),
    ("tools-power-tools",           "Power Tools",                             "https://www.amazon.com/gp/new-releases/hi/228013/",               "tools",          2,  7),
    ("tools-measuring",             "Measuring & Layout Tools",                "https://www.amazon.com/gp/new-releases/hi/256928011/",            "tools",          2,  7),
    ("tools-safety",                "Safety & Security",                       "https://www.amazon.com/gp/new-releases/hi/667846011/",            "tools",          2,  7),
    ("tools-storage",               "Tool Storage & Garage",                   "https://www.amazon.com/gp/new-releases/hi/256930011/",            "tools",          2,  7),
    ("tools-fasteners",             "Fasteners",                               "https://www.amazon.com/gp/new-releases/hi/256929011/",            "tools",          3,  14),
    ("tools-lighting",              "Lighting & Ceiling Fans",                 "https://www.amazon.com/gp/new-releases/hi/495224/",               "tools",          2,  7),
    ("tools-plumbing",              "Rough Plumbing",                          "https://www.amazon.com/gp/new-releases/hi/256927011/",            "tools",          3,  14),

    # ── HOME & KITCHEN ALT KATEGORİLERİ ────────────────────────────────
    ("home-kitchen-storage",        "Storage & Organization",                  "https://www.amazon.com/gp/new-releases/home-garden/3734871/",     "home-kitchen",   1,  7),
    ("home-kitchen-bedding",        "Bedding",                                 "https://www.amazon.com/gp/new-releases/home-garden/3732961/",     "home-kitchen",   2,  7),
    ("home-kitchen-bath",           "Bath",                                    "https://www.amazon.com/gp/new-releases/home-garden/3732981/",     "home-kitchen",   2,  7),
    ("home-kitchen-cookware",       "Cookware",                                "https://www.amazon.com/gp/new-releases/home-garden/3737121/",     "home-kitchen",   2,  7),
    ("home-kitchen-cleaning",       "Cleaning Supplies",                       "https://www.amazon.com/gp/new-releases/home-garden/3760901/",     "home-kitchen",   3,  7),
    ("home-kitchen-furniture",      "Furniture",                               "https://www.amazon.com/gp/new-releases/home-garden/1063306/",     "home-kitchen",   3,  14),

    # ── SPORTS & OUTDOORS ALT KATEGORİLERİ ─────────────────────────────
    ("sports-exercise",             "Exercise & Fitness",                      "https://www.amazon.com/gp/new-releases/sporting-goods/3407731/",  "sports-outdoors", 1, 7),
    ("sports-outdoor-recreation",   "Outdoor Recreation",                      "https://www.amazon.com/gp/new-releases/sporting-goods/706814011/","sports-outdoors", 2, 7),
    ("sports-team-sports",          "Team Sports",                             "https://www.amazon.com/gp/new-releases/sporting-goods/3375251/",  "sports-outdoors", 3, 14),
    ("sports-water-sports",         "Water Sports",                            "https://www.amazon.com/gp/new-releases/sporting-goods/3412321/",  "sports-outdoors", 3, 14),

    # ── GARDEN & OUTDOOR ALT KATEGORİLERİ ──────────────────────────────
    ("garden-tools",                "Gardening Tools",                         "https://www.amazon.com/gp/new-releases/lawn-garden/2972638011/",  "garden-outdoor", 1, 7),
    ("garden-watering",             "Watering Equipment",                      "https://www.amazon.com/gp/new-releases/lawn-garden/2972638011/",  "garden-outdoor", 2, 7),
    ("garden-outdoor-furniture",    "Outdoor Furniture",                       "https://www.amazon.com/gp/new-releases/lawn-garden/3732961/",     "garden-outdoor", 3, 14),

    # ── OFFICE PRODUCTS ALT KATEGORİLERİ ────────────────────────────────
    ("office-desk-accessories",     "Desk Accessories & Workspace Organizers", "https://www.amazon.com/gp/new-releases/office-products/1069242/", "office-products", 1, 7),
    ("office-pens-writing",         "Pens, Pencils & Writing Supplies",        "https://www.amazon.com/gp/new-releases/office-products/1069244/", "office-products", 3, 14),

    # ── PET SUPPLIES ALT KATEGORİLERİ ───────────────────────────────────
    ("pet-dogs",                    "Dogs",                                    "https://www.amazon.com/gp/new-releases/pet-supplies/2975312011/", "pet-supplies",   2, 7),
    ("pet-cats",                    "Cats",                                    "https://www.amazon.com/gp/new-releases/pet-supplies/2975306011/", "pet-supplies",   2, 7),

    # ── AUTOMOTIVE ALT KATEGORİLERİ ─────────────────────────────────────
    ("auto-interior",               "Interior Accessories",                    "https://www.amazon.com/gp/new-releases/automotive/15684181/",     "automotive",     2, 7),
    ("auto-exterior",               "Exterior Accessories",                    "https://www.amazon.com/gp/new-releases/automotive/15690151/",     "automotive",     3, 14),
    ("auto-tools-equipment",        "Tools & Equipment",                       "https://www.amazon.com/gp/new-releases/automotive/15707461/",     "automotive",     2, 7),

    # ── HEALTH & HOUSEHOLD ALT KATEGORİLERİ ─────────────────────────────
    ("health-personal-care",        "Personal Care",                           "https://www.amazon.com/gp/new-releases/hpc/3760901/",             "health-household", 3, 7),
    ("health-household-supplies",   "Household Supplies",                      "https://www.amazon.com/gp/new-releases/hpc/1055398/",             "health-household", 3, 7),
]


def seed():
    """Eksik kategorileri veritabanına ekler."""
    create_tables()
    db = SessionLocal()

    try:
        # Slug → id eşlemesi için önce üst kategorileri ekle
        slug_to_id: dict[str, int] = {}

        added = 0
        skipped = 0

        for slug, display_name, url, parent_slug, priority, cooldown_days in CATEGORIES:
            # Zaten var mı?
            existing = db.query(Category).filter(Category.slug == slug).first()
            if existing:
                slug_to_id[slug] = existing.id
                skipped += 1
                continue

            parent_id = slug_to_id.get(parent_slug) if parent_slug else None

            cat = Category(
                slug=slug,
                display_name=display_name,
                url=url,
                parent_id=parent_id,
                priority=priority,
                cooldown_days=cooldown_days,
                is_active=True,
            )
            db.add(cat)
            db.flush()  # ID'yi almak için flush
            slug_to_id[slug] = cat.id
            added += 1

        db.commit()
        total_active = db.query(Category).filter(Category.is_active == True).count()
        print(f"Done: {added} categories added, {skipped} already existed.")
        print(f"Total active categories: {total_active}")

    finally:
        db.close()


if __name__ == "__main__":
    seed()
