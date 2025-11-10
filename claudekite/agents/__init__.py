"""
Multi-Agent Architecture for Trading System.

Four specialized agents:
1. Trading Execution Agent - Order placement and execution
2. Risk Management Agent - Pre-trade validation and risk checks
3. Monitoring & Alert Agent - System monitoring and notifications
4. Data Management Agent - Data persistence and analytics
"""

from claudekite.agents.base import BaseAgent, AgentStatus
from claudekite.agents.trading_execution import TradingExecutionAgent
from claudekite.agents.risk_management import RiskManagementAgent
from claudekite.agents.monitoring_alert import MonitoringAlertAgent
from claudekite.agents.data_management import DataManagementAgent

__all__ = [
    "BaseAgent",
    "AgentStatus",
    "TradingExecutionAgent",
    "RiskManagementAgent",
    "MonitoringAlertAgent",
    "DataManagementAgent",
]
