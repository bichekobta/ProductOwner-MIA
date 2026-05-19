"""Vector service providing Qdrant-backed upsert and search operations."""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

# 🐛 DEBUG: Enable remote debugging with debugpy
if os.getenv("ENABLE_DEBUGPY", "false").lower() == "true":
    import debugpy
    debug_port = int(os.getenv("DEBUGPY_PORT", "5685"))
    debugpy.listen(("0.0.0.0", debug_port))
    print(f"🐛 [VECTOR-SERVICE] Debugpy listening on port {debug_port}")
    # Uncomment next line to wait for debugger to attach before starting
    # debugpy.wait_for_client()

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

try:
    from libs.vectorstore.qdrant_store import (
        DistanceMetric,
        QdrantVectorStore,
        VectorSpec,
    )
except ModuleNotFoundError:  # pragma: no cover - during local tests without libs copied
    QdrantVectorStore = None  # type: ignore
    DistanceMetric = None  # type: ignore
    VectorSpec = None  # type: ignore


app = FastAPI(title="IA-Factory Vector Service", version="v1")


def _require_env(name: str) -> str:
    value = os.environ.get(name)
    if value is None or value == "":
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _optional_bool(name: str) -> Optional[bool]:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return None
    val = raw.strip().lower()
    if val in ("1", "true", "yes", "on"):
        return True
    if val in ("0", "false", "no", "off"):
        return False
    raise RuntimeError(f"Invalid boolean value for {name}: {raw}")


def _optional_int(name: str) -> Optional[int]:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return None
    try:
        return int(raw)
    except ValueError as exc:
        raise RuntimeError(f"Invalid integer value for {name}: {raw}") from exc


class UpsertVectorItem(BaseModel):
    id: str
    vector: List[float]
    payload: Dict[str, Any] = Field(default_factory=dict)


class UpsertRequest(BaseModel):
    vectors: List[UpsertVectorItem]


class SearchRequest(BaseModel):
    vector: List[float]
    limit: int = 10


@app.on_event("startup")
async def configure_store() -> None:
    """Initialise the vector backend and ensure target collection exists."""

    if QdrantVectorStore is None:
        app.state.vector_store = None
        app.state.config_error = "Vector library not available"
        return

    qdrant_url = _require_env("QDRANT_URL")
    collection_name = _require_env("QDRANT_COLLECTION")
    vector_name = _require_env("QDRANT_VECTOR_NAME")
    vector_size_raw = _require_env("QDRANT_VECTOR_SIZE")
    metric_raw = _require_env("QDRANT_DISTANCE_METRIC")

    try:
        vector_size = int(vector_size_raw)
    except ValueError:
        app.state.vector_store = None
        app.state.config_error = f"Invalid QDRANT_VECTOR_SIZE: {vector_size_raw}"
        return

    try:
        metric = DistanceMetric(metric_raw.lower())
    except Exception:
        app.state.vector_store = None
        app.state.config_error = f"Unsupported QDRANT_DISTANCE_METRIC: {metric_raw}"
        return

    on_disk = _optional_bool("QDRANT_ON_DISK") or False
    on_disk_payload = _optional_bool("QDRANT_ON_DISK_PAYLOAD") or False
    hnsw_m = _optional_int("QDRANT_HNSW_M")
    hnsw_ef_construct = _optional_int("QDRANT_HNSW_EF_CONSTRUCT")
    hnsw_on_disk = _optional_bool("QDRANT_HNSW_ON_DISK")

    store = QdrantVectorStore(url=qdrant_url)

    try:
        if not store.collection_exists(collection_name):
            spec = VectorSpec(
                name=vector_name, size=vector_size, metric=metric, on_disk=on_disk
            )
            store.create_collection(
                collection_name=collection_name,
                vector_spec=spec,
                on_disk_payload=on_disk_payload,
                hnsw_m=hnsw_m,
                hnsw_ef_construct=hnsw_ef_construct,
                hnsw_on_disk=hnsw_on_disk,
            )
        app.state.vector_store = store
        app.state.collection_name = collection_name
        app.state.vector_name = vector_name
        app.state.vector_size = vector_size
        app.state.config_error = None
    except Exception as exc:  # pragma: no cover
        app.state.vector_store = None
        app.state.config_error = str(exc)


@app.get("/healthz")
async def healthcheck() -> Dict[str, Any]:
    """Report service readiness and Qdrant collection status."""

    store = getattr(app.state, "vector_store", None)
    config_error = getattr(app.state, "config_error", None)
    collection_name = getattr(app.state, "collection_name", None)
    status = "ok" if store and not config_error else "degraded"
    return {
        "status": status,
        "collection": collection_name,
        "vector_name": getattr(app.state, "vector_name", None),
        "vector_size": getattr(app.state, "vector_size", None),
        "error": config_error,
    }


@app.post("/v1/vectors")
async def upsert_vectors(request: UpsertRequest) -> Dict[str, Any]:
    store = getattr(app.state, "vector_store", None)
    collection_name = getattr(app.state, "collection_name", None)
    vector_name = getattr(app.state, "vector_name", None)
    vector_size = getattr(app.state, "vector_size", None)
    if (
        store is None
        or collection_name is None
        or vector_name is None
        or vector_size is None
    ):
        raise HTTPException(status_code=503, detail="Vector backend not initialised")

    points = []
    for item in request.vectors:
        if len(item.vector) != vector_size:
            raise HTTPException(
                status_code=422,
                detail=f"Vector length {len(item.vector)} does not match expected {vector_size}",
            )
        points.append(
            {
                "id": item.id,
                "vector": item.vector,
                "payload": item.payload,
            }
        )

    store.upsert_records(
        collection_name=collection_name,
        records=points,
        vector_name=vector_name,
        id_field="id",
        vector_field="vector",
        payload_field="payload",
        wait=True,
    )
    return {"upserted": len(points), "collection": collection_name}


@app.post("/v1/search")
async def search_vectors(request: SearchRequest) -> Dict[str, Any]:
    store = getattr(app.state, "vector_store", None)
    collection_name = getattr(app.state, "collection_name", None)
    vector_name = getattr(app.state, "vector_name", None)
    vector_size = getattr(app.state, "vector_size", None)
    if (
        store is None
        or collection_name is None
        or vector_name is None
        or vector_size is None
    ):
        raise HTTPException(status_code=503, detail="Vector backend not initialised")

    if len(request.vector) != vector_size:
        raise HTTPException(
            status_code=422,
            detail=f"Query vector length {len(request.vector)} does not match expected {vector_size}",
        )

    results = store.search(
        collection_name=collection_name,
        query_vector=request.vector,
        vector_name=vector_name,
        limit=request.limit,
        query_filter=None,
        with_payload=True,
    )

    hits: List[Dict[str, Any]] = []
    for r in results:
        hits.append({"id": r.id, "score": r.score, "payload": r.payload})
    return {"hits": hits, "count": len(hits)}
