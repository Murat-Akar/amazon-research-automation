# Faz 1 — Tamamlanan İşler ve Dosya Yapısı

## Projeye Genel Bakış
AI destekli Amazon ürün araştırma sistemi. Private label fırsatları bulmak için
Amazon New Releases sayfalarını tarar, verileri veritabanına kaydeder ve analiz eder.

**Teknik Yığın:** Python 3.12 + FastAPI + SQLAlchemy + SQLite + Playwright

---

## Oluşturulan Klasör Yapısı

```
amazon-research/
├── .env                          # API key ve ayarlar (git'e gitmez)
├── .env.example                  # .env şablonu
├── .gitignore
├── pyproject.toml                # Python bağımlılıkları
│
├── backend/
│   ├── __init__.py
│   ├── main.py                   # FastAPI uygulama giriş noktası
│   ├── config.py                 # Tüm ayarlar .env'den okunur
│   ├── database.py               # SQLAlchemy engine + session + create_tables()
│   │
│   ├── models/
│   │   ├── __init__.py
│   │   ├── product.py            # Product + Scan tabloları
│   │   ├── market_data.py        # MarketData tablosu (Faz 3 için hazır)
│   │   ├── supplier.py           # SupplierData tablosu (Faz 4 için hazır)
│   │   ├── score.py              # Score + FilterSettings tabloları
│   │   └── category.py           # Category tablosu (crawl queue)
│   │
│   ├── scrapers/
│   │   ├── __init__.py
│   │   ├── base.py               # BaseScraper: retry, rate limit, random delay
│   │   ├── amazon_scraper.py     # Amazon New Releases scraper (Playwright)
│   │   └── scan_service.py       # Scraper + DB entegrasyonu
│   │
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes_scan.py        # POST /api/scan/start, GET /api/scan/{id}/status
│   │   ├── routes_products.py    # GET /api/products/, GET /api/products/{asin}
│   │   ├── routes_settings.py    # GET/PUT /api/settings/
│   │   └── routes_categories.py  # GET /api/categories/, GET /api/categories/next
│   │
│   └── utils/
│       ├── __init__.py
│       └── logger.py             # Merkezi loglama (konsol + dosya, UTF-8)
│
├── scripts/
│   ├── seed_categories.py        # 43 kategoriyi DB'ye yazar
│   ├── test_scraper.py           # Scraper'ı DB'ye yazmadan test eder
│   └── run_full_scan.py          # Tam entegrasyon: tara + DB'ye kaydet
│
└── data/
    ├── database.sqlite           # SQLite veritabanı
    └── logs/
        └── app.log               # Uygulama logları
```

---

## Dosya Detayları

### `backend/config.py`
- Pydantic Settings kullanır — tüm değerler `.env` dosyasından okunur
- Hiçbir değer koda gömülü değil
- Tek global `settings` instance'ı — her yerden `from backend.config import settings` ile erişilir
- İçerdiği ayarlar: API key'ler, DB URL, scraper delay/retry/rate limit, filtre varsayılanları, Helium10 bilgileri

### `backend/database.py`
- SQLAlchemy engine oluşturur (SQLite, `check_same_thread=False`)
- `SessionLocal` factory — her request için ayrı session
- `Base` sınıfı — tüm modeller buradan türetilir
- `create_tables()` — uygulama başlarken tüm tabloları oluşturur
- `get_db()` — FastAPI dependency injection için session sağlar

### `backend/models/product.py`
İki tablo içerir:

**`products` tablosu:**
- `asin` (unique, indexed) — Amazon'un ürün kimliği
- `title`, `price`, `category`, `rating`, `review_count`, `bsr`
- `image_url`, `amazon_url`
- `product_type`, `complexity`, `pl_suitability` — Faz 2'de AI sınıflandırma ile doldurulacak
- `status`: new → filtered → analyzed → scored (veya rejected)
- `source`: new_releases veya search
- `rejection_reason` — neden elendi
- `scan_id` — hangi taramada bulundu
- `discovered_at`, `updated_at`

**`scans` tablosu:**
- Her tarama oturumunun kaydı
- `category`, `status` (running/completed/failed)
- `started_at`, `completed_at`
- `products_found`, `products_filtered`, `products_rejected`
- `error_message`

### `backend/models/market_data.py`
Faz 3 (Keepa + Helium10) için hazır tablo:
- `main_keyword`, `search_volume`
- `trend_direction` (growing/stable/declining/seasonal), `trend_percentage`
- `avg_review_top10`, `avg_revenue_top10`, `review_to_revenue_ratio`
- `low_review_sellers_count`, `low_review_sellers_revenue`
- `new_entrant_success_rate` — yeni girişimcilerin başarı oranı
- `data_source` (helium10/keepa/estimated)

### `backend/models/supplier.py`
Faz 4 (Alibaba) için hazır tablo:
- `unit_cost_low`, `unit_cost_high` — birim maliyet aralığı
- `moq` — minimum sipariş adedi
- `supplier_count`, `alibaba_url`

### `backend/models/score.py`
İki tablo içerir:

