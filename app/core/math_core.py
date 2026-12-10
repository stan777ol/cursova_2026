import numpy as np
from pykalman import KalmanFilter
from app.utils.logger import logger
import datetime

import torch
import torch.nn as nn
import torch.optim as optim

# Новий імпорт від бекендера
from app.core.ml_prep import get_unified_ml_dataset


# 1. Багатовимірна LSTM
class CurrencyLSTM(nn.Module):
    def __init__(self, input_size, hidden_size=64, num_layers=2, output_size=1):
        super(CurrencyLSTM, self).__init__()
        self.hidden_size = hidden_size
        self.num_layers = num_layers

        self.lstm = nn.LSTM(input_size, hidden_size, num_layers, batch_first=True, dropout=0.2)
        self.fc = nn.Linear(hidden_size, output_size)

    def forward(self, x):
        h0 = torch.zeros(self.num_layers, x.size(0), self.hidden_size).requires_grad_()
        c0 = torch.zeros(self.num_layers, x.size(0), self.hidden_size).requires_grad_()
        out, _ = self.lstm(x, (h0.detach(), c0.detach()))
        out = self.fc(out[:, -1, :])
        return out


class CurrencyMathProcessor:

    def apply_kalman_filter(self, prices):
        logger.info("Запуск фільтра Калмана.")
        try:
            if len(prices) == 0: return []
            kf = KalmanFilter(
                transition_matrices=[1], observation_matrices=[1],
                initial_state_mean=prices[0], observation_covariance=0.01, transition_covariance=0.2
            )
            state_means, _ = kf.smooth(prices)
            return state_means.flatten().tolist()
        except Exception as e:
            logger.error(f"Помилка у фільтрі Калмана: {e}", exc_info=True)
            return []

    def calculate_polynomial_trend(self, prices, days):
        logger.info("Запуск розрахунку поліноміального тренду.")
        try:
            x = np.arange(len(prices))
            degree = 2 if days <= 7 else 3 if days <= 31 else 4
            coeffs = np.polyfit(x, prices, degree)
            poly = np.poly1d(coeffs)
            return poly(x).tolist()
        except Exception as e:
            logger.error(f"Помилка у тренді: {e}", exc_info=True)
            return []

    # 2. Оновлений LSTM для датасету з багатьма фічами
    def predict_lstm_multivariate(self, df_norm, target_col_idx=0, seq_length=10, predict_days=7, epochs=50):
        logger.info("Запуск багатовимірної LSTM.")

        # Фікс типів даних для PyTorch (зберігаємо твій попередній фікс)
        data = df_norm.astype('float32').values
        num_features = data.shape[1]

        if len(data) <= seq_length:
            return []

        # Формування вікон
        x_data, y_data = [], []
        for i in range(len(data) - seq_length):
            x_data.append(data[i:(i + seq_length), :])
            y_data.append(data[i + seq_length, target_col_idx])

        x_tensor = torch.tensor(np.array(x_data), dtype=torch.float32)
        y_tensor = torch.tensor(np.array(y_data), dtype=torch.float32).unsqueeze(-1)

        model = CurrencyLSTM(input_size=num_features)
        optimizer = optim.Adam(model.parameters(), lr=0.005)
        criterion = nn.MSELoss()

        model.train()
        for epoch in range(epochs):
            optimizer.zero_grad()
            outputs = model(x_tensor)
            loss = criterion(outputs, y_tensor)
            loss.backward()
            optimizer.step()

        model.eval()
        predictions_norm = []
        current_seq = data[-seq_length:, :].copy()

        with torch.no_grad():
            for _ in range(predict_days):
                seq_tensor = torch.tensor(current_seq, dtype=torch.float32).unsqueeze(0)
                pred_norm = model(seq_tensor).item()
                predictions_norm.append(pred_norm)

                new_step = current_seq[-1, :].copy()
                new_step[target_col_idx] = pred_norm
                current_seq = np.vstack((current_seq[1:, :], new_step))

        return predictions_norm

    # 3. Головний метод (Оновлено за документацією)
    def process(self, currency_code="USD", days=30, predict_days=7):
        try:
            # 1. Формуємо динамічну назву цільової колонки (наприклад, "EUR_Rate")
            target_currency_col = f"{currency_code}_Rate"

            # 2. Викликаємо датасет, передаючи конкретну валюту
            df_norm, min_vals, max_vals = get_unified_ml_dataset(currency_code=currency_code, days=days)

            # Перевірка на порожній датасет від бекенду
            if df_norm.empty:
                return {"error": "API недоступні або немає даних."}

            full_dates = df_norm.index.strftime('%Y-%m-%d').tolist()

            # 3. Тепер get_loc успішно знайде цільову колонку, бо база віддала саме її
            target_idx = df_norm.columns.get_loc(target_currency_col)

            # --- Прогноз LSTM ---
            lstm_preds_norm = self.predict_lstm_multivariate(df_norm, target_col_idx=target_idx,
                                                             predict_days=predict_days)

            # --- Денормалізація ---
            target_min = min_vals[target_currency_col]
            target_max = max_vals[target_currency_col]
            lstm_preds_real = [p * (target_max - target_min) + target_min for p in lstm_preds_norm]

            # --- Історія для графіка та Калмана ---
            history_norm = df_norm[target_currency_col].values
            history_real = [p * (target_max - target_min) + target_min for p in history_norm]

            exact_chart = self.apply_kalman_filter(history_real)
            trend_chart = self.calculate_polynomial_trend(exact_chart, days)

            # --- Генерація дат ---
            last_date = datetime.datetime.strptime(full_dates[-1], '%Y-%m-%d')
            future_dates = [(last_date + datetime.timedelta(days=i)).strftime('%Y-%m-%d') for i in
                            range(1, predict_days + 1)]

            return {
                "status": "success",
                "dates": full_dates,
                "exact_line": [round(p, 4) for p in exact_chart],
                "trend_line": [round(p, 4) for p in trend_chart],
                "lstm_future_dates": future_dates,
                "lstm_predictions": [round(p, 4) for p in lstm_preds_real]
            }
        except Exception as e:
            logger.critical(f"Збій: {e}", exc_info=True)
            return {"error": "Помилка розрахунків."}


# ==========================================
# БЛОК ЛОКАЛЬНОГО ТЕСТУВАННЯ
# ==========================================
def run_local_test():
    print("🚀 Запуск локального тестування мат-ядра...")

    # Створюємо таблицю макропоказників, якщо її раптом ще немає
    from app.db.database import init_macro_db
    init_macro_db()

    try:
        processor = CurrencyMathProcessor()
        print("🧠 Виклик методу process(). Звернення до ml_prep за даними...")

        # Тестуємо з динамічною валютою (наприклад, USD),
        # даємо 730 днів історії для навчання і просимо прогноз на 14 днів
        result = processor.process(currency_code="USD", days=365, predict_days=20)

        if "error" in result:
            print(f"❌ Помилка: {result['error']}")
            return

        print("✅ Розрахунки успішно завершено! Результати:")
        print(f" - Оброблено днів історії: {len(result['dates'])}")
        print(f" - Остання реальна дата: {result['dates'][-1]}")

        print(f"\n🔮 Прогноз LSTM на майбутнє ({len(result['lstm_future_dates'])} днів):")
        for date, price in zip(result['lstm_future_dates'], result['lstm_predictions']):
            print(f"   {date}: {price} ₴")

    except Exception as e:
        print(f"❌ Сталася помилка під час тестування: {e}")


if __name__ == "__main__":
    run_local_test()