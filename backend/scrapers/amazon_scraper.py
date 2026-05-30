"""
Amazon New Releases scraper.
Playwright headed mod ile çalışır — lokal bilgisayarda tarayıcı açılır.
"""

import re
import time
from dataclasses import dataclass
from typing import Optional
from playwright.sync_api import sync_playwright, Page, Browser, BrowserContext, TimeoutError as PlaywrightTimeout

from backend.scrapers.base import BaseScraper
from backend.config import settings


@dataclass
class RawProduct:
    """Scraping sonucu ham ürün verisi. Veritabanına yazmadan önce kullanılır."""
    asin: str
    title: str
    price: Optional[float] = None
    rating: Optional[float] = None
    review_count: Optional[int] = None
    category: Optional[str] = None
    image_url: Optional[str] = None
    amazon_url: Optional[str] = None
    bsr: Optional[int] = None


# Amazon kategori URL'leri — New Releases sayfaları
CATEGORY_URLS = {
    "tools":           "https://www.amazon.com/gp/new-releases/hi/ref=zg_bsnr_nav_hi_2",
    "home-kitchen":    "https://www.amazon.com/gp/new-releases/home-garden/ref=zg_bsnr_nav_home-garden_1",
    "sports":          "https://www.amazon.com/gp/new-releases/sporting-goods/ref=zg_bsnr_nav_sg_1",
    "garden":          "https://www.amazon.com/gp/new-releases/lawn-garden/ref=zg_bsnr_nav_lg_1",
    "office":          "https://www.amazon.com/gp/new-releases/office-products/ref=zg_bsnr_nav_op_1",
    "pet-supplies":    "https://www.amazon.com/gp/new-releases/pet-supplies/ref=zg_bsnr_nav_ps_1",
    "automotive":      "https://www.amazon.com/gp/new-releases/automotive/ref=zg_bsnr_nav_automotive_1",
    "baby":            "https://www.amazon.com/gp/new-releases/baby-products/ref=zg_bsnr_nav_baby_1",
    "all":             "https://www.amazon.com/gp/new-releases/ref=zg_bsnr_tab",
}


