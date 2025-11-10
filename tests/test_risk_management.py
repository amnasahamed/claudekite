"""Tests for Risk Management Agent."""

import pytest
from datetime import datetime, time
from claudekite.agents.risk_management import RiskManagementAgent, CircuitBreakerState


@pytest.mark.asyncio
async def test_agent_start_stop():
    """Test agent lifecycle."""
    agent = RiskManagementAgent()

    await agent.start()
    assert agent.is_running()
    assert agent.circuit_breaker_state == CircuitBreakerState.CLOSED

    await agent.stop()
    assert not agent.is_running()


@pytest.mark.asyncio
async def test_validate_order():
    """Test order validation."""
    agent = RiskManagementAgent()
    await agent.start()

    order = {
        "tradingsymbol": "RELIANCE",
        "transaction_type": "BUY",
        "quantity": 10,
        "order_type": "MARKET",
        "price": 2500
    }

    result = await agent.validate_order(order, portfolio_value=1000000)

    assert "approved" in result
    assert "risk_level" in result
    assert "checks" in result
    assert "warnings" in result
    assert "rejections" in result

    await agent.stop()


@pytest.mark.asyncio
async def test_market_hours_check():
    """Test market hours validation."""
    agent = RiskManagementAgent()
    await agent.start()

    result = await agent._check_market_hours()

    assert "passed" in result
    assert "reason" in result

    # The result will depend on when the test is run
    # Just verify the structure is correct

    await agent.stop()


@pytest.mark.asyncio
async def test_position_size_check():
    """Test position size validation."""
    agent = RiskManagementAgent()
    await agent.start()

    # Small position - should pass
    order = {
        "quantity": 10,
        "price": 1000
    }
    result = await agent._check_position_size(order, portfolio_value=1000000)
    assert result["passed"] is True

    # Large position - should fail
    order = {
        "quantity": 1000,
        "price": 2000
    }
    result = await agent._check_position_size(order, portfolio_value=1000000)
    assert result["passed"] is False

    await agent.stop()


@pytest.mark.asyncio
async def test_circuit_breaker():
    """Test circuit breaker functionality."""
    agent = RiskManagementAgent()
    await agent.start()

    assert agent.circuit_breaker_state == CircuitBreakerState.CLOSED

    # Trigger circuit breaker
    await agent._trigger_circuit_breaker("Test trigger")

    assert agent.circuit_breaker_state == CircuitBreakerState.OPEN
    assert agent.stats["circuit_breaker_triggers"] == 1

    await agent.stop()
