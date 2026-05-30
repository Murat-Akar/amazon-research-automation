"""
Helium 10 Xray scraper.

Playwright ile gerçek Chrome'u başlatır, Helium 10 extension'ı yükler,
Amazon arama sayfasında Xray'i çalıştırır ve pazar verilerini çeker.

Çekilen veriler:
- Search volume (aylık arama hacmi)
- Top 10 ürünün revenue, review, fiyat verileri
- Düşük reviewlu satıcı analizi (0-75 review)
- New Entrant Viability metriği

ÖNEMLI: Bu scraper Playwright Chromium değil, sistemdeki gerçek Chrome ile
çalışır. Chrome extension'ları Playwright Chromium'unda desteklenmez.
"""

import time
import re
import statistics
from dataclasses import dataclass, field
from typing import Optional
from playwright.sync_api import sync_playwright, Page, BrowserContext, TimeoutError as PlaywrightTimeout

from backend.scrapers.base import BaseScraper
from backend.config import settings
from backend.utils.logger import setup_logger

logger = setup_logger(__name__)

CHROME_EXECUTABLE = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
LOW_REVIEW_THRESHOLD = 75  # BUSINESS_RULES: 0-75 review arası = yeni giriş


@dataclass
class XrayProduct:
    """Helium 10 Xray'den alınan tek ürün verisi."""
    asin: str = ""
    title: str = ""
    brand: str = ""
    price: Optional[float] = None
    monthly_revenue: Optional[float] = None
    monthly_sales: Optional[int] = None
    review_count: Optional[int] = None
    rating: Optional[float] = None
    bsr: Optional[int] = None


@dataclass
class MarketAnalysis:
    """Bir keyword için pazar analizi sonucu."""
    keyword: str
    total_products_analyzed: int = 0

    # Talep
    search_volume: Optional[int] = None
    total_revenue: Optional[float] = None

    # Rekabet (top 10)
    avg_reviews_top10: Optional[float] = None
    avg_price_top10: Optional[float] = None
    avg_revenue_top10: Optional[float] = None

    # New Entrant Viability — BUSINESS_RULES 3.2
    low_review_seller_count: int = 0                    # 0-75 review arası satıcı sayısı
    low_review_median_revenue: Optional[float] = None   # Medyan gelir (ortalama değil!)
    low_review_total_revenue: Optional[float] = None    # Toplam gelir
    low_review_revenue_share: Optional[float] = None    # Toplam gelirdeki yüzdesi

    # Ham veri
    products: list[XrayProduct] = field(default_factory=list)

    def is_viable_for_new_entrant(self) -> bool:
        """
        BUSINESS_RULES 3.2: Yeni girişimci için pazar uygun mu?
        Medyan gelir $1,000+ ve en az 3 düşük reviewlu satıcı olmalı.
        """
        if self.low_review_seller_count < 3:
            return False
        if self.low_review_median_revenue is None:
            return False
        return self.low_review_median_revenue >= 1000


