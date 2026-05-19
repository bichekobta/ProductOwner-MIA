"""
Locust Load Test para LLM Gateway - Gemini 2.5 Flash

Este archivo contiene pruebas de carga para el LLM Gateway,
específicamente usando solo Gemini 2.5 Flash como proveedor.

Uso:
    # Activar entorno virtual
    source venv/bin/activate
    
    # Ejecutar con interfaz web (puerto 8089)
    # Acceso local: http://localhost:8089
    # Acceso remoto: https://aifactory.api-ux.com/locust/
    locust -f tests/locustfile.py --host=http://localhost:8082
    
    # Ejecutar sin interfaz web (headless)
    locust -f tests/locustfile.py --host=http://localhost:8082 --headless -u 10 -r 2 -t 60s
    
    # Ejecutar con configuración específica
    locust -f tests/locustfile.py --host=http://localhost:8082 -u 50 -r 5 -t 5m
    
    # Ejecutar accesible desde fuera (para usar con nginx reverse proxy)
    # El host debe ser la URL interna del gateway (localhost:8082 o llm-gateway:8000)
    locust -f tests/locustfile.py --host=http://localhost:8082 --web-host=0.0.0.0
"""

from locust import HttpUser, task, between, events
from locust.contrib.fasthttp import FastHttpUser
import json
import random
import time
import logging

# Configuración de logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Modelos objetivo (mezcla de cloud y on-prem)
TARGETS = [
    {"model": "gemini-2.5-flash", "provider": "gemini"},
    {"model": "unsloth/Meta-Llama-3.1-8B-Instruct-bnb-4bit", "provider": None},  # dejar que el gateway rote (mapped a vllm)
]

# Límites de tokens por modelo para evitar 400 en modelos con contexto corto
MODEL_LIMITS = {
    "gemini-2.5-flash": {"short": 500, "medium": 1000, "long": 2000, "fast": 500},
    "unsloth/Meta-Llama-3.1-8B-Instruct-bnb-4bit": {
        "short": 256,
        "medium": 512,
        "long": 768,
        "fast": 256,
    },
}

# Prompts de prueba variados para simular uso real
TEST_PROMPTS = [
    "Explica qué es la inteligencia artificial en 3 párrafos.",
    "Escribe un resumen de las mejores prácticas de desarrollo de software.",
    "¿Cuáles son las ventajas y desventajas de usar microservicios?",
    "Describe el proceso de CI/CD en desarrollo de software.",
    "¿Qué es el patrón de diseño Singleton y cuándo debería usarse?",
    "Explica la diferencia entre REST y GraphQL.",
    "¿Cómo funciona el sistema de caché en aplicaciones web?",
    "Describe los principios SOLID de programación orientada a objetos.",
    "¿Qué es la arquitectura de microservicios y cuáles son sus beneficios?",
    "Explica cómo funciona el protocolo HTTP/2.",
    "¿Cuáles son las mejores prácticas para manejar errores en APIs?",
    "Describe el concepto de inmutabilidad en programación funcional.",
    "¿Qué es el event sourcing y cuándo es útil?",
    "Explica cómo funciona el sistema de autenticación JWT.",
    "¿Qué son los circuit breakers y por qué son importantes?",
]


