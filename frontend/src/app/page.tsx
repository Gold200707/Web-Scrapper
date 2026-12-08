"use client";

import React, { useState } from "react";
import Link from "next/link";
import { api } from "@/services/api";
import { Play, Trash2, Globe, Terminal, Loader2, Cpu } from "lucide-react";

interface ScraperLog {
  id: string;
  platform: string;
  message: string;
  type: "info" | "success" | "error";
  timestamp: string;
}

export default function ScraperDashboard() {
  const [query, setQuery] = useState("RTX 4060");
  const [category, setCategory] = useState("hardware");
  const [limit, setLimit] = useState<number | undefined>(20);
  
  const [loadingPlatform, setLoadingPlatform] = useState<string | null>(null);
  const [loadingGlobal, setLoadingGlobal] = useState(false);
  const [loadingPurge, setLoadingPurge] = useState(false);
  
  const [logs, setLogs] = useState<ScraperLog[]>([]);

  const addLog = (platform: string, message: string, type: "info" | "success" | "error" = "info") => {
    const newLog: ScraperLog = {
      id: Math.random().toString(36).substring(2, 9),
      platform,
      message,
      type,
      timestamp: new Date().toLocaleTimeString(),
    };
    setLogs((prev) => [newLog, ...prev.slice(0, 49)]);
  };

  // Disparar coleta de um scraper específico (ex: ebay, mercado_livre, kabum...)
  const handleRunScraper = async (platformId: string, platformName: string) => {
    if (!query.trim()) {
      alert("Por favor, digite um termo de busca.");
      return;
    }

    setLoadingPlatform(platformId);
    addLog(platformName, `Iniciando extração para o termo "${query}"...`, "info");

    try {
      const res = await api.collectPlatform(platformId, query, category, limit);
      addLog(platformName, `Sucesso! Coleta finalizada.`, "success");
      console.log(res);
    } catch (error: any) {
      addLog(platformName, `Erro na coleta: ${error.message || "Falha desconhecida"}`, "error");
    } finally {
      setLoadingPlatform(null);
    }
  };

  // Disparar coleta global (todos os scrapers em simultâneo)
  const handleRunAll = async () => {
    if (!query.trim()) {
      alert("Por favor, digite um termo de busca.");
      return;
    }

    setLoadingGlobal(true);
    addLog("Global", `Disparando varredura global em todas as plataformas para "${query}"...`, "info");

    try {
      const res = await api.collectAll(query, category, limit);
      addLog("Global", `Varredura global concluída com sucesso!`, "success");
      console.log(res);
    } catch (error: any) {
      addLog("Global", `Erro na varredura global: ${error.message}`, "error");
    } finally {
      setLoadingGlobal(false);
    }
  };

  // Expurgar / Limpar banco de dados
  const handlePurgeDatabase = async () => {
    if (!confirm("Tem certeza que deseja deletar todos os dados coletados?")) return;

    setLoadingPurge(true);
    addLog("Database", `Limpando base de dados de produtos...`, "info");

    try {
      await api.purgeProducts();
      addLog("Database", `Base de dados limpa com sucesso.`, "success");
    } catch (error: any) {
      addLog("Database", `Erro ao limpar base: ${error.message}`, "error");
    } finally {
      setLoadingPurge(false);
    }
  };

  // Lista de plataformas e scrapers integrados
  const platforms = [
    { id: "ebay", name: "eBay", description: "Scraper automatizado com Playwright e evasão Akamai" },
    { id: "mercadolivre", name: "Mercado Livre", description: "Extração de anúncios novos e usados do marketplace" },
    { id: "kabum", name: "KaBuM!", description: "Monitoramento de preços de hardware e componentes PC" },
    { id: "pichau", name: "Pichau", description: "Varredura de placas de vídeo, processadores e ofertas" },
    { id: "terabyte", name: "TerabyteShop", description: "Coleta de preços e disponibilidade de hardware" },
    { id: "olx", name: "OLX", description: "Varredura de produtos usados e seminovos de hardware" },
    { id: "amazon", name: "Amazon", description: "Coleta de ofertas globais e nacionais de eletrônicos" },
  ];

  return (
    <main className="min-h-screen bg-[#0f172a] text-slate-100 p-6 md:p-10">
      <div className="max-w-7xl mx-auto space-y-8">
        
        {/* Header */}
        <header className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 border-b border-slate-800 pb-6">
          <div>
            <h1 className="text-3xl font-bold tracking-tight text-white flex items-center gap-3">
              <Globe className="w-8 h-8 text-indigo-500" />
              Painel de Scrapers & Coleta
            </h1>
            <p className="text-slate-400 text-sm mt-1">
              Gerencie execuções individuais por marketplace e monitore o fluxo dos robôs.
            </p>
          </div>

          <Link
            href="/products"
            className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white font-medium text-sm rounded-lg transition shadow-lg shadow-indigo-500/20"
          >
            Explorador de Produtos &rarr;
          </Link>
        </header>

        {/* Parâmetros Globais */}
        <section className="bg-slate-900/60 border border-slate-800 p-5 rounded-xl shadow-md grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-semibold uppercase text-slate-400 mb-1">Termo de Busca (Query)</label>
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ex: RTX 4060, Ryzen 7..."
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase text-slate-400 mb-1">Categoria</label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-indigo-500"
            >
              <option value="hardware">Hardware</option>
              <option value="smartphones">Smartphones</option>
              <option value="watches">Relógios / Luxo</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase text-slate-400 mb-1">Limite Máximo de Itens</label>
            <input
              type="number"
              value={limit || ""}
              onChange={(e) => setLimit(e.target.value ? Number(e.target.value) : undefined)}
              placeholder="Ex: 50"
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-indigo-500"
            />
          </div>
        </section>

        {/* Ações Globais */}
        <div className="flex flex-wrap items-center justify-between gap-4 bg-slate-900/40 border border-slate-800/80 p-4 rounded-xl">
          <button
            onClick={handleRunAll}
            disabled={loadingGlobal}
            className="flex items-center gap-2 px-5 py-2.5 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white font-medium text-sm rounded-lg transition shadow-lg shadow-emerald-600/20"
          >
            {loadingGlobal ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4 fill-current" />}
            Executar Todos os Scrapers em Simultâneo
          </button>

          <button
            onClick={handlePurgeDatabase}
            disabled={loadingPurge}
            className="flex items-center gap-2 px-4 py-2.5 bg-rose-600/20 hover:bg-rose-600/30 text-rose-400 border border-rose-500/30 font-medium text-sm rounded-lg transition"
          >
            {loadingPurge ? <Loader2 className="w-4 h-4 animate-spin" /> : <Trash2 className="w-4 h-4" />}
            Limpar Base de Dados
          </button>
        </div>

        {/* Grid de Scrapers Individuais */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {platforms.map((plat) => (
            <div key={plat.id} className="bg-slate-900 border border-slate-800 rounded-xl p-5 flex flex-col justify-between shadow-lg hover:border-slate-700 transition">
              <div>
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-lg font-semibold text-white flex items-center gap-2">
                    <Cpu className="w-5 h-5 text-indigo-400" />
                    {plat.name}
                  </h3>
                  <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">
                    Pronto
                  </span>
                </div>
                <p className="text-slate-400 text-xs mb-6">{plat.description}</p>
              </div>

              <button
                onClick={() => handleRunScraper(plat.id, plat.name)}
                disabled={loadingPlatform === plat.id}
                className="w-full flex items-center justify-center gap-2 py-2.5 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white font-medium text-sm rounded-lg transition shadow-md shadow-indigo-600/20"
              >
                {loadingPlatform === plat.id ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    Extraindo dados...
                  </>
                ) : (
                  <>
                    <Play className="w-4 h-4 fill-current" />
                    Iniciar {plat.name}
                  </>
                )}
              </button>
            </div>
          ))}
        </div>

        {/* Terminal de Logs */}
        <section className="bg-slate-950 border border-slate-800 rounded-xl overflow-hidden shadow-2xl">
          <div className="bg-slate-900 px-4 py-3 border-b border-slate-800 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Terminal className="w-4 h-4 text-indigo-400" />
              <span className="text-xs font-mono uppercase text-slate-300 tracking-wider">Terminal de Logs em Tempo Real</span>
            </div>
            <span className="text-xs text-slate-500 font-mono">{logs.length} eventos registrados</span>
          </div>

          <div className="p-4 h-64 overflow-y-auto font-mono text-xs space-y-2">
            {logs.length === 0 ? (
              <p className="text-slate-600 italic">Nenhum evento registrado ainda. Dispare um scraper acima para monitorar.</p>
            ) : (
              logs.map((log) => (
                <div key={log.id} className="flex items-start gap-2 border-b border-slate-900 pb-1">
                  <span className="text-slate-500 shrink-0">[{log.timestamp}]</span>
                  <span className="text-indigo-400 shrink-0 font-semibold">[{log.platform}]:</span>
                  <span
                    className={`flex-1 break-all ${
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