from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Iterable, List, Optional, Sequence

from qdrant_client import QdrantClient, models


class DistanceMetric(str, Enum):
    COSINE = "cosine"
    DOT = "dot"
    EUCLID = "euclid"
    MANHATTAN = "manhattan"

    def to_qdrant(self) -> models.Distance:
        mapping = {
            DistanceMetric.COSINE: models.Distance.COSINE,
            DistanceMetric.DOT: models.Distance.DOT,
            DistanceMetric.EUCLID: models.Distance.EUCLID,
            DistanceMetric.MANHATTAN: models.Distance.MANHATTAN,
        }
        return mapping[self]


@dataclass
class VectorSpec:
    name: str
    size: int
    metric: DistanceMetric
    on_disk: bool = False


class QdrantVectorStore:
    def __init__(
        self, url: str, api_key: Optional[str] = None, timeout: Optional[float] = 10.0
    ) -> None:
        if not url:
            raise ValueError("Qdrant URL must be provided")
        self.client = QdrantClient(url=url, api_key=api_key, timeout=timeout)

    def collection_exists(self, collection_name: str) -> bool:
        return bool(self.client.collection_exists(collection_name=collection_name))

    def list_collections(self) -> List[str]:
        collections = self.client.get_collections()
        return [c.name for c in collections.collections]

    def create_collection(
        self,
        collection_name: str,
        vector_spec: VectorSpec,
        on_disk_payload: bool = False,
        hnsw_m: Optional[int] = None,
        hnsw_ef_construct: Optional[int] = None,
        hnsw_on_disk: Optional[bool] = None,
    ) -> None:
        vectors_config: Dict[str, models.VectorParams] = {
            vector_spec.name: models.VectorParams(
                size=vector_spec.size,
                distance=vector_spec.metric.to_qdrant(),
                on_disk=vector_spec.on_disk,
            )
        }

        hnsw_config = None
        if (
            hnsw_m is not None
            or hnsw_ef_construct is not None
            or hnsw_on_disk is not None
        ):
            hnsw_config = models.HnswConfig(
                m=hnsw_m, ef_construct=hnsw_ef_construct, on_disk=hnsw_on_disk
            )

        self.client.create_collection(
            collection_name=collection_name,
            vectors_config=vectors_config,
            hnsw_config=hnsw_config,
            on_disk_payload=on_disk_payload,
        )

    def delete_collection(self, collection_name: str) -> None:
        self.client.delete_collection(collection_name=collection_name)

    def upsert_records(
        self,
        collection_name: str,
        records: Iterable[Dict[str, Any]],
        vector_name: str,
        id_field: str,
        vector_field: str,
        payload_field: str,
        wait: bool = True,
    ) -> None:
        points: List[models.PointStruct] = []
        for record in records:
            if id_field not in record:
                raise ValueError(f"Missing id field '{id_field}' in record")
            if vector_field not in record:
                raise ValueError(f"Missing vector field '{vector_field}' in record")
            if payload_field not in record:
                raise ValueError(f"Missing payload field '{payload_field}' in record")

            vector: Sequence[float] = record[vector_field]
            if not isinstance(vector, (list, tuple)):
                raise ValueError("Vector must be a list or tuple of floats")

            payload = record[payload_field]
            if payload is None or not isinstance(payload, dict):
                raise ValueError("Payload must be a non-null dict")

            point_id = record[id_field]
            point = models.PointStruct(
                id=point_id,
                vector={vector_name: vector},
                payload=payload,
            )
            points.append(point)

        self.client.upsert(collection_name=collection_name, points=points, wait=wait)

    def search(
        self,
        collection_name: str,
        query_vector: Sequence[float],
        vector_name: str,
        limit: int = 10,
        query_filter: Optional[models.Filter] = None,
        with_payload: bool = True,
    ) -> List[models.ScoredPoint]:
        return self.client.search(
            collection_name=collection_name,
            query_vector=(vector_name, list(query_vector)),
            limit=limit,
            query_filter=query_filter,
            with_payload=with_payload,
        )


__all__ = ["QdrantVectorStore", "VectorSpec", "DistanceMetric"]
