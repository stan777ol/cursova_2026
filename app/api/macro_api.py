import asyncio
import aiohttp
import logging
from datetime import datetime, timedelta
from app.db.database import insert_macro_bulk

logger = logging.getLogger(__name__)


async def fetch_fred_indicator(session: aiohttp.ClientSession, series_id: str, indicator_name: str, api_key: str,
                               days: int = 365):
    """Асинхронний збір макроекономіки з ФРС США (FRED)."""
    if not api_key:
        return []

    start_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
    url = "https://api.stlouisfed.org/fred/series/observations"
    params = {"series_id": series_id, "api_key": api_key, "file_type": "json", "observation_start": start_date}

    try:
        async with session.get(url, params=params, timeout=15) as response:
            response.raise_for_status()
            data = await response.json()
            records = []
            for item in data.get('observations', []):
                if item['value'] != '.':
                    records.append((indicator_name, item['date'], float(item['value'])))
            return records
    except Exception as e:
        logger.error(f"❌ Помилка FRED ({indicator_name}): {e}")
        return []

async def fetch_binance_crypto(session: aiohttp.ClientSession, symbol: str = "BTCUSDT", days: int = 365):
    """Асинхронний збір ціни Біткоїна з Binance."""
    url = f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval=1d&limit={days}"
    try:
        async with session.get(url, timeout=15) as response:
            response.raise_for_status()
            data = await response.json()
            records = []
            for item in data:
                date_str = datetime.fromtimestamp(item[0] / 1000.0).strftime('%Y-%m-%d')
                price = float(item[4])
                records.append(("Bitcoin", date_str, price))
            return records
    except Exception as e:
        logger.error(f"❌ Помилка завантаження Binance ({symbol}): {e}")
        return []


async def fetch_yahoo_commodity(session: aiohttp.ClientSession, ticker: str, indicator_name: str):
    """Надійний асинхронний збір біржових товарів (Нафта, Пшениця) з Yahoo Finance."""
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?interval=1d&range=1y"

    # Маскуємося під реальний браузер Chrome, щоб API ніколи нас не блокувало
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json"
    }

    try:
        async with session.get(url, headers=headers, timeout=15) as response:
            response.raise_for_status()
            data = await response.json()

            result = data['chart']['result'][0]
            timestamps = result['timestamp']
            prices = result['indicators']['quote'][0]['close']

            records = []
            for ts, price in zip(timestamps, prices):
                if price is not None and ts is not None:
                    date_str = datetime.fromtimestamp(ts).strftime('%Y-%m-%d')
                    records.append((indicator_name, date_str, round(price, 2)))

            logger.info(f"✅ Отримано {len(records)} записів для {indicator_name} ({ticker})")
            return records
    except Exception as e:
        logger.error(f"❌ Помилка завантаження товару з Yahoo ({indicator_name}): {e}")
        return []


async def collect_all_macro_data():
    """Головний збірник усіх макроекономічних чинників."""
    logger.info("🚀 Запуск асинхронного збору: FRED + Binance + Commodities...")

    FRED_API_KEY = "3fef02461eccee8680fc7a1cd07702ef"

    async with aiohttp.ClientSession() as session:
        tasks = [
            # 1. Американська макроекономіка (FRED)
            fetch_fred_indicator(session, "FEDFUNDS", "US_Fed_Rate", FRED_API_KEY, days=365),
            fetch_fred_indicator(session, "UNRATE", "US_Unemployment", FRED_API_KEY, days=365),

            # 2. Крипторинок (Binance)
            fetch_binance_crypto(session, "BTCUSDT", 365),

            # 3. Енергоносії та Агро (Надійний пул Yahoo Charts)
            # CL=F - сира нафта Crude Oil, ZW=F - пшениця Chicago Wheat
            fetch_yahoo_commodity(session, "CL=F", "Crude_Oil"),
            fetch_yahoo_commodity(session, "ZW=F", "Wheat")
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_records = []
        for result in results:
            if isinstance(result, list):
                all_records.extend(result)

        if all_records:
            insert_macro_bulk(all_records)
            logger.info("✅ Всі макропоказники (FRED, BTC, Нафта, Пшениця) збережено в базу.")