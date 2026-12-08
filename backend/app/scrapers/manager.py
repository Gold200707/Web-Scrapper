import asyncio
from typing import List, Optional
from sqlalchemy.orm import Session

from app.schemas.product import CategoryEnum, ScrapedProduct
from app.scrapers.olx import OlxScraper
from app.scrapers.kabum import KabumScraper
from app.scrapers.pichau import PichauScraper
from app.scrapers.terabyte import TerabyteScraper
from app.scrapers.amazon import AmazonScraper
from app.scrapers.ebay import EbayScraper
from app.scrapers.mercadolivre import MercadoLivreScraper
from app.service.product_service import save_collected_products

class ScraperManager:
    def __init__(self):
        self.scrapers = [
            OlxScraper(),
            KabumScraper(),
            PichauScraper(),
            TerabyteScraper(),
            AmazonScraper(),
            EbayScraper(),
            MercadoLivreScraper(),
        ]

    async def run_all(
        self, query: str, category: CategoryEnum, limit_per_store: Optional[int] = None
    ) -> List[ScrapedProduct]:
        """Executa a raspagem em paralelo para todas as plataformas configuradas."""
        # Normaliza 0 ou valores negativos para None (sem limite)
        target_limit = limit_per_store if (limit_per_store and limit_per_store > 0) else None

        tasks = [
            scraper.scrape(query=query, category=category, limit=target_limit)
            for scraper in self.scrapers
        ]

        # Executa todos os scrapers concorrentemente
        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_products: List[ScrapedProduct] = []
        for res in results:
            if isinstance(res, list):
                all_products.extend(res)
            elif isinstance(res, Exception):
                print(f"[ScraperManager Error]: Erro ao executar scraper: {res}")

        return all_products

    async def run_and_save_all(
        self, db: Session, query: str, category: CategoryEnum, limit_per_store: Optional[int] = None
    ) -> int:
        """Executa a raspagem em todas as plataformas e salva os produtos na base de dados."""
        products = await self.run_all(query=query, category=category, limit_per_store=limit_per_store)
        processed_count = save_collected_products(db, products)
        return processed_count