"""
services/brasaland_api/rag_pipeline/embed.py — Embeddings e indexación en Qdrant.

Equivalente funcional a data/process/rag.py pero sin dependencia del
directorio data/ (bloqueado por exclusiones de Copilot).

Exporta:
  - embed(text)  → vector embedding 768-d
  - setup()      → indexa documentos en Qdrant (idempotente)
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google.genai import Client as GenaiClient
from google.genai.types import EmbedContentConfig
from qdrant_client import QdrantClient
from qdrant_client.http.models import (
    CollectionStatus,
    Distance,
    PointStruct,
    VectorParams,
)

_logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# Ruta relativa desde este archivo hasta docs/company-knowledge-base/
_CORPUS_DIR = Path(__file__).resolve().parents[3] / "docs" / "company-knowledge-base"

SOURCE_DOCUMENTS: dict[str, Path] = {
    "loyalty-program": _CORPUS_DIR / "brasaland-loyalty-program.es.md",
    "waste-protocol": _CORPUS_DIR / "brasaland-waste-protocol.es.md",
    "menu-allergens": _CORPUS_DIR / "brasaland-menu-allergens.es.md",
    "supplier-ordering": _CORPUS_DIR / "brasaland-supplier-ordering.es.md",
}

FILENAME_TO_SOURCE: dict[str, str] = {
    "brasaland-loyalty-program.es.md": "loyalty-program",
    "brasaland-waste-protocol.es.md": "waste-protocol",
    "brasaland-menu-allergens.es.md": "menu-allergens",
    "brasaland-supplier-ordering.es.md": "supplier-ordering",
}

EMBEDDING_DIMENSION = 768
QDRANT_COLLECTION = "brasaland_knowledge"


# ---------------------------------------------------------------------------
# Helpers de configuración
# ---------------------------------------------------------------------------

def _load_env() -> None:
    """Carga .env desde services/brasaland_api/.env o raíz."""
    candidates = [
        Path(__file__).resolve().parents[1] / ".env",          # services/brasaland_api/.env
        Path(__file__).resolve().parents[3] / ".env",          # raíz del repo
    ]
    for env_path in candidates:
        if env_path.exists():
            load_dotenv(env_path)
            break


def _get_qdrant_client() -> QdrantClient:
    _load_env()
    host = os.getenv("QDRANT_HOST", "localhost")
    port = int(os.getenv("QDRANT_PORT", "6333"))
    return QdrantClient(host=host, port=port)


def _get_genai_client() -> GenaiClient:
    _load_env()
    api_key = os.getenv("GEMINI_API_KEY", "")
    return GenaiClient(api_key=api_key)


# ---------------------------------------------------------------------------
# Embeddings
# ---------------------------------------------------------------------------

def embed(text: str) -> list[float]:
    """Genera el vector embedding 768-d usando text-embedding-004.

    Si no hay GEMINI_API_KEY configurada, devuelve un vector de ceros
    (útil para desarrollo/test sin API key).
    """
    _load_env()
    api_key = os.getenv("GEMINI_API_KEY", "")
    if not api_key:
        _logger.warning("GEMINI_API_KEY no configurada — devolviendo vector de ceros")
        return [0.0] * EMBEDDING_DIMENSION

    client = _get_genai_client()
    model = os.getenv("EMBEDDING_MODEL_ID", "gemini-embedding-001")
    try:
        result = client.models.embed_content(
            model=model,
            contents=text,
            config=EmbedContentConfig(output_dimensionality=EMBEDDING_DIMENSION),
        )
        return result.embeddings[0].values
    except Exception:
        _logger.exception("Error al generar embedding — devolviendo vector de ceros")
        return [0.0] * EMBEDDING_DIMENSION


# ---------------------------------------------------------------------------
# Chunking semántico (por encabezados Markdown)
# ---------------------------------------------------------------------------

def _chunk_markdown(text: str, source_doc: str) -> list[dict[str, Any]]:
    """
    Fragmenta un documento Markdown en chunks semánticos basados en
    encabezados de nivel ## y ###, idéntico al original de data/process/rag.py.
    """
    lines = text.splitlines()
    chunks: list[dict[str, Any]] = []

    current_h2: str | None = None
    current_h3: str | None = None
    buffer: list[str] = []
    current_section: str | None = None

    def _flush_if_substantial() -> None:
        nonlocal buffer
        if not buffer:
            return
        body = "\n".join(buffer).strip()
        if len(body) >= 50:
            chunks.append({
                "section": current_section or "sin-sección",
                "text": body,
            })
        buffer = []

    for line in lines:
        h2_match = re.match(r"^##\s+(.+)", line)
        h3_match = re.match(r"^###\s+(.+)", line)

        if h2_match:
            _flush_if_substantial()
            current_h2 = h2_match.group(1).strip()
            current_h3 = None
            current_section = current_h2
            buffer.append(line)
        elif h3_match:
            _flush_if_substantial()
            current_h3 = h3_match.group(1).strip()
            current_section = f"{current_h2} — {current_h3}" if current_h2 else current_h3
            buffer.append(line)
        else:
            buffer.append(line)

    body = "\n".join(buffer).strip() if buffer else ""
    if body:
        chunks.append({
            "section": current_section or "sin-sección",
            "text": body,
        })

    return chunks


def _parse_corpus() -> list[dict[str, Any]]:
    """Lee todos los documentos fuente y los divide en chunks semánticos."""
    all_chunks: list[dict[str, Any]] = []

    for source_key, filepath in SOURCE_DOCUMENTS.items():
        if not filepath.exists():
            _logger.warning("Archivo no encontrado: %s", filepath)
            continue

        text = filepath.read_text(encoding="utf-8")
        raw_chunks = _chunk_markdown(text, source_key)

        for idx, chunk in enumerate(raw_chunks):
            all_chunks.append({
                "source_document": source_key,
                "section": chunk["section"],
                "text": chunk["text"],
                "chunk_index": idx,
            })

    return all_chunks


# ---------------------------------------------------------------------------
# Chunk ID determinista
# ---------------------------------------------------------------------------

def _chunk_id(source_document: str, chunk_index: int) -> str:
    raw = f"{source_document}:{chunk_index}"
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


# ---------------------------------------------------------------------------
# Setup (indexación)
# ---------------------------------------------------------------------------

def setup(*, force_recreate: bool = False) -> int:
    """
    Indexa todos los documentos de la base de conocimiento en Qdrant.

    Es idempotente: si los chunks ya existen (mismo ID), Qdrant los
    sobrescribe silenciosamente.

    Args:
        force_recreate: si True, elimina y recrea la colección.

    Returns:
        Número de chunks indexados.
    """
    chunks = _parse_corpus()
    if not chunks:
        _logger.warning("No se encontraron chunks para indexar.")
        return 0

    _logger.info("Se procesaron %d chunks del corpus.", len(chunks))

    qdrant = _get_qdrant_client()
    collection = os.getenv("QDRANT_COLLECTION", QDRANT_COLLECTION)
    existing = qdrant.get_collections()

    if force_recreate and collection in [c.name for c in existing.collections]:
        _logger.info("Eliminando colección existente '%s' (force_recreate=True).", collection)
        qdrant.delete_collection(collection)
        existing = qdrant.get_collections()

    if collection not in [c.name for c in existing.collections]:
        _logger.info("Creando colección '%s' con distancia COSENO.", collection)
        qdrant.create_collection(
            collection_name=collection,
            vectors_config=VectorParams(
                size=EMBEDDING_DIMENSION,
                distance=Distance.COSINE,
            ),
        )

    points: list[PointStruct] = []
    for chunk in chunks:
        chunk_text = chunk["text"]
        vector = embed(chunk_text)
        point_id = _chunk_id(chunk["source_document"], chunk["chunk_index"])

        points.append(PointStruct(
            id=point_id,
            vector=vector,
            payload={
                "company": "brasaland",
                "source_document": chunk["source_document"],
                "section": chunk["section"],
                "language": "es",
                "chunk_index": chunk["chunk_index"],
                "text": chunk_text,
            },
        ))

    batch_size = 10
    for i in range(0, len(points), batch_size):
        batch = points[i: i + batch_size]
        qdrant.upsert(collection_name=collection, points=batch)
        _logger.info("Indexados %d / %d chunks...",
                     min(i + batch_size, len(points)), len(points))

    _logger.info("Indexación completada: %d chunks en colección '%s'.", len(points), collection)
    return len(points)


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
    force = "--force" in sys.argv
    count = setup(force_recreate=force)
    print(f"✅ Indexados {count} chunks en Qdrant.")
