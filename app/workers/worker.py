import pika
import json
import logging
import ssl
import sys
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.append(parent_dir)

# Імпортуємо реальні функції з вашого пайплайну
try:
    from app.api.api_client import smart_sync, collect_all_macro_data
except ImportError:
    print("Увага: api_client.py не знайдено! Переконайся, що файли в одній папці.")

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Твоя адреса хмарного RabbitMQ
CLOUDAMQP_URL = "amqps://qwotcuzm:4osN3d-kj-_OG4EWgUj6pCpcy4q6JZ7q@cow.rmq2.cloudamqp.com/qwotcuzm"
QUEUE_NAME = 'currency_tasks'


def process_task(ch, method, properties, body):
    """Реальна бізнес-логіка воркера"""
    try:
        # 1. Розшифровуємо повідомлення від інтерфейсу
        payload = body.decode('utf-8')
        try:
            data = json.loads(payload)
            pair = data.get("pair", "USD/UAH")
        except json.JSONDecodeError:
            pair = payload  # Якщо передали просто рядок

        # Беремо базову валюту (з "USD/UAH" -> "USD")
        base_currency = pair.split('/')[0] if '/' in pair else pair

        logger.info(f"📥 Отримано завдання на оновлення: {base_currency}")

        # 2. ВИКЛИК РЕАЛЬНОГО DATA PIPELINE (замість імітації)
        smart_sync(base_currency)
        collect_all_macro_data()

        logger.info(f"✅ Дані для {base_currency} успішно оновлено в базі!")

        # 3. Підтверджуємо RabbitMQ, що завдання виконано
        ch.basic_ack(delivery_tag=method.delivery_tag)

    except Exception as e:
        logger.error(f"❌ Критична помилка під час оновлення: {e}")
        # requeue=False відправить завдання у мертву чергу (DLQ), якщо вона налаштована
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)


def start_worker():
    # Налаштовуємо ігнорування SSL для Mac (як ми робили в клієнті)
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE

    params = pika.URLParameters(CLOUDAMQP_URL)
    params.ssl_options = pika.SSLOptions(context)

    try:
        connection = pika.BlockingConnection(params)
        channel = connection.channel()
        channel.queue_declare(queue=QUEUE_NAME)

        # КРИТИЧНА ВИМОГА ТЗ: Безпека потоків SQLite
        channel.basic_qos(prefetch_count=1)

        channel.basic_consume(queue=QUEUE_NAME, on_message_callback=process_task)

        logger.info("🚀 Воркер успішно запущено. Очікування завдань...")
        channel.start_consuming()
    except Exception as e:
        logger.error(f"Помилка запуску воркера: {e}")


if __name__ == "__main__":
    start_worker()