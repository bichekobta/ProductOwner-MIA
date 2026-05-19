#!/usr/bin/env python3
"""
Script de validación del sistema de contexto robusto.

Verifica que:
1. Todos los módulos se importan correctamente
2. Las variables de entorno están configuradas
3. Los servicios singleton funcionan
4. La estructura de modelos es correcta

Uso:
    python validate_robust_context.py
"""

import sys
from pathlib import Path

# Add app to path
sys.path.insert(0, str(Path(__file__).parent / "app"))


def validate_imports():
    """Valida que todos los módulos se importan correctamente."""
    print("=" * 70)
    print("1. Validando imports...")
    print("=" * 70)

    errors = []

    try:
        from app.services import retrieval_models

        print("✅ retrieval_models importado correctamente")
    except Exception as e:
        errors.append(f"❌ Error importando retrieval_models: {e}")

    try:
        from app.services import query_intention_service

        print("✅ query_intention_service importado correctamente")
    except Exception as e:
        errors.append(f"❌ Error importando query_intention_service: {e}")

    try:
        from app.services import retrieval_service

        print("✅ retrieval_service importado correctamente")
    except Exception as e:
        errors.append(f"❌ Error importando retrieval_service: {e}")

    try:
        from app.services import context_builder

        print("✅ context_builder importado correctamente")
    except Exception as e:
        errors.append(f"❌ Error importando context_builder: {e}")

    try:
        from app.services import robust_context_service

        print("✅ robust_context_service importado correctamente")
    except Exception as e:
        errors.append(f"❌ Error importando robust_context_service: {e}")

    if errors:
        print("\n❌ ERRORES DE IMPORTACIÓN:")
        for error in errors:
            print(f"  {error}")
        return False

    print("\n✅ Todos los módulos importados correctamente\n")
    return True


def validate_models():
    """Valida la estructura de los modelos Pydantic."""
    print("=" * 70)
    print("2. Validando modelos Pydantic...")
    print("=" * 70)

    try:
        from app.services.retrieval_models import (
            ContextItem,
            DocumentScope,
            PlannerInput,
            QueryIntent,
            RetrievalPlan,
            SourcePlan,
            SourceType,
            UseSource,
        )

        # Validar enums
        assert hasattr(QueryIntent, "DOC_RECENT_ATTACHMENT")
        assert hasattr(QueryIntent, "PROJECT_SUMMARY")
        print("✅ QueryIntent enum válido")

        assert hasattr(SourceType, "PROJECT_DESCRIPTION")
        assert hasattr(SourceType, "CONVERSATION_ATTACHMENT")
        print("✅ SourceType enum válido")

        assert hasattr(UseSource, "YES")
        print("✅ UseSource enum válido")

        assert hasattr(DocumentScope, "ALL")
        print("✅ DocumentScope enum válido")

        # Validar modelos
        source_plan = SourcePlan(
            type=SourceType.PROJECT_DESCRIPTION,
            use=UseSource.YES,
        )
        assert source_plan.type == SourceType.PROJECT_DESCRIPTION
        print("✅ SourcePlan funcional")

        plan = RetrievalPlan(
            intent=QueryIntent.PROJECT_SUMMARY,
            global_query_rewrite="test query",
            sources=[source_plan],
        )
        assert plan.intent == QueryIntent.PROJECT_SUMMARY
        print("✅ RetrievalPlan funcional")

        item = ContextItem(
            source_type="PROJECT_DESCRIPTION",
            score=0.85,
            chunk_text="test text",
            project_id="test-proj",
            chunk_index=0,
        )
        assert item.score == 0.85
        print("✅ ContextItem funcional")

        planner_input = PlannerInput(
            user_query="test query",
        )
        assert planner_input.user_query == "test query"
        print("✅ PlannerInput funcional")

        print("\n✅ Todos los modelos validados correctamente\n")
        return True

    except Exception as e:
        print(f"\n❌ Error validando modelos: {e}\n")
        import traceback

        traceback.print_exc()
        return False


def validate_env():
    """Valida que las variables de entorno necesarias están configuradas."""
    print("=" * 70)
    print("3. Validando variables de entorno...")
    print("=" * 70)

    import os

    required_vars = {
        "GEMINI_API_KEY": "Requerida para Planner y Embeddings",
        "QDRANT_URL": "URL de Qdrant (default: http://qdrant:6333)",
    }

    optional_vars = {
        "GEMINI_PLANNER_MODEL": "Modelo de Gemini (default: gemini-2.0-flash-exp)",
        "EMBEDDING_DIMENSIONS": "Dimensiones (default: 768)",
        "CHUNK_SIZE": "Tamaño de chunks (default: 1000)",
        "CHUNK_OVERLAP": "Overlap de chunks (default: 200)",
    }

    warnings = []
    errors = []

    # Validar requeridas
    for var, description in required_vars.items():
        value = os.getenv(var)
        if value:
            # Ocultar API key
            display_value = (
                f"{value[:10]}..." if var == "GEMINI_API_KEY" else value
            )
            print(f"✅ {var}: {display_value}")
        else:
            errors.append(f"❌ {var} no configurada ({description})")

    # Validar opcionales
    for var, description in optional_vars.items():
        value = os.getenv(var)
        if value:
            print(f"✅ {var}: {value}")
        else:
            warnings.append(f"⚠️  {var} no configurada, se usará default ({description})")

    if warnings:
        print("\nAdvertencias:")
        for warning in warnings:
            print(f"  {warning}")

    if errors:
        print("\n❌ ERRORES DE CONFIGURACIÓN:")
        for error in errors:
            print(f"  {error}")
        print("\n💡 Configura las variables faltantes en .env o docker-compose.yml\n")
        return False

    print("\n✅ Variables de entorno validadas correctamente\n")
    return True


