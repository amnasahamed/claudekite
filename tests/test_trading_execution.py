"""Tests for Trading Execution Agent."""

import pytest
from datetime import datetime
from claudekite.agents.trading_execution import TradingExecutionAgent, OrderStatus


@pytest.mark.asyncio
async def test_agent_start_stop():
    """Test agent lifecycle."""
    agent = TradingExecutionAgent()

    await agent.start()
    assert agent.is_running()

    await agent.stop()
    assert not agent.is_running()


@pytest.mark.asyncio
async def test_execute_basket_dry_run():
    """Test basket execution in dry run mode."""
    agent = TradingExecutionAgent()
    await agent.start()

    orders = [
        {
            "tradingsymbol": "RELIANCE",
            "exchange": "NSE",
            "transaction_type": "BUY",
            "quantity": 10,
            "order_type": "MARKET",
            "product": "MIS"
        }
    ]

    result = await agent.execute_basket("test_basket", orders, dry_run=True)

    assert result["basket_name"] == "test_basket"
    assert result["dry_run"] is True
    assert len(result["orders"]) == 1
    assert result["orders"][0]["status"] == OrderStatus.EXECUTED.value
    assert result["orders"][0]["dry_run"] is True

    await agent.stop()


@pytest.mark.asyncio
async def test_validate_order():
    """Test order validation."""
    agent = TradingExecutionAgent()
    await agent.start()

    # Valid order
    valid_order = {
        "tradingsymbol": "RELIANCE",
        "transaction_type": "BUY",
        "quantity": 10,
        "order_type": "MARKET"
    }
    assert await agent._validate_order(valid_order) is True

    # Invalid order - missing fields
    invalid_order = {
        "tradingsymbol": "RELIANCE"
    }
    assert await agent._validate_order(invalid_order) is False

    # Invalid order - negative quantity
    invalid_order = {
        "tradingsymbol": "RELIANCE",
        "transaction_type": "BUY",
        "quantity": -10,
        "order_type": "MARKET"
    }
    assert await agent._validate_order(invalid_order) is False

    await agent.stop()


@pytest.mark.asyncio
async def test_agent_statistics():
    """Test agent statistics."""
    agent = TradingExecutionAgent()
    await agent.start()

    stats = agent.get_statistics()
    assert "total_orders" in stats
    assert "successful_orders" in stats
    assert "failed_orders" in stats
    assert "active_orders" in stats

    await agent.stop()