class LLMGatewayUser(HttpUser):
    """
    Usuario de Locust que simula llamadas al LLM Gateway.
    
    Configurado para usar específicamente Gemini 2.5 Flash.
    """
    
    # Tiempo de espera entre tareas (1-3 segundos)
    wait_time = between(1, 3)
    
    # Host por defecto (se puede sobrescribir con --host)
    host = "http://localhost:8082"
    
    def on_start(self):
        """Se ejecuta cuando un usuario virtual inicia."""
        logger.info("🚀 Usuario virtual iniciado")
        # Verificar que el servicio está disponible
        try:
            response = self.client.get("/health", name="Health Check")
            if response.status_code == 200:
                health_data = response.json()
                logger.info(f"✅ Gateway saludable - Estado: {health_data.get('status')}")
                providers = health_data.get('providers', {})
                for p in ["gemini", "vllm"]:
                    if p in providers:
                        ps = providers[p]
                        logger.info(
                            f"   {p}: {ps.get('status')} (Circuit Breaker: {ps.get('circuit_breaker')})"
                        )
            else:
                logger.warning(f"⚠️ Gateway retornó status {response.status_code}")
        except Exception as e:
            logger.error(f"❌ Error al verificar health: {e}")

    def pick_target(self):
        """Elegir modelo/proveedor por request para repartir carga."""
        target = random.choice(TARGETS)
        return target["model"], target.get("provider")
    
    def max_tokens_for(self, model: str, kind: str, default: int) -> int:
        limits = MODEL_LIMITS.get(model, {})
        return limits.get(kind, default)
    
    @task(3)
    def chat_completion_short(self):
        """
        Tarea: Completar chat con prompt corto.
        Peso: 3 (se ejecuta 3 veces más frecuentemente)
        """
        prompt = random.choice(TEST_PROMPTS[:5])  # Prompts más cortos
        model, provider = self.pick_target()
        
        payload = {
            "model": model,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 0.7,
            "max_tokens": self.max_tokens_for(model, "short", 500),
            # provider: only set if explicitly forced
            **({"provider": provider} if provider else {})
        }
        
        with self.client.post(
            "/chat/completions",
            json=payload,
            name=f"Chat Completion (Short) - {model}",
            catch_response=True
        ) as response:
            if response.status_code == 200:
                data = response.json()
                provider_used = data.get("provider", "unknown")
                cached = data.get("cached", False)
                
                # Validar que se usó el proveedor correcto
                if provider and provider_used != provider:
                    response.failure(
                        f"Provider incorrecto: esperado {provider}, obtenido {provider_used}"
                    )
                else:
                    usage = data.get("usage", {})
                    total_tokens = usage.get("total_tokens", 0)
                    response.success()
                    if random.random() < 0.1:
                        logger.debug(
                            f"✅ Respuesta exitosa - Provider: {provider_used}, "
                            f"Cached: {cached}, Tokens: {total_tokens}"
                        )
            elif response.status_code == 503:
                response.failure("Service Unavailable - Todos los proveedores fallaron")
            elif response.status_code == 504:
                response.failure("Gateway Timeout")
            else:
                response.failure(f"Error {response.status_code}: {response.text}")
    
    @task(2)
    def chat_completion_medium(self):
        """
        Tarea: Completar chat con prompt medio.
        Peso: 2
        """
        prompt = random.choice(TEST_PROMPTS[5:10])
        model, provider = self.pick_target()
        
        payload = {
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": "Eres un asistente experto en desarrollo de software."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 0.5,
            "max_tokens": self.max_tokens_for(model, "medium", 1000),
            **({"provider": provider} if provider else {})
        }
        
        with self.client.post(
            "/chat/completions",
            json=payload,
            name=f"Chat Completion (Medium) - {model}",
            catch_response=True
        ) as response:
            if response.status_code == 200:
                data = response.json()
                provider_used = data.get("provider", "unknown")
                
                if provider and provider_used != provider:
                    response.failure(f"Provider incorrecto: {provider_used}")
                else:
                    response.success()
            else:
                response.failure(f"Error {response.status_code}")
    
    @task(1)
    def chat_completion_long(self):
        """
        Tarea: Completar chat con prompt largo y más tokens.
        Peso: 1 (menos frecuente)
        """
        prompt = random.choice(TEST_PROMPTS[10:])
        model, provider = self.pick_target()
        
        # Construir prompt más complejo
        full_prompt = f"""
        {prompt}
        
        Por favor, proporciona una respuesta detallada que incluya:
        1. Una explicación clara del concepto
        2. Ejemplos prácticos de uso
        3. Casos de uso comunes
        4. Consideraciones importantes
        """
        
        payload = {
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": "Eres un experto técnico que proporciona respuestas detalladas y bien estructuradas."
                },
                {
                    "role": "user",
                    "content": full_prompt
                }
            ],
            "temperature": 0.3,
            "max_tokens": self.max_tokens_for(model, "long", 2000),
            **({"provider": provider} if provider else {})
        }
        
        with self.client.post(
            "/chat/completions",
            json=payload,
            name=f"Chat Completion (Long) - {model}",
            catch_response=True
        ) as response:
            if response.status_code == 200:
                data = response.json()
                provider_used = data.get("provider", "unknown")
                
                if provider and provider_used != provider:
                    response.failure(f"Provider incorrecto: {provider_used}")
                else:
                    choices = data.get("choices", [])
                    if choices and choices[0].get("message", {}).get("content"):
                        response.success()
                    else:
                        response.failure("Respuesta vacía")
            else:
                response.failure(f"Error {response.status_code}")
    
    @task(1)
    def list_models(self):
        """
        Tarea: Listar modelos disponibles.
        Peso: 1 (menos frecuente)
        """
        # No fijamos modelo aquí; solo verificamos que el endpoint responda.
        with self.client.get(
            "/models",
            name="List Models",
            catch_response=True
        ) as response:
            if response.status_code == 200:
                data = response.json()
                models = data.get("data", [])
                
                if models:
                    response.success()
                else:
                    response.failure("Lista de modelos vacía")
            else:
                response.failure(f"Error {response.status_code}")
    
    @task(1)
    def health_check(self):
        """
        Tarea: Health check del gateway.
        Peso: 1
        """
        with self.client.get(
            "/health",
            name="Health Check",
            catch_response=True
        ) as response:
            if response.status_code == 200:
                data = response.json()
                status = data.get("status", "unknown")
                
                if status in ["healthy", "degraded"]:
                    response.success()
                else:
                    response.failure(f"Estado no saludable: {status}")
            else:
                response.failure(f"Error {response.status_code}")


