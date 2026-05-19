FROM python:3.11-slim

WORKDIR /app

# Instalar dependencias del sistema
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copiar requirements
COPY services/data/embeddings-service/requirements.txt .

# Instalar dependencias Python con reintentos y timeout extendido
RUN pip install --no-cache-dir --retries 3 --default-timeout=100 -r requirements.txt

# Copiar código de la aplicación
COPY services/data/embeddings-service/app /app/app

# Variables de entorno
ENV TRANSFORMERS_CACHE=/app/models
ENV HF_HOME=/app/models
ENV EMBEDDING_MODEL=all-MiniLM-L6-v2

# Crear directorio de modelos
RUN mkdir -p /app/models && chmod 777 /app/models

# Exponer puerto
EXPOSE 8210

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=90s --retries=3 \
    CMD curl -f http://localhost:8210/health || exit 1

# Ejecutar aplicación (descargará modelo en primer inicio)
CMD ["python3", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8210"]
