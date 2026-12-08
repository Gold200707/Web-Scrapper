from typing import Optional, List
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session

# Mantido exatamente como o teu projeto precisa
from app.db.database import get_db
from app.models.product import Product
from app.schemas.product import (
    ConditionEnum,
    CategoryEnum,
    SearchAggregatorResponse
)

router = APIRouter(prefix="/api/products", tags=["Products"])

@router.get("/search", response_model=SearchAggregatorResponse)
def search_aggregator(
    q: str = Query("", description="Termo de busca (vazio para todos)"),
    category: Optional[CategoryEnum] = None,
    condition: Optional[ConditionEnum] = None,
    platforms: Optional[List[str]] = Query(None, description="Filtre por lojas"),
    page: int = Query(1, ge=1),
    size: int = Query(10000, ge=1, le=50000), # Limite elevado para trazer todos os itens de uma só vez
    db: Session = Depends(get_db)
):
    # Se o q estiver vazio, traz todos os produtos da base de dados
    query = db.query(Product)
    if q and q.strip() != "":
        query = query.filter(Product.title.ilike(f"%{q}%"))

    if category:
        query = query.filter(Product.category == category.value)
    
    if condition:
        query = query.filter(Product.condition == condition.value)

    if platforms:
        query = query.filter(Product.platform.in_(platforms))

    total = query.count()
    items = query.order_by(Product.price.asc()).offset((page - 1) * size).limit(size).all()

    # Contagem para os resumos (Novos vs Usados)
    total_new = db.query(Product).filter(Product.condition == "new").count()
    total_used = db.query(Product).filter(Product.condition == "used").count()

    return {
        "query": q,
        "total_results": total,
        "summary": {
            "total_new": total_new,
            "total_used": total_used
        },
        "page": page,
        "size": size,
        "items": items
    }


@router.delete("/", response_model=dict)
def purge_all_products(db: Session = Depends(get_db)):
    """Deleta todos os produtos armazenados na base de dados para permitir nova coleta limpa."""
    try:
        deleted_count = db.query(Product).delete()
        db.commit()
        return {
            "status": "success",
            "message": f"{deleted_count} produtos removidos com sucesso.",
            "deleted_count": deleted_count
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Erro ao limpar base de dados: {str(e)}")