import json
import ssl
from typing import Any, Dict, Union

import pika

from app.config import settings
from app.utils.logger import logger


class RabbitMQClient:
    """Клієнт для захищеної передачі завдань у чергу RabbitMQ за протоколом AMQPS."""

    def __init__(self) -> None:
        self.cloudamqp_url: str = settings.CLOUDAMQP_URL
        self.queue_name: str = settings.RABBITMQ_QUEUE
        self.connection: pika.BlockingConnection | None = None
        self.channel: pika.adapters.blocking_connection.BlockingChannel | None = None

        if not self.cloudamqp_url:
            logger.warning("CLOUDAMQP_URL не задано у .env — клієнт RabbitMQ не ініціалізовано.")
        else:
            self._connect()

    def _connect(self) -> None:
        try:
            context = ssl.create_default_context()
            params = pika.URLParameters(self.cloudamqp_url)
            params.ssl_options = pika.SSLOptions(context)
            params.heartbeat = 60
            params.blocked_connection_timeout = 30

            self.connection = pika.BlockingConnection(params)
            self.channel = self.connection.channel()
            self.channel.queue_declare(queue=self.queue_name, durable=True)
            logger.info("Підключення до RabbitMQ встановлено (черга: %s)", self.queue_name)
        except Exception as exc:
            self.connection = None
            self.channel = None
            logger.error("Помилка підключення до RabbitMQ: %s", exc)

    def send_task(self, task_data: Union[Dict[str, Any], str]) -> bool:
        """Серіалізує завдання у JSON та одноразово публікує його в персистентну чергу."""
        if not self.channel or not self.connection or self.connection.is_closed:
            logger.info("З'єднання з RabbitMQ втрачено. Спроба перепідключення...")
            self._connect()

        if not self.channel:
            logger.error("Не вдалося відправити завдання: брокер недоступний.")
            return False

        try:
            body = json.dumps(task_data, ensure_ascii=False) if isinstance(task_data, dict) else str(task_data)
            self.channel.basic_publish(
                exchange="",
                routing_key=self.queue_name,
                body=body.encode("utf-8"),
                properties=pika.BasicProperties(
                    delivery_mode=2,
                    content_type="application/json",
                ),
            )
            logger.info("Завдання відправлено в чергу '%s': %s", self.queue_name, body)
            return True
        except Exception as exc:
            logger.error("Помилка під час відправки повідомлення: %s", exc)
            return False

    def close(self) -> None:
        if self.connection and not self.connection.is_closed:
            self.connection.close()
            logger.info("З'єднання з RabbitMQ закрито.")