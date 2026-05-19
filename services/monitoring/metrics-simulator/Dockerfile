FROM python:3.11-slim

WORKDIR /app

# Instalar dependencias
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copiar código
COPY app/ ./app/

# Exponer puerto
EXPOSE 9091

# Comando de inicio
CMD ["python", "-m", "app.main"]
