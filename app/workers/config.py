import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Налаштування RabbitMQ
    RABBITMQ_URL: str = os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost/")
    QUEUE_NAME: str = "currency_tasks"
    DLQ_NAME: str = "currency_tasks_dead_letter"

    # Етап 1: П-2 — ліміт одночасних завдань (Х)
    CONCURRENCY_LIMIT: int = int(os.getenv("CONCURRENCY_LIMIT", 3))


settings = Settings()