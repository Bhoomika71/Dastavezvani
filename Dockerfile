FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

RUN pip install uv

COPY backend/requirements.txt backend/requirements.txt
RUN uv pip install --system -r backend/requirements.txt

COPY backend backend
COPY frontend frontend
COPY data data

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000"]
