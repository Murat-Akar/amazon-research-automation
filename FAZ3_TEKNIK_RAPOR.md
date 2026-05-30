# Faz 3 Teknik Rapor — Helium 10 Xray Otomasyon

## Proje Amacı
Amazon private label araştırması için Helium 10 Xray verisini otomatik olarak okumak.
Kullanıcı manuel olarak şunu yapıyor:
1. Amazon'da keyword arıyor (örn: "portable bidet")
2. Chrome toolbar'daki Helium 10 ikonuna tıklıyor
3. Açılan popup'tan "Xray — Amazon Product Research" seçiyor
4. Xray paneli açılıyor (40-70 ürün listesi, revenue/sales/reviews/BSR verisi)
5. Reviews sütununa 2 kez tıklıyor (azdan çoğa sıralama)
6. Verileri okuyor

Bu akışı tamamen otomatize etmek istiyoruz.

---

## Sistem Bilgisi
- OS: Windows 11
- Chrome: 146.0.7680.178 (gerçek kurulum, gerçek Google hesabı profili)
- Profil: `C:\Users\Murat\AppData\Local\Google\Chrome\User Data\Default`
- Helium 10: Extension ID `njmehopjdpcckochcggncklnlmikcbnb`, versiyon 8.36.2, Manifest V3
- Python 3.11+
- Ekran: 1512px genişlik (tahmini, PyAutoGUI'den)

---

## Denenen Stratejiler ve Sonuçları

---

### STRATEJİ 1: Playwright + launch_persistent_context (Gerçek Profil)

**Yaklaşım:**
```python
pw.chromium.launch_persistent_context(
    user_data_dir=r"C:\Users\Murat\AppData\Local\Google\Chrome\User Data",
    executable_path=CHROME_EXECUTABLE,
    headless=False,
    args=["--load-extension={path}", "--enable-extensions"],
    ignore_default_args=["--disable-extensions"],
)
```

**Sonuç:** Script tamamen takılıp kalıyor, hiç açılmıyor.

**Neden Olmuyor:**
Chrome "single-instance" mimarisi kullanıyor. Aynı `--user-data-dir` ile ikinci bir Chrome instance başlatılamaz. Eğer Chrome zaten açıksa, yeni subprocess sadece mevcut instance'a "yeni tab aç" mesajı gönderip çıkıyor. Playwright Chromium ise gerçek Chrome binary değil — kendine ait Chromium kullanıyor. Bu da Helium 10'un gerçek Chrome profilindeki auth token'larına erişememesi anlamına geliyor.

---

### STRATEJİ 1B: Playwright + launch_persistent_context (Boş Test Profili)

**Yaklaşım:**
```python
pw.chromium.launch_persistent_context(
    user_data_dir="browser-data/",  # boş profil
    executable_path=CHROME_EXECUTABLE,
    args=["--load-extension={EXTENSION_PATH}"],
    ignore_default_args=["--disable-extensions"],
)
```

**Sonuç:** Playwright Chromium crash — exit code `2147483651` (Windows STATUS_BREAKPOINT).

**Neden Olmuyor:**
Playwright Chromium, Helium 10'un kullandığı Manifest V3 format ile uyumsuz. MV3 `service_worker` tabanlı background script kullanıyor. Playwright Chromium bunu yüklerken crash ediyor. Bu Playwright'ın bilinen bir kısıtlaması — MV3 extension'ları tam olarak desteklemiyor.

---

### STRATEJİ 1C: subprocess + CDP sabit port (Gerçek Profil)

**Yaklaşım:**
```python
subprocess.Popen([
    "chrome.exe",
    "--remote-debugging-port=9222",
    "--user-data-dir=C:\\...\\User Data",
    ...
])
# Bağlan:
playwright.chromium.connect_over_cdp("http://127.0.0.1:9222")
```

**Sonuç:** `ECONNREFUSED 127.0.0.1:9222` — port hiç açılmıyor.

**Neden Olmuyor:**
Chrome güvenlik politikası. Gerçek kullanıcı profiliyle (`User Data`) `--remote-debugging-port` flag'i kullanıldığında, Chrome debug portunu dışarıya açmıyor. Bu bir güvenlik özelliği — Chrome, kendi kullanıcı verilerini debug portu üzerinden erişime kapatıyor.

---

### STRATEJİ 1D: subprocess + DevToolsActivePort (Gerçek Profil, port=0)

**Yaklaşım:**
```python
subprocess.Popen([
    "chrome.exe",
    "--remote-debugging-port=0",  # rastgele port
    "--user-data-dir=C:\\...\\User Data",
])
# Bekle ve DevToolsActivePort dosyasını oku
devtools_file = os.path.join(USER_DATA_DIR, "DevToolsActivePort")
```

**Sonuç:** Chrome açılıyor, Amazon yükleniyor, Helium 10 extension görünüyor — ama `DevToolsActivePort` dosyası hiç oluşturulmuyor.

**Gözlem:** Screenshot'ta Helium 10'un Amazon sayfasına başarıyla inject olduğu görüldü (Xray summary banner görünüyor). Ama Playwright bağlanamıyor.

**Neden Olmuyor:**
Gerçek Chrome profili ile Chrome, `DevToolsActivePort` dosyasını `--user-data-dir` dizinine yazmıyor. Test profili (boş dizin) ile çalışıyordu ama gerçek profilde çalışmıyor.

---

### STRATEJİ 1E: subprocess + DevToolsActivePort (Test Profili) + extension kopyalama

**Yaklaşım:**
Boş bir test profili oluştur, extension dosyalarını ve auth token'larını kopyala.

**Sonuç:** DevToolsActivePort oluştu, Playwright bağlandı! Ama Helium 10 extension Amazon'a inject etmiyor.

**Neden Olmuyor:**
Windows DPAPI (Data Protection API) şifrelemesi. Helium 10'un auth token'ı `chrome.storage.local`'da şifreli olarak saklanıyor. Bu şifreleme Windows kullanıcı hesabına ve Chrome profil kimliğine bağlı. Test profiline kopyalanan token çözülemiyor → extension "login değil" görüyor → inject etmiyor.

**Kritik Bulgu:** Helium 10 Xray'in DOM yapısı keşfedildi:
- Container: `id="xray-amazon-table_wrapper"` (ama Xray popup'ta, regular DOM'da değil)
- Sütunlar: `data-field-name="title"`, `data-field-name="asin"`, vb.
- Bu element `document.getElementById()` ile bulunabiliyor

---

### STRATEJİ 2: undetected-chromedriver (Selenium)

**Yaklaşım:**
```python
import undetected_chromedriver as uc
options = uc.ChromeOptions()
options.add_argument(f"--user-data-dir={CHROME_USER_DATA_DIR}")
driver = uc.Chrome(options=options, version_main=146)
```

**Sonuç:** Chrome açılıyor (Google.com yükleniyor), ama `uc.Chrome()` çağrısı sonsuz bekliyor — hiç devam etmiyor.

**Neden Olmuyor:**
undetected-chromedriver gerçek Chrome'u ChromeDriver üzerinden başlatıyor. Ancak gerçek kullanıcı profiliyle başlatıldığında, ChromeDriver'ın CDP bağlantısı kuramıyor. Aynı temel sorun — Chrome gerçek profille CDP debug portunu bloke ediyor.

---

### STRATEJİ 3: Chrome Extension Bridge

**Yaklaşım:**
Özel bir Chrome extension (`h10-bridge-extension`) yazıldı. Bu extension:
- Amazon sayfalarında MutationObserver ile DOM değişikliklerini izliyor
- Helium 10'un inject ettiği elementleri yakalamaya çalışıyor
- Verileri local Python HTTP server'a POST ediyor

**İlk Sonuç (Umut Verici):**
Server veri aldı! `xray-amazon-table_wrapper` DOM'da bulundu ve HTML yapısı keşfedildi:
```html
<div id="xray-amazon-table_wrapper">
  <!-- data-field-name="title", "asin", "price", "reviewsNumber", "estMonthlyRevenue" vb. -->
</div>
```

**Sonraki Testlerde Sorun:**
`document.getElementById('xray-amazon-table_wrapper')` → `null` döndürüyor.

**Chrome console'da doğrulama:**
```javascript
document.getElementById('xray-amazon-table_wrapper')  // → null
document.querySelectorAll('[id*="xray"]').length       // → 1
// Tek xray elementi: <div id="h10-xray"><div></div></div> (36 karakter, boş)
```

**Neden Olmuyor:**
Helium 10 Xray popup'ı normal sayfa DOM'una inject **etmiyor**. Extension kendi render context'inde çalışıyor. İlk testte `xray-amazon-table_wrapper` bulunmuştu — bu muhtemelen timing şansıydı veya farklı bir koşulda gerçekleşti. Tutarlı olarak DOM'dan erişilemiyor.

**Teknik Açıklama:** Chrome extension'ları "isolated world" çalışıyor. Helium 10 Xray UI'sını extension'ın kendi sayfasına render ediyor olabilir (extension popup window), veya çok özel bir shadow DOM / portal yapısı kullanıyor. Normal `document` scope'undan erişilemiyor.

---

### STRATEJİ 4: PyAutoGUI + Claude Vision

**Yaklaşım:**
CDP/DOM'a hiç dokunmadan, mouse/keyboard otomasyonu + screenshot + Claude Vision ile veri okuma.

```
1. subprocess ile Chrome aç
2. Claude Vision ile H10 extension ikonunu bul (koordinat al)
3. İkona tıkla → popup aç
4. "Xray" butonuna tıkla
5. Screenshot al → Claude Vision ile parse et
```

**Sorun 1: Chrome odağı**
Script başladığında VS Code terminali odakta. Chrome'u açıp `time.sleep(6)` + `pyautogui.click(screen_w//2, screen_h//2)` eklendi.

**Sorun 2: URL terminale yazıldı**
İlk denemede `Ctrl+L` kullanılmadı, `search_url` terminale yazıldı. Düzeltme: `pyautogui.hotkey("ctrl", "l")` kullanıldı.

**Sorun 3: H10 ikonu bulunamıyor veya yanlış koordinat**
- İlk deneme: Claude (1279, 60) döndürdü — URL barına tıkladı
- İkinci deneme: (1277, 60) — yine yanlış, URL barını tıkladı
- Crop yaklaşımı denendi: Ekranın sağ üst köşesini crop edip Claude'a gönder

**Sorun 4: "Assistant prefill" desteklenmiyor**
`claude-opus-4-6` modeli `assistant` role prefill'i desteklemiyor. JSON parsing için regex yaklaşımına geçildi.

**Mevcut Durum:**
Script çalışıyor, H10 ikonunu buluyor, Xray popup açılıyor (screenshot'ta görüldü), Xray paneli de açılıyor. Ama son alınan veri hatalı:
- Sadece 3 ürün (Xray tam yüklenmeden SS alınıyor)
- ASIN/revenue None (Xray paneli değil Amazon sayfası parse ediliyor)

**Devam Eden Sorun:**
Claude Vision tam ekran screenshot'ta H10 ikonunu doğru koordinatta bulamıyor. Ekranın büyük bir kısmını görünce küçük toolbar ikonlarını hatalı koordinatlarda gösteriyor.

---

## Özet: Neden Hiçbir Şey Çalışmıyor?

### Temel Çelişki

| İhtiyaç | Teknik Gereksinim | Engel |
|---------|-------------------|-------|
| Helium 10 çalışsın | Gerçek Chrome + gerçek profil (Google login, DPAPI auth token) | Chrome profil kilidi |
| Otomatik kontrol | CDP debug portu açık olsun | Chrome gerçek profille debug portu açmıyor |
| DOM okuma | `document.getElementById` ile veriyi al | Helium 10 Xray regular DOM'a inject etmiyor |
| Mouse otomasyonu | Koordinat tespiti güvenilir olsun | Claude Vision küçük ikonları tam koordinatta bulamıyor |

### Ana Sorunlar

1. **Chrome + CDP = İmkânsız (gerçek profille)**
   Chrome güvenlik politikası gereği gerçek kullanıcı profiliyle remote debugging kapalı.

2. **Helium 10 = Kapalı Kutu**
   Xray verisini normal DOM'a inject etmiyor. Extension kendi context'inde render ediyor.
   DOM'dan okumak için içine girilemiyor.

3. **PyAutoGUI + Claude Vision = Koordinat Güvenilirliği Düşük**
   Tam ekran screenshot'ta küçük toolbar ikonları (16x16 px) tutarlı koordinat veremiyor.
   Crop yaklaşımı denendi ama henüz test edilmedi.

---

## Çalışan Tek Şey

**Manuel Test Konfirmasyonu:**
Kullanıcı manuel olarak şunları yaptı ve başarılı oldu:
1. Chrome'u açtı, Amazon'da keyword aradı
2. Sağ üstteki H10 ikonuna (mavi grid, Claude ikonunun solunda) tıkladı
3. Popup'tan "Xray — Amazon Product Research" seçti
4. 5-10 saniye içinde Xray paneli tam yüklendi
5. "Reviews" sütununa 2 kez tıklayınca azdan çoğa sıralandı
6. Veriler ekranda tam göründü (ASIN, fiyat, reviews, revenue vb.)

**PyAutoGUI Screenshot Alımı Çalışıyor:**
Script screenshot alabiliyor ve Claude Vision ile okuyabiliyor.
Sorun: doğru ekranı screenshot almak, doğru koordinatları kullanmak.

---

## Bilinmeyen/Araştırılmamış Yaklaşımlar

1. **Helium 10 API**: Sadece Enterprise planda var, kullanıcıda Platinum plan var — erişim yok.

2. **Helium 10 Export Özelliği**: Xray panelinde "Export" butonu var. CSV/JSON export edebiliyor. Bu butona tıklayıp dosyayı okumak DOM parsing'den çok daha güvenilir olabilir.

3. **PyAutoGUI template matching**: `pyautogui.locateOnScreen()` ile H10 ikonunun küçük bir PNG'sini template olarak saklayıp ekranda bul. Claude Vision'dan daha güvenilir olabilir.

4. **Sabit koordinat**: Kullanıcı bir kez H10 ikonunun üzerine gelip koordinatı kaydetsin, script her seferinde o koordinatı kullansın.

5. **Keyboard shortcut**: Helium 10'un Xray için klavye kısayolu var mı? Varsa mouse yerine kısayol kullan.

6. **Windows UI Automation (pywinauto)**: Chrome'un accessibility tree'si üzerinden extension ikonunu bul — koordinat bağımsız, element tabanlı erişim.

7. **Chrome Extension Messaging**: Bizim extension, Helium 10 extension'ına `chrome.runtime.sendMessage()` ile mesaj gönderebilir mi? Extension-to-extension iletişim.

8. **Selenium + debuggerAddress**: Chrome'u subprocess ile debug port OLMADAN açıp, selenium'un "attach to existing" özelliğiyle bağlan. Bu belki farklı çalışır.

---

## Kullanıcı Profil Bilgileri
- Helium 10 Platinum: $99/ay — Xray, Black Box, Cerebro, Magnet erişimi var
- Keepa API: ~$54/ay
- Amazon hesabı var, Chrome'da login
- Google hesabı Chrome'a bağlı (profil senkronize)
- Ekran çözünürlüğü: muhtemelen 1920x1080 veya 2560x1440 (DPI scaling olabilir)

---

## Dosya Yapısı (Mevcut)

```
scripts/
  xray_automation.py    ← PyAutoGUI + Claude Vision (Strateji 4, devam ediyor)
  run_filters.py
  run_full_scan.py
  seed_categories.py
  test_scraper.py
backend/
  config.py             ← settings (API keys, db, vb.)
  scrapers/
    helium10_scraper.py ← Henüz çalışmıyor (placeholder)
data/
  screenshots/          ← Debug screenshot'ları
  xray_results/         ← Claude Vision parse çıktıları
```
