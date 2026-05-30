# CLAUDE.md — Claude Code Proje Bağlam Dosyası

## Bu Proje Nedir?
AI destekli Amazon ürün araştırma sistemi. Amazon'da private label fırsatları bulmak için
manuel iş akışını otomatikleştiren bir araç.

## Geliştirici Profili
- Başlangıç/orta seviye programcı
- Güçlü iş sezgisi (Amazon FBA uzmanı)
- Production-level kod kalitesi istiyor ama anlaşılır olmalı
- Türkçe iletişim, kod ve değişken isimleri İngilizce

## Teknik Yığın
- **Backend:** Python 3.11+, FastAPI, SQLAlchemy, Pydantic
- **Frontend:** React (Vite), Tailwind CSS, Recharts
- **Scraping:** Playwright (headed mod, lokal çalışma)
- **API'ler:** Keepa API, Claude API (anthropic SDK)
- **Veritabanı:** SQLite (başlangıç)
- **Çalışma Ortamı:** Lokal bilgisayar

## Kod Yazım Kuralları
- Her fonksiyon docstring ile belgelenmeli
- Type hint kullanılmalı
- Error handling her yerde olmalı (try/except)
- Logging her önemli adımda olmalı
- Konfigürasyon .env dosyasından gelsin
- Scraper'lar base class'tan türetilsin (DRY)

## Önemli Bağlam
- Helium 10 Platinum planı var ($99/ay) — Xray, Black Box, Cerebro, Magnet erişimi var
- Helium 10 API YOK (sadece Enterprise planında) — browser automation gerekli
- Keepa API kullanılacak (~$54/ay) — fiyat/BSR geçmişi için
- Sistem karar vermiyor, puan veriyor — final karar insanda
- Rate limiting kritik — Amazon ve Helium 10'da agresif limit uygula

## Dosya Yapısı
- backend/ — FastAPI uygulaması
- backend/scrapers/ — Veri toplama modülleri
- backend/engines/ — İş mantığı (filtreleme, analiz, puanlama)
- backend/models/ — SQLAlchemy modelleri
- backend/api/ — REST API endpoint'leri
- frontend/ — React dashboard
- scripts/ — Bağımsız çalışan yardımcı scriptler
- data/ — SQLite DB, exportlar, loglar

---

## İş Karar Kuralları (Özet)

> Detaylı açıklama ve örnekler için: BUSINESS_RULES.md

### Filtreleme
- **Hard filter (kesin eleme):** Food, Chemical, Hazmat, Grocery → analiz etme, token harcama
- **Soft filter (skora yansır):** Fiyat $25–$50 ideal, $15 altı düşük skor, $70 üstü düşük skor

### En Kritik Metrik: New Entrant Viability
Kullanıcının asıl sorusu: **"Düşük reviewlu satıcılar (0–75 review) bu pazarda para kazanıyor mu?"**
- Average review tek başına anlamsız — yeni girenlerin MEDYAN gelirini kullan
- Düşük reviewlu satıcıların medyan geliri < $1,000 ise pazar kötü
- Total revenue < $200k/ay ise pazar küçük

### Rekabet Eşikleri (göreceli, skor hesaplamada kullan)
- Average reviews < 100 → düşük rekabet
- Average reviews 100–500 → girilebilir
- Average reviews > 1500 → çok yüksek rekabet

### Kârlılık Hedefi
- Kullanıcı Freight Cost = $0, Unit Manufacturing Cost = DDP (hepsi dahil) olarak girer
- **Hedef ROI: %120–%135** (Helium 10 Profitability Calculator mantığı)
- Formül: `ROI = (Net Profit / DDP) × 100`
- ROI < %100 ise eleme, %120+ ise güçlü fırsat