**`scores` tablosu** — Faz 5 için hazır:
- 6 boyutlu skor: `demand_score`, `competition_score`, `entry_score`, `margin_score`, `sourcing_score`, `risk_score`
- `final_score` — ağırlıklı ortalama
- `ai_notes` — Claude API analiz özeti

**`filter_settings` tablosu:**
- key/value çiftleri olarak kullanıcı ayarları
- Varsayılan değerler: min_price=15, max_price=70, excluded_categories=food,chemical,hazmat,grocery vb.

### `backend/models/category.py`
Crawl queue sistemi için tablo:
- `slug` (unique) — örn. "tools", "home-kitchen-storage"
- `display_name`, `url` — Amazon New Releases URL'si
- `parent_id` — üst kategori referansı (hiyerarşi)
- `priority` (1-5) — 1 en yüksek
- `is_active` — false yapılırsa hiç taranmaz
- `cooldown_days` — kaç günde bir tekrar taransın (varsayılan 7)
- `last_scanned_at` — son tarama zamanı
- `total_products_found`, `scan_count` — istatistik
- `is_due()` metodu — cooldown süresi dolmuş mu kontrol eder

**43 kategori seed edildi:**
- 13 üst kategori (Tools, Home & Kitchen, Sports, Garden, Office, Pet, Automotive, Baby, Toys, Health, Arts, Musical, Electronics)
- 30 alt kategori (Tools altında 8, Home & Kitchen altında 6, vb.)
- Priority 1: Tools, Home & Kitchen, Garden Tools, Sports Exercise, Office Desk
- Cooldown: çoğu 7 gün, niş kategoriler 14 gün

### `backend/scrapers/base.py`
Tüm scraper'ların türeyeceği abstract base class:
- `random_delay()` — 2-5 saniye arası rastgele bekleme (bot tespitini zorlaştırır)
- `rate_limit_check()` — dakikada max 10 sayfa sınırı (aşılırsa dakika tamamlanana kadar bekler)
- `get_random_user_agent()` — 4 farklı User-Agent arasında rotasyon
- `scrape()` — abstract method, alt sınıflar implement eder

### `backend/scrapers/amazon_scraper.py`
Amazon New Releases scraper — Playwright headed mod (tarayıcı görünür):

**`scrape(category, max_pages)`** — test için, slug ile çalışır  
**`scrape_url(url, category_slug, max_pages)`** — production için, URL doğrudan DB'den gelir

Teknik detaylar:
- Headed Chromium (`headless=False`) — lokal kullanım için
- `--disable-blink-features=AutomationControlled` — Playwright tespitini zorlaştırır
- `navigator.webdriver` property'si gizlenir
- `i18n-prefs=USD` cookie'si — Amazon'u USD göstermeye zorlar (IP bazlı CAD/diğer para birimi sorununu önler)
- Viewport: 1366x768, locale: en-US, timezone: America/New_York
- Sayfa scroll: lazy-load ürünler için yavaş scroll
- Bot tespiti: title/URL'de "robot check", "captcha" kontrolü
- ASIN çıkarma: `data-asin` attribute veya `/dp/XXXXXXXXXX` URL pattern
- Fiyat çıkarma: birden fazla CSS selector dener, regex ile float'a çevirir
- Rating: `aria-label="X out of 5 stars"` pattern
- Review count: `aria-label="X,XXX ratings"` pattern
- Retry: her sayfa için 3 deneme, exponential backoff (5s, 10s, 15s)

**`CATEGORY_URLS` sözlüğü** — test scripti için 9 kategori tanımlı (production'da DB'den URL gelir)

### `backend/scrapers/scan_service.py`
Scraper ile veritabanı arasındaki köprü:

**`get_next_category(db)`:**
- Aktif kategorileri sorgular
- `last_scanned_at IS NULL` olanlar önce (hiç taranmamış)
- Sonra priority'ye göre (1 en yüksek)
- `is_due()` kontrolü — cooldown geçmemiş kategoriler atlanır
- Döner: taranacak `Category` nesnesi

**`run_scan(scan_id, category_slug, max_pages)`:**
- Kategori URL'ini DB'den alır
- `scrape_url()` çağırır
- Her ürün için ASIN duplicate kontrolü yapar
- Yeni ürünleri `status=NEW` ile kaydeder
- `Scan.status = completed`, `completed_at`, `products_found` günceller
- `Category.last_scanned_at`, `total_products_found`, `scan_count` günceller
- Hata durumunda `Scan.status = failed`, `error_message` kaydeder

### `backend/api/routes_scan.py`
- `POST /api/scan/start` — yeni tarama başlatır, arka planda çalışır, anında scan ID döner
- `GET /api/scan/{id}/status` — tarama durumu
- `GET /api/scan/` — son 50 tarama listesi

### `backend/api/routes_products.py`
- `GET /api/products/` — ürün listesi
  - Filtreler: status, min_price, max_price, category
  - Sıralama: herhangi bir alan, asc/desc
  - Sayfalama: page + page_size
- `GET /api/products/{asin}` — tek ürün detayı
- `GET /api/products/stats/summary` — pipeline istatistikleri (status başına ürün sayısı)