def validate_services():
    """Valida que los servicios singleton funcionan."""
    print("=" * 70)
    print("4. Validando servicios singleton...")
    print("=" * 70)

    try:
        from app.services.context_builder import get_context_builder
        from app.services.query_intention_service import get_query_intention_service
        from app.services.retrieval_service import get_retrieval_service
        from app.services.robust_context_service import get_robust_context_service

        # QueryIntentionService
        service1 = get_query_intention_service()
        service2 = get_query_intention_service()
        assert service1 is service2, "QueryIntentionService no es singleton"
        print("✅ QueryIntentionService singleton funcional")

        # RetrievalService
        service1 = get_retrieval_service()
        service2 = get_retrieval_service()
        assert service1 is service2, "RetrievalService no es singleton"
        print("✅ RetrievalService singleton funcional")

        # ContextBuilder
        builder1 = get_context_builder()
        builder2 = get_context_builder()
        assert builder1 is builder2, "ContextBuilder no es singleton"
        print("✅ ContextBuilder singleton funcional")

        # RobustContextService
        service1 = get_robust_context_service()
        service2 = get_robust_context_service()
        assert service1 is service2, "RobustContextService no es singleton"
        print("✅ RobustContextService singleton funcional")

        print("\n✅ Todos los servicios singleton validados correctamente\n")
        return True

    except Exception as e:
        print(f"\n❌ Error validando servicios: {e}\n")
        import traceback

        traceback.print_exc()
        return False


def validate_document_vectorization():
    """Valida que DocumentVectorizationService tiene los campos actualizados."""
    print("=" * 70)
    print("5. Validando DocumentVectorizationService...")
    print("=" * 70)

    try:
        from app.services.document_vectorization_service import (
            DocumentVectorizationService,
        )

        # Verificar que los métodos existen
        service = DocumentVectorizationService()

        # Verificar métodos principales
        assert hasattr(service, "process_document_async")
        assert hasattr(service, "process_message_async")
        print("✅ Métodos principales existen")

        # Verificar métodos privados
        assert hasattr(service, "_upload_vectors_to_qdrant")
        assert hasattr(service, "_upload_message_vectors_to_qdrant")
        print("✅ Métodos de upload existen")

        # Verificar que el código incluye los campos nuevos
        import inspect

        source_code = inspect.getsource(service.process_document_async)

        # Verificar menciones de campos nuevos
        required_fields = [
            "is_project_description",
            "doc_type",
            "source",
            "uploaded_by",
        ]

        missing_fields = []
        for field in required_fields:
            if field not in source_code:
                missing_fields.append(field)

        if missing_fields:
            print(f"⚠️  Campos no encontrados en código: {missing_fields}")
            print("   Verifica que process_document_async incluye los campos adicionales")
        else:
            print("✅ Campos adicionales incluidos en process_document_async")

        print("\n✅ DocumentVectorizationService validado correctamente\n")
        return True

    except Exception as e:
        print(f"\n❌ Error validando DocumentVectorizationService: {e}\n")
        import traceback

        traceback.print_exc()
        return False


def print_summary(results):
    """Imprime resumen de validaciones."""
    print("=" * 70)
    print("RESUMEN DE VALIDACIÓN")
    print("=" * 70)

    all_passed = all(results.values())

    for check, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status} - {check}")

    print("=" * 70)

    if all_passed:
        print("✅ TODAS LAS VALIDACIONES PASARON")
        print("\nEl sistema de contexto robusto está correctamente configurado.")
        print("\nPróximos pasos:")
        print("1. Revisa INTEGRATION_GUIDE.md para integrar en messages.py")
        print("2. Revisa EXAMPLE_INTEGRATION.py para ver ejemplos de código")
        print("3. Revisa ROBUST_CONTEXT_SYSTEM.md para documentación completa")
        return 0
    else:
        print("❌ ALGUNAS VALIDACIONES FALLARON")
        print("\nRevisa los errores arriba y corrige antes de continuar.")
        return 1


def main():
    """Ejecuta todas las validaciones."""
    print("\n")
    print("=" * 70)
    print(" VALIDACIÓN DEL SISTEMA DE CONTEXTO ROBUSTO")
    print("=" * 70)
    print("\n")

    results = {
        "Imports": validate_imports(),
        "Modelos Pydantic": validate_models(),
        "Variables de Entorno": validate_env(),
        "Servicios Singleton": validate_services(),
        "DocumentVectorizationService": validate_document_vectorization(),
    }

    print("\n")
    exit_code = print_summary(results)
    print("\n")

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
