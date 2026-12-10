import logging
import sys
import os
import platform
from logging.handlers import RotatingFileHandler


def setup_logger():
    app_logger = logging.getLogger("BBMS_Logger")
    app_logger.setLevel(logging.DEBUG)

    formatter = logging.Formatter('%(asctime)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s')

    # РОЗУМНИЙ ШЛЯХ ДЛЯ ЗБЕРЕЖЕННЯ ЛОГІВ
    app_name = "BBMS_Forecast"

    if platform.system() == "Windows":
        # Ховаємо в C:\Users\Ім'я\AppData\Roaming\BBMS_Forecast
        base_dir = os.path.join(os.environ.get("APPDATA", ""), app_name)
    else:
        # Для Mac/Linux ховаємо в ~/.BBMS_Forecast (прихована папка)
        base_dir = os.path.join(os.path.expanduser("~"), f".{app_name.lower()}")

    # Створюємо цю папку, якщо її ще немає
    os.makedirs(base_dir, exist_ok=True)

    log_file_path = os.path.join(base_dir, 'app.log')

    # File Handler
    file_handler = RotatingFileHandler(
        log_file_path,
        maxBytes=5 * 1024 * 1024,
        backupCount=1,
        encoding='utf-8'
    )
    file_handler.setFormatter(formatter)

    # Console Handler (щоб ви бачили логи в PyCharm)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)

    if not app_logger.handlers:
        app_logger.addHandler(file_handler)
        app_logger.addHandler(console_handler)

    return app_logger


logger = setup_logger()