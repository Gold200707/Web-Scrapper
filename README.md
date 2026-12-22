# Agregador Gamer — Rastreador de Preços de Hardware

Plataforma full-stack para monitoramento, coleta automatizada e comparação de preços de hardware (GPUs, CPUs, periféricos e eletrônicos) em múltiplos marketplaces nacionais e internacionais.

---

## Sumário

- [Funcionalidades](#funcionalidades)
- [Stack Tecnológica](#stack-tecnológica)
- [Estrutura do Projeto](#estrutura-do-projeto)
- [Variáveis de Ambiente](#variáveis-de-ambiente)
- [Como Executar Localmente](#como-executar-localmente)
- [Principais Endpoints da API](#principais-endpoints-da-api)
- [Fluxo de Git](#fluxo-de-git)
- [Licença](#licença)

---

## Funcionalidades

### Backend e Scrapers
- **API RESTful com FastAPI:** gerenciamento de coletas, consulta e limpeza da base de dados.
- **Integrações de marketplace:**
  - **Mercado Livre:** API pública com fallback automatizado via Playwright e Chrome, extração de fração/centavos, priorização de ofertas/descontos e deduplicação tripla.
  - **eBay:** coleta global em USD via Playwright.
  - **Varejo e classificados:** KaBuM!, Pichau, TerabyteShop, OLX e Amazon.
- **Resiliência:** suporte a retries, timeout, circuit breaker e deduplicação por `external_id`, URL normalizada e par `(título, preço)`.

### Frontend (Dark Mode)
- **Painel de Scrapers (`/`):**
  - Configuração global de `query`, `category` e `limit`.
  - Execução individual por marketplace ou varredura global simultânea.
  - Limpeza da base de dados.
  - Console de logs em tempo real.
- **Explorador de Produtos (`/products`):**
  - Busca por título em tempo real.
  - Filtros de preço mínimo e máximo (BRL).
  - Ordenação por menor ou maior preço.
  - Conversão automática de moedas (`USD` para `BRL`) com taxa configurável.
  - Cards com imagem, plataforma, condição (`Novo` / `Usado`), preço normalizado e link direto para o anúncio.

---

## Stack Tecnológica

- **Frontend:** Next.js (App Router), React, TypeScript, Tailwind CSS, Lucide Icons.
- **Backend:** Python, FastAPI, Playwright, `curl_cffi`.

---

## Estrutura do Projeto

```text
Agregador_Gamer/
├── app/
│   ├── core/            # Resiliência e utilitários
│   ├── schemas/         # Schemas Pydantic (ScrapedProduct, enums, etc.)
│   └── scrapers/        # Scrapers individuais (mercadolivre.py, ebay.py, ...)
└── frontend/
    └── src/
        ├── app/
        │   ├── layout.tsx         # Layout raiz e tema dark mode
        │   ├── page.tsx           # Painel de Scrapers e Coleta
        │   └── products/
        │       └── page.tsx       # Explorador de Produtos
        └── services/
            └── api.ts             # Cliente HTTP para o backend FastAPI

```

---

## Variáveis de Ambiente

### Backend (`.env` na raiz)

```env
# Define se o Playwright do Mercado Livre executa em modo headless (true/false)
# Utilize false na primeira execução caso seja necessário autenticar a conta
ML_HEADLESS=true

```

### Frontend (`frontend/.env.local`)

```env
# URL base da API FastAPI
NEXT_PUBLIC_API_URL=http://localhost:8000

# Taxa de conversão USD -> BRL exibida no explorador
NEXT_PUBLIC_USD_TO_BRL_RATE=5.50

```

---

## Como Executar Localmente

### 1. Backend (FastAPI)

```bash
# Crie e ative um ambiente virtual (recomendado)
python -m venv .venv
source .venv/bin/activate   # Linux/macOS
.venv\Scripts\activate      # Windows

# Instale as dependências
pip install -r requirements.txt
playwright install chromium

# Inicie o servidor
uvicorn app.main:app --reload --port 8000

```

A documentação interativa (Swagger UI) fica disponível em `http://localhost:8000/docs`.

### 2. Frontend (Next.js)

```bash
cd frontend

# Instale as dependências
npm install

# Inicie o servidor de desenvolvimento
npm run dev

```

A aplicação fica disponível em `http://localhost:3000`.

---

## Principais Endpoints da API

| Método | Endpoint | Descrição |
| --- | --- | --- |
| `POST` | `/api/collect/{platform}?query=...&category=...&limit=...` | Dispara a coleta em um marketplace específico (`mercadolivre`, `ebay`, `kabum`, `pichau`, `terabyte`, `olx`, `amazon`). |
| `POST` | `/api/collect/all?query=...&category=...&limit=...` | Executa todos os scrapers em simultâneo. |
| `GET` | `/api/products/search?q=...` | Retorna os produtos armazenados na base de dados. |
| `DELETE` | `/api/products` | Remove todos os produtos coletados da base. |

---

## Fluxo de Git

```bash
git add README.md
git commit -m "docs: update README"
git push

```

---

## Licença

Projeto de uso pessoal e educacional. Adaptação e evolução permitidas conforme a necessidade do contexto.
