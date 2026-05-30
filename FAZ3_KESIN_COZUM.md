# Faz 3 — Kesin Çözüm: PyAutoGUI + Template Matching + CSV Export

## Bu Doküman Nedir?
Günlerdir Helium 10 Xray verilerini otomatik okumak için CDP, Selenium, DOM okuma, Claude Vision
gibi karmaşık yöntemler denedik. HİÇBİRİ çalışmadı. Bu doküman, **çalışacak olan basit çözümü** içeriyor.

## Neden Önceki Yöntemler Çalışmadı (Özet)
- **CDP/Playwright/Selenium:** Chrome gerçek profilde debug port açmıyor → bağlantı imkânsız
- **DOM okuma:** Helium 10 Xray'i regular DOM'a inject etmiyor → erişilemiyor
- **Claude Vision koordinat:** Tam ekran screenshot'ta 16px ikon bulunamıyor → güvenilmez

## Yeni Yaklaşım: Neden Çalışacak?
1. Chrome'a BAĞLANMIYORUZ — debug port, CDP, DOM okuma yok
2. Ekranı OKUMUYORUZ — OCR, Claude Vision ile veri parse etme yok
3. Sadece TIKLIYORUZ — PyAutoGUI template matching ile butonlara basıyoruz
4. Veriyi CSV'DEN OKUYORUZ — Helium 10'un kendi Export butonu CSV veriyor

---

## Sistem Bilgisi
- OS: Windows 11
- Ekran: 1920x1080, DPI scaling %125 (efektif: 1536x864)
- Chrome: gerçek kurulum, gerçek profil, Helium 10 Platinum aktif
- Helium 10 Extension: v8.36.2, ID: njmehopjdpcckochcggncklnlmikcbnb
- Python 3.11+
- Chrome zoom: %100

### DPI Scaling Uyarısı (KRİTİK)
Windows %125 scaling kullanıyor. PyAutoGUI DPI-aware olmayabilir.
Script başında şu kontrolü yap:
```python
import ctypes
# Windows DPI awareness ayarla — bu olmazsa koordinatlar kayar
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import pyautogui
# Gerçek ekran boyutunu doğrula
screen_w, screen_h = pyautogui.size()
print(f"PyAutoGUI ekran boyutu: {screen_w}x{screen_h}")
# Beklenen: 1920x1080 (DPI aware) veya 1536x864 (DPI unaware)
# Eğer 1536x864 dönerse, DPI awareness çalışmamış demek — koordinatlar buna göre ayarlanmalı
```

---

## ADIM 0: Template Görsellerini Hazırla (TEK SEFERLİK, MANUEL)

Bu adım kullanıcı tarafından bir kez yapılır. Script her çalışmada bu görselleri kullanır.

### Gerekli Template Görselleri

Kullanıcıdan şu görselleri hazırlamasını iste. Her biri küçük bir ekran kesiti (crop):

1. **`templates/h10_icon.png`**
   Chrome toolbar'daki Helium 10 ikonu (mavi grid ikonu).
   Yaklaşık 24x24 veya 32x32 piksel crop.
   Screenshot 1'deki toolbar'dan kesilecek.

2. **`templates/xray_menu_item.png`**
   H10 popup menüsünden "Xray — Amazon Product Research" yazısı.
   Yaklaşık 300x40 piksel crop.
   Screenshot 1'deki menü öğesinden kesilecek.

3. **`templates/export_button.png`**
   Xray panelindeki "Export" butonu (indirme ikonu + "Export" yazısı).
   Yaklaşık 100x30 piksel crop.
   Screenshot 3'teki Export butonundan kesilecek.

4. **`templates/csv_option.png`**
   Export dropdown'daki "...as a CSV file" yazısı.
   Yaklaşık 150x30 piksel crop.
   Screenshot 3'teki dropdown'dan kesilecek.

