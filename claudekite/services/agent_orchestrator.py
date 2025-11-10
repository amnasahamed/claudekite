"""
Agent Orchestrator - Coordinates all 4 agents and manages their interactions.
"""

import asyncio
from typing import Any, Dict, List, Optional
from datetime import datetime

from loguru import logger

from claudekite.agents import (
    TradingExecutionAgent,
    RiskManagementAgent,
    MonitoringAlertAgent,
    DataManagementAgent,
)
from claudekite.agents.monitoring_alert import AlertLevel
from claudekite.services.scheduler import SchedulerService
from claudekite.services.kite_client import KiteClient
from claudekite.core.config import settings


class AgentOrchestrator:
    """
    Central orchestrator for all agents.

    Coordinates interactions between:
    1. Trading Execution Agent
    2. Risk Management Agent
    3. Monitoring & Alert Agent
    4. Data Management Agent

    Workflow:
    1. Scheduler triggers basket execution
    2. Monitoring agent sends pre-alert
    3. Risk agent validates all orders
    4. Execution agent places approved orders
    5. Data agent persists all transactions
    6. Monitoring agent sends status updates
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize agent orchestrator."""
        self.config = config or {}
        self.logger = logger.bind(service="orchestrator")

        # Initialize all agents
        self.trading_agent = TradingExecutionAgent(config.get("trading", {}))
        self.risk_agent = RiskManagementAgent(config.get("risk", {}))
        self.monitoring_agent = MonitoringAlertAgent(config.get("monitoring", {}))
        self.data_agent = DataManagementAgent(config.get("data", {}))

        # Initialize services
        self.scheduler = SchedulerService()
        self.kite_client = KiteClient()

        # State
        self.running = False
        self.agents_started = False

    async def start(self) -> None:
        """Start all agents and services."""
        if self.running:
            self.logger.warning("Orchestrator already running")
            return

        self.logger.info("Starting Agent Orchestrator...")

        try:
            # Start Kite client
            await self.kite_client.connect()

            # Start all agents
            await self.trading_agent.start()
            await self.risk_agent.start()
            await self.monitoring_agent.start()
            await self.data_agent.start()

            self.agents_started = True

            # Start scheduler
            await self.scheduler.start()

            # Set scheduler callbacks
            self.scheduler.set_execution_callback(self.execute_basket)
            self.scheduler.set_alert_callback(self.send_pre_execution_alert)

            self.running = True

            # Send startup notification
            await self.monitoring_agent.send_alert(
                "ClaudeKite Started",
                "All agents initialized and ready for trading",
                AlertLevel.INFO
            )

            self.logger.info("Agent Orchestrator started successfully")

        except Exception as e:
            self.logger.error(f"Failed to start orchestrator: {e}")
            await self.stop()
            raise

    async def stop(self) -> None:
        """Stop all agents and services."""
        if not self.running:
            self.logger.warning("Orchestrator not running")
            return

        self.logger.info("Stopping Agent Orchestrator...")

        try:
            # Send shutdown notification
            if self.agents_started and self.monitoring_agent.is_running():
                await self.monitoring_agent.send_alert(
                    "ClaudeKite Shutdown",
                    "System is shutting down gracefully",
                    AlertLevel.WARNING
                )

            # Stop scheduler
            await self.scheduler.stop()

            # Stop all agents
            if self.agents_started:
                await self.trading_agent.stop()
                await self.risk_agent.stop()
                await self.monitoring_agent.stop()
                await self.data_agent.stop()

            # Close Kite client
            await self.kite_client.close()

            self.running = False
            self.agents_started = False

            self.logger.info("Agent Orchestrator stopped")

        except Exception as e:
            self.logger.error(f"Error during orchestrator shutdown: {e}")

    async def execute_basket(
        self,
        basket_name: str,
        orders: List[Dict[str, Any]],
        dry_run: bool = False
    ) -> Dict[str, Any]:
        """
        Execute a basket with full risk checks and monitoring.

        This is the main workflow that coordinates all agents:
        1. Risk validation for each order
        2. Order execution for approved orders
        3. Data persistence
        4. Status monitoring and alerts

        Args:
            basket_name: Name of basket
            orders: List of order specifications
            dry_run: Dry run mode

        Returns:
            Execution result
        """
        self.logger.info(f"Orchestrating basket execution: {basket_name} ({len(orders)} orders)")

        execution_start = datetime.now()

        # Send execution start notification
        await self.monitoring_agent.send_alert(
            f"Basket Execution Started: {basket_name}",
            f"Executing {len(orders)} orders...",
            AlertLevel.INFO
        )

        # Step 1: Validate all orders through Risk Management Agent
        validated_orders = []
        rejected_orders = []

        for order_spec in orders:
            validation_result = await self.risk_agent.validate_order(order_spec)

            if validation_result["approved"]:
                validated_orders.append(order_spec)
            else:
                rejected_orders.append({
                    "order": order_spec,
                    "rejections": validation_result["rejections"]
                })

                # Send alert for rejected order
                await self.monitoring_agent.send_alert(
                    f"Order Rejected: {order_spec.get('tradingsymbol')}",
                    f"Reasons: {', '.join(validation_result['rejections'])}",
                    AlertLevel.WARNING
                )

        self.logger.info(
            f"Risk validation complete: {len(validated_orders)} approved, "
            f"{len(rejected_orders)} rejected"
        )

        # Step 2: Execute approved orders through Trading Execution Agent
        execution_result = await self.trading_agent.execute_basket(
            basket_name=basket_name,
            orders=validated_orders,
            dry_run=dry_run or settings.dry_run_mode
        )

        # Step 3: Persist all data through Data Management Agent
        for order_result in execution_result["orders"]:
            await self.data_agent.save_order(order_result)

        # Also save rejected orders
        for rejected in rejected_orders:
            await self.data_agent.save_order({
                **rejected["order"],
                "status": "REJECTED",
                "rejection_reasons": rejected["rejections"],
                "timestamp": datetime.now().isoformat()
            })

        # Step 4: Send completion notification
        execution_time = (datetime.now() - execution_start).total_seconds()

        success_count = len([o for o in execution_result["orders"] if o.get("status") in ["PLACED", "EXECUTED"]])
        failure_count = len(execution_result["orders"]) - success_count

        alert_level = AlertLevel.INFO if execution_result["success"] else AlertLevel.WARNING

        await self.monitoring_agent.send_alert(
            f"Basket Execution Complete: {basket_name}",
            f"✅ Success: {success_count}\n"
            f"❌ Failed: {failure_count}\n"
            f"⏱️ Time: {execution_time:.2f}s\n"
            f"{'[DRY RUN]' if dry_run or settings.dry_run_mode else ''}",
            alert_level
        )

        self.logger.info(f"Basket execution complete: {basket_name}")

        return {
            "basket_name": basket_name,
            "execution_result": execution_result,
            "validated_orders": len(validated_orders),
            "rejected_orders": rejected_orders,
            "execution_time_seconds": execution_time,
        }

    async def send_pre_execution_alert(
        self,
        basket_name: str,
        orders: List[Dict[str, Any]],
        execution_time: datetime,
        abort_timeout: int
    ) -> None:
        """
        Send pre-execution alert through Monitoring Agent.

        Args:
            basket_name: Basket name
            orders: List of orders
            execution_time: Scheduled execution time
            abort_timeout: Seconds before execution
        """
        await self.monitoring_agent.send_pre_execution_alert(
            basket_name=basket_name,
            orders=orders,
            execution_time=execution_time,
            abort_timeout=abort_timeout
        )

    async def get_system_status(self) -> Dict[str, Any]:
        """
        Get comprehensive system status from all agents.

        Returns:
            System status dictionary
        """
        return {
            "orchestrator": {
                "running": self.running,
                "agents_started": self.agents_started,
            },
            "agents": {
                "trading_execution": self.trading_agent.get_status(),
                "risk_management": self.risk_agent.get_status(),
                "monitoring_alert": self.monitoring_agent.get_status(),
                "data_management": self.data_agent.get_status(),
            },
            "statistics": {
                "trading": self.trading_agent.get_statistics(),
                "risk": self.risk_agent.get_statistics(),
                "monitoring": self.monitoring_agent.get_statistics(),
                "data": self.data_agent.get_statistics(),
            },
            "scheduled_baskets": len(self.scheduler.get_scheduled_baskets()),
            "timestamp": datetime.now().isoformat(),
        }

    async def health_check(self) -> Dict[str, Any]:
        """
        Perform health check on all agents.

        Returns:
            Health status
        """
        health = {
            "healthy": True,
            "agents": {},
            "timestamp": datetime.now().isoformat(),
        }

        # Check each agent
        agents = {
            "trading_execution": self.trading_agent,
            "risk_management": self.risk_agent,
            "monitoring_alert": self.monitoring_agent,
            "data_management": self.data_agent,
        }

        for name, agent in agents.items():
            is_healthy = agent.is_healthy()
            health["agents"][name] = {
                "healthy": is_healthy,
                "running": agent.is_running(),
                "status": agent.status.value,
            }

            if not is_healthy:
                health["healthy"] = False

        return health

    def schedule_basket(self, basket_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Schedule a basket for execution.

        Args:
            basket_config: Basket configuration

        Returns:
            Scheduled basket info
        """
        from claudekite.services.scheduler import ScheduleType
        from datetime import time

        # Parse schedule type
        schedule_type = ScheduleType(basket_config.get("schedule_type", "daily"))

        # Parse execution time
        time_str = basket_config.get("execution_time", "09:15:00")
        hour, minute, second = map(int, time_str.split(":"))
        execution_time = time(hour, minute, second)

        # Schedule the basket
        scheduled_basket = self.scheduler.schedule_basket(
            basket_id=basket_config["basket_id"],
            basket_name=basket_config["basket_name"],
            orders=basket_config["orders"],
            schedule_type=schedule_type,
            execution_time=execution_time,
            enabled=basket_config.get("enabled", True),
            dry_run=basket_config.get("dry_run", False),
            pre_alert=basket_config.get("pre_alert", True),
            pre_alert_minutes=basket_config.get("pre_alert_minutes", 5),
        )

        return {
            "basket_id": scheduled_basket.basket_id,
            "basket_name": scheduled_basket.basket_name,
            "schedule_type": scheduled_basket.schedule_type.value,
            "execution_time": scheduled_basket.execution_time.isoformat(),
            "enabled": scheduled_basket.enabled,
        }

    async def restart_agent(self, agent_name: str) -> bool:
        """
        Restart a specific agent.

        Args:
            agent_name: Name of agent to restart

        Returns:
            True if successful
        """
        agents = {
            "trading_execution": self.trading_agent,
            "risk_management": self.risk_agent,
            "monitoring_alert": self.monitoring_agent,
            "data_management": self.data_agent,
        }

        agent = agents.get(agent_name)
        if not agent:
            self.logger.error(f"Unknown agent: {agent_name}")
            return False

        try:
            self.logger.info(f"Restarting agent: {agent_name}")
            await agent.restart()
            return True
        except Exception as e:
            self.logger.error(f"Failed to restart agent {agent_name}: {e}")
            return False
