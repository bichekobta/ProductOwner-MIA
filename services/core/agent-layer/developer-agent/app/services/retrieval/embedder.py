from __future__ import annotations

import os
import logging
from typing import List

import httpx


logger = logging.getLogger(__name__)


class OpenAIEmbedder:
    """Embedder que usa Embeddings Service en lugar de OpenAI directo."""
    
    def __init__(self, model: str | None = None) -> None:
        embeddings_url = os.getenv("EMBEDDINGS_SERVICE_URL")
        if not embeddings_url:
            raise RuntimeError("EMBEDDINGS_SERVICE_URL is required")
        
        self.embeddings_url = embeddings_url.rstrip("/")
        logger.info(f"OpenAIEmbedder using service: {self.embeddings_url}")
    
    def embed_text(self, text: str) -> List[float]:
        """Generate embedding for single text."""
        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.post(
                    f"{self.embeddings_url}/v1/embeddings",
                    json={"input": text}
                )
                response.raise_for_status()
                data = response.json()
                return data.get("embedding", [])
        except Exception as exc:
            logger.error(f"Embedding generation failed: {exc}")
            raise RuntimeError(f"Failed to generate embedding: {exc}") from exc