5. **`templates/reviews_header.png`** (opsiyonel)
   Xray tablosundaki "Reviews" sütun başlığı.
   Sıralama yapmak için kullanılacak.
   Screenshot 2'deki tablo başlığından kesilecek.

6. **`templates/load_more_button.png`** (opsiyonel)
   Xray altındaki "Load More" butonu — tüm ürünleri yüklemek için.
   Screenshot 2'nin altındaki butondan kesilecek.

### Template Hazırlama Talimatı (Kullanıcıya Gösterilecek)
```
Template görselleri hazırlamak için:
1. Chrome'u aç, Amazon'da bir keyword ara (örn: "portable bidet")
2. Helium 10 Xray'i manuel olarak aç
3. Tam ekran screenshot al (Win+Shift+S veya Print Screen)
4. Paint veya herhangi bir editörde aç
5. Her buton/ikon için sadece o bölgeyi crop et
6. templates/ klasörüne kaydet (PNG formatında)
7. Crop yaparken butonun etrafında fazla boşluk bırakma — sadece buton/ikon

ÖNEMLİ: Template'ler Chrome zoom %100 iken alınmalı.
ÖNEMLİ: Dark mode / light mode değişirse template'ler güncellenmeli.
```

### Template Dizini Yapısı
```
templates/
├── h10_icon.png           # H10 toolbar ikonu
├── xray_menu_item.png     # "Xray — Amazon Product Research" menü öğesi
├── export_button.png      # Export butonu
├── csv_option.png         # "...as a CSV file" seçeneği
├── reviews_header.png     # Reviews sütun başlığı (opsiyonel)
└── load_more_button.png   # Load More butonu (opsiyonel)
```

---

## ADIM 1: Kurulum

```bash
pip install pyautogui pillow opencv-python pandas
```

`opencv-python` gerekli çünkü `pyautogui.locateOnScreen()` confidence parametresi
OpenCV'nin template matching algoritmasını kullanıyor.

---

## ADIM 2: Ana Otomasyon Scripti

### Dosya: `scripts/xray_csv_automation.py`

