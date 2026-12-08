import meilisearch
from app.config import settings

client = meilisearch.Client(settings.MEILI_URL, settings.MEILI_MASTER_KEY)
index = client.index("products")

def setup_meilisearch():
    """Configura atributos de filtro e ordenação no Meilisearch."""
    index.update_filterable_attributes(["category", "condition", "platform"])
    index.update_sortable_attributes(["price", "created_at"])

def index_products_to_meili(products: list[dict]):
    """Indexa a lista de produtos salvos no Meilisearch."""
    if products:
        index.add_documents(products, primary_key="id")