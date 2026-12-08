import uuid
from datetime import datetime
from sqlalchemy import Column, String, Float, DateTime, Text
from app.db.database import Base

class Product(Base):
    __tablename__ = "products"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    external_id = Column(String, index=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    price = Column(Float, nullable=False)
    condition = Column(String, default="used")     # "new" ou "used"
    category = Column(String, index=True)          # "console", "hardware", "peripheral", etc.
    platform = Column(String, index=True)          # "MercadoLivre", "OLX", etc.
    location = Column(String, nullable=True)
    product_url = Column(String, unique=True, nullable=False)
    image_url = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)