class Helium10Scraper(BaseScraper):
    """
    Helium 10 Xray browser automation scraper.
    Gerçek Chrome + Helium 10 extension kullanır.
    """

    def __init__(self):
        super().__init__(name="helium10")
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None
        self._logged_in: bool = False

    # ── Public API ────────────────────────────────────────────────────────

    def scrape(self, keyword: str) -> MarketAnalysis:
        """
        Verilen keyword için Helium 10 Xray analizi yapar.

        Args:
            keyword: Amazon'da aranacak ürün keyword'ü (örn. "portable bidet")

        Returns:
            MarketAnalysis — pazar verileri
        """
        logger.info(f"Helium 10 Xray analizi başlıyor: '{keyword}'")

        with sync_playwright() as pw:
            self._launch_browser(pw)
            try:
                if not self._logged_in:
                    self._login()

                analysis = self._run_xray(keyword)
                return analysis
            finally:
                self._close_browser()

    def scrape_multiple(self, keywords: list[str]) -> dict[str, MarketAnalysis]:
        """
        Birden fazla keyword için Xray analizi yapar.
        Tek tarayıcı oturumunda çalışır — her keyword için yeniden login gerekmez.
        """
        results = {}

        with sync_playwright() as pw:
            self._launch_browser(pw)
            try:
                if not self._logged_in:
                    self._login()

                for i, keyword in enumerate(keywords):
                    logger.info(f"Keyword {i+1}/{len(keywords)}: '{keyword}'")
                    try:
                        results[keyword] = self._run_xray(keyword)
                    except Exception as e:
                        logger.error(f"Keyword '{keyword}' analiz hatası: {e}")
                        results[keyword] = MarketAnalysis(keyword=keyword)

                    if i < len(keywords) - 1:
                        self.random_delay()
            finally:
                self._close_browser()

        return results

    # ── Browser yönetimi ─────────────────────────────────────────────────

    def _launch_browser(self, pw) -> None:
        """
        Gerçek Chrome'u Helium 10 extension ile başlatır.
        Persistent context kullanır — extension'lar için zorunlu.
        """
        extension_path = settings.helium10_extension_path
        if not extension_path:
            raise ValueError("HELIUM10_EXTENSION_PATH .env'de tanımlı değil.")

        # Gerçek Chrome profilini kullan — Helium 10 zaten yüklü ve giriş yapılmış
        # ÖNEMLI: Bu script çalışırken Chrome kapalı olmalı
        import os
        user_data_dir = r"C:\Users\Murat\AppData\Local\Google\Chrome\User Data"

        self._context = pw.chromium.launch_persistent_context(
            user_data_dir=user_data_dir,
            executable_path=CHROME_EXECUTABLE,
            headless=False,
            args=[
                f"--load-extension={extension_path}",
                "--enable-extensions",
                "--no-sandbox",
                "--disable-blink-features=AutomationControlled",
            ],
            ignore_default_args=["--disable-extensions"],
            viewport={"width": 1366, "height": 768},
            locale="en-US",
            timezone_id="America/New_York",
        )

        # USD cookie
        self._context.add_cookies([{
            "name": "i18n-prefs",
            "value": "USD",
            "domain": ".amazon.com",
            "path": "/",
        }])

        self._page = self._context.new_page()
        self._page.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        logger.info("Chrome + Helium 10 extension başlatıldı.")

    def _close_browser(self) -> None:
        """Tarayıcıyı kapatır."""
        try:
            if self._context:
                self._context.close()
                logger.info("Tarayıcı kapatıldı.")
        except Exception as e:
            logger.warning(f"Tarayıcı kapatılırken hata: {e}")

    # ── Login ─────────────────────────────────────────────────────────────

    def _login(self) -> None:
        """
        Helium 10'a giriş yapar.
        Extension popup'ı üzerinden değil, doğrudan web sitesi üzerinden login olur.
        """
        logger.info("Helium 10'a giriş yapılıyor...")

        try:
            self._page.goto("https://members.helium10.com/", wait_until="domcontentloaded", timeout=30_000)
            time.sleep(2)

            # Zaten giriş yapılmış mı kontrol et
            if "dashboard" in self._page.url or "members.helium10.com" in self._page.url:
                if self._page.query_selector("[data-testid='user-menu'], .user-avatar, nav.main-nav"):
                    logger.info("Helium 10'a zaten giriş yapılmış.")
                    self._logged_in = True
                    return

            # Login sayfasına git
            self._page.goto("https://members.helium10.com/login", wait_until="domcontentloaded", timeout=30_000)
            time.sleep(2)

            # Email
            email_input = self._page.wait_for_selector("input[type='email'], input[name='email'], #email", timeout=10_000)
            email_input.fill(settings.helium10_email)
            time.sleep(0.5)

            # Password
            password_input = self._page.wait_for_selector("input[type='password'], input[name='password'], #password", timeout=10_000)
            password_input.fill(settings.helium10_password)
            time.sleep(0.5)

            # Submit
            submit_btn = self._page.query_selector("button[type='submit'], button.login-btn, input[type='submit']")
            if submit_btn:
                submit_btn.click()
            else:
                password_input.press("Enter")

            # Login tamamlanana kadar bekle
            self._page.wait_for_url("**/dashboard**", timeout=20_000)
            self._logged_in = True
            logger.info("Helium 10 girişi başarılı.")
            time.sleep(2)

        except PlaywrightTimeout:
            logger.error("Helium 10 login timeout — manuel giriş gerekebilir.")
            # Manuel giriş için bekle
            logger.info("30 saniye bekleniyor — tarayıcıdan manuel giriş yapın...")
            time.sleep(30)
            self._logged_in = True
        except Exception as e:
            logger.error(f"Login hatası: {e}")
            raise

    # ── Xray çalıştırma ───────────────────────────────────────────────────

    def _run_xray(self, keyword: str) -> MarketAnalysis:
        """
        Amazon'da keyword araması yapar, Helium 10 Xray'i çalıştırır,
        verileri çeker.
        """
        analysis = MarketAnalysis(keyword=keyword)

        # Amazon'da ara
        search_url = f"https://www.amazon.com/s?k={keyword.replace(' ', '+')}"
        logger.info(f"Amazon'da aranıyor: {search_url}")
        self._page.goto(search_url, wait_until="domcontentloaded", timeout=30_000)
        time.sleep(3)

        # Xray butonunu bul ve tıkla
        if not self._click_xray_button():
            logger.warning(f"Xray butonu bulunamadı: '{keyword}'")
            return analysis

        # Xray verilerinin yüklenmesini bekle
        logger.info("Xray verileri yükleniyor...")
        if not self._wait_for_xray_data():
            logger.warning("Xray verileri yüklenemedi.")
            return analysis

        # Search volume al
        analysis.search_volume = self._extract_search_volume()

        # Ürün satırlarını parse et
        analysis.products = self._extract_xray_products()
        analysis.total_products_analyzed = len(analysis.products)

        if analysis.products:
            self._calculate_market_metrics(analysis)

        logger.info(
            f"Xray tamamlandı: '{keyword}' | "
            f"{analysis.total_products_analyzed} ürün | "
            f"search_volume={analysis.search_volume} | "
            f"total_revenue=${analysis.total_revenue:,.0f}" if analysis.total_revenue else
            f"Xray tamamlandı: '{keyword}' | {analysis.total_products_analyzed} ürün"
        )

        return analysis

    def _click_xray_button(self) -> bool:
        """Helium 10 Xray toolbar butonunu bulup tıklar."""
        # Xray butonu için olası seçiciler
        xray_selectors = [
            "button[data-testid='xray-button']",
            "button.h10-xray-btn",
            "[class*='xray'][class*='btn']",
            "button:has-text('X-ray')",
            "button:has-text('Xray')",
        ]

        for selector in xray_selectors:
            try:
                btn = self._page.wait_for_selector(selector, timeout=5_000)
                if btn:
                    btn.click()
                    logger.debug(f"Xray butonu tıklandı: {selector}")
                    time.sleep(2)
                    return True
            except PlaywrightTimeout:
                continue
            except Exception:
                continue

        # Toolbar'da Helium 10 icon'una tıkla
        try:
            h10_icon = self._page.wait_for_selector(
                "[id*='helium'], [class*='helium10'], #h10-extension-icon",
                timeout=5_000
            )
            if h10_icon:
                h10_icon.click()
                time.sleep(1)
                # Sonra Xray'i ara
                xray_btn = self._page.wait_for_selector(
                    "button:has-text('X-ray'), button:has-text('Xray')",
                    timeout=5_000
                )
                if xray_btn:
                    xray_btn.click()
                    time.sleep(2)
                    return True
        except Exception:
            pass

        return False

    def _wait_for_xray_data(self) -> bool:
        """Xray tablosunun yüklenmesini bekler."""
        # Xray modal/panel içinde ürün satırlarını bekle
        selectors = [
            "table.xray-table tbody tr",
            "[class*='xray-product-row']",
            "[data-testid='xray-product']",
            "div.h10-xray-product",
        ]

        for selector in selectors:
            try:
                self._page.wait_for_selector(selector, timeout=20_000)
                return True
            except PlaywrightTimeout:
                continue

        return False

    def _extract_search_volume(self) -> Optional[int]:
        """Xray panelinden search volume değerini çeker."""
        selectors = [
            "[data-testid='search-volume']",
            "[class*='search-volume']",
            "span.search-volume-value",
        ]

        for selector in selectors:
            try:
                el = self._page.query_selector(selector)
                if el:
                    text = el.inner_text().strip()
                    # "12,345" veya "12K" formatını parse et
                    return self._parse_number(text)
            except Exception:
                continue

        return None

    def _extract_xray_products(self) -> list[XrayProduct]:
        """Xray tablosundaki tüm ürün satırlarını parse eder."""
        products = []

        # Tablo satırları için seçiciler
        row_selectors = [
            "table.xray-table tbody tr",
            "[class*='xray-product-row']",
            "[data-testid='xray-product']",
        ]

        rows = []
        for selector in row_selectors:
            rows = self._page.query_selector_all(selector)
            if rows:
                break

        logger.debug(f"{len(rows)} Xray ürün satırı bulundu.")

        for row in rows[:10]:  # Top 10 yeterli
            try:
                product = self._parse_xray_row(row)
                if product and product.asin:
                    products.append(product)
            except Exception as e:
                logger.debug(f"Xray satır parse hatası: {e}")
                continue

        return products

    def _parse_xray_row(self, row) -> Optional[XrayProduct]:
        """Tek bir Xray satırından ürün verisi çeker."""
        product = XrayProduct()

        # ASIN
        asin_el = row.query_selector("[data-asin], a[href*='/dp/']")
        if asin_el:
            asin = asin_el.get_attribute("data-asin")
            if not asin:
                href = asin_el.get_attribute("href") or ""
                match = re.search(r"/dp/([A-Z0-9]{10})", href)
                if match:
                    asin = match.group(1)
            product.asin = asin or ""

        # Başlık
        title_el = row.query_selector("[class*='title'], td.product-title, a.product-link")
        if title_el:
            product.title = title_el.inner_text().strip()[:200]

        # Fiyat
        price_el = row.query_selector("[class*='price'], td.price")
        if price_el:
            product.price = self._parse_currency(price_el.inner_text())

        # Revenue (en kritik)
        rev_el = row.query_selector("[class*='revenue'], td.revenue, [data-key='revenue']")
        if rev_el:
            product.monthly_revenue = self._parse_currency(rev_el.inner_text())

        # Review sayısı
        review_el = row.query_selector("[class*='review'], td.reviews, [data-key='reviews']")
        if review_el:
            product.review_count = self._parse_integer(review_el.inner_text())

        # Rating
        rating_el = row.query_selector("[class*='rating'], td.rating")
        if rating_el:
            text = rating_el.inner_text().strip()
            match = re.search(r"([\d.]+)", text)
            if match:
                try:
                    product.rating = float(match.group(1))
                except ValueError:
                    pass

        return product if product.asin else None

    # ── Metrik hesaplama ─────────────────────────────────────────────────

    def _calculate_market_metrics(self, analysis: MarketAnalysis) -> None:
        """
        Ham ürün listesinden pazar metriklerini hesaplar.
        BUSINESS_RULES 3.2 ve 3.4'e göre.
        """
        products = analysis.products
        top10 = products[:10]

        # Total revenue
        revenues = [p.monthly_revenue for p in top10 if p.monthly_revenue is not None]
        if revenues:
            analysis.total_revenue = sum(revenues)
            analysis.avg_revenue_top10 = statistics.mean(revenues)

        # Avg reviews top 10
        review_counts = [p.review_count for p in top10 if p.review_count is not None]
        if review_counts:
            analysis.avg_reviews_top10 = statistics.mean(review_counts)

        # Avg price top 10
        prices = [p.price for p in top10 if p.price is not None]
        if prices:
            analysis.avg_price_top10 = statistics.mean(prices)

        # New Entrant Viability — BUSINESS_RULES 3.2
        # Düşük reviewlu satıcılar: 0-75 review
        low_review_products = [
            p for p in top10
            if p.review_count is not None and p.review_count <= LOW_REVIEW_THRESHOLD
        ]

        analysis.low_review_seller_count = len(low_review_products)

        low_revenues = [p.monthly_revenue for p in low_review_products if p.monthly_revenue is not None]
        if low_revenues:
            # BUSINESS_RULES: medyan kullan, ortalama değil — outlier'ları engeller
            analysis.low_review_median_revenue = statistics.median(low_revenues)
            analysis.low_review_total_revenue = sum(low_revenues)

            if analysis.total_revenue and analysis.total_revenue > 0:
                analysis.low_review_revenue_share = (
                    analysis.low_review_total_revenue / analysis.total_revenue * 100
                )

    # ── Parse yardımcıları ────────────────────────────────────────────────

    def _parse_currency(self, text: str) -> Optional[float]:
        """'$1,234.56' veya '1,234' formatını float'a çevirir."""
        if not text:
            return None
        cleaned = re.sub(r"[^\d.,K]", "", text.upper())
        if "K" in cleaned:
            cleaned = cleaned.replace("K", "")
            try:
                return float(cleaned.replace(",", "")) * 1000
            except ValueError:
                return None
        try:
            return float(cleaned.replace(",", ""))
        except ValueError:
            return None

    def _parse_integer(self, text: str) -> Optional[int]:
        """'1,234' veya '1.2K' formatını integer'a çevirir."""
        val = self._parse_currency(text)
        return int(val) if val is not None else None

    def _parse_number(self, text: str) -> Optional[int]:
        """Search volume gibi sayıları parse eder. '12,345' veya '12K'."""
        val = self._parse_currency(text)
        return int(val) if val is not None else None