# Eventos personalizados para métricas adicionales
@events.request.add_listener
def on_request(request_type, name, response_time, response_length, exception, **kwargs):
    """
    Listener para eventos de request.
    Permite agregar lógica personalizada o logging.
    """
    if exception:
        logger.debug(f"❌ Request fallido: {name} - {exception}")
    elif response_time > 5000:  # Más de 5 segundos
        logger.warning(f"⚠️ Request lento: {name} - {response_time}ms")


@events.test_start.add_listener
def on_test_start(environment, **kwargs):
    """Se ejecuta cuando inicia la prueba."""
    logger.info("=" * 60)
    logger.info("🚀 INICIANDO PRUEBA DE CARGA - LLM GATEWAY")
    logger.info(f"   Host: {environment.host}")
    logger.info("   Targets: " + ", ".join([t['model'] for t in TARGETS]))
    logger.info("=" * 60)


@events.test_stop.add_listener
def on_test_stop(environment, **kwargs):
    """Se ejecuta cuando termina la prueba."""
    logger.info("=" * 60)
    logger.info("✅ PRUEBA DE CARGA FINALIZADA")
    logger.info("=" * 60)


# Clase alternativa usando FastHttpUser para mejor rendimiento
class FastLLMGatewayUser(FastHttpUser):
    """
    Versión optimizada usando FastHttpUser.
    Úsala para pruebas de alta concurrencia.
    
    Uso:
        locust -f tests/locustfile.py --host=http://localhost:8082 FastLLMGatewayUser
    """
    
    wait_time = between(1, 3)
    host = "http://localhost:8082"
    
    def on_start(self):
        logger.info("🚀 Fast user iniciado")
    
    @task(3)
    def chat_completion_short(self):
        prompt = random.choice(TEST_PROMPTS[:5])
        target = random.choice(TARGETS)
        model, provider = target["model"], target.get("provider")
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.7,
            "max_tokens": MODEL_LIMITS.get(model, {}).get("fast", 500),
            **({"provider": provider} if provider else {})
        }
        
        with self.client.post(
            "/chat/completions",
            json=payload,
            name=f"Fast Chat Completion - {model}",
            catch_response=True
        ) as response:
            if response.status_code == 200:
                data = response.json()
                if provider and data.get("provider") != provider:
                    response.failure(f"Provider incorrecto: {data.get('provider')}")
                else:
                    response.success()
            else:
                response.failure(f"Error {response.status_code}")
