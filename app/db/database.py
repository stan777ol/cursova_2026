import os
import sqlite3
import pandas as pd
import logging
from datetime import datetime, timedelta
from contextlib import closing  # Додано для автоматичного закриття з'єднань

logger = logging.getLogger(__name__)

# Приховуємо шлях всередині модуля
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_DB_PATH = os.path.join(_BASE_DIR, "../../data/currency_db.sqlite")


def get_connection():
    """Єдина точка входу для підключення до бази."""
    return sqlite3.connect(_DB_PATH)


def init_db():
    """Створює таблицю для збереження курсів валют, якщо її ще немає."""
    try:
        # closing автоматично закриє conn в кінці блоку
        with closing(get_connection()) as conn:
            # with conn автоматично зробить commit() або rollback() у разі помилки
            with conn:
                conn.execute('''
                             CREATE TABLE IF NOT EXISTS exchange_rates
                             (
                                 id
                                 INTEGER
                                 PRIMARY
                                 KEY
                                 AUTOINCREMENT,
                                 currency_code
                                 TEXT
                                 NOT
                                 NULL,
                                 exchange_date
                                 DATE
                                 NOT
                                 NULL,
                                 rate
                                 REAL
                                 NOT
                                 NULL,
                                 UNIQUE
                             (
                                 currency_code,
                                 exchange_date
                             )
                                 )
                             ''')
        logger.debug("Структура бази даних перевірена/ініціалізована.")
    except sqlite3.Error as e:
        logger.error(f"❌ Помилка при ініціалізації БД: {e}")


def insert_rate(currency_code: str, exchange_date: str, rate: float):
    """Додає новий курс у базу або ігнорує запис, якщо він вже існує."""
    try:
        with closing(get_connection()) as conn:
            with conn:
                conn.execute('''
                             INSERT
                             OR IGNORE INTO exchange_rates (currency_code, exchange_date, rate)
                    VALUES (?, ?, ?)
                             ''', (currency_code, exchange_date, rate))
    except sqlite3.Error as e:
        logger.error(f"❌ Помилка збереження одиничного курсу {currency_code} на {exchange_date}: {e}")


def get_data_for_math_pandas(currency_code: str, days: int = 365):
    """Витягує дані з бази та повертає їх як pandas DataFrame для математика."""
    try:
        cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

        query = '''
                SELECT exchange_date as date, rate
                FROM exchange_rates
                WHERE currency_code = ? AND date (exchange_date) >= date (?)
                ORDER BY exchange_date ASC \
                '''

        with closing(get_connection()) as conn:
            df = pd.read_sql_query(query, conn, params=(currency_code, cutoff_date))

        df['date'] = pd.to_datetime(df['date'])
        df.set_index('date', inplace=True)

        logger.info(f"📊 Pandas: Вивантажено {len(df)} рядків для {currency_code}.")
        return df

    except Exception as e:
        logger.error(f"❌ Помилка при вивантаженні даних для Pandas: {e}")
        return pd.DataFrame()


def insert_rates_bulk(records: list):
    """Пакетне збереження масиву даних за один раз."""
    if not records:
        return

    try:
        with closing(get_connection()) as conn:
            with conn:
                conn.executemany('''
                                 INSERT
                                 OR IGNORE INTO exchange_rates (currency_code, exchange_date, rate)
                    VALUES (?, ?, ?)
                                 ''', records)
        logger.debug(f"Успішно виконано масове збереження {len(records)} записів.")
    except sqlite3.Error as e:
        logger.error(f"❌ Помилка при масовому збереженні в базу: {e}")


def get_last_saved_date(currency_code: str):
    """Повертає найсвіжішу дату, яка вже є в базі для цієї валюти."""
    try:
        with closing(get_connection()) as conn:
            # Викликаємо execute і одразу забираємо перший результат
            result = conn.execute(
                "SELECT MAX(exchange_date) FROM exchange_rates WHERE currency_code = ?",
                (currency_code,)
            ).fetchone()[0]

        if result:
            return datetime.strptime(result, "%Y-%m-%d")
        return None

    except sqlite3.Error as e:
        logger.error(f"❌ Помилка при пошуку останньої дати для {currency_code}: {e}")
        return None


def init_macro_db():
    """Створює таблицю для збереження макроекономічних показників."""
    try:
        with closing(get_connection()) as conn:
            with conn:
                conn.execute('''
                             CREATE TABLE IF NOT EXISTS macro_indicators
                             (
                                 id
                                 INTEGER
                                 PRIMARY
                                 KEY
                                 AUTOINCREMENT,
                                 indicator_name
                                 TEXT
                                 NOT
                                 NULL,
                                 record_date
                                 DATE
                                 NOT
                                 NULL,
                                 value
                                 REAL
                                 NOT
                                 NULL,
                                 UNIQUE
                             (
                                 indicator_name,
                                 record_date
                             )
                                 )
                             ''')
        logger.debug("Таблиця macro_indicators успішно ініціалізована.")
    except sqlite3.Error as e:
        logger.error(f"❌ Помилка ініціалізації БД для макропоказників: {e}")


def insert_macro_bulk(records: list):
    """Пакетне збереження макропоказників."""
    if not records:
        return

    try:
        with closing(get_connection()) as conn:
            with conn:
                cursor = conn.executemany('''
                                          INSERT
                                          OR IGNORE INTO macro_indicators (indicator_name, record_date, value)
                    VALUES (?, ?, ?)
                                          ''', records)
        logger.info(f"✅ Збережено {cursor.rowcount} нових записів макропоказників.")
    except sqlite3.Error as e:
        logger.error(f"❌ Помилка масового збереження макропоказників: {e}")


def get_macro_for_pandas(indicator_name: str, days: int = 365):
    """Витягує макропоказник у форматі DataFrame."""
    try:
        cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

        query = '''
                SELECT record_date as date, value
                FROM macro_indicators
                WHERE indicator_name = ? AND date (record_date) >= date (?)
                ORDER BY record_date ASC \
                '''

        with closing(get_connection()) as conn:
            df = pd.read_sql_query(query, conn, params=(indicator_name, cutoff_date))

        df['date'] = pd.to_datetime(df['date'])
        df.set_index('date', inplace=True)
        return df

    except Exception as e:
        logger.error(f"❌ Помилка вивантаження {indicator_name} для Pandas: {e}")
        return pd.DataFrame()