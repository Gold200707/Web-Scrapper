"use client";

import React, { useState, useEffect, useMemo } from "react";
import Link from "next/link";
import { api, ScrapedProduct } from "@/services/api";
import {
  Search,
  ArrowUpDown,
  ExternalLink,
  Package,
  Loader2,
  ArrowLeft,
  RefreshCw,
  RotateCcw,
} from "lucide-react";

const USD_TO_BRL_RATE = Number(process.env.NEXT_PUBLIC_USD_TO_BRL_RATE || "5.50");

const normalizePrice = (rawPrice: number | string): number => {
  const num = Number(rawPrice);
  if (isNaN(num)) return 0;

  if (num > 0 && num < 10) {
    return num * 1000;
  }
  return num;
};

const resolveCurrency = (product: ScrapedProduct): string => {
  const explicit = product.currency?.trim().toUpperCase();
  if (explicit) return explicit;

  if (product.platform?.trim().toLowerCase() === "ebay") {
    return "USD";
  }

  return "BRL";
};

const convertToBrl = (price: number, product: ScrapedProduct): number => {
  if (!Number.isFinite(price) || price <= 0) return 0;
  const currency = resolveCurrency(product);
  if (currency === "USD") {
    return price * USD_TO_BRL_RATE;
  }
  return price;
};