```python
"""
Helium 10 Xray CSV Export Otomasyonu.

Bu script:
1. Chrome'u açar, Amazon'da keyword aratır
2. Template matching ile H10 Xray'i açar
3. Export → CSV tıklar
4. İndirilen CSV'yi okur ve veritabanına kaydeder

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
TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "..", "templates")
RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "xray_results")

# PyAutoGUI güvenlik ayarları
pyautogui.FAILSAFE = True   # Mouse sol üst köşeye giderse dur
pyautogui.PAUSE = 0.3       # Her komut arası 300ms bekle

# Loglama
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(os.path.join(RESULTS_DIR, "automation.log"), encoding="utf-8")
    ]
)
logger = logging.getLogger(__name__)

# Template confidence seviyesi (0.0 - 1.0)
# %125 scaling ile biraz düşük tutmak gerekebilir
CONFIDENCE = 0.8


def ensure_dirs():
    """Gerekli dizinleri oluştur."""
    os.makedirs(TEMPLATES_DIR, exist_ok=True)
    os.makedirs(RESULTS_DIR, exist_ok=True)


def check_templates():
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
        logger.error("Lütfen ADIM 0'daki talimatlara göre template'leri hazırlayın.")
        return False
    
    logger.info(f"Tüm template'ler mevcut: {required}")
    return True


def find_and_click(template_name, description, timeout=15, click=True, double_click=False):
    """
    Template matching ile ekranda bir öğeyi bul ve tıkla.
    
    Args:
        template_name: templates/ içindeki dosya adı (örn: "h10_icon.png")
        description: Log mesajı için açıklama (örn: "Helium 10 ikonu")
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
            logger.warning(f"Template matching hatası: {e}")
        
        time.sleep(1)
    
    logger.error(f"BULUNAMADI: {description} ({timeout}s timeout)")
    return None


def get_latest_csv(before_time):
    """
    Downloads klasöründeki en son indirilen CSV dosyasını bul.
    Sadece before_time'dan SONRA oluşturulmuş dosyaları dikkate al.
    """
    csv_pattern = os.path.join(DOWNLOADS_DIR, "*.csv")
    csv_files = glob.glob(csv_pattern)
    
    # Sadece yeni dosyaları filtrele
    new_files = []
    for f in csv_files:
        if os.path.getmtime(f) > before_time:
            new_files.append(f)
    
    if not new_files:
        return None
    
    # En son oluşturulanı döndür
    latest = max(new_files, key=os.path.getmtime)
    return latest


def open_chrome_and_search(keyword):
    """Chrome'u aç ve Amazon'da keyword arat."""
    
    search_url = f"https://www.amazon.com/s?k={keyword.replace(' ', '+')}"
    
    logger.info(f"Chrome açılıyor: {search_url}")
    subprocess.Popen([CHROME_PATH, search_url])
    
    # Chrome'un açılmasını ve sayfanın yüklenmesini bekle
    time.sleep(8)
    
    # Chrome penceresini öne getir
    # Alt+Tab veya doğrudan tıklama
    # NOT: Chrome zaten ön planda olmalı çünkü yeni açıldı
    
    logger.info("Amazon arama sayfası yüklendi (bekleniyor).")


def open_xray():
    """H10 ikonuna tıkla ve Xray'i aç."""
    
    # Adım 1: H10 toolbar ikonuna tıkla
    result = find_and_click("h10_icon.png", "Helium 10 toolbar ikonu", timeout=10)
    if not result:
        logger.error("H10 ikonu bulunamadı. Chrome toolbar'da Helium 10 extension görünüyor mu?")
        return False
    
    time.sleep(2)  # Popup'ın açılmasını bekle
    
    # Adım 2: "Xray — Amazon Product Research" menü öğesine tıkla
    result = find_and_click("xray_menu_item.png", "Xray menü öğesi", timeout=5)
    if not result:
        logger.error("Xray menü öğesi bulunamadı. H10 popup açıldı mı?")
        return False
    
    # Adım 3: Xray panelinin yüklenmesini bekle
    # Xray 74 ASIN yüklüyor — bu zaman alabilir
    logger.info("Xray paneli yükleniyor (15 saniye bekleniyor)...")
    time.sleep(15)
    
    return True


def click_load_more():
    """
    Xray'de 'Load More' butonuna tıklayarak tüm ürünleri yükle.
    Buton bulunamayana kadar tekrarlı tıkla.
    """
    load_more_template = os.path.join(TEMPLATES_DIR, "load_more_button.png")
    if not os.path.exists(load_more_template):
        logger.info("load_more_button.png template'i yok — Load More atlanıyor.")
        return
    
    click_count = 0
    while click_count < 10:  # Maksimum 10 kez tıkla (güvenlik)
        result = find_and_click("load_more_button.png", "Load More butonu", timeout=5)
        if not result:
            logger.info(f"Load More tamamlandı ({click_count} kez tıklandı).")
            break
        click_count += 1
        time.sleep(3)  # Yüklenmesini bekle


def sort_by_reviews():
    """Reviews sütununa 2 kez tıklayarak azdan çoğa sırala."""
    reviews_template = os.path.join(TEMPLATES_DIR, "reviews_header.png")
    if not os.path.exists(reviews_template):
        logger.info("reviews_header.png template'i yok — sıralama atlanıyor.")
        logger.info("CSV'de sıralama Python ile yapılacak.")
        return
    
    # İlk tıklama: çoktan aza
    result = find_and_click("reviews_header.png", "Reviews sütun başlığı (1. tıklama)", timeout=5)
    if result:
        time.sleep(1)
        # İkinci tıklama: azdan çoğa
        find_and_click("reviews_header.png", "Reviews sütun başlığı (2. tıklama)", timeout=5)
        time.sleep(1)


def export_csv():
    """Export → CSV tıkla ve dosyanın inmesini bekle."""
    
    # Zamanı kaydet — sadece bundan sonra inen CSV'yi okuyacağız
    before_export_time = time.time()
    
    # Adım 1: Export butonuna tıkla
    result = find_and_click("export_button.png", "Export butonu", timeout=10)
    if not result:
        logger.error("Export butonu bulunamadı!")
        return None
    
    time.sleep(1.5)  # Dropdown'ın açılmasını bekle
    
    # Adım 2: "...as a CSV file" seçeneğine tıkla
    result = find_and_click("csv_option.png", "CSV export seçeneği", timeout=5)
    if not result:
        logger.error("CSV seçeneği bulunamadı!")
        return None
    
    # Adım 3: CSV'nin inmesini bekle
    logger.info("CSV indiriliyor...")
    for i in range(30):  # 30 saniye bekle
        time.sleep(1)
        csv_path = get_latest_csv(before_export_time)
        if csv_path:
            # .crdownload uzantısı bitmesini bekle
            if not csv_path.endswith(".crdownload"):
                logger.info(f"CSV indirildi: {csv_path}")
                return csv_path
    
    logger.error("CSV dosyası indirilemedi (30 saniye timeout)!")
    return None


def parse_csv(csv_path, keyword):
    """
    Helium 10 Xray CSV dosyasını parse et.
    CSV sütun isimleri Helium 10'un export formatına göre.
    """
    logger.info(f"CSV okunuyor: {csv_path}")
    
    try:
        df = pd.read_csv(csv_path)
        logger.info(f"CSV satır sayısı: {len(df)}")
        logger.info(f"CSV sütunları: {list(df.columns)}")
        
        # Sonuçları JSON olarak kaydet
        result = {
            "keyword": keyword,
            "timestamp": datetime.now().isoformat(),
            "source_csv": csv_path,
            "product_count": len(df),
            "columns": list(df.columns),
            "products": df.to_dict(orient="records"),
            # Özet istatistikler
            "summary": {}
        }
        
        # Sütun isimlerini keşfet ve özet hesapla
        # NOT: Helium 10 CSV sütun isimleri bilinmiyor — ilk çalışmada keşfedilecek
        # Olası isimler: "ASIN", "Product", "Price", "Revenue", "Reviews", "BSR", "Sales"
        for col in df.columns:
            col_lower = col.lower()
            if "revenue" in col_lower or "rev" in col_lower:
                result["summary"]["avg_revenue"] = float(df[col].mean()) if df[col].dtype in ['float64', 'int64'] else None
                result["summary"]["total_revenue"] = float(df[col].sum()) if df[col].dtype in ['float64', 'int64'] else None
            elif "review" in col_lower:
                result["summary"]["avg_reviews"] = float(df[col].mean()) if df[col].dtype in ['float64', 'int64'] else None
            elif "price" in col_lower:
                result["summary"]["avg_price"] = float(df[col].mean()) if df[col].dtype in ['float64', 'int64'] else None
            elif "sales" in col_lower:
                result["summary"]["avg_sales"] = float(df[col].mean()) if df[col].dtype in ['float64', 'int64'] else None
        
        # Reviews'a göre sırala (azdan çoğa)
        review_col = None
        for col in df.columns:
            if "review" in col.lower():
                review_col = col
                break
        
        if review_col:
            df_sorted = df.sort_values(by=review_col, ascending=True)
            result["products_sorted_by_reviews"] = df_sorted.to_dict(orient="records")
            
            # Düşük review'lu satıcılar (0-40 reviews)
            low_review = df_sorted[df_sorted[review_col] <= 40]
            result["summary"]["low_review_count"] = len(low_review)
            result["summary"]["low_review_products"] = low_review.to_dict(orient="records")
        
        # JSON olarak kaydet
        output_file = os.path.join(
            RESULTS_DIR,
            f"xray_{keyword.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False, default=str)
        
        logger.info(f"Sonuçlar kaydedildi: {output_file}")
        return result
        
    except Exception as e:
        logger.error(f"CSV parse hatası: {e}", exc_info=True)
        return None


def process_keyword(keyword):
    """
    Tek bir keyword için tam otomasyon döngüsü.
    
    Returns:
        dict: Parse edilmiş Xray verisi veya None
    """
    logger.info(f"\n{'='*60}")
    logger.info(f"KEYWORD: {keyword}")
    logger.info(f"{'='*60}")
    
    # 1. Amazon'da ara
    open_chrome_and_search(keyword)
    
    # 2. Xray aç
    if not open_xray():
        logger.error(f"Xray açılamadı: {keyword}")
        return None
    
    # 3. Load More (opsiyonel — tüm ürünleri yükle)
    click_load_more()
    
    # 4. Export CSV
    csv_path = export_csv()
    if not csv_path:
        logger.error(f"CSV export başarısız: {keyword}")
        return None
    
    # 5. CSV'yi parse et
    result = parse_csv(csv_path, keyword)
    
    return result


def run_batch(keywords):
    """
    Birden fazla keyword için sıralı otomasyon.
    Her keyword arasında bekleme süresi var.
    """
    results = []
    
    for i, keyword in enumerate(keywords):
        logger.info(f"\n>>> Keyword {i+1}/{len(keywords)}: {keyword}")
        
        result = process_keyword(keyword)
        if result:
            results.append(result)
            logger.info(f"Başarılı: {keyword} — {result.get('product_count', 0)} ürün")
        else:
            logger.warning(f"Başarısız: {keyword}")
        
        # Keyword'ler arası bekleme (rate limiting)
        if i < len(keywords) - 1:
            wait_time = 15  # 15 saniye
            logger.info(f"Sonraki keyword için {wait_time} saniye bekleniyor...")
            time.sleep(wait_time)
    
    # Özet rapor
    logger.info(f"\n{'='*60}")
    logger.info(f"BATCH TAMAMLANDI: {len(results)}/{len(keywords)} başarılı")
    logger.info(f"{'='*60}")
    
    return results


# === ANA ÇALIŞMA ===
if __name__ == "__main__":
    ensure_dirs()
    
    if not check_templates():
        print("\n" + "="*60)
        print("TEMPLATE GÖRSELLERI HAZIRLANMALI!")
        print("="*60)
        print("""
Lütfen şu adımları takip edin:

1. Chrome'u açın, Amazon'da herhangi bir keyword aratın
2. Helium 10 Xray'i manuel açın
3. Ekran görüntüsü alın (Win+Shift+S)
4. Şu bölgeleri kesin ve templates/ klasörüne kaydedin:
   - h10_icon.png       → Chrome toolbar'daki H10 ikonu (mavi grid)
   - xray_menu_item.png → "Xray — Amazon Product Research" yazısı
   - export_button.png  → Xray'deki Export butonu
   - csv_option.png     → "...as a CSV file" seçeneği
   
Opsiyonel:
   - reviews_header.png    → "Reviews" sütun başlığı
   - load_more_button.png  → "Load More" butonu
        """)
        exit(1)
    
    # === TEST MODU: Tek keyword ===
    print("\n" + "="*60)
    print("HELIUM 10 XRAY CSV OTOMASYON")
    print("="*60)
    print("""
BAŞLAMADAN ÖNCE:
1. TÜM Chrome pencerelerini kapatın
2. Monitörde başka pencere açık olmasın (template matching için)
3. Script çalışırken mouse'a dokunmayın
4. İptal etmek için mouse'u sol üst köşeye götürün (failsafe)
    """)
    
    keyword = input("Test keyword girin (örn: portable bidet): ").strip()
    if not keyword:
        keyword = "portable bidet"
    
    input(f"\nKeyword: '{keyword}' — ENTER'a basarak başlatın...")
    
    result = process_keyword(keyword)
    
    if result:
        print(f"\nBAŞARILI! {result['product_count']} ürün çekildi.")
        print(f"Sonuçlar: {RESULTS_DIR}")
        if result.get("summary"):
            print(f"Özet: {json.dumps(result['summary'], indent=2, default=str)}")
    else:
        print("\nBAŞARISIZ. Log dosyasını kontrol edin.")
```

