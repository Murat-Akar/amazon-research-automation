"""
Helium 10 Xray CSV Export Otomasyonu.

Bu script:
1. Chrome'u açar, Amazon'da keyword aratır
2. Template matching ile H10 Xray'i açar
3. Export → CSV tıklar
4. İndirilen CSV'yi okur ve JSON olarak kaydeder

Gereksinimler:
- pip install pyautogui pillow opencv-python pandas
- templates/ klasöründe template görselleri hazır olmalı
- Chrome KAPALI olmalı (script kendisi açacak)
"""

import ctypes
# DPI awareness — EN BAŞTA olmalı, import'lardan önce
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import pyautogui
import subprocess
import time
import os
import glob
import json
import pandas as pd
import logging
from pathlib import Path
from datetime import datetime

# === KONFİGÜRASYON ===
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
DOWNLOADS_DIR = os.path.expanduser("~/Downloads")
BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = str(BASE_DIR / "templates")
RESULTS_DIR = str(BASE_DIR / "data" / "xray_results")

# PyAutoGUI güvenlik ayarları
pyautogui.FAILSAFE = True   # Mouse sol üst köşeye giderse dur
pyautogui.PAUSE = 0.3       # Her komut arası 300ms bekle

# Template confidence seviyesi (0.0 - 1.0)
# %125 DPI scaling nedeniyle 0.7 ile başlıyoruz
CONFIDENCE = 0.7


def ensure_dirs():
    """Gerekli dizinleri oluştur."""
    os.makedirs(RESULTS_DIR, exist_ok=True)
    # Log dizini
    log_dir = str(BASE_DIR / "data" / "logs")
    os.makedirs(log_dir, exist_ok=True)
    return log_dir


def setup_logging(log_dir):
    """Logging yapılandır."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(
                os.path.join(log_dir, "xray_csv_automation.log"),
                encoding="utf-8"
            )
        ]
    )
    return logging.getLogger(__name__)


def check_templates(logger):
    """Template dosyalarının varlığını kontrol et."""
    required = ["h10_icon.png", "xray_menu_item.png", "export_button.png", "csv_option.png"]
    missing = []
    for name in required:
        path = os.path.join(TEMPLATES_DIR, name)
        if not os.path.exists(path):
            missing.append(name)

    if missing:
        logger.error(f"Eksik template dosyaları: {missing}")
        logger.error(f"Template dizini: {os.path.abspath(TEMPLATES_DIR)}")
        return False

    logger.info(f"Tüm zorunlu template'ler mevcut.")
    return True


def find_and_click(template_name, description, logger, timeout=15, click=True, double_click=False):
    """
    Template matching ile ekranda bir öğeyi bul ve tıkla.

    Args:
        template_name: templates/ içindeki dosya adı (örn: "h10_icon.png")
        description: Log mesajı için açıklama (örn: "Helium 10 ikonu")
        logger: Logger instance
        timeout: Maksimum bekleme süresi (saniye)
        click: True ise tıkla, False ise sadece konumunu döndür
        double_click: True ise çift tıkla

    Returns:
        (x, y) koordinatları veya None
    """
    template_path = os.path.join(TEMPLATES_DIR, template_name)
    logger.info(f"Aranıyor: {description}...")

    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            location = pyautogui.locateOnScreen(
                template_path,
                confidence=CONFIDENCE
            )
            if location:
                center = pyautogui.center(location)
                logger.info(f"Bulundu: {description} → ({center.x}, {center.y})")

                if click:
                    if double_click:
                        pyautogui.doubleClick(center.x, center.y)
                        logger.info(f"Çift tıklandı: {description}")
                    else:
                        pyautogui.click(center.x, center.y)
                        logger.info(f"Tıklandı: {description}")

                return (center.x, center.y)
        except pyautogui.ImageNotFoundException:
            pass
        except Exception as e:
            logger.warning(f"Template matching hatası ({description}): {e}")

        time.sleep(1)

    logger.error(f"BULUNAMADI: {description} ({timeout}s timeout)")
    return None


def get_latest_csv(before_time):
    """
    Downloads klasöründeki en son indirilen CSV veya XLSX dosyasını bul.
    Sadece before_time'dan SONRA oluşturulmuş dosyaları dikkate al.
    """
    new_files = []
    for pattern in ["*.csv", "*.xlsx"]:
        for f in glob.glob(os.path.join(DOWNLOADS_DIR, pattern)):
            if os.path.getmtime(f) > before_time and not f.endswith(".crdownload"):
                new_files.append(f)

    if not new_files:
        return None

    return max(new_files, key=os.path.getmtime)


def open_chrome_and_search(keyword, logger):
    """Chrome'u aç ve Amazon'da keyword arat."""
    search_url = f"https://www.amazon.com/s?k={keyword.replace(' ', '+')}"
    logger.info(f"Chrome açılıyor: {search_url}")
    subprocess.Popen([CHROME_PATH, "--start-maximized", search_url])

    logger.info("Chrome ve Amazon sayfası yükleniyor (8 saniye)...")
    time.sleep(8)


def open_xray(logger):
    """H10 ikonuna tıkla ve Xray'i aç."""

    # Adım 1: H10 toolbar ikonuna tıkla
    result = find_and_click("h10_icon.png", "Helium 10 toolbar ikonu", logger, timeout=10)
    if not result:
        logger.error("H10 ikonu bulunamadı. Chrome toolbar'da Helium 10 extension görünüyor mu?")
        return False

    time.sleep(8)  # Popup'ın açılmasını bekle

    # Adım 2: Xray menü öğesine tıkla
    result = find_and_click("xray_menu_item.png", "Xray menü öğesi", logger, timeout=7)
    if not result:
        logger.error("Xray menü öğesi bulunamadı. H10 popup açıldı mı?")
        return False

    # Adım 3: Xray'in yüklendiğini doğrula — Export butonu görününce hazır
    logger.info("Xray paneli yükleniyor (Export butonu bekleniyor, max 40s)...")
    export_template = os.path.join(TEMPLATES_DIR, "export_button.png")
    start = time.time()
    while time.time() - start < 40:
        try:
            loc = pyautogui.locateOnScreen(export_template, confidence=CONFIDENCE)
            if loc:
                logger.info("Xray yüklendi (Export butonu göründü).")
                return True
        except pyautogui.ImageNotFoundException:
            pass
        except Exception:
            pass
        time.sleep(1)

    logger.error("Xray yüklenemedi: Export butonu 40 saniye içinde görünmedi.")
    return False


