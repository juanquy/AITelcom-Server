FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY services/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY services/requirements.plugins.txt /app/requirements.plugins.txt
RUN pip install --no-cache-dir -r /app/requirements.plugins.txt

COPY services /app/services

EXPOSE 8080

CMD ["uvicorn", "services.server.main:app", "--host", "0.0.0.0", "--port", "8080"]

