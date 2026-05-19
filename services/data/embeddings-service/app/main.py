"""
Embeddings Service - Servicio local de embeddings usando sentence-transformers
No depende de APIs externas, rápido y gratuito
"""

from __future__ import annotations

import logging
import os
from datetime import datetime
from typing import List, Optional

# 🐛 DEBUG: Enable remote debugging with debugpy
if os.getenv("ENABLE_DEBUGPY", "false").lower() == "true":
    import debugpy
    debug_port = int(os.getenv("DEBUGPY_PORT", "5686"))
    debugpy.listen(("0.0.0.0", debug_port))
    print(f"🐛 [EMBEDDINGS-SERVICE] Debugpy listening on port {debug_port}")
    # Uncomment next line to wait for debugger to attach before starting
    # debugpy.wait_for_client()

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Crear app FastAPI
app = FastAPI(
    title="Embeddings Service",
    description="Servicio local de embeddings usando sentence-transformers",
    version="1.0.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================================
# MODELOS
# ============================================================================


class EmbeddingRequest(BaseModel):
    """Request para generar embeddings."""

    input: str = Field(..., description="Texto para generar embedding")
    model: str = Field(
        default="all-MiniLM-L6-v2",
        description="Modelo a usar (all-MiniLM-L6-v2, all-mpnet-base-v2)",
    )


class EmbeddingResponse(BaseModel):
    """Response con embeddings generados."""

    embedding: List[float] = Field(..., description="Vector de embeddings")
    model: str = Field(..., description="Modelo usado")
    dimensions: int = Field(..., description="Dimensiones del vector")
    input_length: int = Field(..., description="Longitud del texto de entrada")


class BatchEmbeddingRequest(BaseModel):
    """Request para generar embeddings en batch."""

    inputs: List[str] = Field(..., description="Lista de textos")
    model: str = Field(default="all-MiniLM-L6-v2", description="Modelo a usar")


class BatchEmbeddingResponse(BaseModel):
    """Response con múltiples embeddings."""

    embeddings: List[List[float]] = Field(..., description="Lista de vectores")
    model: str = Field(..., description="Modelo usado")
    dimensions: int = Field(..., description="Dimensiones de cada vector")
    count: int = Field(..., description="Cantidad de embeddings generados")


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    timestamp: str
    service: str
    version: str
    model_loaded: bool
    model_name: str
    dimensions: int


# ============================================================================
# MODELO GLOBAL (cargado al inicio)
# ============================================================================

_model = None
_model_name = None
_model_dimensions = None


def get_model():
    """Get or initialize the sentence transformer model."""
    global _model, _model_name, _model_dimensions

    if _model is None:
        try:
            from sentence_transformers import SentenceTransformer

            # Usar variable de entorno o default
            model_name = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")

            # Configurar cache
            cache_dir = os.getenv("TRANSFORMERS_CACHE", "/app/models")
            os.makedirs(cache_dir, exist_ok=True)

            logger.info(f"Loading sentence-transformers model: {model_name}")
            logger.info(f"Cache directory: {cache_dir}")

            _model = SentenceTransformer(model_name, cache_folder=cache_dir)
            _model_name = model_name
            _model_dimensions = _model.get_sentence_embedding_dimension()

            logger.info(
                f"✅ Model loaded: {_model_name} ({_model_dimensions} dimensions)"
            )

        except Exception as e:
            logger.error(f"❌ Failed to load model: {str(e)}")
            raise

    return _model


# ============================================================================
# ENDPOINTS
# ============================================================================


@app.on_event("startup")
async def startup_event():
    """Pre-cargar modelo al iniciar."""
    logger.info("🚀 Starting Embeddings Service...")
    try:
        get_model()
        logger.info("✅ Embeddings Service ready")
    except Exception as e:
        logger.error(f"❌ Failed to initialize: {str(e)}")
        raise


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    try:
        model = get_model()
        return HealthResponse(
            status="healthy",
            timestamp=datetime.utcnow().isoformat(),
            service="embeddings-service",
            version="1.0.0",
            model_loaded=True,
            model_name=_model_name or "unknown",
            dimensions=_model_dimensions or 0,
        )
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        return HealthResponse(
            status="unhealthy",
            timestamp=datetime.utcnow().isoformat(),
            service="embeddings-service",
            version="1.0.0",
            model_loaded=False,
            model_name="error",
            dimensions=0,
        )


@app.post("/v1/embeddings", response_model=EmbeddingResponse)
async def generate_embedding(request: EmbeddingRequest):
    """
    Generar embedding para un texto.

    Args:
        request: Texto de entrada y modelo

    Returns:
        Vector de embeddings
    """
    try:
        model = get_model()

        # Truncar texto si es muy largo (8192 tokens)
        text = request.input[:8192]

        # Generar embedding
        logger.debug(f"Generating embedding for text of length {len(text)}")
        embedding = model.encode([text], show_progress_bar=False)[0]

        return EmbeddingResponse(
            embedding=embedding.tolist(),
            model=_model_name,
            dimensions=len(embedding),
            input_length=len(request.input),
        )

    except Exception as e:
        logger.error(f"Error generating embedding: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"Failed to generate embedding: {str(e)}"
        )


@app.post("/v1/embeddings/batch", response_model=BatchEmbeddingResponse)
async def generate_batch_embeddings(request: BatchEmbeddingRequest):
    """
    Generar embeddings para múltiples textos (más eficiente).

    Args:
        request: Lista de textos y modelo

    Returns:
        Lista de vectores de embeddings
    """
    try:
        model = get_model()

        # Truncar textos
        texts = [text[:8192] for text in request.inputs]

        logger.info(f"Generating {len(texts)} embeddings in batch")

        # Generar embeddings en batch (más eficiente)
        embeddings = model.encode(texts, show_progress_bar=False)

        return BatchEmbeddingResponse(
            embeddings=[emb.tolist() for emb in embeddings],
            model=_model_name,
            dimensions=len(embeddings[0]),
            count=len(embeddings),
        )

    except Exception as e:
        logger.error(f"Error generating batch embeddings: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"Failed to generate embeddings: {str(e)}"
        )


@app.get("/v1/models")
async def list_models():
    """Listar modelos disponibles."""
    return {
        "models": [
            {
                "id": "all-MiniLM-L6-v2",
                "name": "all-MiniLM-L6-v2",
                "dimensions": 384,
                "description": "Fast and efficient model (384 dimensions)",
                "recommended": True,
            },
            {
                "id": "all-mpnet-base-v2",
                "name": "all-mpnet-base-v2",
                "dimensions": 768,
                "description": "High quality model (768 dimensions)",
                "recommended": False,
            },
        ],
        "current_model": _model_name or "not_loaded",
        "current_dimensions": _model_dimensions or 0,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8210)
