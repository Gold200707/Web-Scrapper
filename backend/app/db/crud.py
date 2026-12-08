from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert
from app.db.models import Product

def upsert_products(db: Session, products_data: list[dict]) -> list[dict]:
    """
    Insere ou atualiza produtos no PostgreSQL prevenindo duplicatas via product_url.
    Retorna a lista de produtos limpos prontos para indexação no Meilisearch.
    """
    saved_products = []
    
    for item in products_data:
        stmt = insert(Product).values(**item)
        stmt = stmt.on_conflict_do_update(
            index_elements=['product_url'],
            set_={
                'price': stmt.excluded.price,
                'title': stmt.excluded.title,
                'image_url': stmt.excluded.image_url,
                'location': stmt.excluded.location,
                'updated_at': stmt.excluded.updated_at,
            }
        ).returning(Product)

        result = db.execute(stmt)
        product_obj = result.scalar_one()
        
        saved_products.append({
            "id": product_obj.id,
            "external_id": product_obj.external_id,
            "title": product_obj.title,
            "price": product_obj.price,
            "condition": product_obj.condition,
            "category": product_obj.category,
            "platform": product_obj.platform,
            "location": product_obj.location,
            "product_url": product_obj.product_url,
            "image_url": product_obj.image_url,
        })

    db.commit()
    return saved_products