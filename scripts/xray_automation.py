"""
Helium 10 Xray Tam Otomasyon — PyAutoGUI + Claude Vision

Akis:
1. Chrome acilir, Amazon New Releases'e gidilir
2. Claude Vision sayfa ss'ini okur, ürün isimlerini çikarir
3. Her keyword icin:
   a. Amazon'da arama yapilir
   b. H10 extension ikonuna tiklanir, Xray acilir
   c. Reviews sutununa tiklanir (azdan coga siralama)
   d. Screenshot alinir, Claude Vision JSON parse eder
   e. Sonuc kaydedilir

Kullanim:
  python scripts/xray_automation.py
  python scripts/xray_automation.py --keyword "portable bidet"
  python scripts/xray_automation.py --keywords-file data/keywords.txt
  python scripts/xray_automation.py --new-releases  (Amazon New Releases'ten keyword al)
"""

import sys
import os
import time
import json
import base64
import subprocess
import argparse
import logging
from pathlib import Path
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pyautogui
import anthropic

from backend.config import settings

# --- Config ---
CHROME_EXE = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
OUTPUT_DIR = Path(__file__).parent.parent / "data" / "xray_results"
SCREENSHOT_DIR = Path(__file__).parent.parent / "data" / "screenshots"
WAIT_BETWEEN_KEYWORDS = 12  # saniye

NEW_RELEASES_URL = "https://www.amazon.com/gp/new-releases/kitchen/ref=zg_bsnr_nav_kitchen_0"

# PyAutoGUI guvenlik ayari — mouse koseye gidince dur
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.3

# Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(Path(__file__).parent.parent / "data" / "logs" / "xray_automation.log", encoding="utf-8"),
    ]
)
logger = logging.getLogger(__name__)

# Anthropic client
client = anthropic.Anthropic(api_key=settings.anthropic_api_key)


# -------------------------------------------------------------------
# Screenshot yardimcilari
# -------------------------------------------------------------------

def take_screenshot(name: str = "screen") -> Path:
    """Tam ekran screenshot al, kaydet ve path dondur."""
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%H%M%S")
    path = SCREENSHOT_DIR / f"{name}_{ts}.png"
    screenshot = pyautogui.screenshot()
    screenshot.save(str(path))
    logger.info(f"Screenshot: {path.name}")
    return path


def image_to_base64(path: Path) -> str:
    """PNG dosyasini base64 stringe cevir."""
    with open(path, "rb") as f:
        return base64.standard_b64encode(f.read()).decode("utf-8")


# -------------------------------------------------------------------
# Claude Vision fonksiyonlari
# -------------------------------------------------------------------

def ask_claude_coords(image_path: Path, prompt: str, region: tuple = None) -> dict | None:
    """
    Claude'a screenshot gonder, koordinat sor.
    region=(x, y, w, h) ile crop yapilirsa koordinatlar geri donusturulur.
    Donus: {"x": N, "y": N} veya None (tam ekran koordinati)
    """
    import re
    from PIL import Image as PILImage

    if region:
        # Belirtilen bölgeyi crop et, gecici dosyaya kaydet
        rx, ry, rw, rh = region
        img = PILImage.open(image_path)
        cropped = img.crop((rx, ry, rx + rw, ry + rh))
        crop_path = image_path.parent / f"crop_{image_path.name}"
        cropped.save(str(crop_path))
        img_b64 = image_to_base64(crop_path)
    else:
        img_b64 = image_to_base64(image_path)

    try:
        msg = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=64,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": img_b64}},
                    {"type": "text", "text": prompt + "\n\nSADECE su formatta JSON don (baska hicbir sey yazma): {\"x\": N, \"y\": N}"}
                ]
            }]
        )
        text = msg.content[0].text.strip()
        match = re.search(r'"x"\s*:\s*(\d+).*?"y"\s*:\s*(\d+)', text, re.DOTALL)
        if not match:
            match = re.search(r'(\d+)[^\d]+(\d+)', text)
        if not match:
            return None
        lx, ly = int(match.group(1)), int(match.group(2))
        # Region offset ekle
        if region:
            return {"x": region[0] + lx, "y": region[1] + ly}
        return {"x": lx, "y": ly}
    except Exception as e:
        logger.error(f"Claude koordinat hatasi: {e}")
        return None