def click_load_more(logger):
    """
    Xray'de 'Load More' butonuna tıklayarak tüm ürünleri yükle.
    Buton bulunamayana kadar tekrarlı tıkla.
    """
    load_more_template = os.path.join(TEMPLATES_DIR, "load_more_button.png")
    if not os.path.exists(load_more_template):
        logger.info("load_more_button.png yok — Load More atlanıyor.")
        return

    click_count = 0
    while click_count < 10:
        result = find_and_click("load_more_button.png", "Load More butonu", logger, timeout=5)
        if not result:
            logger.info(f"Load More tamamlandı ({click_count} kez tıklandı).")
            break
        click_count += 1
        time.sleep(3)


def sort_by_reviews(logger):
    """Reviews sütununa 2 kez tıklayarak azdan çoğa sırala."""
    reviews_template = os.path.join(TEMPLATES_DIR, "reviews_header.png")
    if not os.path.exists(reviews_template):
        logger.info("reviews_header.png yok — sıralama CSV parse sırasında Python ile yapılacak.")
        return

    result = find_and_click("reviews_header.png", "Reviews başlığı (1. tıklama)", logger, timeout=5)
    if result:
        time.sleep(1)
        find_and_click("reviews_header.png", "Reviews başlığı (2. tıklama)", logger, timeout=5)
        time.sleep(1)


