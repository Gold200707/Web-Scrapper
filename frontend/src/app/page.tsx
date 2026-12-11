"use client";

import React, { useState } from "react";
import Link from "next/link";
import { api } from "@/services/api";
import {
  Play,
  Trash2,
  Globe,
  Terminal,
  Loader2,
  Cpu,
  ArrowUpRight,
  SlidersHorizontal,
  Sparkles,
} from "lucide-react";

interface ScraperLog {
  id: string;
  platform: string;
  message: string;
  type: "info" | "success" | "error";
  timestamp: string;
}

const PLATFORMS = [
  {
    id: "ebay",
    name: "eBay",
    tag: "Global · USD",
    description: "Scraper automatizado com Playwright e evasão Akamai.",
  },
  {
    id: "mercadolivre",
    name: "Mercado Livre",
    tag: "BR · BRL",
    description: "Extração de anúncios novos e usados com foco em ofertas.",
  },
  {
    id: "kabum",
    name: "KaBuM!",
    tag: "Hardware · BR",
    description: "Monitoramento de preços de hardware e componentes PC.",
  },
  {
    id: "pichau",
    name: "Pichau",
    tag: "Hardware · BR",
    description: "Varredura de placas de vídeo, processadores e ofertas.",
  },
  {
    id: "terabyte",
    name: "TerabyteShop",
    tag: "Hardware · BR",
    description: "Coleta de preços e disponibilidade de hardware.",
  },
  {
    id: "olx",
    name: "OLX",
    tag: "Seminovos · BR",
    description: "Varredura de produtos usados e seminovos de hardware.",
  },
  {
    id: "amazon",
    name: "Amazon",
    tag: "Marketplace · BR",
    description: "Coleta de ofertas nacionais e internacionais de eletrônicos.",
  },
];

