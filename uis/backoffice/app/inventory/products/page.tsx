"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { fetchIngredientPrices, fetchProducts, updateIngredientPrice } from "../lib";
import type { Ingredient, IngredientPrice } from "../types";

/*
 * Umbrales de stock (documentados):
 * - current_stock <= stock_minimo * 0.5 → crítico (rojo)
 * - current_stock <= stock_minimo       → bajo (naranja)
 * - current_stock > stock_minimo        → saludable (verde)
 * - current_stock === 0                 → sin stock (gris)
 */

function stockIndicatorClass(item: Ingredient): string {
  if (item.current_stock <= 0) return "bg-stone-700 text-stone-400";
  if (item.current_stock <= item.stock_minimo * 0.5) return "bg-red-900 text-red-200";
  if (item.current_stock <= item.stock_minimo) return "bg-orange-900 text-orange-200";
  return "bg-emerald-900 text-emerald-200";
}

function stockLabel(item: Ingredient): string {
  if (item.current_stock <= 0) return "Sin stock";
  if (item.current_stock <= item.stock_minimo * 0.5) return "Crítico";
  if (item.current_stock <= item.stock_minimo) return "Bajo";
  return "Disponible";
}

export default function ProductsPage() {
  const [products, setProducts] = useState<Ingredient[]>([]);
  const [prices, setPrices] = useState<Record<string, string>>({});
  const [savingPrice, setSavingPrice] = useState<string | null>(null);
  const [priceMessage, setPriceMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  /*
   * useMemo: la clasificación de estado de stock recorre TODOS los productos
   * aplicando 4 umbrales por cada uno (0, minimo*0.5, minimo, saludable).
   * Es un cálculo no trivial (120+ productos en producción real) que solo
   * depende de `products`, así que lo memoizamos para que el render de la
   * tabla no lo repita si el estado no cambió.
   */
  const productStatus = useMemo(() => {
    const map = new Map<
      number,
      { indicatorClass: string; label: string }
    >();
    for (const item of products) {
      map.set(item.id, {
        indicatorClass: stockIndicatorClass(item),
        label: stockLabel(item),
      });
    }
    return map;
  }, [products]);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [data, priceData] = await Promise.all([fetchProducts(), fetchIngredientPrices()]);
      setProducts(data);
      setPrices(Object.fromEntries(priceData.map((price) => [`${price.ingredient_id}-${price.currency}`, price.unit_price])));
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "Error al cargar productos";
      setError(message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function savePrice(productId: number, currency: IngredientPrice["currency"]) {
    const key = `${productId}-${currency}`;
    const value = prices[key] ?? "";
    if (!value || !Number.isSafeInteger(Number(value)) || Number(value) < 1) {
      setPriceMessage("Introduce un precio entero mayor que cero.");
      return;
    }
    setSavingPrice(key);
    setPriceMessage(null);
    try {
      const saved = await updateIngredientPrice(productId, currency, value);
      setPrices((current) => ({ ...current, [key]: saved.unit_price }));
      setPriceMessage("Precio guardado.");
    } catch (err: unknown) {
      setPriceMessage(err instanceof Error ? err.message : "No se pudo guardar el precio.");
    } finally {
      setSavingPrice(null);
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <p className="text-stone-400">Cargando productos…</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl border border-red-700 bg-red-950 p-6 text-center">
        <p className="text-red-200">{error}</p>
        <button
          onClick={load}
          className="mt-4 rounded-lg bg-red-800 px-4 py-2 text-sm text-white hover:bg-red-700"
        >
          Reintentar
        </button>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-10 sm:px-6 lg:px-8">
      <header className="rounded-3xl border border-cyan-300/30 bg-gradient-to-br from-stone-900 to-cyan-950 p-8 shadow-2xl shadow-black/40">
        <p className="text-xs font-bold uppercase tracking-[0.18em] text-cyan-300">
          Inventario Brasaland
        </p>
        <h1 className="mt-4 text-3xl font-black leading-tight sm:text-4xl">
          Gestión de productos
        </h1>
        <p className="mt-4 max-w-3xl text-sm text-stone-300 sm:text-base">
          {products.length} producto{products.length !== 1 ? "s" : ""} registrado
          {products.length !== 1 ? "s" : ""}
        </p>
      </header>

      <nav className="mt-6 flex flex-wrap gap-3 text-sm">
        <Link
          href="/"
          className="rounded-full border border-stone-700 px-4 py-2 text-stone-200 transition hover:border-cyan-300 hover:text-cyan-200"
        >
          Volver al panel principal
        </Link>
      </nav>

      {priceMessage && <p role="status" className="text-sm text-stone-200">{priceMessage}</p>}

      {products.length === 0 ? (
        <div className="rounded-xl border border-stone-700 bg-stone-900 p-8 text-center">
          <p className="text-stone-400">No hay productos registrados en el inventario.</p>
        </div>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-stone-700 bg-stone-950">
          <table className="min-w-full text-left text-sm">
            <thead className="border-b border-stone-700 bg-stone-900">
              <tr className="text-stone-200">
                <th className="px-4 py-3 font-semibold">Nombre</th>
                <th className="px-4 py-3 font-semibold">SKU</th>
                <th className="px-4 py-3 font-semibold">Categoría</th>
                <th className="px-4 py-3 font-semibold">País</th>
                <th className="px-4 py-3 font-semibold">Unidad</th>
                <th className="px-4 py-3 font-semibold">Precio COP</th>
                <th className="px-4 py-3 font-semibold">Precio USD</th>
                <th className="px-4 py-3 font-semibold text-right">Stock actual</th>
                <th className="px-4 py-3 font-semibold">Estado</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody>
              {products.map((item) => {
                const status = productStatus.get(item.id);
                return (
                <tr
                  key={item.id}
                  className="border-b border-stone-800/60 hover:bg-stone-800/30"
                >
                  <td className="px-4 py-3 font-medium text-stone-100">
                    {item.name}
                  </td>
                  <td className="px-4 py-3 text-white">{item.sku}</td>
                  <td className="px-4 py-3 text-white">{item.category}</td>
                  <td className="px-4 py-3 text-white">{item.country}</td>
                  <td className="px-4 py-3 text-white">{item.unit}</td>
                  {(["COP", "USD"] as const).map((currency) => {
                    const key = `${item.id}-${currency}`;
                    return (
                      <td key={currency} className="px-4 py-3">
                        <div className="flex gap-2">
                          <input
                            type="number"
                            min="1"
                            step="1"
                            value={prices[key] ?? ""}
                            onChange={(event) => setPrices((current) => ({ ...current, [key]: event.target.value }))}
                            aria-label={`Precio ${currency} de ${item.name}`}
                            className="w-28 rounded border border-stone-600 bg-stone-950 px-2 py-1 text-white"
                          />
                          <button type="button" disabled={savingPrice !== null} onClick={() => void savePrice(item.id, currency)} className="rounded border border-stone-600 px-2 py-1 text-stone-200 disabled:opacity-50">
                            Guardar
                          </button>
                        </div>
                      </td>
                    );
                  })}
                  <td className="px-4 py-3 text-right font-bold text-white">
                    {item.current_stock}
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`inline-block rounded-full px-3 py-1 text-xs font-bold ${status?.indicatorClass ?? ""}`}
                    >
                      {status?.label ?? ""}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex gap-2">
                      <a
                        href={`/inventory/orders/inbound?product_id=${item.id}`}
                        className="rounded-lg bg-emerald-800 px-3 py-1.5 text-xs font-bold text-emerald-100 hover:bg-emerald-700"
                      >
                        + Entrada
                      </a>
                      <a
                        href={`/inventory/orders/outbound?product_id=${item.id}`}
                        className="rounded-lg bg-amber-800 px-3 py-1.5 text-xs font-bold text-amber-100 hover:bg-amber-700"
                      >
                        - Salida
                      </a>
                    </div>
                  </td>
                </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}