### `backend/api/routes_settings.py`
- `GET /api/settings/` — tüm filtre ayarları (ilk çağrıda varsayılanları seed eder)
- `GET /api/settings/{key}` — tek ayar
- `PUT /api/settings/{key}` — ayar güncelle
- `POST /api/settings/reset` — tüm ayarları varsayılana döndür

**Varsayılan ayarlar:**
- `filter_min_price` = 15.0
- `filter_max_price` = 70.0
- `filter_min_rating` = 3.5
- `filter_min_reviews` = 0
- `excluded_categories` = food,chemical,hazmat,grocery
- `preferred_categories` = mechanical,hardware,household,tools
- `filter_price_enabled` = true
- `filter_category_enabled` = true
- `filter_rating_enabled` = false

### `backend/api/routes_categories.py`
- `GET /api/categories/` — tüm kategoriler (priority sıralı)
- `GET /api/categories/next` — sıradaki taranacak kategori (cooldown kontrolü dahil)
- `PATCH /api/categories/{slug}` — priority / is_active / cooldown_days güncelle

### `backend/utils/logger.py`
- `setup_logger(name)` ile isimli logger oluşturur
- Hem konsola hem `data/logs/app.log` dosyasına yazar
- Format: `2026-04-02 21:14:15 | INFO | module.name | mesaj`
- Windows UTF-8 sorunu çözülmüş (Türkçe karakterler konsola yazılabiliyor)

### `backend/main.py`
- FastAPI app tanımı
- CORS middleware (React frontend için: localhost:5173, localhost:3000)
- `lifespan` — başlangıçta `create_tables()` çağırır
- 4 router mount edilmiş: scan, products, settings, categories
- `GET /health` — uygulama sağlık kontrolü (Keepa/Anthropic API key konfigüre edilmiş mi bilgisi dahil)

---

## Script'ler

### `scripts/seed_categories.py`
- 43 kategoriyi veritabanına yazar (idempotent — zaten varsa atlar)
- Hiyerarşiyi doğru kurar: önce üst kategoriler, sonra alt kategoriler (parent_id)
- Çalıştırma: `python scripts/seed_categories.py`

### `scripts/test_scraper.py`
- Scraper'ı test eder, DB'ye yazmaz
- Varsayılan: tools kategorisi, 1 sayfa
- Çalıştırma: `python scripts/test_scraper.py`

### `scripts/run_full_scan.py`
- Tam entegrasyon: tara + DB'ye kaydet
- `python scripts/run_full_scan.py` → otomatik sonraki kategori
- `python scripts/run_full_scan.py tools` → belirli kategori
- `python scripts/run_full_scan.py tools --pages 3` → sayfa sayısı
- SQL logları susturulmuş, temiz çıktı verir

---

## Önemli Tasarım Kararları

**Neden URL DB'de?**
Scraper başlangıçta hardcoded CATEGORY_URLS dict kullanıyordu. Kategori yönetimi DB'ye taşınınca URL da DB'de saklanmaya başlandı. Böylece kullanıcı yeni kategori ekleyebilir, var olanı deaktive edebilir — kod değişikliği gerekmez.

**Neden cooldown 7 gün, "hiç bakma" değil?**
Amazon New Releases içeriği haftalık döner. Aynı kategoriye 7 günde bir bakmak yeni ürünleri yakalar ama gereksiz tekrarı önler.

**Neden ASIN bazlı deduplication?**
Aynı ürün farklı kategorilerde veya farklı taramalarda tekrar çıkabilir. ASIN unique constraint ile aynı ürün iki kez kaydedilmez — "atlandı" sayısı olarak loglanır.

**Neden headed mod (headless=False)?**
Amazon headless tarayıcıları agresif şekilde tespit eder. Lokal çalışmada görünür tarayıcı daha az engellenir.

**Neden `utcnow()` yerine `datetime.now(UTC)`?**
Python 3.12 `datetime.utcnow()` deprecated saydı. Tüm zaman damgaları `datetime.now(UTC)` ile üretiliyor.

---

## Faz 2'de Neler Yapılacak (Filtreleme Motoru)

Mevcut ürünler `status=NEW` olarak DB'de bekliyor. Faz 2'de:
- `filter_engine.py` yazılacak
- `filter_settings` tablosundaki kurallara göre ürünler taranacak
- Geçenler `status=FILTERED`, elenenler `status=REJECTED + rejection_reason`
- İsteğe bağlı: Claude API ile AI sınıflandırma (product_type, complexity, pl_suitability)
- Filtre sonuçları API üzerinden izlenebilir olacak

---

## Test Sonuçları

- `tools` kategorisi: 47 ürün tarandı, 47'si DB'ye kaydedildi ✓
- `home-kitchen` kategorisi: 49 ürün tarandı, tamamı daha önce tarandığı için atlandı (ASIN dedup çalışıyor) ✓
- USD fiyat cookie fix çalışıyor ✓
- Category `last_scanned_at` güncelleniyor ✓
- `get_next_category()` priority + cooldown'a göre doğru sıralıyor ✓
