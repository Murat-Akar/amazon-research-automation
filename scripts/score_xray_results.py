"""
Xray Sonuçlarını Puan ve Verdict'e Çeviren Script.

BUSINESS_RULES.md'deki kurallara göre her keyword için:
- Hard filter (Food/Grocery/Chemical → SKIP)
- Pazar büyüklüğü analizi
- Rekabet analizi
- New Entrant Viability (EN KRİTİK — ≤75 review satıcıların medyan geliri)
- Fiyat soft filter
- Verdict: STRONG / INVESTIGATE / SKIP + notlar

Kullanım:
    python scripts/score_xray_results.py
    python scripts/score_xray_results.py --file data/xray_results/xray_xxx.json
    python scripts/score_xray_results.py --tracker --category "Home & Kitchen" --subcategory "Storage & Organization"
"""

import json
import os
import sys
import argparse
from pathlib import Path
from datetime import datetime

# Windows terminal UTF-8 desteği
if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


BASE_DIR = Path(__file__).resolve().parent.parent
RESULTS_DIR = BASE_DIR / "data" / "xray_results"

# === HARD FILTER KATEGORİLERİ ===
HARD_FILTER_KEYWORDS = [
    "food", "grocery", "gourmet", "supplement", "vitamin", "protein",
    "chemical", "hazmat", "pesticide", "fertilizer", "health & beauty",
    "beauty", "personal care", "medicine", "drug", "pharmaceutical",
]


def hard_filter_check(products: list) -> tuple[bool, str]:
    """
    Ürünlerin kategorisine bakarak hard filter uygula.
    Herhangi bir ürün yasak kategorideyse True döndür.
    """
    category_counts = {}
    for p in products:
        cat = str(p.get("Category", "") or "").lower()
        if cat:
            category_counts[cat] = category_counts.get(cat, 0) + 1

    for cat, count in category_counts.items():
        for keyword in HARD_FILTER_KEYWORDS:
            if keyword in cat:
                return True, f"Yasak kategori: '{cat}' ({count} ürün)"

    return False, ""


def to_float(val) -> float | None:
    """'30,713.31' veya 30713.31 veya '829' → float. Hata durumunda None."""
    if val is None:
        return None
    try:
        return float(str(val).replace(",", "").replace("$", "").strip())
    except (ValueError, TypeError):
        return None


def compute_metrics_from_products(products: list) -> dict:
    """
    Ürün listesinden temel metrikleri hesapla.
    Eski JSON'larda summary boş olabilir — direkt products'tan oku.
    """
    asin_revenues, parent_revenues, reviews, prices, bsrs = [], [], [], [], []

    for p in products:
        asin_rev = to_float(p.get("ASIN Revenue"))
        if asin_rev is not None:
            asin_revenues.append(asin_rev)

        parent_rev = to_float(p.get("Parent Level Revenue"))
        if parent_rev is not None:
            parent_revenues.append(parent_rev)

        rc = to_float(p.get("Review Count"))
        if rc is not None:
            reviews.append(rc)

        pr = to_float(p.get("Price  $"))
        if pr is not None:
            prices.append(pr)

        bsr = to_float(p.get("BSR"))
        if bsr is not None:
            bsrs.append(bsr)

    def median(lst):
        if not lst:
            return None
        s = sorted(lst)
        n = len(s)
        return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2

    # H10 UI: Total = ASIN Revenue toplamı, Avg = Parent Level Revenue ortalaması
    total_revenue = sum(asin_revenues) if asin_revenues else None
    avg_revenue = sum(parent_revenues) / len(parent_revenues) if parent_revenues else None
    avg_reviews = sum(reviews) / len(reviews) if reviews else None
    avg_price = sum(prices) / len(prices) if prices else None

    # ≤75 review satıcıların ASIN Revenue'su (new entrant viability için)
    low_review_pairs = [
        (to_float(p.get("Review Count")), to_float(p.get("ASIN Revenue")))
        for p in products
    ]
    low_review_revenues = [
        rev for rc, rev in low_review_pairs
        if rc is not None and rc <= 75 and rev is not None
    ]

    return {
        "total_revenue": round(total_revenue, 2) if total_revenue else None,
        "avg_revenue": round(avg_revenue, 2) if avg_revenue else None,
        "avg_reviews": round(avg_reviews, 2) if avg_reviews else None,
        "avg_price": round(avg_price, 2) if avg_price else None,
        "low_review_count_75": len(low_review_revenues),
        "low_review_median_revenue": round(median(low_review_revenues), 2) if low_review_revenues else None,
    }


