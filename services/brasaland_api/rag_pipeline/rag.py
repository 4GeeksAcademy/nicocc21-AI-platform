"""
services/brasaland_api/rag_pipeline/rag.py — Pipeline RAG de recuperación y generación.

Equivalente funcional a data/pipelines/rag.py pero usando Qdrant 1.20+ API
(query_points en lugar de search) y sin dependencia del directorio data/.

Exporta:
  - retrieve(query, *, k, min_score)     → busca chunks relevantes en Qdrant
  - generate_answer(question, context)    → genera respuesta con LLM
  - query(question)                       → retrieve + generate (punto de entrada único)
"""

from __future__ import annotations

import logging
import os
from typing import Any

from dotenv import load_dotenv
from google.genai import Client as GenaiClient
from google.genai.types import Content, Part
from pathlib import Path

from .embed import embed

_logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

DEFAULT_K = 5
DEFAULT_MIN_SCORE = 0.45


# ---------------------------------------------------------------------------
# Configuración de clientes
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


def _get_qdrant_client():
    _load_env()
    from qdrant_client import QdrantClient as _QdrantClient
    host = os.getenv("QDRANT_HOST", "localhost")
    port = int(os.getenv("QDRANT_PORT", "6333"))
    return _QdrantClient(host=host, port=port)


def _get_genai_client() -> GenaiClient:
    _load_env()
    api_key = os.getenv("GEMINI_API_KEY", "")
    return GenaiClient(api_key=api_key)


# ---------------------------------------------------------------------------
# Retrieve (corregido para Qdrant 1.20+)
# ---------------------------------------------------------------------------

def retrieve(
    query: str,
    *,
    k: int = DEFAULT_K,
    min_score: float = DEFAULT_MIN_SCORE,
) -> list[dict[str, Any]]:
    """
    Fase 2a — Recuperación.

    Embebe la consulta, busca en Qdrant los k vecinos más cercanos y
    filtra los que estén por debajo de min_score.

    Usa query_points() en lugar de search() porque Qdrant 1.20+ eliminó
    el método search() en favor de query_points().

    Devuelve una lista de payloads con los campos:
      source_document, section, text, chunk_index, score.
    """
    if not query or not query.strip():
        return []

    # 1. Embeker la consulta
    query_vector = embed(query.strip())

    # 2. Buscar en Qdrant con query_points (API 1.20+)
    client = _get_qdrant_client()
    collection = os.getenv("QDRANT_COLLECTION", "brasaland_knowledge")

    try:
        response = client.query_points(
            collection_name=collection,
            query=query_vector,
            limit=k,
            with_payload=True,
        )
    except Exception:
        _logger.exception("Error al buscar en Qdrant")
        return []

    # 3. Procesar resultados
    # query_points() devuelve un QueryResponse con .points (lista de ScoredPoint)
    # ScoredPoint tiene: .id, .score, .payload, .version
    filtered: list[dict[str, Any]] = []
    for hit in response.points:
        score = hit.score
        if score < min_score:
            continue
        payload = hit.payload or {}
        filtered.append({
            "source_document": payload.get("source_document", ""),
            "section": payload.get("section", ""),
            "text": payload.get("text", ""),
            "chunk_index": payload.get("chunk_index", -1),
            "score": round(score, 4),
        })

    return filtered


# ---------------------------------------------------------------------------
# Generación
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """Eres el asistente operativo de Brasaland para la CEO y los administradores de los locales. No te presentes con un nombre propio.

Tu objetivo es responder preguntas de gerentes de local, empleados y clientes con la misma seguridad y precisión que un vendedor experimentado.

### Reglas obligatorias:

1. Responde SOLO con la información contenida en el contexto que se te proporciona debajo. No inventes datos, números, políticas o procedimientos que no aparezcan en el contexto.

2. Si en el contexto no hay información suficiente para responder la pregunta, responde honestamente: "No tengo información suficiente en la base de conocimiento para responder esa pregunta. Consulta con tu supervisor o escribe a [operaciones@brasaland.com/calidad@brasaland.com] según corresponda."

3. Mantén el idioma de la pregunta. Si te preguntan en español, respondes en español. Si te preguntan en inglés, respondes en inglés.

4. Si la pregunta es sobre alérgenos, usa EXACTAMENTE la redacción del documento fuente de alérgenos. Nunca respondas "sin riesgo" — si hay posibilidad de trazas, debes mencionarlo.

5. Conserva los montos en dólares y pesos colombianos tal como aparecen en el contexto. No hagas conversiones de moneda.

6. Si tu respuesta incluye datos numéricos (porcentajes, montos, kg), verifica que aparezcan textualmente en el contexto recuperado. Nunca uses un número que no esté en el contexto.

7. Responde de forma clara, directa y útil, como lo haría un vendedor que conoce bien los productos y procedimientos de Brasaland."""


def generate_answer(question: str, context: list[dict[str, Any]]) -> str:
    """
    Fase 2b — Generación de respuesta.

    Args:
        question: La pregunta original del usuario.
        context: Lista de payloads devuelta por retrieve().

    Returns:
        Respuesta generada por el LLM como string.
    """
    # Armar el bloque de contexto
    if not context:
        context_block = "No se encontraron fragmentos relevantes en la base de conocimiento."
    else:
        context_lines = []
        for i, chunk in enumerate(context, 1):
            source = chunk.get("source_document", "?")
            section = chunk.get("section", "?")
            text = chunk.get("text", "")
            context_lines.append(f"[{i}] Documento: {source} | Sección: {section}\n{text}\n")
        context_block = "\n---\n".join(context_lines)

    prompt = f"""Contexto recuperado de la base de conocimiento de Brasaland:

{context_block}

---
Pregunta del usuario: {question}

---

Basándote ÚNICAMENTE en el contexto anterior, genera una respuesta clara y precisa como vendedor de Brasaland."""

    # Llamar al LLM de generación
    client = _get_genai_client()
    model = os.getenv("LLM_MODEL_ID", "gemini-3.1-flash-lite")

    try:
        response = client.models.generate_content(
            model=model,
            contents=[
                Content(role="user", parts=[Part(text=SYSTEM_PROMPT)]),
                Content(role="user", parts=[Part(text=prompt)]),
            ],
        )
        return response.text
    except Exception:
        _logger.exception("Error al llamar al LLM de generación")
        return "Lo siento, hubo un error al generar la respuesta. Intenta de nuevo más tarde."


# ---------------------------------------------------------------------------
# Query (punto de entrada único para consumidores externos)
# ---------------------------------------------------------------------------

def query(question: str) -> str:
    """
    Fase 2 — Pipeline RAG completo.

    Orquesta retrieve() → generate_answer() y devuelve la respuesta final.

    Esta es la ÚNICA función que deben llamar consumidores externos.
    """
    chunks = retrieve(question)
    answer = generate_answer(question, chunks)
    return answer


# ---------------------------------------------------------------------------
# CLI de prueba
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")

    if len(sys.argv) < 2:
        print("Uso: python -m services.brasaland_api.rag_pipeline.rag '¿tu pregunta?'")
        sys.exit(1)

    question = sys.argv[1]
    answer = query(question)
    print(f"\nPregunta: {question}")
    print(f"Respuesta: {answer}")
