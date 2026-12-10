import requests
import concurrent.futures
import logging
from datetime import datetime, timedelta
from app.db.database import insert_rates_bulk, get_last_saved_date

logger = logging.getLogger(__name__)

def fetch_nbu_period(currency_code: str, start_date_str: str, end_date_str: str):
    base_url = "https://bank.gov.ua/NBU_Exchange/exchange_site"
    query_params = {
        "start": start_date_str, "end": end_date_str,
        "valcode": currency_code, "sort": "exchangedate",
        "order": "desc", "json": ""
    }
    try:
        response = requests.get(base_url, params=query_params, timeout=10)
        response.raise_for_status()
        data = response.json()
        rates_dict = {}
        for item in data:
            date_obj = datetime.strptime(item['exchangedate'], "%d.%m.%Y")
            db_date_str = date_obj.strftime("%Y-%m-%d")
            rates_dict[db_date_str] = item['rate']
        return rates_dict
    except requests.exceptions.RequestException as e:
        logger.error(f"❌ Помилка масового запиту до НБУ: {e}")
        return {}

def fetch_privatbank_rate(currency_code: str, date_obj):
    pb_date_str = date_obj.strftime("%d.%m.%Y")
    db_date_str = date_obj.strftime("%Y-%m-%d")
    base_url = "https://api.privatbank.ua/p24api/exchange_rates"
    query_params = {"json": "", "date": pb_date_str}
    try:
        response = requests.get(base_url, params=query_params, timeout=10)
        response.raise_for_status()
        data = response.json()
        if 'exchangeRate' in data:
            for rate_info in data['exchangeRate']:
                if rate_info.get('currency') == currency_code:
                    return (currency_code, db_date_str, rate_info.get('saleRateNB'))
    except requests.exceptions.RequestException as e:
        logger.warning(f"⚠️ ПриватБанк API недоступний: {e}")
    return None

def process_missing_days_pb(missing_dates, currency_code):
    if not missing_dates:
        return []
    recovered_records = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        future_to_date = {executor.submit(fetch_privatbank_rate, currency_code, d): d for d in missing_dates}
        for future in concurrent.futures.as_completed(future_to_date):
            result = future.result()
            if result is not None:
                recovered_records.append(result)
    return recovered_records

def populate_historical_data_smart(currency_code: str, days: int = 365):
    logger.info(f"🚀 Завантаження {currency_code} за {days} днів...")
    today = datetime.now()
    start_date = today - timedelta(days=days)
    nbu_start = start_date.strftime("%Y%m%d")
    nbu_end = today.strftime("%Y%m%d")

    nbu_rates = fetch_nbu_period(currency_code, nbu_start, nbu_end)
    valid_records = []
    missing_dates = []

    for i in range(days + 1):
        current_date = start_date + timedelta(days=i)
        db_date_str = current_date.strftime("%Y-%m-%d")
        if db_date_str in nbu_rates:
            valid_records.append((currency_code, db_date_str, nbu_rates[db_date_str]))
        else:
            missing_dates.append(current_date)

    if missing_dates:
        recovered = process_missing_days_pb(missing_dates, currency_code)
        valid_records.extend(recovered)

    valid_records.sort(key=lambda x: x[1])

    if valid_records:
        insert_rates_bulk(valid_records)
        logger.info(f"✅ Збережено {len(valid_records)} записів {currency_code}!")

def smart_sync(currency_code: str):
    """Ця функція тепер живе тут, але буде доступна з api_client"""
    last_date = get_last_saved_date(currency_code)
    today = datetime.now()
    if last_date is None:
        populate_historical_data_smart(currency_code, 365)
    else:
        delta = (today - last_date).days
        if delta > 0:
            populate_historical_data_smart(currency_code, delta)
        else:
            logger.info(f"✅ Дані для {currency_code} актуальні.")