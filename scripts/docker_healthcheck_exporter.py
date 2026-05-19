#!/usr/bin/env python3
"""
Docker Health Check Exporter for Prometheus
Exposes container health status as Prometheus metrics
"""

import os
import docker
import time
from prometheus_client import start_http_server, Gauge, REGISTRY

# Métricas de Prometheus
container_health_status = Gauge(
    'container_health_status',
    'Container health status (1=healthy, 0=unhealthy, -1=none)',
    ['container_name', 'container_id', 'service_name']
)

container_state = Gauge(
    'container_state',
    'Container state (1=running, 0=stopped)',
    ['container_name', 'container_id', 'service_name']
)

def get_service_name(container):
    """Extract service name from container labels"""
    labels = container.labels or {}
    return labels.get('com.docker.compose.service', 'unknown')

def update_container_metrics():
    """Update container health metrics"""
    client = docker.from_env()
    
    try:
        containers = client.containers.list(all=True)
        
        for container in containers:
            container_name = container.name
            container_id = container.id[:12]
            service_name = get_service_name(container)
            
            # Estado del contenedor (running/stopped)
            state = 1 if container.status == 'running' else 0
            container_state.labels(
                container_name=container_name,
                container_id=container_id,
                service_name=service_name
            ).set(state)
            
            # Estado de salud
            health_status = -1  # default: no health check
            if container.attrs.get('State', {}).get('Health'):
                health = container.attrs['State']['Health']
                status_str = health.get('Status', 'unknown')
                
                if status_str == 'healthy':
                    health_status = 1
                elif status_str == 'unhealthy':
                    health_status = 0
                # starting = -1 (default)
            
            container_health_status.labels(
                container_name=container_name,
                container_id=container_id,
                service_name=service_name
            ).set(health_status)
    
    except Exception as e:
        print(f"Error updating metrics: {e}")

def main():
    """Main function"""
    # Puerto donde escuchará el exporter
    port = int(os.getenv('EXPORTER_PORT', 8888))
    
    print(f"Starting Docker Health Check Exporter on port {port}")
    start_http_server(port)
    
    # Loop infinito actualizando métricas cada 15 segundos
    while True:
        update_container_metrics()
        time.sleep(15)

if __name__ == '__main__':
    main()
