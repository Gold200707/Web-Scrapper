import sys
import asyncio
import logging
import traceback

# Corrige o suporte a subprocessos do Playwright no Windows com Python 3.14+
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware  # <-- IMPORTANTE: Importar o CORS

from app.db.database import engine, Base
from app.models.product import Product 

from app.routes.product import router as products_router
from app.routes.collect import router as collect_router
from app.api.endpoints import admin

# Configura o nível de log básico
logging.basicConfig(level=logging.INFO)

# Cria as tabelas do banco de dados no startup (se ainda não existirem)
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Agregador Gamer API",
    description="API para agregação e monitoramento de produtos de hardware e games.",
    version="1.0.0"
)

# ==============================================================================
# CONFIGURAÇÃO DE CORS (Permitir requisições do Next.js na porta 3000)
# ==============================================================================
origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# ==============================================================================

# Inclui os roteadores da aplicação
app.include_router(products_router)
app.include_router(collect_router)
app.include_router(admin.router, prefix="/api")


@app.middleware("http")
async def catch_exceptions_middleware(request: Request, call_next):
    """
    Middleware global para capturar exceções não tratadas e exibir o 
    traceback completo no terminal durante o desenvolvimento.
    """
    try:
        return await call_next(request)
    except Exception as exc:
        error_traceback = traceback.format_exc()
        
        # Exibe o traceback completo de forma visível no terminal
        print("\n" + "=" * 80)
        print(" TRACEBACK DETALHADO DO ERRO:")
        print("=" * 80)
        print(error_traceback)
        print("=" * 80 + "\n")
        
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "detail": "Erro interno no servidor.",
                "error_message": str(exc),
                "error_type": type(exc).__name__,
                "traceback": error_traceback.splitlines()
            }
        )


@app.get("/", tags=["Healthcheck"])
def read_root():
    return {"status": "API online", "message": "Servidor Agregador Gamer ativo."}