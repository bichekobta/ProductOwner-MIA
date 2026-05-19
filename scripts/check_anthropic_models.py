#!/usr/bin/env python3
"""
Script para verificar qué modelos de Anthropic están disponibles en tu cuenta.

Uso:
    python scripts/check_anthropic_models.py
    
O con token explícito:
    ANTHROPIC_API_KEY=tu-token python scripts/check_anthropic_models.py
"""

import os
import sys
from typing import Dict, List, Optional

try:
    from anthropic import Anthropic
except ImportError:
    print("❌ Error: No se encontró el paquete 'anthropic'")
    print("   Instala con: pip install anthropic")
    sys.exit(1)


# Lista de modelos conocidos de Anthropic para probar
KNOWN_MODELS = [
    # Claude Sonnet 4 (más reciente)
    "claude-sonnet-4-20250514",
    "claude-4-sonnet-20250514",  # Variante posible del nombre
    "claude-4-5-sonnet-20250514",  # Otra variante posible
    
    # Claude 3.5 Sonnet
    "claude-3-5-sonnet-20241022",
    "claude-3-5-sonnet-20240620",
    
    # Claude 3 Opus
    "claude-3-opus-20240229",
    
    # Claude 3 Sonnet
    "claude-3-sonnet-20240229",
    
    # Claude 3 Haiku
    "claude-3-haiku-20240307",
    "claude-3-haiku-20240229",
    
    # Claude 2.x
    "claude-2.1",
    "claude-2.0",
    
    # Claude Instant
    "claude-instant-1.2",
    "claude-instant-1.1",
]


def test_model(client: Anthropic, model: str) -> Dict[str, any]:
    """
    Prueba si un modelo está disponible haciendo una llamada simple.
    
    Returns:
        Dict con 'available' (bool), 'error' (str opcional), 'model_returned' (str opcional)
    """
    try:
        # Hacer una llamada muy simple y rápida (1 token de salida)
        response = client.messages.create(
            model=model,
            max_tokens=1,
            messages=[
                {
                    "role": "user",
                    "content": "Hi"
                }
            ]
        )
        
        # Si llegamos aquí, el modelo está disponible
        return {
            "available": True,
            "model_returned": response.model,
            "error": None
        }
    except Exception as e:
        error_str = str(e)
        
        # Errores comunes que indican modelo no disponible
        if "not found" in error_str.lower() or "invalid model" in error_str.lower():
            return {
                "available": False,
                "error": "Model not found",
                "model_returned": None
            }
        elif "authentication" in error_str.lower() or "unauthorized" in error_str.lower():
            return {
                "available": False,
                "error": "Authentication error",
                "model_returned": None
            }
        else:
            # Otro tipo de error (puede ser rate limit, etc.)
            return {
                "available": False,
                "error": error_str[:100],  # Limitar longitud
                "model_returned": None
            }


def main():
    """Función principal."""
    print("=" * 70)
    print("🔍 Verificación de Modelos Disponibles de Anthropic")
    print("=" * 70)
    print()
    
    # Obtener API key
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("❌ Error: No se encontró ANTHROPIC_API_KEY")
        print()
        print("💡 Soluciones:")
        print("   1. Exporta la variable: export ANTHROPIC_API_KEY=tu-token")
        print("   2. O pásala al ejecutar: ANTHROPIC_API_KEY=tu-token python scripts/check_anthropic_models.py")
        print("   3. O créala en un archivo .env y cárgala")
        sys.exit(1)
    
    # Inicializar cliente
    try:
        client = Anthropic(api_key=api_key)
        print(f"✅ Cliente Anthropic inicializado")
        print(f"   Token: {api_key[:10]}...{api_key[-4:]}")
        print()
    except Exception as e:
        print(f"❌ Error al inicializar cliente: {e}")
        sys.exit(1)
    
    # Probar cada modelo
    print(f"🔎 Probando {len(KNOWN_MODELS)} modelos conocidos...")
    print()
    
    available_models = []
    unavailable_models = []
    error_models = []
    
    for i, model in enumerate(KNOWN_MODELS, 1):
        print(f"[{i}/{len(KNOWN_MODELS)}] Probando: {model}...", end=" ", flush=True)
        
        result = test_model(client, model)
        
        if result["available"]:
            print("✅ DISPONIBLE")
            available_models.append({
                "model": model,
                "model_returned": result["model_returned"]
            })
        else:
            if result["error"] == "Model not found":
                print("❌ No disponible")
                unavailable_models.append(model)
            else:
                print(f"⚠️  Error: {result['error']}")
                error_models.append({
                    "model": model,
                    "error": result["error"]
                })
    
    # Mostrar resultados
    print()
    print("=" * 70)
    print("📊 RESULTADOS")
    print("=" * 70)
    print()
    
    if available_models:
        print(f"✅ Modelos DISPONIBLES ({len(available_models)}):")
        print()
        for item in available_models:
            model_name = item["model"]
            returned = item.get("model_returned", model_name)
            if returned != model_name:
                print(f"   • {model_name} (retorna: {returned})")
            else:
                print(f"   • {model_name}")
        print()
    else:
        print("⚠️  No se encontraron modelos disponibles")
        print()
    
    if unavailable_models:
        print(f"❌ Modelos NO DISPONIBLES ({len(unavailable_models)}):")
        for model in unavailable_models:
            print(f"   • {model}")
        print()
    
    if error_models:
        print(f"⚠️  Modelos con ERRORES ({len(error_models)}):")
        for item in error_models:
            print(f"   • {item['model']}: {item['error']}")
        print()
    
    # Recomendación
    if available_models:
        print("=" * 70)
        print("💡 RECOMENDACIÓN")
        print("=" * 70)
        print()
        
        # Buscar el modelo más reciente disponible
        latest = available_models[0]["model"]
        print(f"   Modelo recomendado: {latest}")
        print()
        print("   Para usarlo, actualiza la configuración con:")
        print(f'   CLAUDE_MODEL={latest}')
        print(f'   CLAUDE_DEFAULT_MODEL={latest}')
        print()
    
    print("=" * 70)


if __name__ == "__main__":
    main()

