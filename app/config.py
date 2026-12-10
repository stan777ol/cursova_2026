import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    """Єдина конфігурація мережевих інтерфейсів, таймаутів та брокера повідомлень."""

    # Зовнішні REST API ендпоінти
    NBU_API_URL: str = os.getenv("NBU_API_URL", "https://bank.gov.ua/NBU_Exchange/exchange_site")
    PRIVATBANK_API_URL: str = os.getenv("PRIVATBANK_API_URL", "https://api.privatbank.ua/p24api/exchange_rates")
    FRED_API_URL: str = os.getenv("FRED_API_URL", "https://api.stlouisfed.org/fred/series/observations")
    BINANCE_API_URL: str = os.getenv("BINANCE_API_URL", "https://api.binance.com/api/v3/klines")
    YAHOO_FINANCE_URL: str = os.getenv("YAHOO_FINANCE_URL", "https://query1.finance.yahoo.com/v8/finance/chart")

    # Ключі доступу (зчитуються з .env)
    FRED_API_KEY: str = os.getenv("FRED_API_KEY", "")

    # Налаштування відмовостійкості HTTP
    HTTP_TIMEOUT: int = int(os.getenv("HTTP_TIMEOUT", "15"))
    HTTP_RETRIES: int = int(os.getenv("HTTP_RETRIES", "3"))

    # Налаштування RabbitMQ (AMQPS)
    CLOUDAMQP_URL: str = os.getenv("CLOUDAMQP_URL", "")
    RABBITMQ_QUEUE: str = os.getenv("RABBITMQ_QUEUE", "currency_tasks")
    RABBITMQ_DLQ: str = os.getenv("RABBITMQ_DLQ", "currency_tasks_dead_letter")

    # Підтримувані валюти
    SUPPORTED_CURRENCIES: tuple[str, ...] = ("USD", "EUR", "PLN", "CZK", "GBP")


settings = Settings()