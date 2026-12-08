from typing import List, Optional
from fastapi import APIRouter, Query, Depends
from sqlalchemy.orm import Session

from app.schemas.product import ScrapedProduct, CategoryEnum
from app.scrapers.manager import ScraperManager
from app.db.database import get_db  # Ajustado para o teu import correto do db

router = APIRouter(prefix="/api/collect", tags=["Scrapers"])
scraper_manager = ScraperManager()


@router.get("/all", response_model=dict)
async def search_and_collect(
    query: str = Query(..., description="Termo de busca, ex: RTX 3060"),
    category: CategoryEnum = CategoryEnum.HARDWARE,
    limit_per_store: Optional[int] = Query(
        None, 
        description="Limite por loja. Deixe vazio ou 0 para buscar TODOS os resultados"
    ),
    db: Session = Depends(get_db)
):
    """
    Realiza a raspagem completa nas três plataformas (KaBuM!, OLX, MercadoLivre) e salva os dados na BD.
    """
    limit = limit_per_store if (limit_per_store and limit_per_store > 0) else None

    saved_count = await scraper_manager.run_and_save_all(
        db=db, 
        query=query, 
        category=category, 
        limit_per_store=limit
    )
    
    print(f"[API Collect All] Total de produtos salvos/atualizados: {saved_count}")
    return {"message": f"Raspagem concluída com sucesso. {saved_count} produtos salvos/atualizados."}