FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

# Install dependencies
# Configure pip for better timeout and retry handling
ENV PIP_DEFAULT_TIMEOUT=100 \
    PIP_RETRIES=5 \
    PIP_TIMEOUT=100

# Upgrade pip first for better reliability
RUN pip install --upgrade pip

COPY services/anthropic/requirements.txt requirements.txt
# Install with increased timeout and retries
RUN pip install --no-cache-dir --timeout=100 --retries=5 -r requirements.txt && rm requirements.txt

# Copy application code
COPY services/anthropic/app /app/app

# Create empty shared directory
RUN mkdir -p /app/shared

# Expose port
EXPOSE 8005

# Run the application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8005"]