def get_search_volume(logger) -> int | None:
    """
    Xray paneli açıkken ekran görüntüsü alır ve Claude Vision ile
    'Search Volume' değerini okur.

    Returns:
        Search volume sayısı (int) veya None
    """
    import base64
    import anthropic
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env")
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        logger.warning("ANTHROPIC_API_KEY bulunamadı, search volume atlanıyor.")
        return None

    # Screenshot al
    ss_path = str(BASE_DIR / "data" / "screenshots" / f"sv_{datetime.now().strftime('%H%M%S')}.png")
    os.makedirs(os.path.dirname(ss_path), exist_ok=True)
    pyautogui.screenshot(ss_path)

    # Base64'e çevir
    with open(ss_path, "rb") as f:
        img_b64 = base64.standard_b64encode(f.read()).decode("utf-8")

    try:
        client = anthropic.Anthropic(api_key=api_key)
        msg = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=64,
            messages=[{
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {"type": "base64", "media_type": "image/png", "data": img_b64},
                    },
                    {
                        "type": "text",
                        "text": (
                            "In this Helium 10 Xray panel, find the 'Search Volume' metric "
                            "shown at the top of the panel. Return ONLY the number (digits only, "
                            "no commas or other text). If not visible, return 0."
                        ),
                    },
                ],
            }],
        )
        raw = msg.content[0].text.strip().replace(",", "").replace(".", "")
        sv = int("".join(c for c in raw if c.isdigit()) or "0")
        logger.info(f"Search Volume (Vision): {sv:,}")
        return sv if sv > 0 else None
    except Exception as e:
        logger.warning(f"Search volume okunamadı: {e}")
        return None


def rename_downloaded_file(src_path: str, keyword: str, logger) -> str:
    """
    İndirilen dosyayı keyword ismiyle RESULTS_DIR/xlsx/ klasörüne taşır.
    'Helium_10_Xray_ (3).xlsx' → 'xray_portable_bidet_20260405_143022.xlsx'

    Returns:
        Yeni dosya yolu
    """
    import re
    safe_keyword = re.sub(r"[^\w\s-]", "", keyword.lower())
    safe_keyword = re.sub(r"\s+", "_", safe_keyword).strip("_")[:50]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    ext = os.path.splitext(src_path)[1]  # .xlsx veya .csv

    xlsx_dir = os.path.join(RESULTS_DIR, "xlsx")
    os.makedirs(xlsx_dir, exist_ok=True)

    new_name = f"xray_{safe_keyword}_{timestamp}{ext}"
    new_path = os.path.join(xlsx_dir, new_name)

    os.rename(src_path, new_path)
    logger.info(f"Dosya taşındı: {os.path.basename(src_path)} → {new_name}")
    return new_path


def export_csv(keyword, logger):
    """Export → CSV tıkla, dosyanın inmesini bekle ve keyword ismiyle kaydet.
    Ayrıca Xray panelinden Search Volume değerini okur."""

    # Search volume'u export öncesi oku (Xray paneli açıkken)
    search_volume = get_search_volume(logger)

    # Debug screenshot — export butonunu aramadan önce ekranı kaydet
    debug_path = str(BASE_DIR / "data" / "screenshots" / f"before_export_{datetime.now().strftime('%H%M%S')}.png")
    os.makedirs(os.path.dirname(debug_path), exist_ok=True)
    pyautogui.screenshot(debug_path)
    logger.info(f"Debug screenshot: {debug_path}")

    before_export_time = time.time()

    # Adım 1: Export butonuna tıkla
    result = find_and_click("export_button.png", "Export butonu", logger, timeout=15)
    if not result:
        logger.error("Export butonu bulunamadı!")
        return None

    time.sleep(1.5)  # Dropdown açılsın

    # Adım 2: CSV seçeneğine tıkla
    result = find_and_click("csv_option.png", "CSV export seçeneği", logger, timeout=5)
    if not result:
        logger.error("CSV seçeneği bulunamadı!")
        return None

    # Adım 3: Dosyanın inmesini bekle (max 30 saniye)
    logger.info("Dosya indiriliyor...")
    for _ in range(30):
        time.sleep(1)
        csv_path = get_latest_csv(before_export_time)
        if csv_path and not csv_path.endswith(".crdownload"):
            logger.info(f"Dosya indirildi: {csv_path}")
            renamed_path = rename_downloaded_file(csv_path, keyword, logger)
            return renamed_path, search_volume

    logger.error("Dosya indirilemedi (30 saniye timeout)!")
    return None, search_volume


