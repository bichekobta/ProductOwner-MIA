# ============================================
# Script para levantar el stack de observabilidad
# ============================================

Write-Host "🚀 Levantando stack de observabilidad..." -ForegroundColor Cyan

# Verificar que Docker está corriendo
Write-Host "`n📋 Verificando Docker..." -ForegroundColor Yellow
try {
    docker ps | Out-Null
    Write-Host "✅ Docker está corriendo" -ForegroundColor Green
} catch {
    Write-Host "❌ Docker no está corriendo. Por favor inicia Docker Desktop primero." -ForegroundColor Red
    exit 1
}

# Opción: PROD (completo) o DEV (lite)
$opcion = Read-Host "`n¿Qué stack quieres levantar? (1=PROD completo, 2=DEV lite) [1]"
if ([string]::IsNullOrWhiteSpace($opcion)) {
    $opcion = "1"
}

if ($opcion -eq "1") {
    Write-Host "`n📊 Levantando stack PROD completo (Prometheus + Grafana)..." -ForegroundColor Cyan
    docker-compose -f docker-compose.yml -f docker-compose.observability.yml --profile observability-full up -d
    
    Write-Host "`n✅ Stack PROD levantado!" -ForegroundColor Green
    Write-Host "`n🔗 Accesos:" -ForegroundColor Yellow
    Write-Host "   - Prometheus: http://localhost:9090" -ForegroundColor White
    Write-Host "   - Grafana: http://localhost:3001" -ForegroundColor White
    Write-Host "   - Dashboard Observability Lite: http://localhost:3001/d/observability-lite" -ForegroundColor White
    Write-Host "`n⏳ Espera 30 segundos para que los servicios estén listos..." -ForegroundColor Yellow
} else {
    Write-Host "`n📊 Levantando stack DEV lite (solo Prometheus)..." -ForegroundColor Cyan
    docker-compose -f docker-compose.yml -f docker-compose.observability.lite.yml --profile observability-lite up -d
    
    Write-Host "`n✅ Stack DEV lite levantado!" -ForegroundColor Green
    Write-Host "`n🔗 Accesos:" -ForegroundColor Yellow
    Write-Host "   - Prometheus: http://localhost:9090" -ForegroundColor White
    Write-Host "`n⚠️  Nota: DEV lite no incluye Grafana. Para ver dashboards, usa PROD." -ForegroundColor Yellow
    Write-Host "`n⏳ Espera 30 segundos para que Prometheus esté listo..." -ForegroundColor Yellow
}

Write-Host "`n📊 Para ver el estado de los contenedores:" -ForegroundColor Cyan
Write-Host "   docker ps --filter 'name=prometheus' --filter 'name=grafana'" -ForegroundColor White

Write-Host "`n📝 Para ver logs:" -ForegroundColor Cyan
Write-Host "   docker logs ia-factory-prometheus -f" -ForegroundColor White
if ($opcion -eq "1") {
    Write-Host "   docker logs ia-factory-grafana -f" -ForegroundColor White
}
