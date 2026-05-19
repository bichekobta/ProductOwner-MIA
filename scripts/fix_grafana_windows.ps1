# ============================================
# Script para solucionar problema de montaje de volúmenes en Windows para Grafana
# ============================================

Write-Host "🔧 Solucionando problema de montaje de volúmenes en Windows para Grafana..." -ForegroundColor Cyan

# Crear directorio temporal sin espacios
$tempDir = "$env:TEMP\ai-factory-grafana-config"
Write-Host "`n📁 Creando directorio temporal: $tempDir" -ForegroundColor Yellow

if (Test-Path $tempDir) {
    Remove-Item -Recurse -Force $tempDir
}
New-Item -ItemType Directory -Path $tempDir | Out-Null
New-Item -ItemType Directory -Path "$tempDir\dashboards" | Out-Null
New-Item -ItemType Directory -Path "$tempDir\datasources" | Out-Null

# Copiar archivos de configuración
Write-Host "📋 Copiando archivos de configuración..." -ForegroundColor Yellow
Copy-Item -Path "config\grafana\dashboards\*" -Destination "$tempDir\dashboards" -Recurse -Force
Copy-Item -Path "config\grafana\datasources\*" -Destination "$tempDir\datasources" -Recurse -Force

Write-Host "✅ Archivos copiados" -ForegroundColor Green

# Detener Grafana actual
Write-Host "`n🛑 Deteniendo Grafana actual..." -ForegroundColor Yellow
docker stop ia-factory-grafana 2>&1 | Out-Null
docker rm ia-factory-grafana 2>&1 | Out-Null

# Obtener variables de entorno
$adminUser = if ($env:GRAFANA_ADMIN_USER) { $env:GRAFANA_ADMIN_USER } else { "admin" }
$adminPass = if ($env:GRAFANA_ADMIN_PASSWORD) { $env:GRAFANA_ADMIN_PASSWORD } else { "admin_yas" }

Write-Host "🚀 Creando contenedor con ruta absoluta..." -ForegroundColor Yellow

# Crear contenedor con rutas absolutas
$tempDirEscaped = $tempDir -replace '\\', '/'
docker run -d `
  --name ia-factory-grafana `
  --network ai-factory_ia-factory-network `
  -p 3001:3000 `
  -v "${tempDir}/dashboards:/etc/grafana/provisioning/dashboards:ro" `
  -v "${tempDir}/datasources:/etc/grafana/provisioning/datasources:ro" `
  -v ai-factory_grafana-data:/var/lib/grafana `
  -e GF_SECURITY_ADMIN_USER=$adminUser `
  -e GF_SECURITY_ADMIN_PASSWORD=$adminPass `
  -e GF_USERS_ALLOW_SIGN_UP=false `
  -e GF_SERVER_ROOT_URL="" `
  -e GF_SERVER_SERVE_FROM_SUB_PATH=true `
  -e GF_SERVER_PROTOCOL=http `
  -e GF_LOG_LEVEL=info `
  -e GF_SECURITY_COOKIE_SECURE=false `
  -e GF_SECURITY_COOKIE_SAMESITE=lax `
  -e GF_SECURITY_COOKIE_HTTPONLY=false `
  grafana/grafana:10.2.0

Write-Host "`n✅ Grafana iniciado con configuración alternativa" -ForegroundColor Green
Write-Host "`n📊 Verifica el estado:" -ForegroundColor Cyan
Write-Host "   docker ps --filter name=grafana" -ForegroundColor White
Write-Host "`n🔗 Acceso:" -ForegroundColor Cyan
Write-Host "   http://localhost:3001" -ForegroundColor White
Write-Host "   Usuario: $adminUser" -ForegroundColor White
Write-Host "   Contraseña: $adminPass" -ForegroundColor White

Write-Host "`n⚠️  NOTA: Este es un workaround temporal." -ForegroundColor Yellow
Write-Host "   Para una solución permanente, considera:" -ForegroundColor Yellow
Write-Host "   1. Mover el proyecto a una ruta sin espacios" -ForegroundColor White
Write-Host "   2. Usar WSL2 en lugar de Docker Desktop nativo" -ForegroundColor White
Write-Host "   3. Configurar Docker Desktop para compartir la unidad correctamente" -ForegroundColor White
