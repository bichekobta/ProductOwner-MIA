FROM python:3.11-slim

WORKDIR /app

# Install dependencies
RUN pip install --no-cache-dir docker prometheus-client

# Copy the exporter script
COPY scripts/docker_healthcheck_exporter.py /app/exporter.py

# Expose metrics port
EXPOSE 8888

# Run the exporter
CMD ["python", "/app/exporter.py"]
