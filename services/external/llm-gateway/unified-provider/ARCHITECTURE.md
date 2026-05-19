# Unified LLM Provider - Architecture

## Overview

This document describes the architecture of the unified LLM provider system with plugin-based architecture.

## Architecture Diagram

```plantuml
@startuml Unified-LLM-Provider-Architecture
!theme plain

' ESTE COMANDO ES NECESARIO PARA MEZCLAR CLASES CON COMPONENTES/BASES DE DATOS
allow_mixing

title Unified LLM Provider - Plugin Architecture

' ============================================================================
' COMPONENTS
' ============================================================================

package "FastAPI Application" {
    component "main.py" as Main
    component "cache.py" as Cache
}

package "Core System" {
    abstract class BaseLLMProvider {
        + config: ProviderConfig
        + name: str
        + _client: Any
        --
        + {abstract} chat_completion()
        + {abstract} chat_completion_stream()
        + {abstract} get_available_models()
        + {abstract} health_check()
    }

    class ProviderRegistry {
        - _providers: Dict[str, Type]
        - _instances: Dict[str, Provider]
        --
        + register(name, class)
        + get_provider_class(name)
        + set_instance(name, instance)
        + get_instance(name)
        + list_providers()
    }

    class ProviderFactory {
        --
        + {static} create_provider_config()
        + {static} create_provider()
        + {static} create_all_providers()
        + {static} get_or_create_provider()
    }

    class ProviderConfig {
        + name: str
        + api_key: str
        + enabled: bool
        + timeout_seconds: float
        + max_retries: int
        + cache_enabled: bool
        + cache_ttl_seconds: int
    }
}

package "Plugins" {
    class GroqPlugin {
        - _client: Groq
        --
        + chat_completion()
        + chat_completion_stream()
        + get_available_models()
        + health_check()
    }

    class DeepSeekPlugin {
        - _client: OpenAI
        --
        + chat_completion()
        + chat_completion_stream()
        + get_available_models()
        + health_check()
    }

    class GeminiPlugin {
        - _client: GenerativeModel
        --
        + chat_completion()
        + chat_completion_stream()
        + get_available_models()
        + health_check()
    }

    class AnthropicPlugin {
        - _client: Anthropic
        --
        + chat_completion()
        + chat_completion_stream()
        + get_available_models()
        + health_check()
    }
}

database "Redis" {
    component "Cache Storage" as RedisCache
}

' ============================================================================
' RELATIONSHIPS
' ============================================================================

' Inheritance
BaseLLMProvider <|-- GroqPlugin
BaseLLMProvider <|-- DeepSeekPlugin
BaseLLMProvider <|-- GeminiPlugin
BaseLLMProvider <|-- AnthropicPlugin

' Registry manages providers
ProviderRegistry o-- BaseLLMProvider : manages

' Factory uses registry
ProviderFactory ..> ProviderRegistry : uses
ProviderFactory ..> ProviderConfig : creates
ProviderFactory ..> BaseLLMProvider : instantiates

' Main app uses factory
Main ..> ProviderFactory : uses
Main ..> Cache : uses

' Cache connects to Redis
Cache --> Redis

' Plugins use Redis for caching
GroqPlugin ..> Cache : uses
DeepSeekPlugin ..> Cache : uses
GeminiPlugin ..> Cache : uses
AnthropicPlugin ..> Cache : uses

note right of ProviderRegistry
    Singleton registry that:
    - Stores provider classes
    - Manages provider instances
    - Validates providers implement
      BaseLLMProvider interface
end note

note right of ProviderFactory
    Factory pattern:
    - Reads config from env vars
    - Creates ProviderConfig
    - Instantiates providers
    - Registers instances
end note

note bottom of BaseLLMProvider
    Abstract base class ensures
    all providers implement
    consistent interface
end note

@enduml
```

## Class Diagram

