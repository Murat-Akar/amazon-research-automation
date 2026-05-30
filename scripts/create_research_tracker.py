"""
Research Tracker Excel dosyası oluşturucu.
research_tracker.json'daki verileri Excel'e aktarır.

Yapı:
  - Her subcategory için bir özet (header) satırı
  - Altında o subcategory'de bulunan ürünler için dinamik satırlar
  - Ürün yoksa sadece başlık satırı görünür
  - Ürün eklendikçe Excel yeniden oluşturulur (sıfırdan)

Kullanım:
    python scripts/create_research_tracker.py
"""

import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import json
from pathlib import Path
from datetime import datetime
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

BASE_DIR = Path(__file__).resolve().parent.parent
TRACKER_JSON = BASE_DIR / "data" / "research_tracker.json"
OUTPUT_FILE = BASE_DIR / "data" / "research_tracker.xlsx"

TIER_HEADER_COLORS = {
    "TIER 1": "1F6B35",
    "TIER 2": "0070C0",
    "TIER 3": "7B5500",
}
TIER_ROW_COLORS = {
    "TIER 1": "E2EFDA",
    "TIER 2": "D6E4F0",
    "TIER 3": "FFF2CC",
}
VERDICT_COLORS = {
    "STRONG":      "C6EFCE",
    "INVESTIGATE": "FFEB9C",
    "SKIP":        "FFC7CE",
    "PENDING":     "FFFFFF",
}


def make_border(color="C0C0C0"):
    side = Side(style="thin", color=color)
    return Border(left=side, right=side, top=side, bottom=side)


def make_light_border():
    side = Side(style="thin", color="E0E0E0")
    return Border(left=side, right=side, top=side, bottom=side)


def load_tracker() -> dict:
    if not TRACKER_JSON.exists():
        raise FileNotFoundError(
            f"research_tracker.json bulunamadi: {TRACKER_JSON}\n"
            "Once calistir: python scripts/init_tracker_json.py"
        )
    with open(TRACKER_JSON, "r", encoding="utf-8") as f:
        return json.load(f)


def tier_sort_key(item):
    """TIER 1 → 0, TIER 2 → 1, TIER 3 → 2"""
    tier = item[1].get("tier", "TIER 3")
    return int(tier.split()[-1]) if tier.split()[-1].isdigit() else 9


