FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY services/requirements.txt /app/requirements.txt
RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY services /app/services

EXPOSE 8080

CMD ["uvicorn", "services.server.main:app", "--host", "0.0.0.0", "--port", "8080"]

