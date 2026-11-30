FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

# Install dependencies first so Docker can cache this layer.
COPY backend/requirements.txt backend/requirements.txt

RUN pip install --default-timeout=120 --retries=10 -r backend/requirements.txt

COPY backend backend
COPY frontend frontend
COPY data data

EXPOSE 8000
# Starts without any API key; AI features then show a "key not set" message.
CMD ["uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000"]