def ask_claude_keywords(image_path: Path) -> list[str]:
    """
    Amazon New Releases sayfasinin screenshot'indan urun isimlerini cikar.
    Donus: keyword listesi
    """
    img_b64 = image_to_base64(image_path)
    try:
        msg = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=1024,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": img_b64}},
                    {"type": "text", "text": """Bu Amazon sayfasindaki urun isimlerini Amazon arama keyword'lerine donustur.
Her urun icin kisa, aranabilir bir keyword yaz (marka ismi olmadan, genel kategori + ozellik).
Ornek: "Portable Bidet for Travel USB-C" → "portable bidet travel usb"

SADECE JSON listesi don:
["keyword1", "keyword2", ...]

Max 10 keyword, en ilginc/potansiyelli olanlar."""}
                ]
            }]
        )
        text = msg.content[0].text.strip()
        if text.startswith("```"):
            text = "\n".join(text.split("\n")[1:-1])
        return json.loads(text)
    except Exception as e:
        logger.error(f"Claude keyword hatasi: {e}")
        return []


def ask_claude_xray(image_path: Path, keyword: str) -> dict:
    """
    Xray screenshot'indan urun verilerini parse et.
    Donus: {"summary": {...}, "products": [...]}
    """
    img_b64 = image_to_base64(image_path)
    try:
        msg = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=4096,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": img_b64}},
                    {"type": "text", "text": f"""Bu Helium 10 Xray ekran goruntusunden TUM urunleri ve ozet bilgileri cikar.
Arama keyword'u: "{keyword}"

Her urun icin (yoksa null): rank, title, asin, brand, price, reviews, rating, monthly_sales, monthly_revenue, bsr
Ozet icin: keyword, search_volume, total_revenue, average_revenue, average_price, average_reviews

Sadece JSON don, baska hicbir sey yazma:
{{"summary": {{...}}, "products": [...]}}"""}
                ]
            }]
        )
        import re
        text = msg.content[0].text.strip()
        # ``` blogu varsa ici al
        match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
        if match:
            text = match.group(1)
        return json.loads(text)
    except Exception as e:
        logger.error(f"Claude Xray parse hatasi: {e}")
        return {"summary": {"keyword": keyword}, "products": []}


# -------------------------------------------------------------------
# Chrome + Amazon islemleri
# -------------------------------------------------------------------