```plantuml
@startuml Unified-LLM-Provider-Classes
!theme plain

title Unified LLM Provider - Class Diagram

' ============================================================================
' MODELS
' ============================================================================

class ProviderConfig {
    + name: str
    + api_key: str
    + enabled: bool = True
    + timeout_seconds: float = 30.0
    + max_retries: int = 3
    + cache_enabled: bool = True
    + cache_ttl_seconds: int = 300
}

class ChatMessage {
    + role: str
    + content: str
}

class ChatCompletionRequest {
    + model: str
    + messages: List[ChatMessage]
    + temperature: float = 0.7
    + max_tokens: Optional[int] = None
    + top_p: float = 1.0
    + stream: bool = False
    + response_mime_type: Optional[str] = None
    + response_json_schema: Optional[Dict] = None
}

class ChatCompletionChoice {
    + index: int
    + message: Dict[str, str]
    + finish_reason: Optional[str]
}

class ChatCompletionUsage {
    + prompt_tokens: int
    + completion_tokens: int
    + total_tokens: int
}

class ChatCompletionResponse {
    + id: str
    + object: str = "chat.completion"
    + created: int
    + model: str
    + choices: List[ChatCompletionChoice]
    + usage: ChatCompletionUsage
    + provider: str
    + cached: bool = False
}

class HealthCheckResponse {
    + status: str
    + api_key_configured: bool
    + available_models: List[str]
    + details: Dict[str, Any]
}

' ============================================================================
' BASE PROVIDER
' ============================================================================

abstract class BaseLLMProvider {
    + config: ProviderConfig
    + name: str
    # _client: Any
    --
    + __init__(config: ProviderConfig)
    + {abstract} chat_completion(request) -> ChatCompletionResponse
    + {abstract} chat_completion_stream(request) -> AsyncIterator
    + {abstract} get_available_models() -> List[str]
    + {abstract} health_check() -> HealthCheckResponse
}

' ============================================================================
' REGISTRY
' ============================================================================

class ProviderRegistry {
    - _providers: Dict[str, Type[BaseLLMProvider]]
    - _instances: Dict[str, BaseLLMProvider]
    --
    + register(name: str, provider_class: Type)
    + unregister(name: str)
    + get_provider_class(name: str) -> Type[BaseLLMProvider]
    + set_instance(name: str, instance: BaseLLMProvider)
    + get_instance(name: str) -> BaseLLMProvider
    + has_instance(name: str) -> bool
    + list_providers() -> List[str]
    + list_instances() -> List[str]
    + is_registered(name: str) -> bool
    + clear()
    + get_stats() -> Dict
}

' ============================================================================
' FACTORY
' ============================================================================

class ProviderFactory {
    --
    + {static} create_provider_config(name, api_key?) -> ProviderConfig
    + {static} create_provider(name, config?) -> BaseLLMProvider
    + {static} create_all_providers(enabled?) -> Dict[str, BaseLLMProvider]
    + {static} get_or_create_provider(name) -> BaseLLMProvider
}

' ============================================================================
' EXCEPTIONS
' ============================================================================

class ProviderError {
    Base exception
}

class ProviderNotFoundError {
    + provider_name: str
    + available_providers: List[str]
}

class ProviderAlreadyRegisteredError {
    + provider_name: str
}

class ModelNotAvailableError {
    + model_name: str
    + provider_name: str
    + available_models: List[str]
}

class APIKeyNotConfiguredError {
    + provider_name: str
    + env_var_name: str
}

class ProviderUnavailableError {
    + provider_name: str
    + reason: str
}

class ProviderInitializationError {
    + provider_name: str
    + reason: str
}

' ============================================================================
' RELATIONSHIPS
' ============================================================================

' Provider uses config
BaseLLMProvider o-- ProviderConfig

' Request/Response relationships
ChatCompletionRequest o-- ChatMessage
ChatCompletionResponse o-- ChatCompletionChoice
ChatCompletionResponse o-- ChatCompletionUsage

' Provider returns responses
BaseLLMProvider ..> ChatCompletionResponse : returns
BaseLLMProvider ..> HealthCheckResponse : returns

' Registry manages providers
ProviderRegistry o-- BaseLLMProvider

' Factory creates configs and providers
ProviderFactory ..> ProviderConfig : creates
ProviderFactory ..> BaseLLMProvider : creates
ProviderFactory ..> ProviderRegistry : uses

' Exception hierarchy
ProviderError <|-- ProviderNotFoundError
ProviderError <|-- ProviderAlreadyRegisteredError
ProviderError <|-- ModelNotAvailableError
ProviderError <|-- APIKeyNotConfiguredError
ProviderError <|-- ProviderUnavailableError
ProviderError <|-- ProviderInitializationError

@enduml
```

## Sequence Diagram: Creating Providers