def analyze(data: dict) -> dict:
    """
    Tek bir Xray JSON dosyasını analiz et ve verdict üret.

    Returns:
        dict: Analiz sonucu
    """
    keyword = data.get("keyword", "unknown")
    products = data.get("products", [])
    product_count = data.get("product_count", 0)

    notes = []
    score = 0  # 0-100 arası ham puan

    # --- HARD FILTER ---
    filtered, filter_reason = hard_filter_check(products)
    if filtered:
        return {
            "keyword": keyword,
            "verdict": "SKIP",
            "verdict_reason": "HARD FILTER",
            "score": 0,
            "notes": [f"Hard filter: {filter_reason}"],
            "metrics": {},
        }

    # Metrikleri ürün listesinden hesapla
    # Not: H10 UI'da "Average Revenue" = Parent Level Revenue ortalaması
    m = compute_metrics_from_products(products)
    metrics = {}

    # --- PAZAR BÜYÜKLÜĞܒ ---
    total_revenue = m.get("total_revenue")
    if total_revenue is not None:
        metrics["total_revenue"] = total_revenue
        if total_revenue >= 500_000:
            notes.append(f"Büyük pazar: ${total_revenue:,.0f}/ay")
            score += 25
        elif total_revenue >= 200_000:
            notes.append(f"Orta pazar: ${total_revenue:,.0f}/ay")
            score += 15
        else:
            notes.append(f"KÜÇÜK PAZAR: ${total_revenue:,.0f}/ay (<$200k)")
            score += 0
    else:
        notes.append("Total revenue hesaplanamadı")

    # --- REKABEt ANALİZİ ---
    avg_reviews = m.get("avg_reviews")
    if avg_reviews is not None:
        metrics["avg_reviews"] = avg_reviews
        if avg_reviews < 100:
            notes.append(f"Düşük rekabet: avg {avg_reviews:.0f} review")
            score += 25
        elif avg_reviews < 500:
            notes.append(f"Orta rekabet: avg {avg_reviews:.0f} review")
            score += 15
        elif avg_reviews < 1500:
            notes.append(f"YÜKSEK rekabet: avg {avg_reviews:.0f} review")
            score += 5
        else:
            notes.append(f"ÇOK YÜKSEK rekabet: avg {avg_reviews:.0f} review (>1500)")
            score += 0
    else:
        notes.append("Avg reviews hesaplanamadı")

    # --- NEW ENTRANT VIABİLİTY (EN KRİTİK) ---
    # ≤75 review olan satıcıların ASIN Revenue medyanına bak
    low_review_count = m.get("low_review_count_75", 0)
    low_review_median = m.get("low_review_median_revenue")

    metrics["low_review_count_75"] = low_review_count
    metrics["low_review_median_revenue"] = low_review_median

    if low_review_count == 0:
        notes.append("UYARI: Hiç düşük-review satıcı yok — pazar yeni girişe kapalı olabilir")
        score += 0
    elif low_review_count < 3:
        notes.append(f"Az düşük-review satıcı: sadece {low_review_count} satıcı ≤75 review")
        score += 5
    else:
        notes.append(f"Düşük-review satıcı sayısı: {low_review_count} (≤75 review)")
        score += 10

    if low_review_median is not None:
        metrics["low_review_median_revenue"] = low_review_median
        if low_review_median >= 5_000:
            notes.append(f"Yeni girişçi medyan geliri GÜÇLÜ: ${low_review_median:,.0f}")
            score += 30
        elif low_review_median >= 2_000:
            notes.append(f"Yeni girişçi medyan geliri makul: ${low_review_median:,.0f}")
            score += 20
        elif low_review_median >= 1_000:
            notes.append(f"Yeni girişçi medyan geliri zayıf: ${low_review_median:,.0f}")
            score += 10
        else:
            notes.append(f"KÖTÜ: Yeni girişçi medyan geliri çok düşük: ${low_review_median:,.0f} (<$1k)")
            score += 0
    else:
        notes.append("Yeni girişçi medyan geliri hesaplanamadı")

    # --- FİYAT SOFT FİLTER ---
    avg_price = m.get("avg_price")
    if avg_price is not None:
        metrics["avg_price"] = avg_price
        if 25 <= avg_price <= 50:
            notes.append(f"İdeal fiyat aralığı: avg ${avg_price:.2f}")
            score += 10
        elif 15 <= avg_price <= 70:
            notes.append(f"Kabul edilebilir fiyat: avg ${avg_price:.2f}")
            score += 5
        else:
            notes.append(f"Kötü fiyat aralığı: avg ${avg_price:.2f} (ideal $25-$50)")
            score += 0

    # --- SEARCH VOLUME ---
    search_volume = data.get("search_volume")
    if search_volume is not None:
        metrics["search_volume"] = search_volume
        if search_volume >= 5000:
            notes.append(f"Yüksek arama hacmi: {search_volume:,}/ay")
            score += 15
        elif search_volume >= 1000:
            notes.append(f"Orta arama hacmi: {search_volume:,}/ay")
            score += 10
        elif search_volume >= 100:
            notes.append(f"Düşük arama hacmi: {search_volume:,}/ay")
            score += 5
        else:
            notes.append(f"UYARI: Çok düşük arama hacmi: {search_volume:,}/ay — organik trafik zayıf")
            score += 0
    else:
        notes.append("Search volume verisi yok")

    # --- VERDICT ---
    # Max puan: 25 (pazar) + 25 (rekabet) + 40 (new entrant) + 10 (fiyat) + 15 (search vol) = 115
    if score >= 85:
        verdict = "STRONG"
        verdict_reason = "Tüm temel metrikler güçlü"
    elif score >= 50:
        verdict = "INVESTIGATE"
        verdict_reason = "Bazı güçlü sinyaller — detaylı inceleme gerekiyor"
    else:
        verdict = "SKIP"
        verdict_reason = "Zayıf metrikler"

    # Özel durum: medyan gelir çok düşükse her zaman SKIP
    if low_review_median is not None and low_review_median < 1_000:
        verdict = "SKIP"
        verdict_reason = f"Yeni girişçi medyan geliri çok düşük: ${low_review_median:,.0f}"

    # Özel durum: pazar çok küçükse SKIP
    if total_revenue is not None and total_revenue < 200_000:
        if verdict == "STRONG":
            verdict = "INVESTIGATE"
        verdict_reason = f"Pazar çok küçük: ${total_revenue:,.0f}"

    return {
        "keyword": keyword,
        "verdict": verdict,
        "verdict_reason": verdict_reason,
        "score": score,
        "product_count": product_count,
        "notes": notes,
        "metrics": metrics,
        "analyzed_at": datetime.now().isoformat(),
    }


