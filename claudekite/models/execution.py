"""Execution model for database."""

from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, JSON
from claudekite.models.base import Base, TimestampMixin


class Execution(Base, TimestampMixin):
    """Execution history database model."""

    __tablename__ = "executions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    execution_id = Column(String(100), unique=True, nullable=False, index=True)
    basket_id = Column(String(100), index=True)
    basket_name = Column(String(200))

    # Execution summary
    total_orders = Column(Integer, nullable=False)
    successful_orders = Column(Integer, default=0)
    failed_orders = Column(Integer, default=0)
    rejected_orders = Column(Integer, default=0)

    # Financial summary
    total_value = Column(Float)
    realized_pnl = Column(Float)

    # Execution timing
    started_at = Column(DateTime, nullable=False)
    completed_at = Column(DateTime)
    execution_time_seconds = Column(Float)

    # Status
    status = Column(String(50), nullable=False)  # SUCCESS, PARTIAL, FAILED
    dry_run = Column(Boolean, default=False)

    # Details
    order_ids = Column(JSON)  # List of order IDs
    errors = Column(JSON)  # List of errors
    metadata = Column(JSON)

    def __repr__(self) -> str:
        return f"<Execution(execution_id='{self.execution_id}', basket='{self.basket_name}', status='{self.status}')>"
