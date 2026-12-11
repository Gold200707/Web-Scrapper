const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface ScrapedProduct {
  external_id: string;
  title: string;
  price: number;
  currency: string;
  product_url: string;
  image_url: string | null;
  platform: string;
  condition: "new" | "used";
  category: string;
}

export interface SearchAggregatorResponse {
  query: string;
  total_results: number;
  summary: {
    total_new: number;
    total_used: number;
  };
  page: number;
  size: number;
  items: ScrapedProduct[];
}

export interface CollectResponse {
  status?: string;
  message?: string;
  collected_count?: number;
  total_collected?: number;
  items?: ScrapedProduct[];
  [key: string]: unknown;
}

export const api = {
  // Dispara a coleta em um scraper específico (ex: ebay, mercadolivre)
  collectPlatform: async (
    platformId: string,
    query: string,
    category: string,
    limit?: number
  ): Promise<CollectResponse> => {
    const params = new URLSearchParams({ query, category });
    if (limit) params.append("limit", limit.toString());

    const res = await fetch(`${API_BASE_URL}/api/collect/${platformId}?${params.toString()}`, {
      method: "POST",
    });
    if (!res.ok) throw new Error(`Erro na coleta do ${platformId}`);
    return res.json();
  },

  // Dispara a coleta global (todos os scrapers)
  collectAll: async (
    query: string,
    category: string,
    limit?: number
  ): Promise<CollectResponse> => {
    const params = new URLSearchParams({ query, category });
    if (limit) params.append("limit", limit.toString());

    const res = await fetch(`${API_BASE_URL}/api/collect/all?${params.toString()}`, {
      method: "POST",
    });
    if (!res.ok) throw new Error("Erro na coleta global");
    return res.json();
  },

  // Busca produtos armazenados no banco usando a rota de search do FastAPI
  getProducts: async (query?: string, minPrice?: number, maxPrice?: number) => {
    const params = new URLSearchParams();
    // O backend usa "q" como parâmetro obrigatório de busca
    params.append("q", query && query.trim() !== "" ? query : "");
    if (typeof minPrice === "number" && !Number.isNaN(minPrice)) {
      params.append("min_price", minPrice.toString());
    }
    if (typeof maxPrice === "number" && !Number.isNaN(maxPrice)) {
      params.append("max_price", maxPrice.toString());
    }

    const res = await fetch(`${API_BASE_URL}/api/products/search?${params.toString()}`);
    if (!res.ok) throw new Error("Erro ao buscar produtos");

    const data: SearchAggregatorResponse = await res.json();
    return data.items || [];
  },

  // Deleta/limpa a base de produtos
  purgeProducts: async () => {
    const res = await fetch(`${API_BASE_URL}/api/products`, {
      method: "DELETE",
    });
    if (!res.ok) throw new Error("Erro ao limpar base de dados");
    return res.json();
  },
};