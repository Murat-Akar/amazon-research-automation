# Amazon Product Research System — Geliştirme Yol Haritası

## Proje Bilgileri

- **Geliştirme Aracı:** Claude Code (terminal)
- **Çalışma Ortamı:** Lokal bilgisayar
- **Helium 10 Planı:** Platinum ($99/ay)
- **Veri Stratejisi:** Hibrit (Helium 10 automation + Keepa API + Amazon scraping)
- **Teknik Yığın:** Python (FastAPI) + React + SQLite → PostgreSQL

---

## Proje Klasör Yapısı

```
amazon-research/
├── README.md
├── .env.example                  # API anahtarları şablonu
├── .gitignore
├── pyproject.toml                # Python bağımlılıkları
├── package.json                  # Frontend bağımlılıkları
│
├── backend/
│   ├── main.py                   # FastAPI giriş noktası
│   ├── config.py                 # Konfigürasyon yönetimi
│   ├── database.py               # Veritabanı bağlantısı + modeller
│   │
│   ├── scrapers/                 # Veri toplama katmanı
│   │   ├── __init__.py
│   │   ├── base.py               # Temel scraper sınıfı (retry, rate-limit)
│   │   ├── amazon_scraper.py     # Amazon New Releases + ürün detay
│   │   ├── helium10_scraper.py   # Helium 10 browser automation
│   │   ├── keepa_client.py       # Keepa API istemcisi
│   │   └── alibaba_scraper.py    # Alibaba tedarikçi arama
│   │
│   ├── engines/                  # İş mantığı katmanı
│   │   ├── __init__.py
│   │   ├── filter_engine.py      # Kural tabanlı filtreleme
│   │   ├── market_engine.py      # Talep + rekabet analizi
│   │   ├── profit_engine.py      # Kârlılık hesaplama
│   │   ├── scoring_engine.py     # 6 boyutlu puanlama
│   │   └── ai_engine.py          # Claude API entegrasyonu
│   │
│   ├── models/                   # Veri modelleri
│   │   ├── __init__.py
│   │   ├── product.py            # Ürün veri modeli
│   │   ├── market_data.py        # Pazar verisi modeli
│   │   ├── supplier.py           # Tedarikçi modeli
│   │   └── score.py              # Puanlama modeli
│   │
│   ├── api/                      # API endpoint'leri
│   │   ├── __init__.py
│   │   ├── routes_scan.py        # Tarama başlatma/durum
│   │   ├── routes_products.py    # Ürün CRUD + listeleme
│   │   ├── routes_analysis.py    # Analiz tetikleme
│   │   └── routes_settings.py    # Filtre/ayar yönetimi
│   │
│   └── utils/                    # Yardımcı araçlar
│       ├── __init__.py
│       ├── amazon_fees.py        # Amazon FBA ücret hesaplama
│       ├── currency.py           # Döviz çevirme
│       └── logger.py             # Loglama yapılandırması
│
├── frontend/                     # React dashboard
│   ├── src/
│   │   ├── App.jsx
│   │   ├── pages/
│   │   │   ├── Dashboard.jsx     # Ana sayfa: özet + son taramalar
│   │   │   ├── Scanner.jsx       # Tarama başlatma + filtre ayarları
│   │   │   ├── Products.jsx      # Ürün listesi + sıralama
│   │   │   ├── ProductDetail.jsx # Tek ürün detay + skorlar
│   │   │   └── Settings.jsx      # Sistem ayarları
│   │   └── components/
│   │       ├── ScoreCard.jsx     # Puan gösterimi
│   │       ├── FilterPanel.jsx   # Filtre kontrolları
│   │       ├── ProductTable.jsx  # Sıralanabilir tablo
│   │       └── TrendChart.jsx    # Trend grafiği
│   └── package.json
│
├── scripts/                      # Bağımsız çalışan scriptler
│   ├── seed_categories.py        # Kategori listesi oluşturma
│   ├── test_scraper.py           # Scraper test scripti
│   └── run_full_scan.py          # Tam tarama çalıştırma
│
└── data/                         # Lokal veri deposu
    ├── database.sqlite           # SQLite veritabanı
    ├── exports/                  # CSV/JSON çıktıları
    └── logs/                     # Log dosyaları
```

---

## Faz 1 — Temel Altyapı (Hafta 1-2)

### Hedef
Projenin iskeletini kurmak, veritabanını oluşturmak, ve Amazon'dan ilk veriyi çekmek.

### Claude Code'a Verilecek Görevler (Sırasıyla)

