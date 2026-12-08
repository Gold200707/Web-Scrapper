from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.product import CategoryEnum
from app.scrapers.olx import OlxScraper
from app.scrapers.kabum import KabumScraper
from app.scrapers.pichau import PichauScraper
from app.scrapers.terabyte import TerabyteScraper
from app.scrapers.mercadolivre import MercadoLivreScraper
from app.scrapers.amazon import AmazonScraper
from app.scrapers.ebay import EbayScraper
from app.scrapers.manager import ScraperManager
from app.service.product_service import save_collected_products

router = APIRouter(prefix="/api/collect", tags=["Collect"])


@router.post("/olx")
async def collect_olx(
    query: str = Query(..., description="Termo de busca, ex: RTX 4060"),
    category: CategoryEnum = Query(CategoryEnum.HARDWARE, description="Categoria do produto"),
    limit: Optional[int] = Query(None, description="Limite de itens. Deixe vazio ou 0 para buscar todos."),
    db: Session = Depends(get_db),
):
    target_limit = limit if (limit and limit > 0) else None
    scraper = OlxScraper()
    products_data = await scraper.scrape(query=query, category=category, limit=target_limit)
    processed_count = save_collected_products(db, products_data)

    return {
        "status": "success",
        "platform": "OLX",
        "total_collected": len(products_data),
        "processed_records": processed_count,
        "query": query,
        "products": products_data,
    }


@router.post("/kabum")
async def collect_kabum(
    query: str = Query(..., description="Termo de busca, ex: RTX 4060"),
    category: CategoryEnum = Query(CategoryEnum.HARDWARE, description="Categoria do produto"),
    limit: Optional[int] = Query(None, description="Limite de itens. Deixe vazio ou 0 para buscar todos."),
    db: Session = Depends(get_db),
):
    target_limit = limit if (limit and limit > 0) else None
    scraper = KabumScraper()
    products_data = await scraper.scrape(query=query, category=category, limit=target_limit)
    processed_count = save_collected_products(db, products_data)

    return {
        "status": "success",
        "platform": "Kabum",
        "total_collected": len(products_data),
        "processed_records": processed_count,
        "query": query,
        "products": products_data,
    }


@router.post("/pichau")
async def collect_pichau(
    query: str = Query(..., description="Termo de busca, ex: RTX 4060"),
    category: CategoryEnum = Query(CategoryEnum.HARDWARE, description="Categoria do produto"),
    limit: Optional[int] = Query(None, description="Limite de itens. Deixe vazio ou 0 para buscar todos."),
    db: Session = Depends(get_db),
):
    target_limit = limit if (limit and limit > 0) else None
    scraper = PichauScraper()
    products_data = await scraper.scrape(query=query, category=category, limit=target_limit)
    processed_count = save_collected_products(db, products_data)

    return {
        "status": "success",
        "platform": "Pichau",
        "total_collected": len(products_data),
        "processed_records": processed_count,
        "query": query,
        "products": products_data,
    }


@router.post("/terabyte")
async def collect_terabyte(
    query: str = Query(..., description="Termo de busca, ex: RTX 4060"),
    category: CategoryEnum = Query(CategoryEnum.HARDWARE, description="Categoria do produto"),
    limit: Optional[int] = Query(None, description="Limite de itens. Deixe vazio ou 0 para buscar todos."),
    db: Session = Depends(get_db),
):
    target_limit = limit if (limit and limit > 0) else None
    scraper = TerabyteScraper()
    products_data = await scraper.scrape(query=query, category=category, limit=target_limit)
    processed_count = save_collected_products(db, products_data)

    return {
        "status": "success",
        "platform": "Terabyte",
        "total_collected": len(products_data),
        "processed_records": processed_count,
        "query": query,
        "products": products_data,
    }


@router.post("/mercadolivre")
async def collect_mercadolivre(
    query: str = Query(..., description="Termo de busca, ex: RTX 4060"),
    category: CategoryEnum = Query(CategoryEnum.HARDWARE, description="Categoria do produto"),
    limit: Optional[int] = Query(None, description="Limite de itens. Deixe vazio ou 0 para buscar todos."),
    db: Session = Depends(get_db),
):
    target_limit = limit if (limit and limit > 0) else None
    scraper = MercadoLivreScraper()
    products_data = await scraper.scrape(query=query, category=category, limit=target_limit)
    processed_count = save_collected_products(db, products_data)

    return {
        "status": "success",
        "platform": "Mercado Livre",
        "total_collected": len(products_data),
        "processed_records": processed_count,
        "query": query,
        "products": products_data,
    }


@router.post("/amazon")
async def collect_amazon(
    query: str = Query(..., description="Termo de busca, ex: RTX 4060"),
    category: CategoryEnum = Query(CategoryEnum.HARDWARE, description="Categoria do produto"),
    limit: Optional[int] = Query(None, description="Limite de itens. Deixe vazio ou 0 para buscar todos."),
    db: Session = Depends(get_db),
):
    target_limit = limit if (limit and limit > 0) else None
    scraper = AmazonScraper()
    products_data = await scraper.scrape(query=query, category=category, limit=target_limit)
    processed_count = save_collected_products(db, products_data)

    return {
        "status": "success",
        "platform": "Amazon",
        "total_collected": len(products_data),
        "processed_records": processed_count,
        "query": query,
        "products": products_data,
    }


@router.post("/ebay")
async def collect_ebay(
    query: str = Query(..., description="Termo de busca, ex: RTX 4060"),
    category: CategoryEnum = Query(CategoryEnum.HARDWARE, description="Categoria do produto"),
    limit: Optional[int] = Query(None, description="Limite de itens. Deixe vazio ou 0 para buscar todos."),
    db: Session = Depends(get_db),
):
    target_limit = limit if (limit and limit > 0) else None
    scraper = EbayScraper()
    products_data = await scraper.scrape(query=query, category=category, limit=target_limit)
    processed_count = save_collected_products(db, products_data)

    return {
        "status": "success",
        "platform": "eBay",
        "total_collected": len(products_data),
        "processed_records": processed_count,
        "query": query,
        "products": products_data,
    }


@router.post("/all")
async def collect_all_platforms(
    query: str = Query(..., description="Termo de busca, ex: RTX 4060"),
    category: CategoryEnum = Query(CategoryEnum.HARDWARE, description="Categoria do produto"),
    limit_per_store: Optional[int] = Query(None, description="Limite por loja. Deixe vazio ou 0 para buscar todos."),
    db: Session = Depends(get_db),
):
    target_limit = limit_per_store if (limit_per_store and limit_per_store > 0) else None
    manager = ScraperManager()
    processed_count = await manager.run_and_save_all(
        db=db, query=query, category=category, limit_per_store=target_limit
    )

    return {
        "status": "success",
        "processed_records": processed_count,
        "query": query,
        "message": f"Coleta finalizada para todas as plataformas ativas com termo '{query}'."
    }