def score_file(json_path: str) -> dict:
    """Tek bir JSON dosyasını analiz et."""
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return analyze(data)


def print_result(result: dict):
    """Analiz sonucunu terminale yazdır."""
    verdict_colors = {
        "STRONG":      "[STRONG]",
        "INVESTIGATE": "[INVESTIGATE]",
        "SKIP":        "[SKIP]",
    }
    v = verdict_colors.get(result["verdict"], result["verdict"])

    print(f"\n{'='*60}")
    print(f"KEYWORD : {result['keyword']}")
    print(f"VERDICT : {v}  (skor: {result['score']}/100)")
    print(f"NEDEN   : {result['verdict_reason']}")
    print(f"ÜRÜN    : {result.get('product_count', '?')} ASIN")

    m = result.get("metrics", {})
    if m.get("search_volume") is not None:
        print(f"SEARCH VOL: {m['search_volume']:,}/ay")
    if m.get("total_revenue"):
        print(f"PAZAR   : ${m['total_revenue']:,.0f}/ay")
    if m.get("avg_reviews"):
        print(f"AVG REV : {m['avg_reviews']:.0f}")
    if m.get("avg_price"):
        print(f"AVG FİYAT: ${m['avg_price']:.2f}")
    if m.get("low_review_count_75") is not None:
        print(f"≤75 REVIEW SATICI: {m['low_review_count_75']} kişi")
    if m.get("low_review_median_revenue") is not None:
        print(f"MEDYAN GELİR (≤75 review): ${m['low_review_median_revenue']:,.0f}")

    print("\nNOTLAR:")
    for note in result.get("notes", []):
        print(f"  • {note}")
    print(f"{'='*60}")


