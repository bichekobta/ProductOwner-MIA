FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

COPY services/data/configuration-service/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt && rm requirements.txt

COPY libs /app/libs
COPY services/data/configuration-service/app /app/app
COPY config /app/config

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8203"]
