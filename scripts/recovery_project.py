#!/usr/bin/env python3
"""
Recovery script para completar archivos faltantes de un proyecto.
Ejecuta el validator + finalizer manualmente.
"""

import sys
import os
import json
import requests
from pathlib import Path

PROJECT_ID = "b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f"
WORKSPACE_DIR = f"/workspace/{PROJECT_ID}"
DEVELOPER_AGENT_URL = "http://localhost:8202"

def trigger_recovery():
    """Dispara el endpoint de recovery del developer-agent."""
    
    print(f"🔄 Iniciando recovery para proyecto {PROJECT_ID}...")
    
    # Construir payload de recovery
    payload = {
        "project_id": PROJECT_ID,
        "workspace_path": WORKSPACE_DIR,
        "thread_id": f"recovery-{PROJECT_ID}",
        "force_validator": True,
        "force_finalizer": True,
        "recovery_mode": True
    }
    
    try:
        response = requests.post(
            f"{DEVELOPER_AGENT_URL}/v1/run",
            json=payload,
            timeout=600  # 10 minutos
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Recovery completado exitosamente")
            print(f"📊 Resultado: {json.dumps(result, indent=2)}")
            return True
        else:
            print(f"❌ Error en recovery: {response.status_code}")
            print(f"Respuesta: {response.text}")
            return False
            
    except requests.exceptions.Timeout:
        print("⏰ Timeout esperando respuesta del recovery")
        return False
    except Exception as e:
        print(f"❌ Error ejecutando recovery: {e}")
        return False

if __name__ == "__main__":
    success = trigger_recovery()
    sys.exit(0 if success else 1)
