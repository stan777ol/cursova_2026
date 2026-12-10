import asyncio
from datetime import datetime, timedelta, timezone
from typing import List, Tuple

import aiohttp

from app.config import settings
from app.db.database import insert_macro_bulk
from app.utils.logger import logger


async def fetch_fred_indicator(
    session: aiohttp.ClientSession, series_id: str, indicator_name: str, days: int = 365
) -> List[Tuple[str, str, float]]:
    """Асинхронний збір макроекономічних індикаторів із ФРС США (FRED)."""
    if not settings.FRED_API_KEY:
        logger.warning("FRED_API_KEY не вказано в .env — пропуск %s", indicator_name)
        return []

    start_date = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
    params = {
        "series_id": series_id,
        "api_key": settings.FRED_API_KEY,
        "file_type": "json",
        "observation_start": start_date,
    }

    try:
        async with session.get(settings.FRED_API_URL, params=params) as response:
            response.raise_for_status()
            data = await response.json()
            records: List[Tuple[str, str, float]] = []
            for item in data.get("observations", []):
                val = item.get("value")
                if val not in (None, "."):
                    records.append((indicator_name, item["date"], float(val)))
            return records
    except Exception as exc:
        logger.error("Помилка FRED (%s): %s", indicator_name, exc)
        return []


async def fetch_binance_crypto(
    session: aiohttp.ClientSession, symbol: str = "BTCUSDT", days: int = 365
) -> List[Tuple[str, str, float]]:
    """Асинхронний збір денних котирувань криптоактиву з Binance."""
    params = {"symbol": symbol, "interval": "1d", "limit": days}
    try:
        async with session.get(settings.BINANCE_API_URL, params=params) as response:
            response.raise_for_status()
            data = await response.json()
            records: List[Tuple[str, str, float]] = []
            for item in data:
                date_str = datetime.fromtimestamp(item[0] / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d")
                records.append(("Bitcoin", date_str, float(item[4])))
            return records
    except Exception as exc:
        logger.error("Помилка завантаження Binance (%s): %s", symbol, exc)
        return []


async def fetch_yahoo_commodity(
    session: aiohttp.ClientSession, ticker: str, indicator_name: str
) -> List[Tuple[str, str, float]]:
    """Асинхронний збір біржових товарів (нафта, пшениця) з Yahoo Finance."""
    url = f"{settings.YAHOO_FINANCE_URL}/{ticker}"
    params = {"interval": "1d", "range": "1y"}
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        "Accept": "application/json",
    }

    try:
        async with session.get(url, params=params, headers=headers) as response:
            response.raise_for_status()
            data = await response.json()

            result = data["chart"]["result"][0]
            timestamps = result.get("timestamp", [])
            prices = result["indicators"]["quote"][0].get("close", [])

            records: List[Tuple[str, str, float]] = []
            for ts, price in zip(timestamps, prices):
                if price is not None and ts is not None:
                    date_str = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
                    records.append((indicator_name, date_str, round(float(price), 2)))

            logger.info("Отримано %d записів для %s (%s)", len(records), indicator_name, ticker)
            return records
    except Exception as exc:
        logger.error("Помилка завантаження товару з Yahoo (%s): %s", indicator_name, exc)
        return []


async def collect_all_macro_data() -> None:
    """Конкурентний асинхронний збір усіх макроекономічних індикаторів."""
    logger.info("Запуск асинхронного збору: FRED + Binance + Commodities...")
    timeout = aiohttp.ClientTimeout(total=settings.HTTP_TIMEOUT)

    async with aiohttp.ClientSession(timeout=timeout) as session:
        tasks = [
            fetch_fred_indicator(session, "FEDFUNDS", "US_Fed_Rate", days=365),
            fetch_fred_indicator(session, "UNRATE", "US_Unemployment", days=365),
            fetch_binance_crypto(session, "BTCUSDT", 365),
            fetch_yahoo_commodity(session, "CL=F", "Crude_Oil"),
            fetch_yahoo_commodity(session, "ZW=F", "Wheat"),
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_records: List[Tuple[str, str, float]] = []
        for result in results:
            if isinstance(result, list):
                all_records.extend(result)

        if all_records:
            insert_macro_bulk(all_records)
            logger.info("Усі макропоказники (%d записів) збережено в базу.", len(all_records))