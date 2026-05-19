from __future__ import annotations

import logging
import os
from typing import List, Optional

from qdrant_client import QdrantClient, models


class QdrantRetriever:
    def __init__(
        self,
        url: str,
        api_key: Optional[str] = None,
        collection: str = "",
        vector_name: str = "default",
        top_k: int = 8,
        namespace: Optional[str] = None,
    ) -> None:
        self.logger = logging.getLogger(__name__)
        self.client = QdrantClient(url=url, api_key=api_key)
        self.collection = collection
        self.vector_name = vector_name
        self.top_k = top_k
        self.namespace = namespace
        self.default_vector_size = self._read_int_env(
            "QDRANT_VECTOR_SIZE", fallback=None
        )
        distance_raw = (
            os.getenv("QDRANT_DISTANCE")
            or os.getenv("QDRANT_DISTANCE_METRIC")
            or "cosine"
        )
        distance_attr = distance_raw.upper()
        self.distance_metric = getattr(models.Distance, distance_attr, None)
        if self.distance_metric is None:
            self.logger.warning(
                "Unknown Qdrant distance metric '%s', defaulting to cosine",
                distance_raw,
            )
            self.distance_metric = models.Distance.COSINE
        self.create_if_missing = (
            os.getenv("QDRANT_AUTO_CREATE", "true").lower() != "false"
        )

    @staticmethod
    def _read_int_env(name: str, fallback: Optional[int]) -> Optional[int]:
        raw = os.getenv(name)
        if raw is None or raw == "":
            return fallback
        try:
            return int(raw)
        except ValueError:
            return fallback

    def _vectors_config(self, vector_size: int):
        params = models.VectorParams(size=vector_size, distance=self.distance_metric)
        if self.vector_name and self.vector_name != "default":
            return {self.vector_name: params}
        return params

    def _ensure_collection(self, vector_size: Optional[int] = None) -> None:
        if not self.client.collection_exists(self.collection):
            if not self.create_if_missing:
                raise ValueError(
                    f"Qdrant collection '{self.collection}' not found"
                )
            size = vector_size or self.default_vector_size
            if not size:
                raise RuntimeError(
                    f"Qdrant collection '{self.collection}' missing and vector size unknown"
                )
            self.logger.info(
                "Qdrant collection '%s' missing. Creating with size=%s, distance=%s",
                self.collection,
                size,
                self.distance_metric.value,
            )
            try:
                self.client.create_collection(
                    collection_name=self.collection,
                    vectors_config=self._vectors_config(size),
                )
            except Exception as exc:
                message = str(exc)
                if "already exists" in message:
                    self.logger.info(
                        "Qdrant collection '%s' already exists (detected during creation)",
                        self.collection,
                    )
                else:
                    raise

    def semantic_search(
        self,
        query_vector: List[float],
        filters: Optional[models.Filter] = None,
        top_k: Optional[int] = None,
        with_payload: bool = True,
    ) -> List[models.ScoredPoint]:
        self._ensure_collection(vector_size=len(query_vector))
        k = top_k if top_k is not None else self.top_k
        query = (
            (self.vector_name, query_vector)
            if self.vector_name and self.vector_name != "default"
            else query_vector
        )
        return self.client.search(
            collection_name=self.collection,
            query_vector=query,
            query_filter=filters,
            with_payload=with_payload,
            limit=k,
        )

    def fetch_by_ids(
        self, ids: List[str], with_payload: bool = True
    ) -> List[models.Record]:
        self._ensure_collection()
        return self.client.retrieve(
            collection_name=self.collection,
            ids=ids,
            with_payload=with_payload,
        )
