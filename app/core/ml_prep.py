import pandas as pd
import logging
from app.db.database import get_data_for_math_pandas, get_macro_for_pandas
from typing import Tuple, Dict

logger = logging.getLogger(__name__)


def get_unified_ml_dataset(currency_code: str = 'USD', days: int = 365) -> Tuple[pd.DataFrame, Dict[str, float], Dict[str, float]]:
    """
    Повертає нормалізований DataFrame та параметри нормалізації для де-нормалізації прогнозів.
    Тепер функція динамічно завантажує обрану валюту.
    """
    try:
        # Створюємо динамічну назву колонки (наприклад, "CZK_Rate")
        target_col_name = f"{currency_code}_Rate"

        # Тягнемо з бази саме ту валюту, яку попросив інтерфейс
        df_target = get_data_for_math_pandas(currency_code, days).rename(columns={'rate': target_col_name})

        df_btc = get_macro_for_pandas('Bitcoin', days).rename(columns={'value': 'Bitcoin_Price'})
        df_oil = get_macro_for_pandas('Crude_Oil', days).rename(columns={'value': 'Crude_Oil'})
        df_wheat = get_macro_for_pandas('Wheat', days).rename(columns={'value': 'Wheat_Price'})
        df_fed = get_macro_for_pandas('US_Fed_Rate', days).rename(columns={'value': 'US_Fed_Rate'})

        # Додаємо динамічний датафрейм валюти замість захардкодженого df_usd
        dfs = [df_target, df_btc, df_oil, df_wheat]
        if not df_fed.empty:
            dfs.append(df_fed)

        df_merged = pd.concat(dfs, axis=1, sort=False).sort_index()
        df_merged = df_merged[~df_merged.index.duplicated(keep='first')].asfreq('D')
        df_merged.ffill(inplace=True)
        df_merged.bfill(inplace=True)

        min_vals = df_merged.min().to_dict()
        max_vals = df_merged.max().to_dict()

        df_normalized = (df_merged - df_merged.min()) / (df_merged.max() - df_merged.min())
        df_normalized.fillna(0, inplace=True)

        logger.info(f"✅ Датасет готовий для {currency_code}. Розмірність: {df_normalized.shape}")

        return df_normalized, min_vals, max_vals

    except Exception as e:
        logger.error(f"❌ Помилка: {e}")
        return pd.DataFrame(), {}, {}


if __name__ == "__main__":
    # Тепер отримуємо три значення замість одного
    df, min_vals, max_vals = get_unified_ml_dataset(currency_code='USD', days=365)

    if not df.empty:
        print("\n--- ПЕРЕВІРКА ДАНИХ ---")
        print(f"Отримано датасет розміром: {df.shape}")

        # Перевірка на прикладі першої колонки (USD_Rate)
        col = 'USD_Rate'
        sample_val = df.iloc[-1][col]  # Беремо останнє значення (воно має бути 1.0)

        # Формула розшифровки
        real_val = sample_val * (max_vals[col] - min_vals[col]) + min_vals[col]

        print(f"\nПриклад для {col}:")
        print(f"Нормалізоване значення: {sample_val:.4f}")
        print(f"Реальне значення (розраховане): {real_val:.4f}")
        print(f"Діапазон даних: {min_vals[col]:.2f} - {max_vals[col]:.2f}")

        print("\n--- СЛОВНИК MIN_VALS (для фронтенду) ---")
        print(min_vals)