def create_tracker():
    data = load_tracker()
    subcategories = data["subcategories"]

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Research Tracker"
    ws.sheet_properties.outlineSummaryBelow = False

    # === HEADER ROW ===
    headers = [
        "Tier", "Category", "Subcategory / Ürün Adı",
        "Top ASINs / Notlar",
        "Score\n(0-100)", "Justification", "Verdict",
        "Scanned At", "Notes"
    ]
    header_fill = PatternFill("solid", fgColor="1A1A2E")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    border = make_border()
    light_border = make_light_border()

    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
    ws.row_dimensions[1].height = 36

    row = 2
    last_data_row = 2

    # Tier sırasına göre sırala
    sorted_items = sorted(subcategories.items(), key=tier_sort_key)

    for key, entry in sorted_items:
        tier_name = entry.get("tier", "TIER 3")
        category = entry.get("category", "")
        subcategory = entry.get("subcategory", "")
        products = entry.get("products", [])

        hdr_color = TIER_HEADER_COLORS.get(tier_name, "555555")
        row_color = TIER_ROW_COLORS.get(tier_name, "EEEEEE")
        row_fill = PatternFill("solid", fgColor=row_color)
        tier_fill = PatternFill("solid", fgColor=hdr_color)

        # Özet satırı için best product bilgileri
        if products:
            best = max(products, key=lambda p: p.get("score", 0))
            best_score = best.get("score", "")
            best_verdict = best.get("verdict", "PENDING")
            summary_note = f"{len(products)} ürün tarandı"
        else:
            best_score = ""
            best_verdict = "PENDING"
            summary_note = "Henüz taranmadı"

        # --- Subcategory özet (header) satırı ---
        verdict_fill_color = VERDICT_COLORS.get(best_verdict, "FFFFFF")
        summary_values = [
            tier_name, category, subcategory,
            summary_note, best_score, "", best_verdict, "", ""
        ]
        for col, val in enumerate(summary_values, 1):
            cell = ws.cell(row=row, column=col, value=val)
            cell.border = border

            if col == 1:
                cell.fill = tier_fill
                cell.font = Font(bold=True, color="FFFFFF", size=10)
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif col in (2, 3):
                cell.fill = row_fill
                cell.font = Font(bold=True, size=10)
                cell.alignment = Alignment(vertical="center", wrap_text=True)
            elif col == 5:
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.font = Font(bold=True, size=10)
            elif col == 7:
                cell.fill = PatternFill("solid", fgColor=verdict_fill_color)
                cell.font = Font(bold=True, size=10)
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif col == 8:
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                cell.alignment = Alignment(vertical="center", wrap_text=True)
                cell.font = Font(size=10, italic=(col == 4))

        ws.row_dimensions[row].height = 22
        row += 1

        # --- Ürün satırları (dinamik, kaç ürün varsa o kadar) ---
        for product in products:
            p_name = product.get("name", "")
            p_score = product.get("score", "")
            p_verdict = product.get("verdict", "PENDING")
            p_justification = product.get("justification", "")
            p_notes = product.get("notes", "")
            p_scanned = product.get("scanned_at", "")
            p_asin_notes = _format_metrics(product)

            p_verdict_color = VERDICT_COLORS.get(p_verdict, "FFFFFF")
            product_fill = PatternFill("solid", fgColor="F8F8F8")

            prod_values = [
                "", "", p_name, p_asin_notes,
                p_score, p_justification, p_verdict, p_scanned, p_notes
            ]
            for col, val in enumerate(prod_values, 1):
                cell = ws.cell(row=row, column=col, value=val)
                cell.border = light_border
                cell.fill = product_fill

                if col == 3:
                    cell.font = Font(size=9, color="222222")
                    cell.alignment = Alignment(indent=3, vertical="center", wrap_text=True)
                elif col == 4:
                    cell.font = Font(size=8, color="666666")
                    cell.alignment = Alignment(vertical="center", wrap_text=True)
                elif col == 5:
                    cell.font = Font(size=9, bold=True)
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                elif col == 6:
                    cell.font = Font(size=9)
                    cell.alignment = Alignment(vertical="center", wrap_text=True)
                elif col == 7:
                    cell.fill = PatternFill("solid", fgColor=p_verdict_color)
                    cell.font = Font(size=9, bold=True)
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                elif col == 8:
                    cell.font = Font(size=9)
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                elif col == 9:
                    cell.font = Font(size=9)
                    cell.alignment = Alignment(vertical="center", wrap_text=True)
                else:
                    cell.font = Font(size=9)
                    cell.alignment = Alignment(vertical="center")

            ws.row_dimensions[row].height = 18
            ws.row_dimensions[row].outlineLevel = 1
            ws.row_dimensions[row].hidden = True  # default kapalı
            last_data_row = row
            row += 1

    # === COLUMN WIDTHS ===
    widths = [10, 28, 36, 36, 10, 42, 14, 16, 34]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    # === FREEZE ===
    ws.freeze_panes = "A2"

    # === DATA VALIDATION: Score 0-100 ===
    dv_score = DataValidation(
        type="decimal", operator="between",
        formula1=0, formula2=100,
        showErrorMessage=True,
        errorTitle="Invalid Score",
        error="0 ile 100 arasinda bir sayi girin"
    )
    dv_score.sqref = f"E2:E{last_data_row}"
    ws.add_data_validation(dv_score)

    # === DATA VALIDATION: Verdict dropdown ===
    dv_verdict = DataValidation(
        type="list",
        formula1='"STRONG,INVESTIGATE,SKIP,PENDING"',
        showDropDown=False
    )
    dv_verdict.sqref = f"G2:G{last_data_row}"
    ws.add_data_validation(dv_verdict)

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(OUTPUT_FILE))

    total_products = sum(len(e.get("products", [])) for e in subcategories.values())
    return len(subcategories), total_products


def _format_metrics(product: dict) -> str:
    """Ürün metriklerini kısa özet string'e çevirir."""
    parts = []
    if product.get("total_revenue"):
        parts.append(f"Pazar: ${product['total_revenue']:,.0f}/ay")
    if product.get("avg_reviews"):
        parts.append(f"Avg rev: {product['avg_reviews']:.0f}")
    if product.get("new_entrant_median"):
        parts.append(f"Yeni girici medyan: ${product['new_entrant_median']:,.0f}")
    if product.get("avg_price"):
        parts.append(f"Avg fiyat: ${product['avg_price']:.0f}")
    return " | ".join(parts)


if __name__ == "__main__":
    subcat_count, product_count = create_tracker()
    print(f"Olusturuldu: {OUTPUT_FILE}")
    print(f"Subcategory : {subcat_count}")
    print(f"Urun kaydi  : {product_count}")
    print(f"Son guncelleme: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
