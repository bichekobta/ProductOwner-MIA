#!/bin/bash
# Reconstruye imágenes sin cache y limpia imágenes huérfanas
# Lee del .env para configurar los overrides correctos

set -e

# ============================================
# Load .env file
# ============================================
if [ -f .env ]; then
    # Exportar todas las variables del .env
    export $(cat .env | grep -v '^#' | grep -v '^$' | xargs)
    echo "✅ Variables cargadas desde .env"
else
    echo "❌ Error: archivo .env no encontrado"
    exit 1
fi

# ============================================
# Determinar environment y archivos compose
# ============================================
ENVIRONMENT=${ENVIRONMENT:-production}

# Detectar si docker compose (nuevo) o docker-compose (antiguo) está disponible
if command -v docker &> /dev/null && docker compose version &> /dev/null; then
    COMPOSE_CMD="docker compose"
    echo "✅ Usando: docker compose (integrado)"
elif command -v docker-compose &> /dev/null; then
    COMPOSE_CMD="docker-compose"
    echo "✅ Usando: docker-compose (standalone)"
else
    echo "❌ Error: ni 'docker compose' ni 'docker-compose' encontrados"
    exit 1
fi

case "$ENVIRONMENT" in
    dev)
        echo "📝 Ambiente: DEVELOPMENT"
        COMPOSE_CMD="$COMPOSE_CMD -f docker-compose.yml -f docker-compose.dev.yml"
        ;;
    qa)
        echo "📝 Ambiente: QA"
        COMPOSE_CMD="$COMPOSE_CMD -f docker-compose.yml -f docker-compose.qa.yml"
        ;;
    production)
        echo "📝 Ambiente: PRODUCTION"
        COMPOSE_CMD="$COMPOSE_CMD -f docker-compose.yml -f docker-compose.prod.yml"
        ;;
    *)
        echo "⚠️  Ambiente desconocido: $ENVIRONMENT (usando default)"
        COMPOSE_CMD="$COMPOSE_CMD -f docker-compose.yml"
        ;;
esac

echo "📋 Comando: $COMPOSE_CMD"

# ============================================
# Limpieza y reconstrucción
# ============================================
echo "🧹 Limpiando imágenes huérfanas..."
docker image prune -af

echo "⬇️  Deteniendo contenedores..."
$COMPOSE_CMD down

echo "🔨 Reconstruyendo imágenes sin cache..."
$COMPOSE_CMD build

echo "🚀 Levantando contenedores..."
$COMPOSE_CMD up -d

echo "📊 Espacio usado por Docker:"
docker system df

echo "✅ ¡Listo!"
echo "📝 Ambiente: $ENVIRONMENT"