const formatBrl = (value: number): string =>
  `R$ ${value.toLocaleString("pt-BR", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;

export default function ProductsExplorer() {
  const [products, setProducts] = useState<ScrapedProduct[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");

  // Filtros de preço (em BRL)
  const [minPrice, setMinPrice] = useState<string>("");
  const [maxPrice, setMaxPrice] = useState<string>("");

  // Ordenação: "asc" (menor preço), "desc" (maior preço), "" (padrão)
  const [sortOrder, setSortOrder] = useState<"asc" | "desc" | "">("");

  const fetchProducts = async () => {
    setLoading(true);
    try {
      const data = await api.getProducts("");
      const normalizedData = (data || []).map((p) => ({
        ...p,
        price: normalizePrice(p.price),
      }));
      setProducts(normalizedData);
    } catch (error) {
      console.error("Erro ao carregar produtos:", error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchProducts();
  }, []);

  const hasActiveFilters =
    Boolean(searchQuery.trim()) ||
    minPrice !== "" ||
    maxPrice !== "" ||
    sortOrder !== "";

  const handleClearFilters = () => {
    setSearchQuery("");
    setMinPrice("");
    setMaxPrice("");
    setSortOrder("");
  };

  const filteredAndSortedProducts = useMemo(() => {
    const withBrlPrice = products.map((product) => ({
      product,
      brlPrice: convertToBrl(product.price, product),
    }));

    let result = withBrlPrice;

    if (searchQuery.trim()) {
      const queryLower = searchQuery.toLowerCase();
      result = result.filter(({ product }) =>
        product.title.toLowerCase().includes(queryLower)
      );
    }

    if (minPrice !== "" && !isNaN(Number(minPrice))) {
      const min = Number(minPrice);
      result = result.filter(({ brlPrice }) => brlPrice >= min);
    }

    if (maxPrice !== "" && !isNaN(Number(maxPrice))) {
      const max = Number(maxPrice);
      result = result.filter(({ brlPrice }) => brlPrice <= max);
    }

    if (sortOrder === "asc") {
      result = [...result].sort((a, b) => a.brlPrice - b.brlPrice);
    } else if (sortOrder === "desc") {
      result = [...result].sort((a, b) => b.brlPrice - a.brlPrice);
    }

    return result;
  }, [products, searchQuery, minPrice, maxPrice, sortOrder]);

  return (
    <main className="min-h-screen bg-[#090d16] text-slate-100 py-8 px-4 sm:px-6 lg:px-10">
      <div className="max-w-7xl mx-auto space-y-7">
        {/* Header & Navegação */}
        <header className="flex flex-col md:flex-row justify-between items-start md:items-center gap-5 pb-6 border-b border-slate-800/80">
          <div className="flex items-start sm:items-center gap-4">
            <Link
              href="/"
              className="p-2.5 bg-slate-900/80 border border-slate-800 hover:bg-slate-800 hover:border-slate-700 text-slate-300 hover:text-white rounded-xl transition shrink-0"
              title="Voltar ao Painel"
            >
              <ArrowLeft className="w-5 h-5" />
            </Link>

            <div>
              <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-white flex items-center gap-3">
                <Package className="w-7 h-7 text-indigo-400 shrink-0" />
                Explorador de Produtos
              </h1>
              <p className="text-slate-400 text-sm mt-1">
                Compare preços convertidos em BRL e filtre os itens coletados na base.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <span className="px-3.5 py-1.5 bg-slate-900/80 border border-slate-800/90 rounded-full text-xs font-mono text-slate-300">
              {filteredAndSortedProducts.length}{" "}
              {filteredAndSortedProducts.length === 1 ? "item" : "itens"} exibidos
            </span>

            <button
              onClick={fetchProducts}
              disabled={loading}
              className="inline-flex items-center gap-2 px-4 py-2 bg-slate-900 hover:bg-slate-800 disabled:opacity-50 text-slate-200 font-medium text-xs rounded-xl transition border border-slate-800 hover:border-slate-700"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
              Atualizar Lista
            </button>
          </div>
        </header>

        {/* Barra de Filtros */}
        <section className="bg-slate-900/55 border border-slate-800/80 p-5 sm:p-6 rounded-2xl space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 items-end">
            <div className="space-y-1.5">
              <label className="block text-xs font-medium text-slate-300">
                Buscar por Título
              </label>
              <div className="relative">
                <Search className="absolute left-3.5 top-3 w-4 h-4 text-slate-500" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Ex: RTX 4060..."
                  className="w-full bg-slate-950/90 border border-slate-800 focus:border-indigo-500/80 rounded-xl pl-10 pr-3.5 py-2.5 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none transition"
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <label className="block text-xs font-medium text-slate-300">
                Preço Mínimo (R$)
              </label>
              <input
                type="number"
                min={0}
                value={minPrice}
                onChange={(e) => setMinPrice(e.target.value)}
                placeholder="0.00"
                className="w-full bg-slate-950/90 border border-slate-800 focus:border-indigo-500/80 rounded-xl px-3.5 py-2.5 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none transition"
              />
            </div>

            <div className="space-y-1.5">
              <label className="block text-xs font-medium text-slate-300">
                Preço Máximo (R$)
              </label>
              <input
                type="number"
                min={0}
                value={maxPrice}
                onChange={(e) => setMaxPrice(e.target.value)}
                placeholder="9999.00"
                className="w-full bg-slate-950/90 border border-slate-800 focus:border-indigo-500/80 rounded-xl px-3.5 py-2.5 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none transition"
              />
            </div>

            <div className="space-y-1.5">
              <label className="block text-xs font-medium text-slate-300">
                Ordenar por Preço
              </label>
              <div className="relative">
                <ArrowUpDown className="absolute left-3.5 top-3 w-4 h-4 text-slate-500" />
                <select
                  value={sortOrder}
                  onChange={(e) =>
                    setSortOrder(e.target.value as "asc" | "desc" | "")
                  }
                  className="w-full bg-slate-950/90 border border-slate-800 focus:border-indigo-500/80 rounded-xl pl-10 pr-3.5 py-2.5 text-sm text-slate-100 focus:outline-none transition appearance-none"
                >
                  <option value="">Padrão</option>
                  <option value="asc">Menor para Maior Preço</option>
                  <option value="desc">Maior para Menor Preço</option>
                </select>
              </div>
            </div>
          </div>

          {hasActiveFilters && (
            <div className="flex items-center justify-end pt-1">
              <button
                onClick={handleClearFilters}
                className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-indigo-300 transition"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                Limpar filtros e ordenação
              </button>
            </div>
          )}
        </section>

        {/* Grid de Produtos */}
        {loading ? (
          <div className="flex flex-col items-center justify-center py-24 bg-slate-900/30 border border-slate-800/80 rounded-2xl space-y-3">
            <Loader2 className="w-8 h-8 text-indigo-400 animate-spin" />
            <p className="text-slate-400 text-sm">
              Carregando produtos da base...
            </p>
          </div>
        ) : filteredAndSortedProducts.length === 0 ? (
          <div className="text-center py-20 px-4 bg-slate-900/30 border border-slate-800/80 rounded-2xl">
            <Package className="w-11 h-11 text-slate-600 mx-auto mb-3" />
            <h2 className="text-base font-semibold text-slate-200">
              Nenhum produto encontrado
            </h2>
            <p className="text-slate-500 text-sm mt-1 max-w-md mx-auto">
              Ajuste os filtros aplicados ou execute os scrapers no painel principal para popular a base.
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-5">
            {filteredAndSortedProducts.map(({ product, brlPrice }) => {
              const isUsd = resolveCurrency(product) === "USD";

              return (
                <article
                  key={product.external_id || product.product_url}
                  className="group bg-slate-900/70 hover:bg-slate-900 border border-slate-800/90 hover:border-slate-700 rounded-2xl overflow-hidden flex flex-col justify-between transition-all duration-200"
                >
                  <div>
                    <div className="relative h-48 bg-slate-950/90 border-b border-slate-800/80 flex items-center justify-center overflow-hidden p-4">
                      {product.image_url ? (
                        <img
                          src={product.image_url}
                          alt={product.title}
                          referrerPolicy="no-referrer"
                          className="object-contain h-full w-full group-hover:scale-[1.02] transition-transform duration-200"
                          onError={(e) => {
                            (e.target as HTMLImageElement).style.display = "none";
                          }}
                        />
                      ) : (
                        <Package className="w-10 h-10 text-slate-700" />
                      )}

                      <span className="absolute top-3 left-3 px-2.5 py-1 bg-slate-900/90 text-indigo-300 border border-indigo-500/25 rounded-full text-[11px] font-medium backdrop-blur-sm">
                        {product.platform}
                      </span>

                      <span
                        className={`absolute top-3 right-3 px-2.5 py-1 rounded-full text-[11px] font-medium backdrop-blur-sm ${
                          product.condition === "new"
                            ? "bg-emerald-500/10 text-emerald-300 border border-emerald-500/25"
                            : "bg-amber-500/10 text-amber-300 border border-amber-500/25"
                        }`}
                      >
                        {product.condition === "new" ? "Novo" : "Usado"}
                      </span>
                    </div>

                    <div className="p-4 space-y-3">
                      <h2
                        className="text-sm font-medium text-slate-200 line-clamp-2 min-h-[2.5rem] leading-snug"
                        title={product.title}
                      >
                        {product.title}
                      </h2>

                      <div className="pt-1 space-y-1">
                        <p className="text-xl font-bold tracking-tight text-white">
                          {formatBrl(brlPrice)}
                        </p>

                        {isUsd && (
                          <p className="text-[11px] font-mono text-slate-400">
                            US${" "}
                            {Number(product.price).toLocaleString("en-US", {
                              minimumFractionDigits: 2,
                              maximumFractionDigits: 2,
                            })}{" "}
                            · câmbio R$ {USD_TO_BRL_RATE.toFixed(2)}
                          </p>
                        )}
                      </div>
                    </div>
                  </div>

                  <div className="px-4 pb-4 pt-1">
                    <a
                      href={product.product_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="w-full inline-flex items-center justify-center gap-2 py-2.5 px-3 bg-slate-800/90 hover:bg-indigo-600 text-slate-200 hover:text-white border border-slate-700/70 hover:border-indigo-500 font-medium text-xs rounded-xl transition-colors"
                    >
                      Ver no Marketplace
                      <ExternalLink className="w-3.5 h-3.5" />
                    </a>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </div>
    </main>
  );
}