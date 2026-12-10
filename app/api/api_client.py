import asyncio
import logging

from app.db.database import init_db, init_macro_db
from currency_api import smart_sync
from macro_api import collect_all_macro_data

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger(__name__)


def update_all_data():
    """Функція, яка по черзі запускає оновлення всього."""
    print("-" * 50)
    print("ПОЧАТОК ОНОВЛЕННЯ ДАНИХ")
    print("-" * 50)

    init_db()
    init_macro_db()

    # 1. Запускаємо функції з файлу currency_api.py
    smart_sync("USD")
    smart_sync("EUR")
    smart_sync("PLN")
    smart_sync("CZK")
    smart_sync("GBP")

    print("*" * 50)

    # 2. Запускаємо функції з файлу macro_api.py
    asyncio.run(collect_all_macro_data())

    print("-" * 50)
    print("ОНОВЛЕННЯ ДАНИХ ЗАВЕРШЕНО")
    print("-" * 50)


if __name__ == "__main__":
    update_all_data()