---

## ADIM 3: İlk Çalıştırma ve Debug

### Sıralı Test Planı

İlk çalıştırmada her şeyin bir kerede çalışmasını bekleme.
Adım adım test et:

#### Test 1: DPI ve Ekran Kontrolü
```python
# Sadece şunu çalıştır:
import ctypes
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except:
    pass

import pyautogui
print(f"Ekran: {pyautogui.size()}")
# Beklenen: (1920, 1080) veya (1536, 864)
# Hangisi gelirse template'ler O çözünürlükte alınmalı
```

#### Test 2: Template Matching Kontrolü
```python
# Chrome açık ve Amazon sayfasındayken çalıştır:
import pyautogui
location = pyautogui.locateOnScreen("templates/h10_icon.png", confidence=0.8)
print(f"H10 icon: {location}")
# None dönerse: confidence'ı 0.7'ye düşür ve tekrar dene
# Hâlâ None: template görselini yeniden kes (daha dar/geniş crop)
```

#### Test 3: Tıklama Kontrolü
```python
# H10 ikonunu bulup tıkla, popup açılıyor mu?
import pyautogui
loc = pyautogui.locateOnScreen("templates/h10_icon.png", confidence=0.7)
if loc:
    center = pyautogui.center(loc)
    pyautogui.click(center.x, center.y)
    print("Tıklandı!")
```

