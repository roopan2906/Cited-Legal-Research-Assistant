# Backend image for the Cited Legal Research Assistant.
FROM python:3.11-slim

# Prevent Python from writing .pyc files and buffering logs.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install dependencies first for better layer caching.
COPY backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Copy the application code.
COPY backend/ /app/backend/
COPY data/ /app/data/

# Use a file-based SQLite DB inside the container. Override DATABASE_URL and
# RAW_DATA_DIR via environment (see docker-compose.yml) for persistence.
ENV DATABASE_URL=sqlite:////app/legal_assistant.db \
    RAW_DATA_DIR=/app/data/raw \
    HOST=0.0.0.0 \
    PORT=8000

EXPOSE 8000

# Start the API. The app creates its tables on startup; ingestion is run via
# the compose entrypoint so the corpus is ready before serving traffic.
CMD ["sh", "-c", "python -m backend.app.ingest >/dev/null 2>&1 || true; uvicorn backend.app.main:app --host ${HOST} --port ${PORT}"]