#### 1.1 Proje İskeleti
```
Prompt: "Bana bir Python projesi oluştur:
- pyproject.toml ile bağımlılıkları yönet
- FastAPI backend iskeleti
- SQLite veritabanı (SQLAlchemy ORM)
- Loglama sistemi
- .env dosyası ile konfigürasyon
Gerekli paketler: fastapi, uvicorn, sqlalchemy, playwright, httpx, pydantic, python-dotenv"
```

#### 1.2 Veritabanı Modelleri
```
Prompt: "Şu tablolar için SQLAlchemy modelleri oluştur:
- products: ASIN, title, price, category, rating, review_count, bsr, image_url, 
  discovered_at, source (new_releases/search), status (new/filtered/analyzed/scored)
- scans: scan_id, category, started_at, completed_at, products_found, products_filtered
- market_data: product_id FK, search_volume, trend_direction, trend_percentage, 
  seasonality_label, avg_review_top10, avg_revenue_top10, low_review_sellers_count,
  low_review_sellers_revenue, data_source (helium10/keepa/estimated)
- supplier_data: product_id FK, unit_cost_low, unit_cost_high, moq, supplier_count,
  alibaba_url
- scores: product_id FK, demand_score, competition_score, entry_score, margin_score,
  sourcing_score, risk_score, final_score, scored_at
- filter_settings: key, value, description (kullanıcı ayarları)"
```

#### 1.3 Amazon New Releases Scraper
```
Prompt: "Playwright kullanarak Amazon New Releases sayfasını tarayan bir scraper yaz.
- Headed mod (headless=False) kullan — lokal çalışacak
- Her sayfada: ürün adı, fiyat, ASIN, rating, review sayısı, kategori çek
- Anti-bot önlemleri: random delay (2-5 sn), user-agent rotasyonu
- Retry mantığı: 3 deneme, exponential backoff
- Sonuçları veritabanına kaydet
- Kategori listesi parametre olarak gelsin
- Rate limiting: dakikada max 10 sayfa"
```

#### 1.4 Temel API Endpoint'leri
```
Prompt: "FastAPI ile şu endpoint'leri oluştur:
- POST /api/scan/start — yeni tarama başlat (kategori seçimi)
- GET /api/scan/{id}/status — tarama durumu
- GET /api/products — ürün listesi (filtreleme, sıralama, pagination)
- GET /api/products/{asin} — tek ürün detayı
- GET /api/settings — filtre ayarları
- PUT /api/settings — filtre güncelle"
```

### Faz 1 Tamamlandığında
- Amazon'dan ürün verisi çekilebiliyor
- Veriler veritabanında saklanıyor
- API üzerinden ürünler listelenebiliyor
- Temel hata yakalama ve loglama çalışıyor

---

## Faz 2 — Filtreleme Motoru (Hafta 3)

### Hedef
Kullanıcı tarafından ayarlanabilen kurallarla ürünleri otomatik filtrelemek.

### Claude Code'a Verilecek Görevler

#### 2.1 Kural Tabanlı Filtre Motoru
```
Prompt: "Bir filtreleme motoru oluştur:
- Minimum fiyat filtresi (varsayılan: $15, kullanıcı ayarlayabilir)
- Maksimum fiyat filtresi (varsayılan: $70)
- Kategori hariç tutma listesi (food, chemical, hazmat — kullanıcı ayarlayabilir)
- Kategori tercih listesi (mechanical, simple, household)
- Minimum rating filtresi
- Minimum review sayısı filtresi
- Her kural açılıp kapatılabilir olmalı
- Filtre sonuçları veritabanında 'filtered' olarak işaretlensin
- İstatistik: kaç ürün filtrelendi, neden filtrelendi"
```

#### 2.2 AI Destekli Sınıflandırma (Opsiyonel Katman)
```
Prompt: "Claude API kullanarak ürün sınıflandırma ekle:
- Ürün başlığı ve kategorisine bakarak şunu belirle:
  - Ürün tipi: mechanical / electronic / chemical / food / textile / other
  - Karmaşıklık: simple / moderate / complex
  - Private label uygunluğu: high / medium / low
- Sonuçları veritabanına kaydet
- Batch işleme: bir seferde 10-20 ürün gönder (maliyet optimizasyonu)
- Claude API rate limit'e uy"
```

---

## Faz 3 — Pazar Analizi (Hafta 4-5)

### Hedef
Helium 10 ve Keepa'dan pazar verisi çekerek talep ve rekabet analizi yapmak.

### Claude Code'a Verilecek Görevler