#### Test 4: Tam Akış
Template matching çalışıyorsa, tam scripti çalıştır.

### Sık Karşılaşılacak Sorunlar

| Sorun | Çözüm |
|-------|-------|
| `locateOnScreen` None döner | confidence'ı düşür (0.7 → 0.6). Template'i yeniden kes. Chrome zoom %100 mi kontrol et. |
| Tıklama yanlış yere gidiyor | DPI awareness kontrol et. `pyautogui.size()` sonucuna bak. |
| CSV inmiyor | Chrome'un default download dizinini kontrol et. DOWNLOADS_DIR'i güncelle. |
| Chrome açılmıyor | CHROME_PATH'i kontrol et. Mevcut Chrome instance kapalı mı? |
| H10 popup açılmıyor | Extension aktif mi? Chrome'da `chrome://extensions` kontrol et. |
| Xray yüklenmeden Export'a tıklıyor | `open_xray()` içindeki sleep süresini artır (15 → 25 sn). |
| "Load More" bulunamıyor | Template olmadan da çalışır — sadece ilk sayfa export edilir. |

### Confidence Değeri Ayarlama
```
0.9 = çok katı → küçük piksel farkları bile eşleşmeyi bozar
0.8 = normal → çoğu durumda çalışır (VARSAYILAN)
0.7 = gevşek → hafif bulanık/boyut farkı olsa da bulur
0.6 = çok gevşek → yanlış eşleşme riski artar
```
%125 DPI scaling ile **0.7 ile başlamayı öneriyorum**.