def save_to_tracker(result: dict, category: str, subcategory: str):
    """
    Analiz sonucunu research_tracker.json'a kaydet ve Excel'i yenile.

    Args:
        result:      analyze() çıktısı
        category:    "Home & Kitchen"
        subcategory: "Storage & Organization"
    """
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "tracker_utils",
        Path(__file__).resolve().parent / "tracker_utils.py"
    )
    tracker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tracker)

    m = result.get("metrics", {})
    notes_text = " | ".join(result.get("notes", []))

    product = {
        "name":               result["keyword"],
        "score":              result["score"],
        "verdict":            result["verdict"],
        "justification":      result["verdict_reason"] + (" — " + notes_text if notes_text else ""),
        "total_revenue":      m.get("total_revenue"),
        "avg_reviews":        m.get("avg_reviews"),
        "new_entrant_median": m.get("low_review_median_revenue"),
        "avg_price":          m.get("avg_price"),
        "scanned_at":         datetime.now().strftime("%Y-%m-%d"),
        "notes":              "",
    }

    try:
        is_new = tracker.add_product(category, subcategory, product)
        status = "eklendi" if is_new else "güncellendi"
        print(f"\nTracker: '{result['keyword']}' → {category} > {subcategory} ({status})")
        print("Excel yenileniyor...")
        tracker.rebuild_excel()
        print("Excel güncellendi.")
    except Exception as e:
        print(f"Tracker kayıt hatası: {e}")


def main():
    parser = argparse.ArgumentParser(description="Xray JSON sonuçlarını analiz et")
    parser.add_argument("--file", help="Belirli bir JSON dosyası analiz et")
    parser.add_argument("--all", action="store_true", help="data/xray_results/ içindeki tüm dosyaları analiz et")
    parser.add_argument("--save", action="store_true", help="Sonuçları JSON olarak kaydet")
    parser.add_argument("--tracker", action="store_true", help="Sonuçları research_tracker'a kaydet ve Excel'i yenile")
    parser.add_argument("--category", help="Tracker için kategori (ör: 'Home & Kitchen')")
    parser.add_argument("--subcategory", help="Tracker için alt kategori (ör: 'Storage & Organization')")
    args = parser.parse_args()

    if args.tracker and (not args.category or not args.subcategory):
        print("HATA: --tracker kullanmak için --category ve --subcategory gerekli")
        sys.exit(1)

    if args.file:
        files = [args.file]
    else:
        # En son JSON dosyasını bul (veya --all ile hepsini)
        json_files = sorted(RESULTS_DIR.glob("xray_*.json"), key=os.path.getmtime, reverse=True)
        if not json_files:
            print(f"JSON dosyası bulunamadı: {RESULTS_DIR}")
            sys.exit(1)
        files = [str(f) for f in json_files] if args.all else [str(json_files[0])]

    results = []
    for f in files:
        try:
            result = score_file(f)
            print_result(result)
            results.append(result)

            if args.tracker:
                save_to_tracker(result, args.category, args.subcategory)
        except Exception as e:
            print(f"Hata ({f}): {e}")

    # Özet tablo
    if len(results) > 1:
        print(f"\n{'='*60}")
        print("ÖZET TABLO")
        print(f"{'='*60}")
        print(f"{'Keyword':<40} {'Verdict':<12} {'Skor':>5}")
        print("-" * 60)
        for r in sorted(results, key=lambda x: x["score"], reverse=True):
            print(f"{r['keyword']:<40} {r['verdict']:<12} {r['score']:>5}")

    # Kaydet
    if args.save and results:
        out_path = RESULTS_DIR / f"scores_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False, default=str)
        print(f"\nSonuçlar kaydedildi: {out_path}")


if __name__ == "__main__":
    main()