```plantuml
@startuml Provider-Creation-Sequence
!theme plain

title Provider Creation Sequence

actor Developer
participant "ProviderFactory" as Factory
participant "ProviderRegistry" as Registry
participant "GroqPlugin" as Plugin
database "Environment\nVariables" as Env

Developer -> Factory: create_all_providers()
activate Factory

Factory -> Env: Read ENABLED_PROVIDERS
Env --> Factory: "groq,deepseek,gemini,anthropic"

loop For each provider
    Factory -> Env: Read {PROVIDER}_API_KEY
    Env --> Factory: "sk-..."

    Factory -> Factory: create_provider_config(name)
    activate Factory
    Factory --> Factory: ProviderConfig
    deactivate Factory

    Factory -> Registry: get_provider_class(name)
    activate Registry
    Registry --> Factory: GroqProvider (class)
    deactivate Registry

    Factory -> Plugin: __init__(config)
    activate Plugin
    Plugin -> Plugin: Initialize SDK client
    Plugin --> Factory: instance
    deactivate Plugin

    Factory -> Registry: set_instance(name, instance)
    activate Registry
    Registry --> Factory: OK
    deactivate Registry
end

Factory --> Developer: Dict[str, BaseLLMProvider]
deactivate Factory

@enduml
```

## Sequence Diagram: Chat Completion Request

```plantuml
@startuml Chat-Completion-Sequence
!theme plain

title Chat Completion Request Flow

actor Client
participant "FastAPI\nApp" as App
participant "ProviderRegistry" as Registry
participant "GroqPlugin" as Plugin
participant "CacheManager" as Cache
participant "Redis" as Redis
participant "Groq API" as API

Client -> App: POST /v1/chat/completions\n{provider: "groq", ...}
activate App

App -> Registry: get_instance("groq")
activate Registry
Registry --> App: GroqPlugin instance
deactivate Registry

App -> Cache: get(cache_key)
activate Cache
Cache -> Redis: GET llm:unified:groq:abc123
Redis --> Cache: null (cache miss)
Cache --> App: None
deactivate Cache

App -> Plugin: chat_completion(request)
activate Plugin

Plugin -> Plugin: Validate model
Plugin -> Plugin: Convert to provider format

Plugin -> API: POST /v1/chat/completions
API --> Plugin: Response JSON

Plugin -> Plugin: Convert to standard format
Plugin --> App: ChatCompletionResponse
deactivate Plugin

App -> Cache: set(cache_key, response)
activate Cache
Cache -> Redis: SETEX llm:unified:groq:abc123 300
Redis --> Cache: OK
Cache --> App: OK
deactivate Cache

App --> Client: ChatCompletionResponse JSON
deactivate App

@enduml
```

## Flow Diagram: Plugin Registration

```plantuml
@startuml Plugin-Registration-Flow
!theme plain

title Plugin Auto-Registration Flow

start

:Application startup;

:Import plugins package;

partition "Groq Plugin" {
    :Import groq/__init__.py;
    :Execute: registry.register("groq", GroqProvider);
    note right
        Auto-registration happens
        at import time
    end note
}

partition "DeepSeek Plugin" {
    :Import deepseek/__init__.py;
    :Execute: registry.register("deepseek", DeepSeekProvider);
}

partition "Gemini Plugin" {
    :Import gemini/__init__.py;
    :Execute: registry.register("gemini", GeminiProvider);
}

partition "Anthropic Plugin" {
    :Import anthropic/__init__.py;
    :Execute: registry.register("anthropic", AnthropicProvider);
}

:ProviderFactory.create_all_providers();

:Read ENABLED_PROVIDERS env var;

partition "For each enabled provider" {
    :Read API key from env;
    if (API key exists?) then (yes)
        :Create ProviderConfig;
        :Get provider class from registry;
        :Instantiate provider;
        :Store instance in registry;
    else (no)
        :Log warning;
        :Skip provider;
    endif
}

:Return Dict of initialized providers;

stop

@enduml
```

## Design Patterns Used

### 1. **Abstract Factory Pattern**
- `BaseLLMProvider`: Abstract interface
- Concrete implementations: `GroqPlugin`, `DeepSeekPlugin`, etc.
- `ProviderFactory`: Creates instances based on name

### 2. **Registry Pattern**
- `ProviderRegistry`: Central registry for all providers
- Dynamic registration at import time
- Singleton instances per provider

### 3. **Singleton Pattern**
- Global `registry` instance
- Single instance per provider name

### 4. **Plugin Architecture**
- Plugins auto-register on import
- No code changes needed to add new providers
- Just implement `BaseLLMProvider` interface

## Benefits of This Architecture

1. **Extensibility**: Easy to add new providers (2-4 hours vs 2-3 days)
2. **Maintainability**: Single codebase for all providers
3. **Type Safety**: Pydantic models + type hints
4. **Testability**: Easy to mock providers
5. **Performance**: In-process calls (no HTTP overhead)
6. **Consistency**: All providers have same interface

## Next Steps

See `PLAN_CONSOLIDACION_LLM_PLUGINS.md` for the complete implementation plan.
