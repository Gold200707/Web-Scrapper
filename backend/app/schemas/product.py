from datetime import datetime
from enum import Enum
from typing import Optional, List
from pydantic import BaseModel, ConfigDict

class ConditionEnum(str, Enum):
    NEW = "new"
    USED = "used"
    REFURBISHED = "refurbished"

class CategoryEnum(str, Enum):
    HARDWARE = "hardware"
    PERIFERICOS = "perifericos"
    NOTEBOOKS = "notebooks"
    CONSOLES = "consoles"
    GAMES = "games"

class ScrapedProduct(BaseModel):
    external_id: str
    title: str
    price: float
    platform: str
    condition: ConditionEnum = ConditionEnum.NEW
    category: CategoryEnum
    location: Optional[str] = None
    product_url: str
    image_url: str

class ProductResponse(BaseModel):
    id: int
    external_id: str
    title: str
    price: float
    platform: str
    condition: ConditionEnum
    category: CategoryEnum
    location: Optional[str] = None
    product_url: str
    image_url: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

# --- Schemas para a resposta da Busca ---

class SearchSummary(BaseModel):
    total_new: int
    total_used: int

class SearchAggregatorResponse(BaseModel):
    query: str
    total_results: int
    summary: SearchSummary
    page: int
    size: int
    items: List[ProductResponse]