from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.models.product import Product

router = APIRouter(prefix="/admin", tags=["Admin"])

@router.delete("/clear-database")
def clear_database(db: Session = Depends(get_db)):
    """
    Apaga todos os registos da tabela de produtos para limpar a base de dados.
    """
    try:
        num_deleted = db.query(Product).delete()
        db.commit()
        return {"message": f"Base de dados limpa com sucesso. {num_deleted} produtos removidos."}
    except Exception as e:
        db.rollback()
        return {"error": str(e)}