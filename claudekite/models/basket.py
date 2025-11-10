"""Basket model for database."""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, JSON
from claudekite.models.base import Base, TimestampMixin


class Basket(Base, TimestampMixin):
    """Basket database model."""

    __tablename__ = "baskets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    basket_id = Column(String(100), unique=True, nullable=False, index=True)
    basket_name = Column(String(200), nullable=False)
    description = Column(String(1000))

    # Schedule configuration
    schedule_type = Column(String(50))  # daily, weekly, monthly, one_time, cron
    execution_time = Column(String(20))  # HH:MM:SS
    cron_expression = Column(String(100))

    # Settings
    enabled = Column(Boolean, default=True)
    dry_run = Column(Boolean, default=False)
    pre_alert = Column(Boolean, default=True)
    pre_alert_minutes = Column(Integer, default=5)

    # Execution tracking
    last_execution = Column(DateTime)
    next_execution = Column(DateTime)
    execution_count = Column(Integer, default=0)

    # Orders in basket
    orders = Column(JSON, nullable=False)  # List of order specifications

    # Additional metadata
    metadata = Column(JSON)

    def __repr__(self) -> str:
        return f"<Basket(basket_id='{self.basket_id}', name='{self.basket_name}', enabled={self.enabled})>"
