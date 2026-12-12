"""
services/brasaland_api/agent/nodes.py — Nodos y condiciones de salida del grafo.

Cada nodo tiene una sola responsabilidad. La lógica RAG no se reescribe: los
nodos llaman por separado a `retrieve` y `generate_answer` de
services.brasaland_api.rag_pipeline. Nunca se usa `query()`, que haría ambas cosas a la vez.

Integración de memoria (Hito 8):
  - memory_evaluate: tras generar la respuesta, evalúa si la interacción
    contiene algo memorable y, de ser así, inyecta la propuesta en el estado.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timedelta
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from services.brasaland_api import rag_pipeline as rag
from services.brasaland_api.agent.tools import (
    IncidentToolInput,
    InventoryToolInput,
    run_incident_tool,
    run_inventory_tool,
)

from services.brasaland_api.agent.memory import MemoryManager
from services.brasaland_api.agent.state import SupportAgentState
from services.brasaland_api.inventory_telemetry import locations

EMPTY_QUESTION_ERROR = "La pregunta no puede estar vacía."
NO_CONTEXT_ANSWER = (
    "No tengo información suficiente en la base de conocimiento "
    "para responder esa pregunta."
)

# Instancia compartida del gestor de memoria (singleton a nivel de módulo)
_memory_manager: MemoryManager | None = None


def _get_memory_manager() -> MemoryManager:
    global _memory_manager
    if _memory_manager is None:
        _memory_manager = MemoryManager()
    return _memory_manager


# ── Nodos RAG ──────────────────────────────────────────────────────────


def receive_question_node(state: SupportAgentState) -> dict[str, Any]:
    """Normaliza la pregunta y la valida antes de recuperar contexto."""
    question = state["question"].strip()
    if not question:
        return {"question": question, "error": EMPTY_QUESTION_ERROR}
    return {"question": question}


def retrieve_node(state: SupportAgentState) -> dict[str, Any]:
    """Recupera los chunks que superan el umbral de similitud."""
    return {"documents": rag.retrieve(state["question"])}


def generate_node(state: SupportAgentState) -> dict[str, Any]:
    """Genera la respuesta usando solo el contexto que ya recuperó `retrieve`."""
    return {"answer": rag.generate_answer(state["question"], state.get("documents", []))}


def no_context_node(state: SupportAgentState) -> dict[str, Any]:
    """Responde con honestidad cuando no hay contexto, sin llamar al LLM."""
    return {"answer": NO_CONTEXT_ANSWER}


def _normalize_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(character for character in decomposed if not unicodedata.combining(character))


def _is_inventory_question(question: str) -> bool:
    normalized = _normalize_text(question)
    inventory_terms = (
        "inventario", "stock", "agot", "acab", "termin", "falt", "reponer",
        "reposicion", "existencia", "insumo", "insumos",
    )
    if any(term in normalized for term in inventory_terms):
        return True
    return "local" in normalized and any(term in normalized for term in ("actual", "hoy", "estado"))


def _is_incident_question(question: str) -> bool:
    normalized = _normalize_text(question)
    return any(
        term in normalized
        for term in ("incidencia", "incidente", "reclamo", "queja", "ticket", "fallo operativo", "que paso", "que ocurrio")
    )


def _subtract_months(day: date, months: int) -> date:
    month_index = day.year * 12 + day.month - 1 - months
    year, month_index = divmod(month_index, 12)
    month = month_index + 1
    next_month = date(year + (month == 12), month % 12 + 1, 1)
    last_day = (next_month - timedelta(days=1)).day
    return date(year, month, min(day.day, last_day))


def _requested_location_ids(question: str) -> tuple[int, ...]:
    normalized = _normalize_text(question)
    known_locations = locations()

    explicit_codes = tuple(
        int(location["id"])
        for location in known_locations
        if re.search(rf"\b{re.escape(str(location['code']).casefold())}\b", normalized)
    )
    if explicit_codes:
        return explicit_codes

    named_matches = []
    for location in known_locations:
        display_name = str(location.get("display_name", ""))
        name_parts = display_name.split()
        short_name = " ".join(name_parts[2:]) if len(name_parts) > 2 else ""
        labels = (
            display_name,
            short_name,
            str(location.get("address", "")),
            *location.get("aliases", []),
        )
        if any(_normalize_text(str(label)) in normalized for label in labels if label):
            named_matches.append(location)
    if named_matches:
        return tuple(int(location["id"]) for location in named_matches)

    requested_cities = [
        str(location["city"])
        for location in known_locations
        if _normalize_text(str(location["city"])) in normalized
    ]
    if requested_cities:
        normalized_cities = {_normalize_text(city) for city in requested_cities}
        return tuple(
            int(location["id"])
            for location in known_locations
            if _normalize_text(str(location["city"])) in normalized_cities
        )

    if "florida" in normalized:
        return tuple(int(location["id"]) for location in known_locations if location["country"] == "USA")
    return ()


def inventory_tool_node(state: SupportAgentState) -> dict[str, Any]:
    """Consulta alertas por sede y redacta instrucciones para delegar reposición."""
    question = state["question"]
    result = run_inventory_tool(
        InventoryToolInput(
            location_ids=_requested_location_ids(question),
            low_stock_only=True,
        )
    )
    if not result.success:
        return {"answer": result.error or "No pude consultar el inventario ahora mismo."}

    if not result.data:
        if result.checked_count == 0:
            return {"answer": "No hay productos de inventario registrados para consultar."}
        if result.without_minimum_count:
            return {
                "answer": (
                    "No encontré alertas entre los mínimos configurados, pero "
                    f"{result.without_minimum_count} combinaciones de producto y local no tienen mínimo definido. "
                    "No puedo confirmar si están por agotarse sin ese umbral."
                )
            }
        return {"answer": "No hay productos por debajo del mínimo configurado en los locales consultados."}

    lines = ["Alertas de inventario (consulta de solo lectura):"]
    for item in result.data:
        urgency = "CRÍTICA" if item["urgency"] == "crítica" else "BAJO MÍNIMO"
        stock = f"{item['current_stock']:g} {item['unit']}"
        line = (
            f"- {urgency}: {item['name']} en {item['city']} ({item['location_code']}): "
            f"quedan {stock}"
        )
        if item["minimum_stock"] is not None:
            line += f"; mínimo {item['minimum_stock']:g} {item['unit']}"
        if item["last_supplier_name"]:
            line += f". Último proveedor registrado: {item['last_supplier_name']}"
        else:
            line += ". No hay proveedor registrado para una entrada en ese local"
        line += ". Indicación para el administrador: revisar y solicitar reposición."
        lines.append(line)

    return {"answer": "\n".join(lines)}


def incident_tool_node(state: SupportAgentState) -> dict[str, Any]:
    """Resume incidencias del día sin afirmar responsables no registrados."""
    question = state["question"]
    normalized_question = _normalize_text(question)
    ticket_match = re.search(r"\bINC-\d{4}\b", question, re.IGNORECASE)
    requested_date_match = re.search(r"\b\d{4}-\d{2}-\d{2}\b", question)
    spanish_date_match = re.search(
        r"\b(\d{1,2})\s+de\s+(enero|febrero|marzo|abril|mayo|junio|"
        r"julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre)"
        r"(?:\s+de\s+(\d{4}))?\b",
        normalized_question,
    )
    requested_date: date | None = None
    if requested_date_match:
        try:
            requested_date = date.fromisoformat(requested_date_match.group(0))
        except ValueError:
            requested_date = None
    elif spanish_date_match:
        month_numbers = {
            "enero": 1, "febrero": 2, "marzo": 3, "abril": 4,
            "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
            "septiembre": 9, "setiembre": 9, "octubre": 10,
            "noviembre": 11, "diciembre": 12,
        }
        try:
            requested_date = date(
                int(spanish_date_match.group(3) or date.today().year),
                month_numbers[spanish_date_match.group(2)],
                int(spanish_date_match.group(1)),
            )
        except ValueError:
            requested_date = None
    requested_range_start: date | None = None
    requested_range_end: date | None = None
    year_match = re.search(r"\b(20\d{2})\b", normalized_question)
    month_count_match = re.search(
        r"\b(\d{1,2}|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce)\s+mes(?:es)?\b",
        normalized_question,
    )
    if requested_date:
        requested_range_start = requested_range_end = requested_date
    elif year_match:
        requested_range_start = date(int(year_match.group(1)), 1, 1)
        requested_range_end = date(int(year_match.group(1)), 12, 31)
    elif month_count_match:
        month_counts = {
            "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3,
            "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
            "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12,
        }
        months = int(month_count_match.group(1)) if month_count_match.group(1).isdigit() else month_counts[month_count_match.group(1)]
        requested_range_start = _subtract_months(date.today(), months)
        requested_range_end = date.today()
    requested_day_offset: int | None = None
    if not ticket_match:
        if requested_range_start is None:
            if "ayer" in normalized_question:
                requested_day_offset = -1
            elif "hoy" in normalized_question or "dia" in normalized_question:
                requested_day_offset = 0

    if ticket_match:
        result = run_incident_tool(IncidentToolInput(ticket_id=ticket_match.group(0).upper()))
    else:
        result = run_incident_tool(IncidentToolInput())

    if not result.success:
        return {"answer": result.error or "No pude consultar las incidencias ahora mismo."}

    requested_ids = set(_requested_location_ids(question))
    location_by_code = {str(item["code"]): item for item in locations()}
    if requested_ids:
        requested_codes = {
            code for code, location in location_by_code.items()
            if int(location["id"]) in requested_ids
        }
        incidents = [item for item in result.data if item.get("local_id") in requested_codes]
    else:
        incidents = result.data

    date_note = ""
    if not ticket_match:
        status_filter: set[str] = set()
        if "en seguimiento" in normalized_question or "en progreso" in normalized_question:
            status_filter = {"en_progreso"}
        elif any(term in normalized_question for term in ("abierta", "abiertas", "pendiente", "pendientes")):
            status_filter = {"abierta"}
        elif any(term in normalized_question for term in ("actual", "activas", "activa")):
            status_filter = {"abierta", "en_progreso"}

        if status_filter:
            incidents = [item for item in incidents if item.get("estado") in status_filter]
            if not incidents:
                return {"answer": "No hay incidencias con ese estado en los locales consultados."}
            date_note = "Mostrando incidencias abiertas/en seguimiento, de cualquier fecha registrada."

        if requested_date:
            def reported_on_requested_day(item: dict[str, Any]) -> bool:
                expected_day = requested_date
                return item.get("fecha_reporte") == expected_day.isoformat()

            day_incidents = [item for item in incidents if reported_on_requested_day(item)]
            requested_day_label = requested_date.isoformat()
            if day_incidents:
                incidents = day_incidents
                date_note = f"Incidencias registradas para {requested_day_label}."
            elif incidents:
                latest_date = max(str(item.get("fecha_reporte", "")) for item in incidents)
                incidents = [item for item in incidents if item.get("fecha_reporte") == latest_date]
                date_note = (
                    f"No hay incidencias registradas para {requested_day_label}; "
                    f"muestro el último día disponible ({latest_date})."
                )
        elif requested_range_start and requested_range_end:
            start_text = requested_range_start.isoformat()
            end_text = requested_range_end.isoformat()
            incidents = [
                item for item in incidents
                if start_text <= str(item.get("fecha_reporte", ""))[:10] <= end_text
            ]
            date_note = f"Incidencias registradas entre {start_text} y {end_text}."
        elif requested_day_offset is not None:
            def reported_on_requested_day(item: dict[str, Any]) -> bool:
                location = location_by_code.get(str(item.get("local_id", "")), {})
                try:
                    local_today = datetime.now(ZoneInfo(str(location.get("timezone", "UTC")))).date()
                except ZoneInfoNotFoundError:
                    local_today = date.today()
                expected_day = local_today + timedelta(days=requested_day_offset or 0)
                return item.get("fecha_reporte") == expected_day.isoformat()

            day_incidents = [item for item in incidents if reported_on_requested_day(item)]
            requested_day_label = "ayer" if requested_day_offset == -1 else "hoy"
            if day_incidents:
                incidents = day_incidents
                date_note = f"Incidencias registradas para {requested_day_label}, según la zona horaria de cada local."
            elif incidents:
                latest_date = max(str(item.get("fecha_reporte", "")) for item in incidents)
                incidents = [item for item in incidents if item.get("fecha_reporte") == latest_date]
                date_note = (
                    f"No hay incidencias registradas para {requested_day_label}; "
                    f"muestro el último día disponible ({latest_date})."
                )
        elif incidents and not status_filter:
            latest_date = max(str(item.get("fecha_reporte", "")) for item in incidents)
            incidents = [item for item in incidents if item.get("fecha_reporte") == latest_date]
            date_note = f"Mostrando el último día con incidencias registradas: {latest_date}."

    if not incidents:
        if ticket_match:
            return {"answer": f"No encontré la incidencia {ticket_match.group(0).upper()} en el registro."}
        if requested_range_start and requested_range_end and requested_range_start != requested_range_end:
            return {
                "answer": (
                    "No hay incidencias registradas entre "
                    f"{requested_range_start.isoformat()} y {requested_range_end.isoformat()}."
                )
            }
        day = requested_date.isoformat() if requested_date else "la fecha solicitada"
        if requested_ids:
            scope = ", ".join(sorted(requested_codes)) or "sedes seleccionadas"
            return {"answer": f"No hay incidencias registradas el {day} en los locales {scope}."}
        return {"answer": "Aún no hay incidencias registradas en el sistema."}

    last_update = max(
        str(item.get("updated_at") or item.get("created_at") or item.get("fecha_reporte", ""))
        for item in incidents
    )
    lines = []
    if date_note:
        lines.append(date_note)
    if last_update:
        lines.append(f"Última actualización registrada: {last_update}.")
    lines.append(f"Incidencias en el resumen: {len(incidents)}.")
    for incident in incidents[:20]:
        location_code = str(incident.get("local_id", "Local sin código"))
        location = location_by_code.get(location_code, {})
        city = location.get("city", "ciudad no registrada")
        display_name = str(location.get("display_name") or f"Brasaland {city}")
        location_label = f"{display_name} ({location_code})"
        state = incident.get("estado", "estado no registrado")
        status_label = {
            "en_progreso": "En seguimiento",
            "abierta": "Abierta",
            "resuelta": "Resuelta",
            "descartada": "Descartada",
        }.get(state, state)
        priority = str(incident.get("prioridad", "sin prioridad")).replace("_", " ").upper()
        title = incident.get("title", "Incidencia sin título")
        line = (
            f"- {incident.get('incident_id', 'Sin ID')} | {location_label} | "
            f"{status_label} | prioridad {priority}: {title}."
        )
        if state in {"abierta", "en_progreso"}:
            action = (
                "Pedir actualización al administrador del local."
                if state == "en_progreso"
                else "Delegar revisión con el administrador del local."
            )
            line += f" {action}"
        lines.append(line)

    if len(incidents) > 20:
        lines.append(f"Se muestran 20 de {len(incidents)} incidencias; consulta el panel para el listado completo.")
    return {"answer": "\n".join(lines)}


# ── Nodos de Memoria (Hito 8) ──────────────────────────────────────────


def memory_context_node(state: SupportAgentState) -> dict[str, Any]:
    """Inyecta contexto de memoria relevante antes de generar la respuesta.

    Recupera memorias almacenadas para el local (si se conoce) y las
    adjunta al estado para que `generate` pueda usarlas.
    """
    location_id = _infer_location(state.get("question", ""))
    if not location_id:
        return {}

    try:
        mm = _get_memory_manager()
        context = mm.get_context(location_id)
        if context:
            return {"memory_context": context}
    except Exception:
        pass

    return {}


def memory_evaluate_node(state: SupportAgentState) -> dict[str, Any]:
    """Evalúa la interacción completa para detectar hechos memorables.

    Se ejecuta DESPUÉS de generate. Si detecta algo memorable,
    inyecta `memory_proposal` y `memory_prompt` en el estado para
    que el cliente pueda mostrar la confirmación al usuario.
    """
    location_id = _infer_location(state.get("question", ""))
    if not location_id:
        return {}

    # Combinar pregunta + respuesta como interacción a evaluar
    interaction = f"{state.get('question', '')}\n{state.get('answer', '')}"

    try:
        mm = _get_memory_manager()
        proposal, prompt = mm.evaluate_and_propose(
            interaction_text=interaction,
            location_id=location_id,
        )
        if proposal and prompt:
            return {
                "memory_proposal": proposal.id,
                "memory_prompt": prompt,
            }
    except Exception:
        pass

    return {}


# ── Rutas ──────────────────────────────────────────────────────────────


def route_after_receive(state: SupportAgentState) -> Literal["retrieve", "inventory_tool", "incident_tool", "reject"]:
    if state.get("error"):
        return "reject"
    if _is_incident_question(state["question"]):
        return "incident_tool"
    return "inventory_tool" if _is_inventory_question(state["question"]) else "retrieve"


def route_after_retrieve(state: SupportAgentState) -> Literal["generate", "no_context"]:
    return "generate" if state.get("documents") else "no_context"


# ── Helpers ────────────────────────────────────────────────────────────

# Expresión regular para detectar IDs de local tipo L01, L02, ..., L14
_LOCATION_PATTERN = __import__("re").compile(r"\b(L\d{2})\b", __import__("re").IGNORECASE)


def _infer_location(text: str) -> str:
    """Intenta extraer un ID de local del texto de la pregunta."""
    if not text:
        return ""
    match = _LOCATION_PATTERN.search(text)
    return match.group(1).upper() if match else ""