#### 3.1 Helium 10 Browser Automation
```
Prompt: "Helium 10 Xray Chrome extension verilerini Playwright ile çek.
YAKLAŞIM: Helium 10'a giriş yap → Amazon ürün sayfasına git → 
Xray extension verilerini oku.

Çekilecek veriler:
- Search volume (aylık arama hacmi)
- Revenue estimate (tahmini gelir)
- Review count (top 10 ürün)
- BSR (Best Seller Rank)
- Price ortalaması

NOT: Helium 10 Chrome extension'ı Playwright'a yüklenebilir.
Chromium'a extension yüklemek için --load-extension flag'i kullan.
Headed mod zorunlu."
```

#### 3.2 Keepa API Entegrasyonu
```
Prompt: "Keepa API istemcisi oluştur:
- Product API: ASIN ile ürün verisi çek
  - Fiyat geçmişi (son 90 gün, 365 gün)
  - BSR geçmişi
  - Review sayısı geçmişi
  - Stok durumu
- Token yönetimi: dakikada 20 token limiti
- Trend hesaplama: fiyat ve BSR değişim yüzdesi
- Mevsimsellik tespiti: son 2-3 yılın verisine bak
- Cache: aynı ASIN için 24 saat içinde tekrar sorgu yapma
- Python keepa kütüphanesini kullan (pip install keepa)"
```

#### 3.3 Pazar Analiz Motoru
```
Prompt: "Market analysis engine oluştur:
- Top 10 ürünün ortalama review sayısı (rekabet seviyesi)
- Top 10 ürünün ortalama tahmini geliri
- Review-to-Revenue oranı
- Düşük reviewlu (0-40) satıcı sayısı ve gelirleri
- New Entrant Success Indicator hesapla:
  (düşük reviewlu satıcıların toplam geliri / tüm satıcıların toplam geliri)
- Trend etiketi: Growing / Stable / Declining / Seasonal
- Tüm sonuçları market_data tablosuna kaydet"
```

---

## Faz 4 — Tedarik ve Kârlılık (Hafta 6-7)

### Hedef
Alibaba'dan maliyet verisi çekmek ve kârlılık hesaplamak.

### Claude Code'a Verilecek Görevler

#### 4.1 Alibaba Tedarikçi Arama
```
Prompt: "Alibaba.com'da ürün araması yapan scraper oluştur:
- Ürün keyword'ü ile arama
- İlk 10-20 sonuçtan çek:
  - Birim fiyat aralığı (min-max)
  - MOQ (Minimum Order Quantity)
  - Tedarikçi adı ve puanı
  - Ürün URL'si
- NOT: Alibaba API varsa önce onu dene, yoksa scraping
- Rate limiting: sayfalar arası 3-5 sn bekle"
```

#### 4.2 Amazon FBA Ücret Hesaplayıcı
```
Prompt: "Amazon FBA ücret hesaplayıcı oluştur:
- Referral fee: kategoriye göre (genelde %15)
- FBA fulfillment fee: boyut ve ağırlığa göre
- Storage fee: aylık depo ücreti
- Tahmini kargo maliyeti (Çin → Amazon FBA)
- Landed cost hesaplama:
  landed_cost = unit_cost + shipping_per_unit + customs_duty
- Net margin hesaplama:
  net_margin = selling_price - landed_cost - amazon_fees
- ROI hesaplama:
  roi = net_profit / landed_cost * 100"
```

---

## Faz 5 — Puanlama Sistemi (Hafta 8)

### Hedef
Tüm verileri birleştirip 6 boyutlu puanlama sistemi oluşturmak.

### Claude Code'a Verilecek Görevler

#### 5.1 Puanlama Motoru
```
Prompt: "6 boyutlu puanlama sistemi oluştur (her biri 1-10 arası):

1. DEMAND SCORE:
   - Search volume > 5000: +3
   - Trend: Growing +3, Stable +2, Declining -2
   - Seasonality: Non-seasonal +2, Seasonal -1
   
2. COMPETITION SCORE (düşük rekabet = yüksek skor):
   - Avg reviews top 10 < 100: +3
   - Avg reviews top 10 < 300: +2
   - Avg reviews top 10 > 1000: -2
   
3. ENTRY SCORE (new entrant success):
   - New Entrant Success > 15%: +3
   - Low review sellers > 3: +2
   - Low review revenue share > 10%: +2
   
4. MARGIN SCORE:
   - Net margin > 40%: +3
   - Net margin > 25%: +2
   - Net margin < 15%: -2
   - ROI > 100%: +2
   
5. SOURCING SCORE:
   - Supplier count > 10: +2
   - MOQ < 500: +2
   - Unit cost < $5: +2
   
6. RISK SCORE (düşük risk = yüksek skor):
   - Patent/marka riski (AI değerlendirmesi)
   - Mevsimsellik riski
   - Fiyat savaşı riski (marj daralması trendi)
   
FINAL SCORE = weighted average:
  (Demand×0.20 + Competition×0.15 + Entry×0.20 + Margin×0.25 + Sourcing×0.10 + Risk×0.10)

Her ürün için 'notes' alanına Claude AI ile kısa analiz özeti yaz."
```

