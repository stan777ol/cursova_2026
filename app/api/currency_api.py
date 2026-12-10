import concurrent.futures
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from app.config import settings
from app.db.database import get_last_saved_date, insert_rates_bulk
from app.utils.logger import logger


def _create_http_session() -> requests.Session:
    """Створює HTTP-сесію з автоматичними повторними спробами при тимчасових збоях мережі."""
    session = requests.Session()
    retry_strategy = Retry(
        total=settings.HTTP_RETRIES,
        backoff_factor=0.5,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


def fetch_nbu_period(currency_code: str, start_date_str: str, end_date_str: str) -> Dict[str, float]:
    query_params = {
        "start": start_date_str,
        "end": end_date_str,
        "valcode": currency_code,
        "sort": "exchangedate",
        "order": "desc",
        "json": "",
    }
    try:
        with _create_http_session() as session:
            response = session.get(settings.NBU_API_URL, params=query_params, timeout=settings.HTTP_TIMEOUT)
            response.raise_for_status()
            data = response.json()

        if not isinstance(data, list):
            logger.warning("Неочікуваний формат відповіді НБУ для %s", currency_code)
            return {}

        rates_dict: Dict[str, float] = {}
        for item in data:
            raw_date = item.get("exchangedate")
            raw_rate = item.get("rate")
            if raw_date and raw_rate is not None:
                date_obj = datetime.strptime(raw_date, "%d.%m.%Y")
                rates_dict[date_obj.strftime("%Y-%m-%d")] = float(raw_rate)
        return rates_dict
    except (requests.exceptions.RequestException, ValueError, TypeError) as exc:
        logger.error("Помилка масового запиту до НБУ (%s): %s", currency_code, exc)
        return {}


def fetch_privatbank_rate(currency_code: str, date_obj: datetime) -> Optional[Tuple[str, str, float]]:
    pb_date_str = date_obj.strftime("%d.%m.%Y")
    db_date_str = date_obj.strftime("%Y-%m-%d")
    query_params = {"json": "", "date": pb_date_str}
    try:
        with _create_http_session() as session:
            response = session.get(settings.PRIVATBANK_API_URL, params=query_params, timeout=settings.HTTP_TIMEOUT)
            response.raise_for_status()
            data = response.json()

        for rate_info in data.get("exchangeRate", []):
            if rate_info.get("currency") == currency_code:
                nb_rate = rate_info.get("saleRateNB")
                if nb_rate is not None and float(nb_rate) > 0:
                    return (currency_code, db_date_str, float(nb_rate))
    except (requests.exceptions.RequestException, ValueError, TypeError) as exc:
        logger.warning("ПриватБанк API недоступний для %s (%s): %s", currency_code, pb_date_str, exc)
    return None


def process_missing_days_pb(missing_dates: List[datetime], currency_code: str) -> List[Tuple[str, str, float]]:
    if not missing_dates:
        return []
    recovered_records: List[Tuple[str, str, float]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        future_to_date = {executor.submit(fetch_privatbank_rate, currency_code, d): d for d in missing_dates}
        for future in concurrent.futures.as_completed(future_to_date):
            result = future.result()
            if result is not None:
                recovered_records.append(result)
    return recovered_records


def populate_historical_data_smart(currency_code: str, days: int = 365) -> None:
    logger.info("Завантаження %s за %d днів...", currency_code, days)
    today = datetime.now()
    start_date = today - timedelta(days=days)
    nbu_start = start_date.strftime("%Y%m%d")
    nbu_end = today.strftime("%Y%m%d")

    nbu_rates = fetch_nbu_period(currency_code, nbu_start, nbu_end)
    valid_records: List[Tuple[str, str, float]] = []
    missing_dates: List[datetime] = []

    for i in range(days + 1):
        current_date = start_date + timedelta(days=i)
        db_date_str = current_date.strftime("%Y-%m-%d")
        if db_date_str in nbu_rates:
            valid_records.append((currency_code, db_date_str, nbu_rates[db_date_str]))
        else:
            missing_dates.append(current_date)

    if missing_dates:
        valid_records.extend(process_missing_days_pb(missing_dates, currency_code))

    valid_records.sort(key=lambda x: x[1])

    if valid_records:
        insert_rates_bulk(valid_records)
        logger.info("Збережено %d валідованих записів для %s.", len(valid_records), currency_code)


def smart_sync(currency_code: str) -> None:
    """Синхронізує відсутні дні котирувань у локальній базі даних."""
    last_date = get_last_saved_date(currency_code)
    today = datetime.now()
    if last_date is None:
        populate_historical_data_smart(currency_code, 365)
    else:
        delta = (today - last_date).days
        if delta > 0:
            populate_historical_data_smart(currency_code, delta)
        else:
            logger.info("Дані для %s актуальні.", currency_code)