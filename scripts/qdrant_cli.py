"""Utility CLI for interacting with the Qdrant vector database used by IA-Factory."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterable

import os

from libs.vectorstore import DistanceMetric, QdrantVectorStore, VectorSpec


def get_qdrant_url() -> str:
    return os.getenv("QDRANT_URL", "http://qdrant:6333")


def load_vectors(path: Path) -> Iterable[dict]:
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            yield json.loads(line)


def cmd_create(args: argparse.Namespace) -> None:
    store = QdrantVectorStore(url=get_qdrant_url())
    spec = VectorSpec(
        name=args.vector_name,
        size=args.dimensions,
        metric=DistanceMetric(args.metric.lower()),
        on_disk=args.on_disk,
    )
    store.create_collection(
        collection_name=args.collection,
        vector_spec=spec,
        on_disk_payload=args.on_disk_payload,
    )
    print(f"Created collection '{args.collection}'")


def cmd_upsert(args: argparse.Namespace) -> None:
    store = QdrantVectorStore(url=get_qdrant_url())
    records = list(load_vectors(Path(args.jsonl)))
    store.upsert_records(
        collection_name=args.collection,
        records=records,
        vector_name=args.vector_name,
        id_field=args.id_field,
        vector_field=args.vector_field,
        payload_field=args.payload_field,
    )
    print(f"Upserted {len(records)} records into '{args.collection}'")


def cmd_search(args: argparse.Namespace) -> None:
    store = QdrantVectorStore(url=get_qdrant_url())
    query = json.loads(args.vector)
    results = store.search(
        collection_name=args.collection,
        query_vector=query,
        vector_name=args.vector_name,
        limit=args.limit,
        with_payload=not args.no_payload,
    )
    for point in results:
        payload = point.payload if point.payload else {}
        print(json.dumps({"id": point.id, "score": point.score, "payload": payload}))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Qdrant maintenance commands")
    sub = parser.add_subparsers(dest="command", required=True)

    create = sub.add_parser("create", help="Create a collection")
    create.add_argument("collection")
    create.add_argument("vector_name")
    create.add_argument("dimensions", type=int)
    create.add_argument("metric", choices=[m.value for m in DistanceMetric], default="cosine")
    create.add_argument("--on-disk", action="store_true")
    create.add_argument("--on-disk-payload", action="store_true")
    create.set_defaults(func=cmd_create)

    upsert = sub.add_parser("upsert", help="Upsert vectors from JSONL")
    upsert.add_argument("collection")
    upsert.add_argument("vector_name")
    upsert.add_argument("jsonl", help="Path to JSONL file containing records")
    upsert.add_argument("--id-field", default="id")
    upsert.add_argument("--vector-field", default="vector")
    upsert.add_argument("--payload-field", default="payload")
    upsert.set_defaults(func=cmd_upsert)

    search = sub.add_parser("search", help="Search for similar vectors")
    search.add_argument("collection")
    search.add_argument("vector_name")
    search.add_argument("vector", help="Query vector as JSON array")
    search.add_argument("--limit", type=int, default=5)
    search.add_argument("--no-payload", action="store_true")
    search.set_defaults(func=cmd_search)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