class AmazonScraper(BaseScraper):
    """
    Amazon New Releases sayfasını tarayan scraper.
    Headed mod (tarayıcı görünür) — lokal çalışma için.
    """

    def __init__(self):
        super().__init__(name="amazon")
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None

    # ------------------------------------------------------------------ #
    #  Public API                                                          #
    # ------------------------------------------------------------------ #

    def scrape(self, category: str, max_pages: int = 5) -> list[RawProduct]:
        """
        Verilen kategorinin New Releases sayfalarını tarar.
        Test scripti için kullanılır — CATEGORY_URLS sözlüğündeki slug ile çalışır.

        Args:
            category: CATEGORY_URLS sözlüğündeki anahtar (örn. "tools")
            max_pages: Kaç sayfa taransın (her sayfa ~48 ürün içerir)
        """
        if category not in CATEGORY_URLS:
            available = ", ".join(CATEGORY_URLS.keys())
            raise ValueError(f"Bilinmeyen kategori: '{category}'. Geçerli kategoriler: {available}")

        return self.scrape_url(
            url=CATEGORY_URLS[category],
            category_slug=category,
            max_pages=max_pages,
        )

    def scrape_url(self, url: str, category_slug: str, max_pages: int = 5) -> list[RawProduct]:
        """
        Verilen URL'den New Releases sayfalarını tarar.
        Prodüksiyon kullanımı için — URL doğrudan veritabanından gelir.

        Args:
            url: Amazon New Releases base URL
            category_slug: Kayıt ve loglama için kategori adı
            max_pages: Kaç sayfa taransın
        """
        all_products: list[RawProduct] = []

        self.logger.info(f"Amazon New Releases taraması başlıyor: kategori={category_slug}, max_pages={max_pages}")

        base_url = url  # parametre adıyla çakışmayı önlemek için yerel isim
        with sync_playwright() as pw:
            self._launch_browser(pw)
            try:
                for page_num in range(1, max_pages + 1):
                    # Sayfa URL'ini oluştur (sayfa 1 base URL, sonrası pg=2 vb.)
                    page_url = base_url if page_num == 1 else f"{base_url}?pg={page_num}"

                    self.logger.info(f"Sayfa {page_num}/{max_pages} taranıyor: {page_url}")

                    products = self._scrape_page(page_url, category_slug, page_num)
                    all_products.extend(products)

                    self.logger.info(f"Sayfa {page_num}: {len(products)} ürün bulundu (toplam: {len(all_products)})")

                    # Son sayfada ise bekleme
                    if page_num < max_pages:
                        self.rate_limit_check()
                        self.random_delay()

            finally:
                self._close_browser()

        self.logger.info(f"Tarama tamamlandı. Toplam {len(all_products)} ürün bulundu.")
        return all_products

    # ------------------------------------------------------------------ #
    #  Browser yönetimi                                                    #
    # ------------------------------------------------------------------ #

    def _launch_browser(self, pw) -> None:
        """Headed Chromium tarayıcısını başlatır."""
        self._browser = pw.chromium.launch(
            headless=False,  # Tarayıcı görünür — lokal kullanım
            args=[
                "--no-sandbox",
                "--disable-blink-features=AutomationControlled",  # Selenium/Playwright tespitini zorlaştırır
            ],
        )
        self._context = self._browser.new_context(
            user_agent=self.get_random_user_agent(),
            viewport={"width": 1366, "height": 768},
            locale="en-US",
            timezone_id="America/New_York",
        )
        # Playwright'ın navigator.webdriver özelliğini gizle
        self._context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )

        # Amazon'u USD göstermeye zorla (IP bazlı CAD/diğer para birimi sorununu önler)
        self._context.add_cookies([
            {
                "name": "i18n-prefs",
                "value": "USD",
                "domain": ".amazon.com",
                "path": "/",
            }
        ])

        self._page = self._context.new_page()
        self.logger.info("Tarayıcı başlatıldı.")

    def _close_browser(self) -> None:
        """Tarayıcıyı kapatır."""
        try:
            if self._browser:
                self._browser.close()
                self.logger.info("Tarayıcı kapatıldı.")
        except Exception as e:
            self.logger.warning(f"Tarayıcı kapatılırken hata: {e}")

    # ------------------------------------------------------------------ #
    #  Sayfa kazıma                                                        #
    # ------------------------------------------------------------------ #

    def _scrape_page(self, url: str, category: str, page_num: int) -> list[RawProduct]:
        """
        Tek bir New Releases sayfasını tarar.

        Returns:
            O sayfadan bulunan ürünlerin listesi
        """
        products: list[RawProduct] = []

        for attempt in range(1, settings.scraper_max_retries + 1):
            try:
                self._page.goto(url, wait_until="domcontentloaded", timeout=30_000)

                # CAPTCHA veya engel var mı?
                if self._is_blocked():
                    self.logger.warning(f"Sayfa {page_num}: Amazon erişimi engelledi. Deneme {attempt}/{settings.scraper_max_retries}")
                    if attempt < settings.scraper_max_retries:
                        time.sleep(10 * attempt)  # Exponential backoff
                        continue
                    else:
                        self.logger.error(f"Sayfa {page_num}: Tüm denemeler başarısız.")
                        return []

                # Ürün kartlarının yüklenmesini bekle
                try:
                    self._page.wait_for_selector(
                        "div.zg-grid-general-faceout, li.zg-item-immersion",
                        timeout=15_000
                    )
                except PlaywrightTimeout:
                    self.logger.warning(f"Sayfa {page_num}: Ürün kartları yüklenemedi.")
                    return []

                # Sayfayı yavaşça scroll et (lazy-load için)
                self._slow_scroll()

                # Ürünleri parse et
                products = self._parse_products(category)
                break  # Başarılı — döngüden çık

            except PlaywrightTimeout:
                self.logger.warning(f"Sayfa {page_num}: Timeout. Deneme {attempt}/{settings.scraper_max_retries}")
                if attempt < settings.scraper_max_retries:
                    time.sleep(5 * attempt)
            except Exception as e:
                self.logger.error(f"Sayfa {page_num}: Beklenmeyen hata: {e}")
                if attempt < settings.scraper_max_retries:
                    time.sleep(5 * attempt)
                else:
                    break

        return products

    def _parse_products(self, category: str) -> list[RawProduct]:
        """
        Yüklenmiş sayfadaki ürün kartlarını parse eder.
        Amazon'un New Releases sayfasında iki farklı kart yapısı olabilir.
        """
        products: list[RawProduct] = []

        # Kart seçiciler — Amazon zaman zaman HTML yapısını değiştirir
        card_selectors = [
            "div.zg-grid-general-faceout",
            "li.zg-item-immersion",
        ]

        cards = []
        for selector in card_selectors:
            cards = self._page.query_selector_all(selector)
            if cards:
                self.logger.debug(f"{len(cards)} ürün kartı bulundu ({selector})")
                break

        if not cards:
            self.logger.warning("Hiç ürün kartı bulunamadı — HTML yapısı değişmiş olabilir.")
            return []

        for card in cards:
            try:
                product = self._parse_card(card, category)
                if product:
                    products.append(product)
            except Exception as e:
                self.logger.debug(f"Kart parse hatası (atlanıyor): {e}")
                continue

        return products

    def _parse_card(self, card, category: str) -> Optional[RawProduct]:
        """Tek bir ürün kartından veri çıkarır."""

        # --- ASIN ---
        asin = self._extract_asin(card)
        if not asin:
            return None  # ASIN yoksa ürünü atla

        # --- Başlık ---
        title = self._get_text(card, [
            "div._cDEzb_p13n-sc-css-line-clamp-3_g3dy1",
            "span.zg-text-center-align",
            "div.p13n-sc-truncate-desktop-type2",
            "span._cDEzb_p13n-sc-css-line-clamp-1_1fnue",
            "div[class*='truncate']",
        ])
        if not title:
            return None

        # --- Fiyat ---
        price = self._extract_price(card)

        # --- Rating ---
        rating = self._extract_rating(card)

        # --- Yorum sayısı ---
        review_count = self._extract_review_count(card)

        # --- Resim URL ---
        img_el = card.query_selector("img")
        image_url = img_el.get_attribute("src") if img_el else None

        # --- Amazon URL ---
        link_el = card.query_selector("a.a-link-normal[href*='/dp/']")
        amazon_url = None
        if link_el:
            href = link_el.get_attribute("href")
            if href:
                amazon_url = f"https://www.amazon.com{href}" if href.startswith("/") else href

        return RawProduct(
            asin=asin,
            title=title.strip(),
            price=price,
            rating=rating,
            review_count=review_count,
            category=category,
            image_url=image_url,
            amazon_url=amazon_url,
        )

    # ------------------------------------------------------------------ #
    #  Yardımcı çıkarma fonksiyonları                                      #
    # ------------------------------------------------------------------ #

    def _extract_asin(self, card) -> Optional[str]:
        """Kart içinden ASIN çıkarır. Birden fazla yöntem dener."""
        # Yöntem 1: data-asin attribute
        asin = card.get_attribute("data-asin")
        if asin and len(asin) == 10:
            return asin

        # Yöntem 2: /dp/XXXXXXXXXX URL pattern
        link = card.query_selector("a[href*='/dp/']")
        if link:
            href = link.get_attribute("href") or ""
            match = re.search(r"/dp/([A-Z0-9]{10})", href)
            if match:
                return match.group(1)

        return None

    def _extract_price(self, card) -> Optional[float]:
        """Fiyatı float olarak çıkarır."""
        price_text = self._get_text(card, [
            "span.p13n-sc-price",
            "span._cDEzb_p13n-sc-price_3mJ9Z",
            "span.a-price > span.a-offscreen",
            "span[class*='price']",
        ])
        if not price_text:
            return None

        # "$29.99" → 29.99
        match = re.search(r"[\d,]+\.?\d*", price_text.replace(",", ""))
        if match:
            try:
                return float(match.group())
            except ValueError:
                return None
        return None

    def _extract_rating(self, card) -> Optional[float]:
        """Yıldız puanını float olarak çıkarır."""
        rating_el = card.query_selector("span.a-icon-alt")
        if rating_el:
            text = rating_el.inner_text()
            match = re.search(r"([\d.]+)\s+out of", text)
            if match:
                try:
                    return float(match.group(1))
                except ValueError:
                    pass

        # aria-label'dan dene: "4.5 out of 5 stars"
        for el in card.query_selector_all("[aria-label*='out of']"):
            aria = el.get_attribute("aria-label") or ""
            match = re.search(r"([\d.]+)\s+out of", aria)
            if match:
                try:
                    return float(match.group(1))
                except ValueError:
                    pass

        return None

    def _extract_review_count(self, card) -> Optional[int]:
        """Yorum sayısını integer olarak çıkarır."""
        # aria-label'dan dene: "1,234 ratings"
        for el in card.query_selector_all("[aria-label*='rating']"):
            aria = el.get_attribute("aria-label") or ""
            match = re.search(r"([\d,]+)\s+rating", aria)
            if match:
                try:
                    return int(match.group(1).replace(",", ""))
                except ValueError:
                    pass

        # Text içinden dene
        count_text = self._get_text(card, [
            "span.a-size-small.a-link-normal",
        ])
        if count_text:
            match = re.search(r"([\d,]+)", count_text)
            if match:
                try:
                    return int(match.group(1).replace(",", ""))
                except ValueError:
                    pass

        return None

    def _get_text(self, element, selectors: list[str]) -> Optional[str]:
        """
        Verilen seçicilerden birini bulup inner_text döner.
        İlk eşleşen seçici kullanılır.
        """
        for selector in selectors:
            el = element.query_selector(selector)
            if el:
                text = el.inner_text().strip()
                if text:
                    return text
        return None

    def _is_blocked(self) -> bool:
        """Amazon'un bot engelleme veya CAPTCHA sayfasında olup olmadığını kontrol eder."""
        title = self._page.title().lower()
        url = self._page.url.lower()
        blocked_signals = [
            "robot check" in title,
            "sorry" in title and "amazon" not in title,
            "captcha" in url,
            "ap/signin" in url and "new-releases" not in url,
        ]
        return any(blocked_signals)

    def _slow_scroll(self) -> None:
        """
        Sayfayı yavaşça kaydırır.
        Lazy-load ürünlerin yüklenmesi için ve daha insan gibi görünmek için.
        """
        self._page.evaluate("""
            () => new Promise((resolve) => {
                let totalHeight = 0;
                const distance = 300;
                const timer = setInterval(() => {
                    window.scrollBy(0, distance);
                    totalHeight += distance;
                    if (totalHeight >= document.body.scrollHeight) {
                        clearInterval(timer);
                        resolve();
                    }
                }, 150);
            })
        """)
        time.sleep(1)  # Scroll sonrası 1 sn bekle
