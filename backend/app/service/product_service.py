from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert
from app.models.product import Product  # Ajusta o import conforme o teu modelo SQLAlchemy
from app.schemas.product import ScrapedProduct
from typing import List

def save_collected_products(db: Session, products: List[ScrapedProduct]) -> int:
    if not products:
        return 0

    inserted_count = 0
    for prod in products:
        # Prepara os dados do dicionário
        values = {
            "external_id": prod.external_id,
            "platform": prod.platform,
            "title": prod.title,
            "price": prod.price,
            "condition": prod.condition.value if hasattr(prod.condition, "value") else prod.condition,
            "category": prod.category.value if hasattr(prod.category, "value") else prod.category,
            "location": prod.location,
            "product_url": prod.product_url,
            "image_url": prod.image_url,
        }

        # Constrói o comando de Upsert (Insere ou atualiza se já existir o par external_id + platform)
        stmt = insert(Product).values(**values)
        stmt = stmt.on_conflict_do_update(
            index_elements=['external_id', 'platform'],  # As colunas da restrição única
            set_={
                "title": stmt.excluded.title,
                "price": stmt.excluded.price,
                "condition": stmt.excluded.condition,
                "category": stmt.excluded.category,
                "location": stmt.excluded.location,
                "product_url": stmt.excluded.product_url,
                "image_url": stmt.excluded.image_url,
                "updated_at": stmt.excluded.updated_at,
            }
        )

        db.execute(stmt)
        inserted_count += 1

    db.commit()
    return inserted_count