def open_chrome(url: str):
    """Chrome'u belirtilen URL ile ac."""
    logger.info(f"Chrome aciliyor: {url[:60]}")
    subprocess.Popen([
        CHROME_EXE,
        "--start-maximized",
        "--no-first-run",
        "--no-default-browser-check",
        url,
    ])
    time.sleep(6)
    # Chrome penceresine odaklan — taskbar'da Chrome ikonuna tıkla
    # En guvenilir yol: ekranin ortasına tıkla (Chrome maximize oldu)
    screen_w, screen_h = pyautogui.size()
    pyautogui.click(screen_w // 2, screen_h // 2)
    time.sleep(1)


def search_amazon(keyword: str):
    """Amazon arama cubuguna keyword yaz ve ara."""
    search_url = f"https://www.amazon.com/s?k={keyword.replace(' ', '+')}"
    logger.info(f"Amazon aranıyor: {keyword}")

    # Chrome adres cubuguna git (Ctrl+L her zaman calisir)
    pyautogui.hotkey("ctrl", "l")
    time.sleep(0.5)
    pyautogui.hotkey("ctrl", "a")
    time.sleep(0.2)
    pyautogui.typewrite(search_url, interval=0.04)
    time.sleep(0.2)
    pyautogui.press("enter")
    time.sleep(6)


def open_xray() -> bool:
    """
    H10 extension ikonuna tikla, popup'ta Xray butonuna tikla.
    Basarili olursa True, olmazsa False dondur.
    """
    logger.info("Xray aciliyor...")

    # 1. H10 extension ikonunu bul — sadece sag ust koseyi crop et
    screen_w, screen_h = pyautogui.size()
    # Chrome toolbar: y=0-80, sag yarisi (extension ikonlari burada)
    toolbar_region = (screen_w // 2, 0, screen_w // 2, 80)

    ss = take_screenshot("find_h10_icon")
    coords = ask_claude_coords(ss,
        "Bu Chrome tarayici toolbar'inin sag kismi. "
        "Mavi renkte kare grid deseni olan Helium 10 ikonunu bul. "
        "Sag tarafta turuncu alev (Claude) ikonu var — Helium 10 onun solunda. "
        "Helium 10 ikonunun tam merkez koordinatlarini ver.",
        region=toolbar_region)

    if not coords:
        logger.error("H10 ikonu bulunamadi!")
        return False

    logger.info(f"H10 ikonu tiklanıyor: {coords}")
    pyautogui.click(coords["x"], coords["y"])
    time.sleep(2)

    # 2. Acilan popup'ta "Xray — Amazon Product Research" satirini bul
    ss = take_screenshot("h10_popup")
    xray_coords = ask_claude_coords(ss,
        "Helium 10 extension popup'i acildi. Sag tarafta beyaz bir panel var. "
        "Bu panelde 'Xray' veya 'Xray — Amazon Product Research' yazisini bul. "
        "O satirin/butonun koordinatlarini ver.")

    if not xray_coords:
        logger.error("Xray butonu bulunamadi!")
        pyautogui.press("escape")
        return False

    logger.info(f"Xray tiklanıyor: {xray_coords}")
    pyautogui.click(xray_coords["x"], xray_coords["y"])

    # 3. Xray paneli yukleniyor — 8 saniye bekle
    logger.info("Xray paneli yukleniyor (8 saniye)...")
    time.sleep(8)

    return True


def sort_by_reviews() -> bool:
    """Xray'de Reviews sutun basligina tikla (azdan coga siralama)."""
    logger.info("Reviews'a gore siralama yapiliyor...")

    ss = take_screenshot("xray_loaded")
    coords = ask_claude_coords(ss,
        "Helium 10 Xray paneli acik. Buyuk bir overlay modal pencere var icerisinde urun listesi. "
        "Bu tablonun baslik satirinda 'Reviews' yazisini bul ve o sutun basliginin koordinatlarini ver. "
        "Sadece tablo BASLIGINI bul, urun satirlarini degil.")

    if not coords:
        logger.warning("Reviews sutun basigi bulunamadi, siralama atlaniyor.")
        return False

    logger.info(f"Reviews sutunu tiklanıyor: {coords}")
    # 2 kez tikla — azdan coga siralama icin
    pyautogui.click(coords["x"], coords["y"])
    time.sleep(1.5)
    pyautogui.click(coords["x"], coords["y"])
    time.sleep(2)

    take_screenshot("after_reviews_sort")
    return True


def capture_xray(keyword: str) -> dict:
    """Xray screenshot al ve Claude Vision ile parse et."""
    ss = take_screenshot(f"xray_{keyword.replace(' ', '_')[:20]}")
    logger.info("Xray verisi okunuyor (Claude Vision)...")
    data = ask_claude_xray(ss, keyword)
    return data


def save_result(keyword: str, data: dict):
    """Sonucu JSON olarak kaydet."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = keyword.replace(" ", "_").replace("/", "-")[:50]
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = OUTPUT_DIR / f"{safe_name}_{ts}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    logger.info(f"Kaydedildi: {path.name}")
    return path


def print_result(data: dict):
    """Sonucu terminale yaz."""
    summary = data.get("summary", {})
    products = data.get("products", [])

    print(f"\n{'='*60}")
    print(f"KEYWORD  : {summary.get('keyword', '?')}")
    print(f"Hacim    : {summary.get('search_volume', '?')}")
    print(f"Top.Gel. : ${summary.get('total_revenue', '?')}")
    print(f"Ort.Gel. : ${summary.get('average_revenue', '?')}")
    print(f"Ort.Fiy. : ${summary.get('average_price', '?')}")
    print(f"Ort.Yor. : {summary.get('average_reviews', '?')}")
    print(f"\nURUNLER  : {len(products)} adet")
    print(f"{'#':<4} {'ASIN':<12} {'Fiy':<7} {'Yorum':<7} {'Gelir':<10} Baslik")
    print("-" * 65)
    for p in products[:15]:
        print(f"{str(p.get('rank','?')):<4} "
              f"{str(p.get('asin','?')):<12} "
              f"${str(p.get('price','?')):<6} "
              f"{str(p.get('reviews','?')):<7} "
              f"${str(p.get('monthly_revenue','?')):<9} "
              f"{str(p.get('title','?'))[:28]}")
    if len(products) > 15:
        print(f"  ... ve {len(products)-15} urun daha")
    print("="*60)


# -------------------------------------------------------------------
# Ana akis
# -------------------------------------------------------------------

def process_keyword(keyword: str):
    """Tek bir keyword icin tam akisi calistir."""
    logger.info(f"\n>>> KEYWORD: {keyword}")

    # Amazon'da ara
    search_amazon(keyword)

    # Xray ac
    if not open_xray():
        logger.error(f"Xray acilamadi: {keyword}")
        return None

    # Reviews'a gore sirala
    sort_by_reviews()

    # Veriyi al
    data = capture_xray(keyword)
    data["keyword"] = keyword
    data.setdefault("summary", {})["keyword"] = keyword

    # Kaydet ve yazdir
    save_result(keyword, data)
    print_result(data)

    return data


def get_keywords_from_new_releases() -> list[str]:
    """Amazon New Releases'ten keyword listesi olustur."""
    logger.info("New Releases sayfasi aciliyor...")
    open_chrome(NEW_RELEASES_URL)
    time.sleep(4)

    ss = take_screenshot("new_releases")
    keywords = ask_claude_keywords(ss)
    logger.info(f"New Releases'ten {len(keywords)} keyword alindi: {keywords}")
    return keywords


def main():
    parser = argparse.ArgumentParser(description="Helium 10 Xray Otomasyon")
    parser.add_argument("--keyword", type=str, help="Tek keyword ara")
    parser.add_argument("--keywords-file", type=str, help="Keyword listesi dosyasi (her satir bir keyword)")
    parser.add_argument("--new-releases", action="store_true", help="Amazon New Releases'ten keyword al")
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Keyword kaynagi sec
    if args.keyword:
        keywords = [args.keyword]
    elif args.keywords_file:
        with open(args.keywords_file, encoding="utf-8") as f:
            keywords = [line.strip() for line in f if line.strip()]
        logger.info(f"{len(keywords)} keyword yuklendi: {args.keywords_file}")
    elif args.new_releases:
        keywords = get_keywords_from_new_releases()
    else:
        # Default: New Releases
        keywords = get_keywords_from_new_releases()

    if not keywords:
        logger.error("Keyword bulunamadi!")
        return

    logger.info(f"\nToplam {len(keywords)} keyword islenecek.")
    logger.info("DIKKAT: Script calisirken mouse'a dokunma!")
    logger.info("Durdurmak icin mouse'u sol ust koseye gotür (FAILSAFE).\n")
    time.sleep(3)

    # Chrome ac (ilk keyword icin — sonrakilerde zaten acik olacak)
    if not args.new_releases:
        open_chrome(f"https://www.amazon.com/s?k={keywords[0].replace(' ', '+')}")
        keywords_to_process = keywords
    else:
        # New Releases'tan geldik, Chrome zaten acik
        keywords_to_process = keywords

    # Her keyword'u isle
    results = []
    for i, keyword in enumerate(keywords_to_process):
        logger.info(f"\n[{i+1}/{len(keywords_to_process)}] {keyword}")
        try:
            data = process_keyword(keyword)
            if data:
                results.append(data)
        except pyautogui.FailSafeException:
            logger.warning("FAILSAFE tetiklendi — script durduruldu.")
            break
        except Exception as e:
            logger.error(f"Hata ({keyword}): {e}", exc_info=True)

        # Sonraki keyword'e gecmeden once bekle
        if i < len(keywords_to_process) - 1:
            logger.info(f"{WAIT_BETWEEN_KEYWORDS} saniye bekleniyor...")
            time.sleep(WAIT_BETWEEN_KEYWORDS)

    # Ozet
    logger.info(f"\n{'='*55}")
    logger.info(f"TAMAMLANDI: {len(results)}/{len(keywords_to_process)} keyword islendi")
    logger.info(f"Sonuclar: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
