FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    LOG_LEVEL=INFO

WORKDIR /app

# Install system dependencies for OCR (Tesseract)
RUN apt-get update && apt-get install -y \
    tesseract-ocr \
    tesseract-ocr-eng \
    tesseract-ocr-spa \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install dependencies
COPY services/core/orchestration/orchestrator/requirements.txt requirements.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt && \
    rm requirements.txt

# Copy shared libraries and application code
COPY libs /app/libs
COPY services/core/shared /app/shared
COPY services/core/orchestration/orchestrator/app /app/app

# Create config directory
RUN mkdir -p /app/config

# Health check for Orchestrator
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8100/healthz || exit 1

# Expose port
EXPOSE 8100

# Run the Orchestrator
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8100", "--workers", "1"]