---

## ADIM 4: Production Entegrasyonu

CSV başarıyla okunduktan sonra, mevcut sisteme entegre et:

### 4.1: CSV → Veritabanı
```python
# CSV sütunlarını öğrendikten sonra market_data tablosuna yaz
# İlk CSV'nin sütun isimlerini logla — bir kez öğrendikten sonra mapping yaz

# Örnek mapping (gerçek sütun isimleri ilk CSV'den öğrenilecek):
COLUMN_MAP = {
    "ASIN": "asin",
    "Product Name": "title", 
    "Price": "price",
    "Monthly Revenue": "est_monthly_revenue",
    "Monthly Sales": "est_monthly_sales",
    "Reviews": "review_count",
    "Rating": "rating",
    "BSR": "bsr",
    # ... diğer sütunlar CSV'den keşfedilecek
}
```

### 4.2: Batch İşleme
```python
keywords = [
    "portable bidet",
    "silicone spatula",
    "cable organizer",
    # ...
]
results = run_batch(keywords)
```

### 4.3: Mevcut Engine'lere Bağlama
- `market_engine.py` → CSV verisinden rekabet analizi
- `scoring_engine.py` → CSV verisinden puan hesaplama
- `filter_engine.py` → CSV verisinden filtreleme

---

## ADIM 5: Keyword Arasında Yeni Arama (ÖNEMLİ)

