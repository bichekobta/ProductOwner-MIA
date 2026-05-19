# ============================================
# Script para solucionar problema de montaje de volúmenes en Windows
# ============================================
# Este script copia los archivos de configuración a un directorio temporal
# sin espacios y crea un contenedor con el volumen montado correctamente

Write-Host "🔧 Solucionando problema de montaje de volúmenes en Windows..." -ForegroundColor Cyan

# Crear directorio temporal sin espacios
$tempDir = "$env:TEMP\ai-factory-prometheus-config"
Write-Host "`n📁 Creando directorio temporal: $tempDir" -ForegroundColor Yellow

if (Test-Path $tempDir) {
    Remove-Item -Recurse -Force $tempDir
}
New-Item -ItemType Directory -Path $tempDir | Out-Null

# Copiar archivos de configuración
Write-Host "📋 Copiando archivos de configuración..." -ForegroundColor Yellow
Copy-Item -Path "config\prometheus\*" -Destination $tempDir -Recurse -Force

Write-Host "✅ Archivos copiados" -ForegroundColor Green

# Detener Prometheus actual
Write-Host "`n🛑 Deteniendo Prometheus actual..." -ForegroundColor Yellow
docker-compose -f docker-compose.yml -f docker-compose.observability.yml --profile observability-full stop prometheus 2>&1 | Out-Null
docker-compose -f docker-compose.yml -f docker-compose.observability.yml --profile observability-full rm -f prometheus 2>&1 | Out-Null

# Crear contenedor con ruta absoluta
Write-Host "🚀 Creando contenedor con ruta absoluta..." -ForegroundColor Yellow

# Crear contenedor con ruta absoluta (sin backticks, usando comillas)
$tempDirEscaped = $tempDir -replace '\\', '/'
docker run -d --name ia-factory-prometheus --network ai-factory_ia-factory-network -p 9090:9090 -v "${tempDir}:/etc/prometheus:ro" -v ai-factory_prometheus-data:/prometheus prom/prometheus:v2.47.2 --config.file=/etc/prometheus/prometheus.yml --storage.tsdb.path=/prometheus --storage.tsdb.retention.time=15d --web.enable-lifecycle

Write-Host "`n✅ Prometheus iniciado con configuración alternativa" -ForegroundColor Green
Write-Host "`n📊 Verifica el estado:" -ForegroundColor Cyan
Write-Host "   docker ps --filter name=prometheus" -ForegroundColor White
Write-Host "`n🔗 Acceso:" -ForegroundColor Cyan
Write-Host "   http://localhost:9090" -ForegroundColor White

Write-Host "`n⚠️  NOTA: Este es un workaround temporal." -ForegroundColor Yellow
Write-Host "   Para una solución permanente, considera:" -ForegroundColor Yellow
Write-Host "   1. Mover el proyecto a una ruta sin espacios" -ForegroundColor White
Write-Host "   2. Usar WSL2 en lugar de Docker Desktop nativo" -ForegroundColor White
Write-Host "   3. Configurar Docker Desktop para compartir la unidad correctamente" -ForegroundColor White
