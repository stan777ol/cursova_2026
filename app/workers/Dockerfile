# Використовуємо slim версію для оптимізації розміру
FROM python:3.12-slim

WORKDIR /app

# Оптимізація кешування шарів
COPY worker_requirements.txt .
RUN pip install --no-cache-dir -r worker_requirements.txt

COPY ../../background_worker .

# DoD: stdout/stderr без буферизації
ENV PYTHONUNBUFFERED=1

CMD ["python", "main.py"]