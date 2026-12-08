"use client";

import React, { useState, useEffect, useMemo } from "react";
import Link from "next/link";
import { api, ScrapedProduct } from "@/services/api";
import { Search, ArrowUpDown, ExternalLink, Package, Loader2, ArrowLeft } from "lucide-react";

export default function ProductsExplorer() {
  const [products, setProducts] = useState<ScrapedProduct[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  
  // Filtros de preço
  const [minPrice, setMinPrice] = useState<string>("");
  const [maxPrice, setMaxPrice] = useState<string>("");

  // Ordenação: "asc" (menor preço), "desc" (maior preço), "" (padrão)
  const [sortOrder, setSortOrder] = useState<"asc" | "desc" | "">("");

  // Função auxiliar para normalizar e corrigir preços mal formatados vindos do scraper
  const normalizePrice = (rawPrice: number | string): number => {
    const num = Number(rawPrice);
    if (isNaN(num)) return 0;
    
    // Se o preço veio como decimal incorreto (ex: 1.76 ou 2.00 para uma placa de vídeo),
    // ajustamos para o valor real caso seja óbvio que o separador foi trocado.
    // Podes ajustar este multiplicador se o teu scraper estiver a dividir por 1000.
    if (num > 0 && num < 10) {
      return num * 1000; // Ex: 1.76 vira 1760.00
    }
    return num;
  };

  // Função para buscar todos os produtos da API
  const fetchProducts = async () => {
    setLoading(true);
    try {
      const data = await api.getProducts(""); 
      // Normaliza o preço de cada produto logo no carregamento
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

  // Filtragem e Ordenação local
  const filteredAndSortedProducts = useMemo(() => {
    let result = [...products];

    // Filtro por termo de busca (título)
    if (searchQuery.trim()) {
      const queryLower = searchQuery.toLowerCase();
      result = result.filter((p) => p.title.toLowerCase().includes(queryLower));
    }

    // Filtro por preço mínimo
    if (minPrice !== "" && !isNaN(Number(minPrice))) {
      result = result.filter((p) => p.price >= Number(minPrice));
    }

    // Filtro por preço máximo
    if (maxPrice !== "" && !isNaN(Number(maxPrice))) {
      result = result.filter((p) => p.price <= Number(maxPrice));
    }

    // Ordenação por preço
    if (sortOrder === "asc") {
      result.sort((a, b) => a.price - b.price);
    } else if (sortOrder === "desc") {
      result.sort((a, b) => b.price - a.price);
    }

    return result;
  }, [products, searchQuery, minPrice, maxPrice, sortOrder]);

  return (
    <main className="min-h-screen bg-[#0f172a] text-slate-100 p-6 md:p-10">
      <div className="max-w-7xl mx-auto space-y-8">
        
        {/* Header & Navegação */}
        <header className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 border-b border-slate-800 pb-6">
          <div className="flex items-center gap-4">
            <Link
              href="/"
              className="p-2.5 bg-slate-900 border border-slate-800 hover:bg-slate-800 text-slate-300 rounded-xl transition"
              title="Voltar ao Painel"
            >
              <ArrowLeft className="w-5 h-5" />
            </Link>
            <div>
              <h1 className="text-3xl font-bold tracking-tight text-white flex items-center gap-3">
                <Package className="w-8 h-8 text-indigo-500" />
                Explorador de Produtos
              </h1>
              <p className="text-slate-400 text-sm mt-1">
                Visualizando todos os itens coletados e armazenados no banco de dados.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={fetchProducts}
              className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 font-medium text-xs rounded-xl transition border border-slate-700"
            >
              Atualizar Lista
            </button>
            <span className="px-3 py-1 bg-slate-900 border border-slate-800 rounded-full text-xs font-mono text-slate-400">
              {filteredAndSortedProducts.length} itens exibidos
            </span>
          </div>
        </header>

        {/* Barra de Filtros */}
        <section className="bg-slate-900/60 border border-slate-800 p-5 rounded-2xl shadow-lg grid grid-cols-1 md:grid-cols-4 gap-4 items-end">
          <div>
            <label className="block text-xs font-semibold uppercase text-slate-400 mb-1">Buscar por Título</label>
            <div className="relative">
              <Search className="absolute left-3 top-2.5 w-4 h-4 text-slate-500" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Ex: RTX 4060..."
                className="w-full bg-slate-950 border border-slate-800 rounded-xl pl-9 pr-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-indigo-500"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase text-slate-400 mb-1">Preço Mínimo (R$)</label>
            <input
              type="number"
              value={minPrice}
              onChange={(e) => setMinPrice(e.target.value)}
              placeholder="0.00"
              className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase text-slate-400 mb-1">Preço Máximo (R$)</label>
            <input
              type="number"
              value={maxPrice}
              onChange={(e) => setMaxPrice(e.target.value)}
              placeholder="9999.00"
              className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase text-slate-400 mb-1">Ordenar por Preço</label>
            <div className="relative">
              <ArrowUpDown className="absolute left-3 top-2.5 w-4 h-4 text-slate-500" />
              <select
                value={sortOrder}
                onChange={(e) => setSortOrder(e.target.value as "asc" | "desc" | "")}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl pl-9 pr-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-indigo-500 appearance-none"
              >
                <option value="">Padrão</option>
                <option value="asc">Menor para Maior Preço</option>
                <option value="desc">Maior para Menor Preço</option>
              </select>
            </div>
          </div>
        </section>

        {/* Grid de Produtos */}
        {loading ? (
          <div className="flex flex-col items-center justify-center py-24 space-y-4">
            <Loader2 className="w-8 h-8 text-indigo-500 animate-spin" />
            <p className="text-slate-400 text-sm">Carregando todos os produtos da base...</p>
          </div>
        ) : filteredAndSortedProducts.length === 0 ? (
          <div className="text-center py-24 bg-slate-900/30 border border-slate-800 rounded-2xl">
            <Package className="w-12 h-12 text-slate-600 mx-auto mb-3" />
            <h3 className="text-lg font-medium text-slate-300">Nenhum produto encontrado</h3>
            <p className="text-slate-500 text-sm mt-1">Execute scrapers no painel principal para popular o banco de dados.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-6">
            {filteredAndSortedProducts.map((product) => (
              <div
                key={product.external_id || product.product_url}
                className="bg-slate-900 border border-slate-800 rounded-2xl overflow-hidden shadow-lg flex flex-col justify-between hover:border-slate-700 transition"
              >
                <div>
                  <div className="relative h-48 bg-slate-950 border-b border-slate-800 flex items-center justify-center overflow-hidden p-4">
                    {product.image_url ? (
                      <img
                        src={product.image_url}
                        alt={product.title}
                        referrerPolicy="no-referrer"
                        className="object-contain h-full w-full"
                        onError={(e) => {
                          (e.target as HTMLImageElement).style.display = "none";
                        }}
                      />
                    ) : (
                      <Package className="w-10 h-10 text-slate-700" />
                  )}
                    
                    <span className="absolute top-3 left-3 px-2.5 py-1 bg-indigo-500/10 text-indigo-400 border border-indigo-500/20 rounded-full text-xs font-semibold backdrop-blur-md">
                      {product.platform}
                    </span>

                    <span
                      className={`absolute top-3 right-3 px-2.5 py-1 rounded-full text-xs font-semibold backdrop-blur-md ${
                        product.condition === "new"
                          ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20"
                          : "bg-amber-500/10 text-amber-400 border border-amber-500/20"
                      }`}
                    >
                      {product.condition === "new" ? "Novo" : "Usado"}
                    </span>
                  </div>

                  <div className="p-4 space-y-2">
                    <h3 className="text-sm font-medium text-slate-200 line-clamp-2 h-10" title={product.title}>
                      {product.title}
                    </h3>

                    <div className="flex items-baseline gap-2 pt-2">
                      <span className="text-xl font-bold text-white">
                        R$ {Number(product.price).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </span>
                    </div>
                  </div>
                </div>

                <div className="p-4 pt-0">
                  <a
                    href={product.product_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="w-full flex items-center justify-center gap-2 py-2.5 bg-slate-800 hover:bg-slate-700 text-slate-200 font-medium text-xs rounded-xl transition border border-slate-700/50"
                  >
                    Ver no Marketplace
                    <ExternalLink className="w-3.5 h-3.5" />
                  </a>
                </div>
              </div>
            ))}
          </div>
        )}

      </div>
    </main>
  );
}