"""Pytest configuration and fixtures."""

import pytest
import asyncio
from pathlib import Path


@pytest.fixture(scope="session")
def event_loop():
    """Create an event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def test_data_dir(tmp_path):
    """Create temporary test data directory."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    (data_dir / "logs").mkdir()
    (data_dir / "db").mkdir()
    (data_dir / "backups").mkdir()

    return data_dir


@pytest.fixture
def sample_order():
    """Sample order specification."""
    return {
        "tradingsymbol": "RELIANCE",
        "exchange": "NSE",
        "transaction_type": "BUY",
        "quantity": 10,
        "order_type": "MARKET",
        "product": "MIS",
        "price": 2500
    }


@pytest.fixture
def sample_basket():
    """Sample basket configuration."""
    return {
        "basket_id": "test_basket_001",
        "basket_name": "Test Basket",
        "schedule_type": "daily",
        "execution_time": "09:15:00",
        "enabled": True,
        "dry_run": True,
        "orders": [
            {
                "tradingsymbol": "RELIANCE",
                "exchange": "NSE",
                "transaction_type": "BUY",
                "quantity": 10,
                "order_type": "MARKET",
                "product": "MIS"
            }
        ]
    }