---

## Faz 6 — Dashboard (Hafta 9-10)

### Hedef
Tüm sistemi kontrol edebileceğin web arayüzü.

### Claude Code'a Verilecek Görevler

#### 6.1 React Dashboard
```
Prompt: "React + Vite ile basit ama fonksiyonel bir dashboard oluştur:

SAYFALAR:
1. Dashboard (Ana Sayfa):
   - Son tarama özeti
   - En iyi 10 fırsat (final score sıralaması)
   - Hızlı istatistikler (toplam ürün, filtrelenen, analiz edilen)

2. Scanner (Tarama):
   - Kategori seçimi
   - Filtre ayarları (fiyat aralığı, hariç kategoriler, vb.)
   - "Taramayı Başlat" butonu
   - Canlı ilerleme göstergesi

3. Products (Ürün Listesi):
   - Sıralanabilir tablo (skor, fiyat, trend, marj)
   - Filtre panel (skor aralığı, trend, kategori)
   - CSV/JSON export butonu

4. Product Detail (Ürün Detay):
   - 6 boyutlu skor kartı (radar/spider chart)
   - Fiyat ve BSR trend grafiği
   - Rekabet analizi özeti
   - Tedarikçi bilgileri
   - AI analiz notu

5. Settings (Ayarlar):
   - Filtre kuralları yönetimi
   - API anahtarları
   - Puanlama ağırlıkları

Kullan: Tailwind CSS, Recharts (grafikler), React Query (API bağlantısı)"
```

---

## Faz 7 — Test ve İyileştirme (Hafta 11-12)

### Görevler
- Tüm scraper'ları gerçek verilerle test et
- Hata senaryolarını ele al (CAPTCHA, timeout, veri eksikliği)
- Puanlama kalibrasyon: bilinen iyi/kötü ürünlerle test et
- Performans optimizasyonu: paralel scraping, cache
- Dokümantasyon yazımı

---

## Teknik Notlar

### Helium 10 Chrome Extension Playwright'a Yükleme
```python
# Helium 10 Chrome extension'ını Playwright'a yüklemek:
context = browser.new_context(
    # Chrome extension'ın lokal yolunu belirt
    # Extension ID: Helium 10 Chrome Web Store ID
)
# NOT: Playwright Chromium'da extension yükleme 
# persistent context gerektirir:
context = playwright.chromium.launch_persistent_context(
    user_data_dir="./browser-data",
    headless=False,
    args=[
        f"--load-extension={extension_path}",
        f"--disable-extensions-except={extension_path}"
    ]
)
```

### Keepa API Python Kullanımı
```python
import keepa
api = keepa.Keepa('YOUR_API_KEY')

# Tek ürün sorgusu
products = api.query('B0XXXXXX', domain='US')
product = products[0]

# Fiyat geçmişi
price_history = product['data']['NEW']
bsr_history = product['data']['SALES']
```

### Claude API Entegrasyonu
```python
import anthropic

client = anthropic.Anthropic(api_key="YOUR_KEY")

# Ürün sınıflandırma
response = client.messages.create(
    model="claude-sonnet-4-20250514",
    max_tokens=500,
    messages=[{
        "role": "user",
        "content": f"Bu Amazon ürününü sınıflandır: {product_title}..."
    }]
)
```

### Tahmini Aylık Maliyet
| Kalem | Maliyet |
|-------|---------|
| Helium 10 Platinum | $99 (mevcut) |
| Keepa API (20 token/dk) | ~$54 |
| Claude API | ~$10-30 |
| Proxy (opsiyonel) | ~$0-50 |
| **TOPLAM EK MALİYET** | **~$64-134/ay** |

---

## Önemli Uyarılar

1. **Amazon ToS:** Scraping Amazon'un kullanım şartlarını ihlal edebilir. 
   Kişisel araştırma amaçlı ve düşük hızda kullan.

2. **Helium 10 ToS:** Browser automation Helium 10'un şartlarını ihlal edebilir.
   Dikkatli ve düşük hızda kullan. Alternatif: verileri manuel export et.

3. **Rate Limiting:** Tüm scraper'larda agresif rate limiting uygula.
   Amazon: max 10 sayfa/dk, Helium 10: max 5 sorgu/dk.

4. **Veri Doğruluğu:** Scraping verileri kırılgan olabilir.
   CSS selector'lar değişebilir — her scraper'da validation katmanı olsun.

5. **İnsan Doğrulaması:** Sistem karar vermiyor, öneriyor.
   Final kararı her zaman sen vermelisin.
