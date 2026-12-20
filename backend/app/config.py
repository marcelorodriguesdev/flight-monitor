"""Configuração central, lida do ambiente / .env (nenhum segredo no código)."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Infra
    database_url: str = "sqlite:///./flight_monitor.db"
    log_level: str = "INFO"
    log_json: bool = True
    cors_origins: str = "http://localhost:5173,http://localhost:8080"

    # Comportamento
    seed_demo: bool = True
    enable_scheduler: bool = True
    scheduler_timezone: str = "America/Sao_Paulo"
    enabled_providers: str = "demo,amadeus,serpapi,kiwi,duffel,scraper"
    provider_timeout_s: float = 25.0
    provider_slow_threshold_s: float = 8.0
    provider_max_retries: int = 2
    provider_backoff_base_s: float = 1.0
    max_dates_per_search: int = 10
    good_moment_percentile: float = 20.0
    good_moment_min_samples: int = 5

    # Câmbio
    fx_api_url: str = "https://api.frankfurter.app/latest"
    fx_fallback_rates: str = "USD:5.50,EUR:6.00,GBP:7.00"

    # Amadeus Self-Service
    amadeus_client_id: SecretStr | None = None
    amadeus_client_secret: SecretStr | None = None
    amadeus_base_url: str = "https://test.api.amadeus.com"

    # Kiwi Tequila
    kiwi_api_key: SecretStr | None = None
    kiwi_base_url: str = "https://api.tequila.kiwi.com"

    # Duffel
    duffel_access_token: SecretStr | None = None
    duffel_base_url: str = "https://api.duffel.com"

    # SerpAPI (Google Flights)
    serpapi_api_key: SecretStr | None = None
    serpapi_base_url: str = "https://serpapi.com/search.json"

    # Scraping (fallback)
    enable_scraping: bool = False
    scraping_sites: str = "kayak,skyscanner,decolar,momondo,maxmilhas"
    scraping_user_agent: str = (
        "FlightMonitorBot/0.1 (+https://github.com/seu-usuario/flight-monitor; uso pessoal)"
    )
    scraping_min_interval_s: float = 30.0
    scraping_cache_ttl_s: int = 3600

    # Alertas
    alert_default_drop_percent: float = 10.0
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: SecretStr | None = None
    smtp_from: str | None = None
    smtp_to: str | None = None
    smtp_starttls: bool = True
    telegram_bot_token: SecretStr | None = None
    telegram_chat_id: str | None = None
    public_app_url: str = "http://localhost:8080"

    @property
    def provider_names(self) -> list[str]:
        return [p.strip() for p in self.enabled_providers.split(",") if p.strip()]

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def fallback_rates(self) -> dict[str, float]:
        rates: dict[str, float] = {"BRL": 1.0}
        for pair in self.fx_fallback_rates.split(","):
            if ":" in pair:
                code, val = pair.split(":", 1)
                rates[code.strip().upper()] = float(val)
        return rates


@lru_cache
def get_settings() -> Settings:
    return Settings()
