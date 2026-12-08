from abc import ABC, abstractmethod
from typing import List
from app.schemas.product import ScrapedProduct, CategoryEnum
from app.core.resilience import CircuitBreaker


class BaseScraper(ABC):
    def __init__(self, platform_name: str):
        self.platform_name = platform_name
        # Cada plataforma mantém o seu próprio Circuit Breaker isolado
        self.circuit_breaker = CircuitBreaker(failure_threshold=3, recovery_time=60.0)

    @abstractmethod
    async def scrape(self, query: str, category: CategoryEnum, limit: int = 20) -> List[ScrapedProduct]:
        """Método assíncrono principal a ser sobrescrito pelos scrapers."""
        pass