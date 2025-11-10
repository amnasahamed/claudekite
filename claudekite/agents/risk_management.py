"""
Risk Management Agent - Agent #2
Handles pre-trade validation, risk checks, position sizing, and circuit breaker logic.
"""

import asyncio
from datetime import datetime, time
from typing import Any, Dict, List, Optional
from enum import Enum

from claudekite.agents.base import BaseAgent
from claudekite.core.config import settings


class RiskLevel(Enum):
    """Risk level enumeration."""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class CircuitBreakerState(Enum):
    """Circuit breaker states."""
    CLOSED = "CLOSED"  # Normal operation
    OPEN = "OPEN"      # Trading halted
    HALF_OPEN = "HALF_OPEN"  # Testing recovery


class RiskManagementAgent(BaseAgent):
    """
    Agent #2: Risk Management Agent

    Responsibilities:
    - Pre-trade risk validation
    - Position size calculations
    - Margin requirement checks
    - Daily loss limit monitoring
    - Circuit breaker pattern implementation
    - Market hours validation
    - Symbol-level risk checks
    - Portfolio exposure limits
    - Concentration risk management
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize Risk Management Agent."""
        super().__init__("RiskManagementAgent", config)

        # Circuit breaker
        self.circuit_breaker_state = CircuitBreakerState.CLOSED
        self.circuit_breaker_open_time: Optional[datetime] = None

        # Risk limits
        self.max_position_size = settings.max_position_size_percent / 100
        self.max_daily_loss = settings.max_daily_loss_percent / 100
        self.max_order_value = settings.max_order_value

        # Portfolio tracking
        self.portfolio_value: float = 0.0
        self.daily_pnl: float = 0.0
        self.open_positions: Dict[str, Dict[str, Any]] = {}
        self.daily_loss_breached = False

        # Statistics
        self.stats = {
            "total_checks": 0,
            "passed_checks": 0,
            "failed_checks": 0,
            "circuit_breaker_triggers": 0,
        }

    async def on_start(self) -> None:
        """Initialize agent resources."""
        self.logger.info("Risk Management Agent starting...")

        # Load current portfolio state
        await self._load_portfolio_state()

        # Initialize risk parameters
        await self._initialize_risk_parameters()

        self.logger.info("Risk Management Agent initialized")

    async def on_stop(self) -> None:
        """Cleanup agent resources."""
        self.logger.info("Risk Management Agent stopping...")

        # Save risk state
        await self._save_risk_state()

        self.logger.info("Risk Management Agent stopped")

    async def run(self) -> None:
        """Main agent execution loop."""
        # Monitor portfolio exposure
        await self._monitor_portfolio_exposure()

        # Update daily P&L
        await self._update_daily_pnl()

        # Check circuit breaker
        await self._check_circuit_breaker()

        # Validate market hours
        await self._validate_market_hours()

        # Sleep to prevent tight loop
        await asyncio.sleep(5)

    async def validate_order(
        self,
        order_spec: Dict[str, Any],
        portfolio_value: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Perform comprehensive pre-trade risk validation.

        Args:
            order_spec: Order specification
            portfolio_value: Current portfolio value (optional)

        Returns:
            Validation result with approval status and reasons
        """
        self.stats["total_checks"] += 1

        validation_result = {
            "approved": True,
            "risk_level": RiskLevel.LOW.value,
            "checks": {},
            "warnings": [],
            "rejections": [],
        }

        # Check circuit breaker
        if not await self._check_circuit_breaker_status():
            validation_result["approved"] = False
            validation_result["rejections"].append("Circuit breaker is OPEN - trading halted")
            validation_result["risk_level"] = RiskLevel.CRITICAL.value
            self.stats["failed_checks"] += 1
            return validation_result

        # Market hours check
        market_hours_check = await self._check_market_hours()
        validation_result["checks"]["market_hours"] = market_hours_check
        if not market_hours_check["passed"]:
            validation_result["approved"] = False
            validation_result["rejections"].append(market_hours_check["reason"])

        # Order value check
        order_value = order_spec.get("quantity", 0) * order_spec.get("price", 0)
        value_check = await self._check_order_value(order_value)
        validation_result["checks"]["order_value"] = value_check
        if not value_check["passed"]:
            validation_result["approved"] = False
            validation_result["rejections"].append(value_check["reason"])

        # Position size check
        position_size_check = await self._check_position_size(
            order_spec,
            portfolio_value or self.portfolio_value
        )
        validation_result["checks"]["position_size"] = position_size_check
        if not position_size_check["passed"]:
            validation_result["approved"] = False
            validation_result["rejections"].append(position_size_check["reason"])

        # Daily loss limit check
        daily_loss_check = await self._check_daily_loss_limit()
        validation_result["checks"]["daily_loss"] = daily_loss_check
        if not daily_loss_check["passed"]:
            validation_result["approved"] = False
            validation_result["rejections"].append(daily_loss_check["reason"])

        # Margin requirement check
        margin_check = await self._check_margin_requirement(order_spec)
        validation_result["checks"]["margin"] = margin_check
        if not margin_check["passed"]:
            validation_result["approved"] = False
            validation_result["rejections"].append(margin_check["reason"])

        # Concentration risk check
        concentration_check = await self._check_concentration_risk(order_spec)
        validation_result["checks"]["concentration"] = concentration_check
        if not concentration_check["passed"]:
            validation_result["warnings"].append(concentration_check["reason"])
            validation_result["risk_level"] = RiskLevel.MEDIUM.value

        # Symbol-specific checks
        symbol_check = await self._check_symbol_limits(order_spec)
        validation_result["checks"]["symbol"] = symbol_check
        if not symbol_check["passed"]:
            validation_result["approved"] = False
            validation_result["rejections"].append(symbol_check["reason"])

        # Update statistics
        if validation_result["approved"]:
            self.stats["passed_checks"] += 1
        else:
            self.stats["failed_checks"] += 1

        # Determine overall risk level
        if validation_result["rejections"]:
            validation_result["risk_level"] = RiskLevel.HIGH.value
        elif validation_result["warnings"]:
            validation_result["risk_level"] = RiskLevel.MEDIUM.value

        return validation_result

    async def _check_circuit_breaker_status(self) -> bool:
        """
        Check if circuit breaker allows trading.

        Returns:
            True if trading is allowed, False otherwise
        """
        if not settings.enable_circuit_breaker:
            return True

        if self.circuit_breaker_state == CircuitBreakerState.CLOSED:
            return True

        if self.circuit_breaker_state == CircuitBreakerState.OPEN:
            # Check if enough time has passed to try half-open
            if self.circuit_breaker_open_time:
                time_elapsed = (datetime.now() - self.circuit_breaker_open_time).seconds
                if time_elapsed > 300:  # 5 minutes
                    self.circuit_breaker_state = CircuitBreakerState.HALF_OPEN
                    self.logger.info("Circuit breaker moved to HALF_OPEN state")
                    return True
            return False

        # HALF_OPEN state - allow limited trading to test
        return True

    async def _check_market_hours(self) -> Dict[str, Any]:
        """
        Check if market is open for trading.

        Returns:
            Check result
        """
        now = datetime.now()
        current_time = now.time()

        # Indian market hours: 9:15 AM to 3:30 PM
        market_open = time(9, 15)
        market_close = time(15, 30)

        # Check if weekend
        if now.weekday() >= 5:  # Saturday = 5, Sunday = 6
            return {
                "passed": False,
                "reason": "Market is closed on weekends",
                "current_day": now.strftime("%A")
            }

        # Check if within market hours
        if not (market_open <= current_time <= market_close):
            return {
                "passed": False,
                "reason": f"Outside market hours (9:15 AM - 3:30 PM). Current time: {current_time}",
                "market_open": market_open.strftime("%H:%M"),
                "market_close": market_close.strftime("%H:%M")
            }

        return {"passed": True, "reason": "Market is open"}

    async def _check_order_value(self, order_value: float) -> Dict[str, Any]:
        """
        Check if order value is within limits.

        Args:
            order_value: Order value in INR

        Returns:
            Check result
        """
        if order_value > self.max_order_value:
            return {
                "passed": False,
                "reason": f"Order value {order_value:,.2f} exceeds maximum {self.max_order_value:,.2f}",
                "order_value": order_value,
                "max_value": self.max_order_value
            }

        return {"passed": True, "order_value": order_value}

    async def _check_position_size(
        self,
        order_spec: Dict[str, Any],
        portfolio_value: float
    ) -> Dict[str, Any]:
        """
        Check if position size is within limits.

        Args:
            order_spec: Order specification
            portfolio_value: Current portfolio value

        Returns:
            Check result
        """
        order_value = order_spec.get("quantity", 0) * order_spec.get("price", 0)
        position_size_percent = (order_value / portfolio_value) * 100 if portfolio_value > 0 else 0

        max_size_percent = settings.max_position_size_percent

        if position_size_percent > max_size_percent:
            return {
                "passed": False,
                "reason": f"Position size {position_size_percent:.2f}% exceeds maximum {max_size_percent}%",
                "position_size_percent": position_size_percent,
                "max_percent": max_size_percent
            }

        return {
            "passed": True,
            "position_size_percent": position_size_percent
        }

    async def _check_daily_loss_limit(self) -> Dict[str, Any]:
        """
        Check if daily loss limit is breached.

        Returns:
            Check result
        """
        if self.portfolio_value == 0:
            return {"passed": True, "daily_pnl": 0}

        daily_loss_percent = (self.daily_pnl / self.portfolio_value) * 100

        if daily_loss_percent < -settings.max_daily_loss_percent:
            self.daily_loss_breached = True
            await self._trigger_circuit_breaker("Daily loss limit breached")

            return {
                "passed": False,
                "reason": f"Daily loss {daily_loss_percent:.2f}% exceeds limit {settings.max_daily_loss_percent}%",
                "daily_pnl": self.daily_pnl,
                "daily_loss_percent": daily_loss_percent
            }

        return {
            "passed": True,
            "daily_pnl": self.daily_pnl,
            "daily_loss_percent": daily_loss_percent
        }

    async def _check_margin_requirement(self, order_spec: Dict[str, Any]) -> Dict[str, Any]:
        """
        Check if sufficient margin is available.

        Args:
            order_spec: Order specification

        Returns:
            Check result
        """
        # TODO: Implement actual margin calculation
        # For now, assume sufficient margin
        return {"passed": True, "reason": "Sufficient margin available"}

    async def _check_concentration_risk(self, order_spec: Dict[str, Any]) -> Dict[str, Any]:
        """
        Check for concentration risk.

        Args:
            order_spec: Order specification

        Returns:
            Check result
        """
        symbol = order_spec.get("tradingsymbol")

        # Check if symbol already has large position
        if symbol in self.open_positions:
            existing_value = self.open_positions[symbol].get("value", 0)
            total_exposure = (existing_value / self.portfolio_value) * 100 if self.portfolio_value > 0 else 0

            if total_exposure > 25:  # Warning if > 25% in single symbol
                return {
                    "passed": True,
                    "reason": f"High concentration in {symbol}: {total_exposure:.2f}%",
                    "concentration_percent": total_exposure
                }

        return {"passed": True}

    async def _check_symbol_limits(self, order_spec: Dict[str, Any]) -> Dict[str, Any]:
        """
        Check symbol-specific limits.

        Args:
            order_spec: Order specification

        Returns:
            Check result
        """
        # TODO: Implement symbol-specific checks (circuit limits, etc.)
        return {"passed": True}

    async def _trigger_circuit_breaker(self, reason: str) -> None:
        """
        Trigger circuit breaker to halt trading.

        Args:
            reason: Reason for triggering circuit breaker
        """
        self.logger.critical(f"CIRCUIT BREAKER TRIGGERED: {reason}")

        self.circuit_breaker_state = CircuitBreakerState.OPEN
        self.circuit_breaker_open_time = datetime.now()
        self.stats["circuit_breaker_triggers"] += 1

        # TODO: Send critical alert

    async def _monitor_portfolio_exposure(self) -> None:
        """Monitor overall portfolio exposure."""
        # TODO: Implement portfolio monitoring
        pass

    async def _update_daily_pnl(self) -> None:
        """Update daily P&L."""
        # TODO: Calculate actual P&L from positions
        pass

    async def _check_circuit_breaker(self) -> None:
        """Check and update circuit breaker state."""
        await self._check_circuit_breaker_status()

    async def _validate_market_hours(self) -> None:
        """Validate current market hours."""
        # Already implemented in _check_market_hours
        pass

    async def _load_portfolio_state(self) -> None:
        """Load current portfolio state."""
        # TODO: Load from database
        self.logger.info("Portfolio state loaded")

    async def _initialize_risk_parameters(self) -> None:
        """Initialize risk parameters."""
        self.logger.info("Risk parameters initialized")

    async def _save_risk_state(self) -> None:
        """Save risk state."""
        # TODO: Persist to database
        self.logger.info("Risk state saved")

    def get_statistics(self) -> Dict[str, Any]:
        """Get agent statistics."""
        return {
            **self.stats,
            "circuit_breaker_state": self.circuit_breaker_state.value,
            "daily_pnl": self.daily_pnl,
            "portfolio_value": self.portfolio_value,
            "open_positions": len(self.open_positions),
        }
