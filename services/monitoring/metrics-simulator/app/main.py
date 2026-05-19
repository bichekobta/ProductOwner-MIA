"""
Servicio de Simulación de Métricas para Observabilidad
Expone las 14 métricas esenciales con datos simulados realistas
"""

import asyncio
import random
import time
from datetime import datetime
from prometheus_client import Counter, Gauge, generate_latest, REGISTRY
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

app = FastAPI(title="Metrics Simulator", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================
# MÉTRICAS - Estado del Sistema
# ============================================
system_status = Gauge(
    "system_status",
    "Estado global del sistema (0=down, 1=healthy, 2=degraded)",
)

using_fallback = Gauge(
    "using_fallback",
    "Si el sistema está operando en modo fallback (0=false, 1=true)",
)

# ============================================
# MÉTRICAS - Agentes
# ============================================
agent_owner_up = Gauge(
    "agent_owner_up",
    "Disponibilidad del owner-agent (0=down, 1=up)",
)

agents_up_total = Gauge(
    "agents_up_total",
    "Número de agentes activos",
)

agents_down_total = Gauge(
    "agents_down_total",
    "Número de agentes no disponibles",
)

# ============================================
# MÉTRICAS - Latencia
# ============================================
orchestrator_request_duration_ms = Gauge(
    "orchestrator_request_duration_ms",
    "Tiempo promedio de respuesta del orchestrator en milisegundos",
)

rest_api_request_duration_ms = Gauge(
    "rest_api_request_duration_ms",
    "Tiempo promedio de respuesta del REST API en milisegundos",
)

# ============================================
# MÉTRICAS - Errores
# ============================================
orchestrator_errors_total = Counter(
    "orchestrator_errors_total",
    "Número total de errores en el orchestrator",
)

rest_api_errors_total = Counter(
    "rest_api_errors_total",
    "Número total de errores en el REST API",
)

# ============================================
# MÉTRICAS - Dependencias Críticas
# ============================================
vector_service_reachable = Gauge(
    "vector_service_reachable",
    "Si el vector-service es alcanzable (0=no, 1=sí)",
)

llm_service_reachable = Gauge(
    "llm_service_reachable",
    "Disponibilidad de al menos un servicio LLM (0=no, 1=sí)",
)

# ============================================
# MÉTRICAS - Recursos
# ============================================
container_cpu_usage_percent = Gauge(
    "container_cpu_usage_percent",
    "Uso de CPU por contenedor core en porcentaje",
)

container_memory_usage_mb = Gauge(
    "container_memory_usage_mb",
    "Consumo de memoria por contenedor core en megabytes",
)

# ============================================
# MÉTRICAS - Eventos
# ============================================
fallback_activations_total = Counter(
    "fallback_activations_total",
    "Cuántas veces el sistema entró en modo fallback",
)

agent_restart_total = Counter(
    "agent_restart_total",
    "Reinicios de agentes en el entorno local",
)


# ============================================
# SIMULACIÓN DE DATOS REALISTAS
# ============================================
def simulate_metrics():
    """Actualiza las métricas con valores simulados realistas"""
    
    # Estado del sistema: generalmente healthy, ocasionalmente degraded
    status_value = random.choices([1, 2], weights=[90, 10])[0]
    system_status.set(status_value)
    
    # Fallback: raramente activo
    using_fallback.set(random.choices([0, 1], weights=[95, 5])[0])
    
    # Agentes: owner generalmente up, otros agentes variados
    agent_owner_up.set(random.choices([0, 1], weights=[5, 95])[0])
    
    # Número de agentes: entre 3-5 up, 0-2 down
    agents_up = random.randint(3, 5)
    agents_down = random.randint(0, 2)
    agents_up_total.set(agents_up)
    agents_down_total.set(agents_down)
    
    # Latencia: valores realistas con variación
    orchestrator_latency = random.gauss(150, 30)  # Media 150ms, desv 30ms
    orchestrator_latency = max(50, min(500, orchestrator_latency))  # Limitar entre 50-500ms
    orchestrator_request_duration_ms.set(orchestrator_latency)
    
    rest_api_latency = random.gauss(120, 25)  # Media 120ms, desv 25ms
    rest_api_latency = max(40, min(400, rest_api_latency))  # Limitar entre 40-400ms
    rest_api_request_duration_ms.set(rest_api_latency)
    
    # Errores: incrementar ocasionalmente
    if random.random() < 0.1:  # 10% de probabilidad
        orchestrator_errors_total.inc(random.randint(1, 3))
    
    if random.random() < 0.08:  # 8% de probabilidad
        rest_api_errors_total.inc(random.randint(1, 2))
    
    # Dependencias: generalmente disponibles
    vector_service_reachable.set(random.choices([0, 1], weights=[3, 97])[0])
    llm_service_reachable.set(random.choices([0, 1], weights=[2, 98])[0])
    
    # Recursos: variación realista
    cpu_usage = random.gauss(45, 15)  # Media 45%, desv 15%
    cpu_usage = max(10, min(90, cpu_usage))  # Limitar entre 10-90%
    container_cpu_usage_percent.set(cpu_usage)
    
    memory_usage = random.gauss(512, 100)  # Media 512MB, desv 100MB
    memory_usage = max(200, min(1024, memory_usage))  # Limitar entre 200-1024MB
    container_memory_usage_mb.set(memory_usage)
    
    # Eventos: incrementar ocasionalmente
    if random.random() < 0.05:  # 5% de probabilidad
        fallback_activations_total.inc(1)
    
    if random.random() < 0.03:  # 3% de probabilidad
        agent_restart_total.inc(random.randint(1, 2))


# ============================================
# ENDPOINTS
# ============================================
@app.get("/metrics")
async def metrics():
    """Endpoint de métricas de Prometheus"""
    simulate_metrics()  # Actualizar métricas antes de exponerlas
    return Response(content=generate_latest(REGISTRY), media_type="text/plain")


@app.get("/health")
async def health():
    """Health check"""
    return {"status": "healthy", "service": "metrics-simulator"}


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "Metrics Simulator",
        "version": "1.0.0",
        "metrics_endpoint": "/metrics",
        "health_endpoint": "/health",
        "description": "Simula las 14 métricas esenciales de observabilidad",
    }


# ============================================
# INICIALIZACIÓN
# ============================================
if __name__ == "__main__":
    # Inicializar métricas con valores iniciales
    simulate_metrics()
    
    print("🚀 Metrics Simulator iniciado")
    print("📊 Métricas disponibles en: http://localhost:9091/metrics")
    print("❤️  Health check en: http://localhost:9091/health")
    
    uvicorn.run(app, host="0.0.0.0", port=9091)