Birden fazla keyword için otomasyon yaparken, her keyword sonrası:
1. Xray panelini kapat (sağ üstteki X butonuna tıkla — `xray_close.png` template'i gerekebilir)
2. Amazon search bar'a yeni keyword yaz
3. Enter'a bas
4. Xray'i tekrar aç

VEYA daha basit:
1. Yeni tab aç (Ctrl+T)
2. Amazon URL'i yaz ve ara
3. Xray aç
4. Export et
5. Tab'ı kapat (Ctrl+W)

Bu ikinci yöntem daha güvenilir — her keyword temiz bir sayfada başlar.

```python
def search_new_keyword(keyword):
    """Yeni tab'da keyword ara."""
    pyautogui.hotkey("ctrl", "t")  # Yeni tab
    time.sleep(1)
    
    search_url = f"https://www.amazon.com/s?k={keyword.replace(' ', '+')}"
    pyautogui.hotkey("ctrl", "l")  # URL bar'a odaklan
    time.sleep(0.5)
    pyautogui.typewrite(search_url, interval=0.02)
    pyautogui.press("enter")
    time.sleep(6)  # Sayfanın yüklenmesini bekle
```

---

## ÖZÜ KISACA

```
ESKİ YAKLAŞIM (çalışmıyor):
  Chrome'a CDP ile BAĞLAN → DOM'dan VERİ OKU → Parse et
  ↓ PROBLEM: Chrome debug port açmıyor, DOM'a erişim yok

YENİ YAKLAŞIM (çalışacak):
  Template matching ile BUTONLARA BAS → Helium 10 kendi CSV'sini EXPORT etsin → CSV'yi OKU
  ↓ AVANTAJ: Chrome'a bağlanmak gerekmiyor, veri %100 doğru
```

Bu kadar basit. Karmaşık yolları bırak, basit yolu uygula.

---

## TROUBLESHOOTING: Template Matching Çalışmıyorsa

Eğer `pyautogui.locateOnScreen()` hiçbir template'i bulamıyorsa, son çare olarak
**sabit koordinat** yaklaşımı kullan:

```python
# Kullanıcı bir kez koordinatları belirlemiş olsun
# (Chrome maximize, zoom %100, ekran 1920x1080, scale %125)

FIXED_COORDS = {
    "h10_icon": (1337, 56),        # Toolbar'daki H10 ikonu — kullanıcı belirleyecek
    "xray_menu_item": (1140, 244), # Xray menü öğesi — kullanıcı belirleyecek
    "export_button": (1233, 353),   # Export butonu — kullanıcı belirleyecek
    "csv_option": (1220, 401),      # CSV seçeneği — kullanıcı belirleyecek
}

# Kullanıcıya koordinat belirleme talimatı:
# 1. Chrome'u maximize et
# 2. Amazon'da arama yap, Xray'i aç
# 3. Python'da çalıştır:
#    import pyautogui
#    import time
#    time.sleep(5)  # 5 saniye içinde mouse'u hedef butonun üzerine götür
#    print(pyautogui.position())  # Koordinatı gösterir
# 4. Her buton için tekrarla ve FIXED_COORDS'a yaz
```

Bu en kaba yöntem ama **garanti çalışır** çünkü Chrome maximize iken toolbar pozisyonları sabit.
