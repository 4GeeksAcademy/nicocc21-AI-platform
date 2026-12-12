"""
services/brasaland_api/rag_pipeline/ — Pipeline RAG de Brasaland.

Alternativa a data/pipelines/rag.py + data/process/rag.py + data/pipelines/rag_safety.py
que se creó porque data/ está bloqueado por exclusiones de Copilot.

Exporta las mismas funciones que los módulos originales:
  - rag_pipeline.setup()            → indexar documentos en Qdrant
  - rag_pipeline.query()            → retrieve + generate (punto de entrada único)
  - rag_pipeline.retrieve()         → recuperar chunks
  - rag_pipeline.generate_answer()  → generar respuesta con LLM
  - rag_pipeline.embed()            → embedding de texto
  - rag_pipeline.sanitize_context() → filtrar prompt injection en chunks
"""

from services.brasaland_api.rag_pipeline.embed import embed, setup
from services.brasaland_api.rag_pipeline.rag import generate_answer, query, retrieve
from services.brasaland_api.rag_pipeline.safety import (
    detect_suspicious_query,
    safe_retrieve,
    sanitize_context,
)

__all__ = [
    "embed",
    "setup",
    "retrieve",
    "generate_answer",
    "query",
    "sanitize_context",
    "safe_retrieve",
    "detect_suspicious_query",
]
