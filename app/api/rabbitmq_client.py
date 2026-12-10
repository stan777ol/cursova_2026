import pika
import json
import ssl


class RabbitMQClient:
    def __init__(self):
        # Твоя унікальна адреса CloudAMQP
        self.cloudamqp_url = "amqps://qwotcuzm:4osN3d-kj-_OG4EWgUj6pCpcy4q6JZ7q@cow.rmq2.cloudamqp.com/qwotcuzm"
        self.queue_name = 'currency_tasks'  # Назва черги (якщо у воркері вона інша — зміни тут)
        self.connection = None
        self.channel = None
        self._connect()



    def _connect(self):
        try:
            # Створюємо контекст, який ігнорує перевірку сертифіката
            context = ssl.create_default_context()
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE

            params = pika.URLParameters(self.cloudamqp_url)
            params.ssl_options = pika.SSLOptions(context)  # Передаємо контекст

            self.connection = pika.BlockingConnection(params)
            self.channel = self.connection.channel()
            # ... решта коду
        except Exception as e:
            print(f"Помилка підключення: {e}")

    def send_task(self, task_data):
        """
        Відправляє завдання в чергу.
        task_data має бути словником (dict) або текстом.
        """
        # Якщо з'єднання розірвалося — пробуємо підключитися знову
        if not self.channel or self.connection.is_closed:
            print("З'єднання втрачено. Спроба перепідключення...")
            self._connect()

        try:
            import json

            # Якщо передали словник, перетворюємо його на JSON-рядок
            if isinstance(task_data, dict):
                body = json.dumps(task_data)
            else:
                body = str(task_data)

            # Відправка самого повідомлення у чергу
            self.channel.basic_publish(
                exchange='',
                routing_key=self.queue_name,
                body=body
            )
            print(f"Завдання успішно відправлено у фонову чергу: {body}")

        except Exception as e:
            print(f"Критична помилка під час відправки: {e}")

        if self.channel:
            try:
                # Перетворюємо дані у JSON, якщо це словник
                if isinstance(task_data, dict):
                    message = json.dumps(task_data)
                else:
                    message = str(task_data)

                self.channel.basic_publish(
                    exchange='',
                    routing_key=self.queue_name,
                    body=message,
                    properties=pika.BasicProperties(
                        delivery_mode=2,  # Робить повідомлення персистентним
                    )
                )
                print(f"Завдання успішно відправлено в чергу: {message}")
                return True
            except Exception as e:
                print(f"Помилка відправки повідомлення: {e}")
                return False
        else:
            print("Не вдалося відправити повідомлення: немає підключення до RabbitMQ.")
            return False

    def close(self):
        """Безпечно закриває з'єднання"""
        if self.connection and not self.connection.is_closed:
            self.connection.close()
            print("З'єднання з RabbitMQ закрито.")


# Для тестування файлу локально
if __name__ == "__main__":
    client = RabbitMQClient()
    # Тестове повідомлення
    client.send_task({"action": "update_currencies", "source": "test_script"})
    client.close()