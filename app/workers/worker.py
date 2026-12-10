import asyncio
import json
import os
import ssl
import sys

import pika

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app.api.currency_api import smart_sync
from app.api.macro_api import collect_all_macro_data
from app.config import settings
from app.db.database import init_db, init_macro_db
from app.utils.logger import logger


def process_task(ch, method, properties, body: bytes) -> None:
    """Обробляє вхідне завдання з черги та оновлює дані в SQLite."""
    try:
        payload = body.decode("utf-8")
        try:
            data = json.loads(payload)
            pair = data.get("pair", "USD/UAH")
        except json.JSONDecodeError:
            pair = payload

        base_currency = pair.split("/")[0].strip().upper() if "/" in pair else pair.strip().upper()
        logger.info("Отримано завдання на оновлення: %s", base_currency)

        smart_sync(base_currency)
        asyncio.run(collect_all_macro_data())

        logger.info("Дані для %s та макроіндикатори успішно оновлено!", base_currency)
        ch.basic_ack(delivery_tag=method.delivery_tag)
    except Exception as exc:
        logger.error("Критична помилка під час обробки завдання: %s", exc, exc_info=True)
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)


def start_worker() -> None:
    if not settings.CLOUDAMQP_URL:
        logger.critical("CLOUDAMQP_URL не задано у .env. Зупинка воркера.")
        return

    init_db()
    init_macro_db()

    context = ssl.create_default_context()
    params = pika.URLParameters(settings.CLOUDAMQP_URL)
    params.ssl_options = pika.SSLOptions(context)
    params.heartbeat = 60

    try:
        connection = pika.BlockingConnection(params)
        channel = connection.channel()
        channel.queue_declare(queue=settings.RABBITMQ_QUEUE, durable=True)
        channel.basic_qos(prefetch_count=1)
        channel.basic_consume(queue=settings.RABBITMQ_QUEUE, on_message_callback=process_task)

        logger.info("Воркер запущено. Очікування завдань у черзі '%s'...", settings.RABBITMQ_QUEUE)
        channel.start_consuming()
    except Exception as exc:
        logger.error("Помилка запуску воркера: %s", exc)


if __name__ == "__main__":
    start_worker()