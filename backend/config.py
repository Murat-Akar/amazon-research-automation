"""
Uygulama konfigürasyonu.
Tüm ayarlar .env dosyasından okunur — hiçbir değer koda gömülmez.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path

# Proje kök dizini
BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Uygulama ayarları. .env dosyasından otomatik okunur."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # API Keys
    keepa_api_key: str = ""
    anthropic_api_key: str = ""

    # Database
    database_url: str = f"sqlite:///{BASE_DIR}/data/database.sqlite"

    # App
    app_env: str = "development"
    log_level: str = "INFO"
    log_file: str = str(BASE_DIR / "data" / "logs" / "app.log")

    # Scraper
    scraper_delay_min: float = 2.0
    scraper_delay_max: float = 5.0
    scraper_max_pages_per_minute: int = 10
    scraper_max_retries: int = 3

    # Filter defaults
    filter_min_price: float = 15.0
    filter_max_price: float = 70.0
    filter_min_rating: float = 3.5
    filter_min_reviews: int = 0

    # Helium 10
    helium10_extension_path: str = ""
    helium10_email: str = ""
    helium10_password: str = ""


# Tek bir global instance — her yerden import edilir
settings = Settings()
