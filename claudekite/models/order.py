"""Order model for database."""

from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, JSON
from claudekite.models.base import Base, TimestampMixin


class Order(Base, TimestampMixin):
    """Order database model."""

    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(String(100), unique=True, nullable=False, index=True)
    basket_id = Column(String(100), index=True)
    basket_name = Column(String(200))

    # Order details
    tradingsymbol = Column(String(100), nullable=False, index=True)
    exchange = Column(String(20))
    transaction_type = Column(String(10))  # BUY, SELL
    order_type = Column(String(20))  # MARKET, LIMIT, SL, SL-M
    product = Column(String(20))  # CNC, MIS, NRML
    quantity = Column(Integer, nullable=False)
    price = Column(Float)
    trigger_price = Column(Float)
    disclosed_quantity = Column(Integer)

    # Status
    status = Column(String(50), nullable=False, index=True)
    status_message = Column(String(500))

    # Execution details
    average_price = Column(Float)
    filled_quantity = Column(Integer)
    pending_quantity = Column(Integer)

    # Timestamps
    placed_at = Column(DateTime)
    executed_at = Column(DateTime)
    cancelled_at = Column(DateTime)

    # Flags
    dry_run = Column(Boolean, default=False)

    # Additional data
    metadata = Column(JSON)

    def __repr__(self) -> str:
        return f"<Order(order_id='{self.order_id}', symbol='{self.tradingsymbol}', status='{self.status}')>"
