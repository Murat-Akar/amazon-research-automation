"""
Tüm scraper'ların türediği base class.
Retry, rate limiting ve random delay mantığı burada tanımlanır.
"""

import time
import random
from abc import ABC, abstractmethod
from tenacity import retry, stop_after_attempt, wait_exponential, before_sleep_log
import logging

from backend.config import settings
from backend.utils.logger import setup_logger


class BaseScraper(ABC):
    """
    Tüm scraper'lar bu sınıftan türetilir.
    Ortak davranışlar: delay, rate limit, retry, user-agent rotasyonu.
    """

    # Kullanılacak User-Agent listesi — Amazon bot tespitini zorlaştırır
    USER_AGENTS = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 Edg/122.0.0.0",
    ]

    def __init__(self, name: str):
        self.name = name
        self.logger = setup_logger(f"scraper.{name}")
        self._page_count = 0
        self._minute_start = time.time()

    def random_delay(self) -> None:
        """
        Sayfalar arası rastgele bekleme süresi uygular.
        Bot tespitini zorlaştırmak için sabit değil rastgele beklenir.
        """
        delay = random.uniform(settings.scraper_delay_min, settings.scraper_delay_max)
        self.logger.debug(f"{delay:.1f} saniye bekleniyor...")
        time.sleep(delay)

    def rate_limit_check(self) -> None:
        """
        Dakikada max sayfa limitini aşmamak için kontrol yapar.
        Limit dolmuşsa, dakika tamamlanana kadar bekler.
        """
        self._page_count += 1
        elapsed = time.time() - self._minute_start

        if self._page_count >= settings.scraper_max_pages_per_minute:
            if elapsed < 60:
                wait_time = 60 - elapsed + random.uniform(1, 3)
                self.logger.info(
                    f"Rate limit: {self._page_count} sayfa/dk limitine ulaşıldı. "
                    f"{wait_time:.0f} saniye bekleniyor..."
                )
                time.sleep(wait_time)
            # Sayacı sıfırla
            self._page_count = 0
            self._minute_start = time.time()

    def get_random_user_agent(self) -> str:
        """Rastgele bir User-Agent döner."""
        return random.choice(self.USER_AGENTS)

    @abstractmethod
    def scrape(self, *args, **kwargs):
        """
        Alt sınıflar bu metodu implement eder.
        Asıl veri toplama işlemi burada gerçekleşir.
        """
        pass
