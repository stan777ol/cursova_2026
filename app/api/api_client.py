import asyncio
from typing import Sequence

from app.api.currency_api import smart_sync
from app.api.macro_api import collect_all_macro_data
from app.config import settings
from app.db.database import init_db, init_macro_db
from app.utils.logger import logger


def update_all_data(currencies: Sequence[str] = settings.SUPPORTED_CURRENCIES) -> None:
    """Послідовно оновлює курси валют та асинхронно збирає макроекономічні показники."""
    logger.info("Початок синхронізації фінансових та макроекономічних даних")

    init_db()
    init_macro_db()

    for code in currencies:
        try:
            smart_sync(code)
        except Exception as exc:
            logger.error("Помилка синхронізації валюти %s: %s", code, exc)

    try:
        asyncio.run(collect_all_macro_data())
    except Exception as exc:
        logger.error("Помилка під час збору макроданих: %s", exc)

    logger.info("Оновлення даних завершено")


if __name__ == "__main__":
    update_all_data()