def parse_csv(csv_path, keyword, logger, search_volume=None):
    """
    Helium 10 Xray CSV dosyasını parse et ve JSON olarak kaydet.
    CSV sütun isimleri ilk çalışmada loglanacak — Helium 10'un kendi formatı.
    """
    logger.info(f"CSV okunuyor: {csv_path}")

    try:
        if csv_path.endswith(".xlsx"):
            df = pd.read_excel(csv_path)
        else:
            df = pd.read_csv(csv_path)
        logger.info(f"Satır sayısı: {len(df)}")
        logger.info(f"Sütunlar: {list(df.columns)}")

        # Helium 10 XLSX'te sayısal sütunlar string olarak geliyor: "30,713.31", "14,432"
        # Tüm sütunları numeric'e çevirmeyi dene
        NUMERIC_COLS = [
            "Price  $", "ASIN Revenue", "Parent Level Revenue",
            "ASIN Sales", "Parent Level Sales", "Review Count",
            "BSR", "Fees  $", "Ratings", "Active Sellers",
        ]
        for col in NUMERIC_COLS:
            if col in df.columns:
                df[col] = pd.to_numeric(
                    df[col].astype(str).str.replace(",", "").str.replace("$", "").str.strip(),
                    errors="coerce"
                )

        result = {
            "keyword": keyword,
            "timestamp": datetime.now().isoformat(),
            "source_csv": csv_path,
            "product_count": len(df),
            "search_volume": search_volume,
            "columns": list(df.columns),
            "products": df.to_dict(orient="records"),
            "summary": {}
        }

        def get_col(keywords, exclude=None):
            """Sütun listesinden anahtar kelimeye göre sütun bul."""
            for col in df.columns:
                col_lower = col.lower()
                if all(k in col_lower for k in keywords):
                    if exclude and any(e in col_lower for e in exclude):
                        continue
                    return col
            return None

        price_col   = get_col(["price"])
        revenue_col = get_col(["asin", "revenue"])   # "ASIN Revenue"
        sales_col   = get_col(["asin", "sales"])     # "ASIN Sales"
        review_col  = get_col(["review", "count"])   # "Review Count"
        bsr_col     = get_col(["bsr"])

        def safe_stat(col, func):
            if col and col in df.columns and pd.api.types.is_numeric_dtype(df[col]):
                return round(float(func(df[col].dropna())), 2)
            return None

        result["summary"] = {
            "total_revenue": safe_stat(revenue_col, lambda s: s.sum()),
            "avg_revenue":   safe_stat(revenue_col, lambda s: s.mean()),
            "avg_price":     safe_stat(price_col,   lambda s: s.mean()),
            "avg_bsr":       safe_stat(bsr_col,     lambda s: s.mean()),
            "avg_reviews":   safe_stat(review_col,  lambda s: s.mean()),
            "avg_sales":     safe_stat(sales_col,   lambda s: s.mean()),
            "search_volume": None,  # H10 UI'da gösteriliyor ama export'a dahil değil
        }

        # Reviews'a göre sırala ve düşük-review satıcı analizi
        if review_col and pd.api.types.is_numeric_dtype(df[review_col]):
            df_sorted = df.sort_values(by=review_col, ascending=True)
            result["products_sorted_by_reviews"] = df_sorted.to_dict(orient="records")

            low_review = df_sorted[df_sorted[review_col] <= 75]
            result["summary"]["low_review_count_75"] = len(low_review)

            if revenue_col and pd.api.types.is_numeric_dtype(df[revenue_col]):
                low_rev_revenue = low_review[revenue_col].dropna()
                result["summary"]["low_review_median_revenue"] = (
                    round(float(low_rev_revenue.median()), 2) if len(low_rev_revenue) > 0 else None
                )

        # JSON kaydet
        safe_keyword = keyword.replace(' ', '_').replace('/', '-')
        output_file = os.path.join(
            RESULTS_DIR,
            f"xray_{safe_keyword}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False, default=str)

        logger.info(f"Sonuçlar kaydedildi: {output_file}")
        return result

    except Exception as e:
        logger.error(f"CSV parse hatası: {e}", exc_info=True)
        return None


def search_new_keyword(keyword, logger):
    """Yeni tab'da keyword ara (batch mod için)."""
    pyautogui.hotkey("ctrl", "t")
    time.sleep(1)

    search_url = f"https://www.amazon.com/s?k={keyword.replace(' ', '+')}"
    pyautogui.hotkey("ctrl", "l")
    time.sleep(0.5)
    pyautogui.typewrite(search_url, interval=0.02)
    pyautogui.press("enter")
    logger.info(f"Yeni tab'da arama: {keyword}")
    time.sleep(6)


def process_keyword(keyword, logger, first_keyword=True):
    """
    Tek bir keyword için tam otomasyon döngüsü.

    Args:
        first_keyword: True ise Chrome'u yeni açar, False ise yeni tab açar.

    Returns:
        dict: Parse edilmiş Xray verisi veya None
    """
    logger.info(f"\n{'='*60}")
    logger.info(f"KEYWORD: {keyword}")
    logger.info(f"{'='*60}")

    if first_keyword:
        open_chrome_and_search(keyword, logger)
    else:
        search_new_keyword(keyword, logger)
        time.sleep(2)  # Sayfa yüklensin

    if not open_xray(logger):
        logger.error(f"Xray açılamadı: {keyword}")
        return None

    click_load_more(logger)
    sort_by_reviews(logger)

    csv_path, search_volume = export_csv(keyword, logger)
    if not csv_path:
        logger.error(f"CSV export başarısız: {keyword}")
        return None

    return parse_csv(csv_path, keyword, logger, search_volume=search_volume)


def run_batch(keywords, logger):
    """Birden fazla keyword için sıralı otomasyon."""
    results = []

    for i, keyword in enumerate(keywords):
        logger.info(f"\n>>> Keyword {i+1}/{len(keywords)}: {keyword}")

        result = process_keyword(keyword, logger, first_keyword=(i == 0))
        if result:
            results.append(result)
            logger.info(f"Başarılı: {keyword} — {result.get('product_count', 0)} ürün")
        else:
            logger.warning(f"Başarısız: {keyword}")

        if i < len(keywords) - 1:
            logger.info("Sonraki keyword için 15 saniye bekleniyor...")
            time.sleep(15)

    logger.info(f"\n{'='*60}")
    logger.info(f"BATCH TAMAMLANDI: {len(results)}/{len(keywords)} başarılı")
    logger.info(f"{'='*60}")
    return results


# === ANA ÇALIŞMA ===
if __name__ == "__main__":
    log_dir = ensure_dirs()
    logger = setup_logging(log_dir)

    # DPI ve ekran boyutu bilgisi
    screen_w, screen_h = pyautogui.size()
    logger.info(f"Ekran boyutu (PyAutoGUI): {screen_w}x{screen_h}")

    if not check_templates(logger):
        print("\n" + "="*60)
        print("TEMPLATE GÖRSELLERİ HAZIRLANMALI!")
        print("="*60)
        print("""
Lütfen şu adımları takip edin:
1. Chrome'u açın, Amazon'da bir keyword aratın
2. Helium 10 Xray'i manuel açın
3. Şu görselleri templates/ klasörüne kaydedin:
   - h10_icon.png       → Toolbar'daki H10 ikonu (mavi grid)
   - xray_menu_item.png → "Xray — Amazon Product Research" yazısı
   - export_button.png  → Xray'deki Export butonu
   - csv_option.png     → "...as a CSV file" seçeneği
        """)
        exit(1)

    print("\n" + "="*60)
    print("HELIUM 10 XRAY CSV OTOMASYON")
    print("="*60)
    print(f"Ekran boyutu: {screen_w}x{screen_h}")
    print(f"Template dizini: {TEMPLATES_DIR}")
    print(f"Sonuç dizini: {RESULTS_DIR}")
    print("""
BAŞLAMADAN ÖNCE:
1. TÜM Chrome pencerelerini kapatın
2. Script çalışırken mouse'a dokunmayın
3. İptal: mouse'u sol üst köşeye götürün (failsafe)
    """)

    keyword = input("Test keyword girin (örn: portable bidet): ").strip()
    if not keyword:
        keyword = "portable bidet"

    input(f"\nKeyword: '{keyword}' — ENTER'a basarak başlatın...")

    result = process_keyword(keyword, logger, first_keyword=True)

    if result:
        print(f"\nBAŞARILI! {result['product_count']} ürün çekildi.")
        print(f"Sonuçlar: {RESULTS_DIR}")
        if result.get("summary"):
            print(f"Özet:\n{json.dumps(result['summary'], indent=2, default=str)}")
    else:
        print("\nBAŞARISIZ. Log dosyasını kontrol edin.")
        print(f"Log: {log_dir}/xray_csv_automation.log")
