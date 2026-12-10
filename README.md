<p align="center">
  <img src="assets/banner.png" alt="BBMS Currency Forecast Analyzer Banner" width="650" style="border-radius: 10px;">
</p>

<h1 align="center">BBMS — Аналізатор та Прогноз Курсу Валют 📈💵</h1>

<p align="center">
  <i>Кросплатформний десктопний додаток для аналізу історичних фінансових даних та прогнозування курсів валют за допомогою методів обчислювальної математики. <br>Проєкт реалізовано в рамках курсу чисельних методів.</i>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/PyQt6-UI_Framework-41CD52?style=for-the-badge&logo=qt&logoColor=white" alt="PyQt6">
  <img src="https://img.shields.io/badge/SQLite-Database-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite">
  <img src="https://img.shields.io/badge/GitHub_Actions-CI/CD-2088FF?style=for-the-badge&logo=github-actions&logoColor=white" alt="GitHub Actions">
</p>

---

## ⚡️ Швидкий запуск на Windows (Без встановлення Python)

Завдяки автоматизованій збірці **CI/CD через GitHub Actions**, ви можете скачати вже готовий додаток:

1. Перейдіть у вкладку **[Actions](../../actions)** цього репозиторію.
2. Оберіть останню успішну збірку **Build Windows EXE** (із зеленою галочкою ✅).
3. У самому низу сторінки в розділі **Artifacts** завантажте архів `CurrencyForecast-Windows-EXE`.
4. Розпакуйте його та запустіть файл `CurrencyForecast.exe`.

---

## 🧮 Використані чисельні методи

Для аналізу ринку та прогнозування в математичне ядро додатка інтегровано:

| Метод | Математична основа | Призначення в додатку |
| :--- | :--- | :--- |
| **Метод найменших квадратів (МНК)** | Побудова лінійної функції тренду $y = ax + b$ | Виявлення загального напрямку руху курсу та побудова прогнозів на майбутнє |
| **Кубічні сплайни** | Інтерполяція кубічними поліномами | Побудова плавних та деталізованих графіків коливань валюти між відомими точками |
| **Формула Сімпсона** | Чисельне інтегрування параболічним методом | Обчислення точного середньозваженого значення курсу за обраний історичний період |

---

## 📂 Структура проєкту

Проєкт структуровано згідно зі стандартами модульного програмування:
* `main.py` — головна точка входу, запуск графічного інтерфейсу на PyQt6.
* `database.py` — логіка роботи з локальною базою даних SQLite (`currency_db.sqlite`).
* `math_core.py` — обчислювальне ядро (алгоритми МНК, кубічних сплайнів та інтегрування).
* `api_client.py` — модуль для автоматичної синхронізації та оновлення актуальних курсів валют.
* `.github/workflows/build.yml` — конфігурація хмарної збірки додатка під Windows.

---

## 🚀 Як запустити локально (Для розробників)

Для розгортання проєкту на власному комп'ютері виконайте такі кроки в терміналі:

```bash
# 1. Клонуємо репозиторій
git clone https://github.com/bremboos/course-if-valuet.git
cd course-if-valuet

# 2. Створюємо та активуємо віртуальне оточення
python -m venv venv
source venv/bin/activate  # Для macOS/Linux
# venv\Scripts\activate  # Для Windows

# 3. Встановлюємо необхідні залежності
pip install -r worker_requirements.txt

# 4. Запускаємо програму
python main.py
```

---

## 👥 Команда розробників

* **Boreiko Roman** ([@bremboos](https://github.com/bremboos)) — Team Lead / DevOps / Архітектура проєкту 🛠️
* **Bublyk Stanislav** ([@stan777ol](https://github.com/stan777ol)) — Математичні моделі & Обчислення 🧮
* **Meleniuk Oleh** ([@Zimocod](https://github.com/Zimocod)) — Data Engineering & Робота з БД SQLite 🗄️
* **Shalko Damian** ([@DEMICHR](https://github.com/DEMICHR)) — UI/UX Дизайн & Інтерфейс PyQt6 🎨