export default function ScraperDashboard() {
  const [query, setQuery] = useState("RTX 4060");
  const [category, setCategory] = useState("hardware");
  const [limit, setLimit] = useState<number | undefined>(20);

  const [loadingPlatform, setLoadingPlatform] = useState<string | null>(null);
  const [loadingGlobal, setLoadingGlobal] = useState(false);
  const [loadingPurge, setLoadingPurge] = useState(false);

  const [logs, setLogs] = useState<ScraperLog[]>([]);

  const addLog = (
    platform: string,
    message: string,
    type: "info" | "success" | "error" = "info"
  ) => {
    const newLog: ScraperLog = {
      id: Math.random().toString(36).substring(2, 9),
      platform,
      message,
      type,
      timestamp: new Date().toLocaleTimeString("pt-BR"),
    };
    setLogs((prev) => [newLog, ...prev.slice(0, 49)]);
  };

  const handleRunScraper = async (platformId: string, platformName: string) => {
    if (!query.trim()) {
      alert("Por favor, digite um termo de busca.");
      return;
    }

    setLoadingPlatform(platformId);
    addLog(platformName, `Iniciando extração para "${query.trim()}"...`, "info");

    try {
      const res = await api.collectPlatform(platformId, query.trim(), category, limit);
      const count =
        typeof res?.collected_count === "number"
          ? res.collected_count
          : Array.isArray(res?.items)
          ? res.items.length
          : null;
      addLog(
        platformName,
        count !== null
          ? `Coleta finalizada com sucesso (${count} itens).`
          : "Coleta finalizada com sucesso.",
        "success"
      );
    } catch (error: any) {
      addLog(
        platformName,
        `Erro na coleta: ${error?.message || "Falha desconhecida"}`,
        "error"
      );
    } finally {
      setLoadingPlatform(null);
    }
  };

  const handleRunAll = async () => {
    if (!query.trim()) {
      alert("Por favor, digite um termo de busca.");
      return;
    }

    setLoadingGlobal(true);
    addLog(
      "Global",
      `Disparando varredura em todas as plataformas para "${query.trim()}"...`,
      "info"
    );

    try {
      await api.collectAll(query.trim(), category, limit);
      addLog("Global", "Varredura global concluída com sucesso.", "success");
    } catch (error: any) {
      addLog(
        "Global",
        `Erro na varredura global: ${error?.message || "Falha desconhecida"}`,
        "error"
      );
    } finally {
      setLoadingGlobal(false);
    }
  };

  const handlePurgeDatabase = async () => {
    if (!confirm("Tem certeza que deseja deletar todos os dados coletados?")) return;

    setLoadingPurge(true);
    addLog("Database", "Limpando base de dados de produtos...", "info");

    try {
      await api.purgeProducts();
      addLog("Database", "Base de dados limpa com sucesso.", "success");
    } catch (error: any) {
      addLog(
        "Database",
        `Erro ao limpar base: ${error?.message || "Falha desconhecida"}`,
        "error"
      );
    } finally {
      setLoadingPurge(false);
    }
  };

  const anyBusy = loadingGlobal || loadingPurge || Boolean(loadingPlatform);

  return (
    <main className="min-h-screen bg-[#090d16] text-slate-100 py-8 px-4 sm:px-6 lg:px-10">
      <div className="max-w-7xl mx-auto space-y-7">
        {/* Topbar / Header */}
        <header className="flex flex-col md:flex-row md:items-center justify-between gap-5 pb-6 border-b border-slate-800/80">
          <div className="space-y-1.5">
            <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded-full bg-indigo-500/10 border border-indigo-500/20 text-indigo-300 text-xs font-medium">
              <Sparkles className="w-3.5 h-3.5 text-indigo-400" />
              Central de Extração
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-white flex items-center gap-3">
              <span className="p-2 rounded-xl bg-slate-900 border border-slate-800 text-indigo-400">
                <Globe className="w-6 h-6" />
              </span>
              Painel de Scrapers &amp; Coleta
            </h1>
            <p className="text-slate-400 text-sm max-w-2xl">
              Configure os parâmetros da busca, acione marketplaces individualmente ou em lote e acompanhe a execução em tempo real.
            </p>
          </div>

          <Link
            href="/products"
            className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-medium text-sm transition shadow-lg shadow-indigo-950/60 shrink-0"
          >
            Explorador de Produtos
            <ArrowUpRight className="w-4 h-4" />
          </Link>
        </header>

        {/* Parâmetros da Coleta */}
        <section className="bg-slate-900/55 border border-slate-800/80 rounded-2xl p-5 sm:p-6 backdrop-blur-sm">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400 mb-4">
            <SlidersHorizontal className="w-3.5 h-3.5 text-indigo-400" />
            Parâmetros da Varredura
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="space-y-1.5">
              <label className="block text-xs font-medium text-slate-300">
                Termo de Busca (Query)
              </label>
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Ex: RTX 4060, Ryzen 7..."
                className="w-full bg-slate-950/90 border border-slate-800 focus:border-indigo-500/80 rounded-xl px-3.5 py-2.5 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none transition"
              />
            </div>

            <div className="space-y-1.5">
              <label className="block text-xs font-medium text-slate-300">
                Categoria
              </label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full bg-slate-950/90 border border-slate-800 focus:border-indigo-500/80 rounded-xl px-3.5 py-2.5 text-sm text-slate-100 focus:outline-none transition"
              >
                <option value="hardware">Hardware</option>
                <option value="smartphones">Smartphones</option>
                <option value="watches">Relógios / Luxo</option>
              </select>
            </div>

            <div className="space-y-1.5">
              <label className="block text-xs font-medium text-slate-300">
                Limite Máximo de Itens
              </label>
              <input
                type="number"
                min={1}
                value={limit ?? ""}
                onChange={(e) =>
                  setLimit(e.target.value ? Number(e.target.value) : undefined)
                }
                placeholder="Sem limite fixo"
                className="w-full bg-slate-950/90 border border-slate-800 focus:border-indigo-500/80 rounded-xl px-3.5 py-2.5 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none transition"
              />
            </div>
          </div>
        </section>

        {/* Barra de Ações Globais */}
        <section className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-slate-900/40 border border-slate-800/80 rounded-2xl p-4">
          <button
            onClick={handleRunAll}
            disabled={anyBusy}
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 disabled:cursor-not-allowed text-white font-medium text-sm transition shadow-md shadow-emerald-950/50"
          >
            {loadingGlobal ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Play className="w-4 h-4 fill-current" />
            )}
            Executar Todos os Scrapers
          </button>

          <button
            onClick={handlePurgeDatabase}
            disabled={anyBusy}
            className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-rose-500/10 hover:bg-rose-500/20 disabled:opacity-50 disabled:cursor-not-allowed text-rose-300 border border-rose-500/25 font-medium text-sm transition"
          >
            {loadingPurge ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Trash2 className="w-4 h-4" />
            )}
            Limpar Base de Dados
          </button>
        </section>

        {/* Grid de Scrapers Individuais */}
        <section className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {PLATFORMS.map((plat) => {
            const isRunning = loadingPlatform === plat.id;

            return (
              <article
                key={plat.id}
                className="group bg-slate-900/70 hover:bg-slate-900 border border-slate-800/90 hover:border-slate-700 rounded-2xl p-5 flex flex-col justify-between transition-all duration-200"
              >
                <div>
                  <div className="flex items-start justify-between gap-3 mb-3">
                    <div className="flex items-center gap-2.5">
                      <span className="p-2 rounded-lg bg-indigo-500/10 border border-indigo-500/20 text-indigo-400">
                        <Cpu className="w-4 h-4" />
                      </span>
                      <h2 className="text-base font-semibold text-white">
                        {plat.name}
                      </h2>
                    </div>

                    <span className="px-2.5 py-0.5 rounded-full text-[11px] font-mono bg-slate-800/90 text-slate-300 border border-slate-700/70">
                      {plat.tag}
                    </span>
                  </div>

                  <p className="text-slate-400 text-xs leading-relaxed mb-6">
                    {plat.description}
                  </p>
                </div>

                <button
                  onClick={() => handleRunScraper(plat.id, plat.name)}
                  disabled={anyBusy}
                  className="w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl bg-slate-800 hover:bg-indigo-600 text-slate-100 hover:text-white border border-slate-700/80 hover:border-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed font-medium text-xs sm:text-sm transition-colors"
                >
                  {isRunning ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      Extraindo dados...
                    </>
                  ) : (
                    <>
                      <Play className="w-3.5 h-3.5 fill-current" />
                      Iniciar {plat.name}
                    </>
                  )}
                </button>
              </article>
            );
          })}
        </section>

        {/* Terminal de Logs */}
        <section className="bg-[#060911] border border-slate-800/90 rounded-2xl overflow-hidden shadow-xl">
          <div className="bg-slate-900/80 px-4 py-3 border-b border-slate-800/90 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <span className="w-2 h-2 rounded-full bg-emerald-400/90" />
              <Terminal className="w-4 h-4 text-indigo-400" />
              <span className="text-xs font-mono uppercase tracking-wider text-slate-300">
                Terminal de Logs
              </span>
            </div>

            <div className="flex items-center gap-3">
              {logs.length > 0 && (
                <button
                  onClick={() => setLogs([])}
                  className="text-[11px] font-mono text-slate-400 hover:text-slate-200 transition"
                >
                  Limpar logs
                </button>
              )}
              <span className="text-xs text-slate-500 font-mono">
                {logs.length} {logs.length === 1 ? "evento" : "eventos"}
              </span>
            </div>
          </div>

          <div className="p-4 h-60 overflow-y-auto font-mono text-xs space-y-1.5">
            {logs.length === 0 ? (
              <p className="text-slate-600 italic">
                Nenhum evento registrado ainda. Inicie uma coleta acima para acompanhar.
              </p>
            ) : (
              logs.map((log) => (
                <div
                  key={log.id}
                  className="flex items-start gap-2.5 py-1 border-b border-slate-900/80 last:border-b-0"
                >
                  <span className="text-slate-500 shrink-0">[{log.timestamp}]</span>
                  <span className="text-indigo-400 shrink-0 font-semibold">
                    [{log.platform}]
                  </span>
                  <span
                    className={`flex-1 break-words ${
                      log.type === "success"
                        ? "text-emerald-400"
                        : log.type === "error"
                        ? "text-rose-400"
                        : "text-slate-300"
                    }`}
                  >
                    {log.message}
                  </span>
                </div>
              ))
            )}
          </div>
        </section>
      </div>
    </main>
  );
}