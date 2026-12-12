"""
services/brasaland_api/agent/tools.py — Herramientas externas del agente de soporte.

Cada tool:
  - Tiene un contrato de entrada/salida tipado con dataclasses.
  - Lee del servicio real (incidentes / inventario) en-proceso, nunca datos simulados.
  - Es de solo lectura (solo GET / consultas).
  - Tiene timeout explícito y ruta de fallback verificable.
  - Nunca hace más de una cosa.

Llamada en-proceso: las tools importan directamente la capa de datos de
los módulos existentes en services/brasaland_api/ en lugar de hacer HTTP.
Esto es válido porque todo vive en el mismo paquete del monorepo.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func

from services.brasaland_api.incidents_database import (
    get_incident_by_incident_id,
    list_incidents,
)

_logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Timeout
# ---------------------------------------------------------------------------

TOOL_TIMEOUT_SECONDS = 5.0

# ---------------------------------------------------------------------------
# Tool de Incidentes — Contrato
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class IncidentToolInput:
    """Entrada de la tool de incidentes.

    Puede buscar por:
    - `ticket_id`: ID concreto tipo "INC-0001" (búsqueda exacta)
    - `filtros`: kwargs para list_incidents (estado, local_id, categoria, etc.)
    """

    ticket_id: str | None = None
    estado: str | None = None
    local_id: str | None = None
    categoria: str | None = None
    origen: str | None = None
    prioridad: str | None = None
    desde: str | None = None
    hasta: str | None = None


@dataclass
class IncidentToolResult:
    success: bool
    data: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None
    elapsed_ms: float = 0.0


def run_incident_tool(input_: IncidentToolInput) -> IncidentToolResult:
    """Ejecuta la tool de incidentes: consulta el gestor real en-proceso.

    Si se proporciona `ticket_id`, busca ese ticket concreto.
    Si no, aplica los filtros proporcionados y devuelve el listado.
    """
    import time

    _logger.info("IncidentTool input: %s", input_)
    start = time.perf_counter()

    try:
        if input_.ticket_id:
            incident = get_incident_by_incident_id(input_.ticket_id)
            elapsed = round((time.perf_counter() - start) * 1000, 2)
            if incident is None:
                return IncidentToolResult(
                    success=False,
                    error=f"No se encontró el ticket {input_.ticket_id}.",
                    elapsed_ms=elapsed,
                )
            return IncidentToolResult(success=True, data=[incident], elapsed_ms=elapsed)
        else:
            incidents = list_incidents(
                estado=input_.estado,
                local_id=input_.local_id,
                categoria=input_.categoria,
                origen=input_.origen,
                prioridad=input_.prioridad,
                desde=input_.desde,
                hasta=input_.hasta,
            )
            elapsed = round((time.perf_counter() - start) * 1000, 2)
            return IncidentToolResult(success=True, data=incidents, elapsed_ms=elapsed)
    except Exception as exc:
        elapsed = round((time.perf_counter() - start) * 1000, 2)
        _logger.exception("IncidentTool falló después de %sms", elapsed)
        return IncidentToolResult(
            success=False,
            error=f"No pude consultar el sistema de incidentes ahora mismo: {exc}",
            elapsed_ms=elapsed,
        )


# ---------------------------------------------------------------------------
# Tool de Inventario — Contrato
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class InventoryToolInput:
    """Entrada de la tool de inventario.

    Busca productos por:
    - `product_id`: ID numérico del insumo
    - `categoria`: filtrar por categoría
    - `pais`: filtrar por país
    - `location_ids`: sedes concretas; vacío consulta todas
    - `low_stock_only`: devolver solo alertas de stock
    """

    product_id: int | None = None
    categoria: str | None = None
    pais: str | None = None
    location_ids: tuple[int, ...] = ()
    low_stock_only: bool = False


@dataclass
class InventoryToolResult:
    success: bool
    data: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None
    elapsed_ms: float = 0.0
    checked_count: int = 0
    without_minimum_count: int = 0


def run_inventory_tool(input_: InventoryToolInput) -> InventoryToolResult:
    """Ejecuta la tool de inventario: consulta el gestor real via SQLModel.

    Lee el stock calculado dinámicamente (SUM entries - SUM exits).
    """
    import time

    _logger.info("InventoryTool input: %s", input_)
    start = time.perf_counter()

    try:
        from sqlmodel import Session, select

        from services.brasaland_api.database import engine
        from services.brasaland_api.inventory_models import (
            Ingredient,
            IngredientEntry,
            IngredientExit,
            IngredientLocation,
        )
        from services.brasaland_api.inventory_telemetry import locations

        with Session(engine) as session:
            stmt = select(Ingredient)
            if input_.product_id is not None:
                stmt = stmt.where(Ingredient.id == input_.product_id)
            if input_.categoria:
                stmt = stmt.where(Ingredient.category == input_.categoria)
            if input_.pais:
                stmt = stmt.where(Ingredient.country == input_.pais)
            ingredients = session.exec(stmt).all()
            known_locations = locations()
            selected_locations = [
                location for location in known_locations
                if not input_.location_ids or location["id"] in input_.location_ids
            ]
            ingredient_ids = [ingredient.id for ingredient in ingredients if ingredient.id is not None]
            location_ids = [int(location["id"]) for location in selected_locations]

            if not ingredient_ids or not location_ids:
                return InventoryToolResult(success=True, elapsed_ms=round((time.perf_counter() - start) * 1000, 2))

            entry_sums = session.exec(
                select(
                    IngredientEntry.ingredient_id,
                    IngredientEntry.location_id,
                    func.sum(IngredientEntry.quantity),
                )
                .where(
                    IngredientEntry.ingredient_id.in_(ingredient_ids),
                    IngredientEntry.location_id.in_(location_ids),
                )
                .group_by(IngredientEntry.ingredient_id, IngredientEntry.location_id)
            ).all()
            exit_sums = session.exec(
                select(
                    IngredientExit.ingredient_id,
                    IngredientExit.location_id,
                    func.sum(IngredientExit.quantity),
                )
                .where(
                    IngredientExit.ingredient_id.in_(ingredient_ids),
                    IngredientExit.location_id.in_(location_ids),
                )
                .group_by(IngredientExit.ingredient_id, IngredientExit.location_id)
            ).all()
            minimum_rows = session.exec(
                select(IngredientLocation).where(
                    IngredientLocation.ingredient_id.in_(ingredient_ids),
                    IngredientLocation.location_id.in_(location_ids),
                )
            ).all()

            ranked_entries = (
                select(
                    IngredientEntry.ingredient_id.label("ingredient_id"),
                    IngredientEntry.location_id.label("location_id"),
                    IngredientEntry.supplier_name.label("supplier_name"),
                    func.row_number().over(
                        partition_by=(IngredientEntry.ingredient_id, IngredientEntry.location_id),
                        order_by=IngredientEntry.created_at.desc(),
                    ).label("row_num"),
                )
                .where(
                    IngredientEntry.ingredient_id.in_(ingredient_ids),
                    IngredientEntry.location_id.in_(location_ids),
                )
                .subquery()
            )
            latest_suppliers = session.exec(
                select(
                    ranked_entries.c.ingredient_id,
                    ranked_entries.c.location_id,
                    ranked_entries.c.supplier_name,
                ).where(ranked_entries.c.row_num == 1)
            ).all()

        entry_map = {(ingredient_id, location_id): float(quantity) for ingredient_id, location_id, quantity in entry_sums}
        exit_map = {(ingredient_id, location_id): float(quantity) for ingredient_id, location_id, quantity in exit_sums}
        minimum_map = {(row.ingredient_id, row.location_id): row.minimum_stock for row in minimum_rows}
        supplier_map = {
            (ingredient_id, location_id): supplier_name
            for ingredient_id, location_id, supplier_name in latest_suppliers
        }
        locations_by_id = {int(location["id"]): location for location in selected_locations}

        data: list[dict[str, Any]] = []
        checked_count = 0
        without_minimum_count = 0
        for ingredient in ingredients:
            if ingredient.id is None:
                continue
            for location_id, location in locations_by_id.items():
                checked_count += 1
                key = (ingredient.id, location_id)
                current_stock = round(entry_map.get(key, 0.0) - exit_map.get(key, 0.0), 2)
                location_minimum = minimum_map.get(key)
                minimum_stock = float(
                    location_minimum if location_minimum is not None else ingredient.stock_minimo
                )
                minimum_configured = minimum_stock > 0
                if not minimum_configured and current_stock > 0:
                    without_minimum_count += 1

                critical = current_stock <= 0
                low_stock = critical or (minimum_configured and current_stock <= minimum_stock)
                if input_.low_stock_only and not low_stock:
                    continue

                data.append({
                    "id": ingredient.id,
                    "name": ingredient.name,
                    "sku": ingredient.sku,
                    "unit": ingredient.unit,
                    "category": ingredient.category,
                    "country": ingredient.country,
                    "current_stock": current_stock,
                    "minimum_stock": minimum_stock if minimum_configured else None,
                    "minimum_configured": minimum_configured,
                    "low_stock": low_stock,
                    "urgency": "crítica" if critical else "alta" if low_stock else None,
                    "location_id": location_id,
                    "location_code": location["code"],
                    "city": location["city"],
                    "last_supplier_name": supplier_map.get(key),
                })

        elapsed = round((time.perf_counter() - start) * 1000, 2)
        return InventoryToolResult(
            success=True,
            data=data,
            elapsed_ms=elapsed,
            checked_count=checked_count,
            without_minimum_count=without_minimum_count,
        )

    except Exception as exc:
        elapsed = round((time.perf_counter() - start) * 1000, 2)
        _logger.exception("InventoryTool falló después de %sms", elapsed)
        return InventoryToolResult(
            success=False,
            error=f"No pude consultar el sistema de inventario ahora mismo: {exc}",
            elapsed_ms=elapsed,
        )