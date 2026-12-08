from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, UniqueConstraint
from app.db.database import Base


class Product(Base):
    __tablename__ = "products"

    # Autoincremento nativo do PostgreSQL / SQLAlchemy
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    external_id = Column(String, nullable=False, index=True)
    platform = Column(String, nullable=False, index=True)
    title = Column(String, nullable=False)
    price = Column(Float, nullable=False)
    condition = Column(String, nullable=False, default="new")
    category = Column(String, nullable=False, index=True)
    location = Column(String, nullable=True)
    product_url = Column(String, nullable=False)
    image_url = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("external_id", "platform", name="uix_external_platform"),
    )