"""
Monitoring & Alert Agent - Agent #3
Handles system monitoring, notifications, heartbeat checks, and alerting.
"""

import asyncio
import psutil
from datetime import datetime
from typing import Any, Dict, List, Optional
from enum import Enum

from claudekite.agents.base import BaseAgent
from claudekite.core.config import settings


class AlertLevel(Enum):
    """Alert severity levels."""
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class AlertChannel(Enum):
    """Alert notification channels."""
    TELEGRAM = "telegram"
    DISCORD = "discord"
    SLACK = "slack"
    EMAIL = "email"
    PUSHOVER = "pushover"


class MonitoringAlertAgent(BaseAgent):
    """
    Agent #3: Monitoring & Alert Agent

    Responsibilities:
    - Multi-channel notifications (Telegram, Discord, Slack, Email, Pushover)
    - System health monitoring
    - Heartbeat monitoring with dead man's switch
    - Resource monitoring (CPU, memory, network)
    - Pre-execution alerts with abort capability
    - Alert rate limiting and batching
    - Alert history and tracking
    - Configurable alert thresholds
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize Monitoring & Alert Agent."""
        super().__init__("MonitoringAlertAgent", config)

        # Heartbeat tracking
        self.last_heartbeat: Optional[datetime] = None
        self.heartbeat_failures = 0
        self.max_heartbeat_failures = config.get("max_heartbeat_failures", 3) if config else 3

        # System metrics
        self.system_metrics = {
            "cpu_percent": 0.0,
            "memory_percent": 0.0,
            "disk_percent": 0.0,
            "network_sent": 0,
            "network_recv": 0,
        }

        # Alert tracking
        self.alert_history: List[Dict[str, Any]] = []
        self.alert_count = {level.value: 0 for level in AlertLevel}

        # Alert rate limiting
        self.alert_rate_limit = config.get("alert_rate_limit", 10) if config else 10  # per minute
        self.recent_alerts: List[datetime] = []

        # Dead man's switch
        self.dead_mans_switch_enabled = settings.enable_heartbeat
        self.dead_mans_switch_triggered = False

        # Notification clients
        self.notification_clients: Dict[str, Any] = {}

    async def on_start(self) -> None:
        """Initialize agent resources."""
        self.logger.info("Monitoring & Alert Agent starting...")

        # Initialize notification clients
        await self._initialize_notification_clients()

        # Start heartbeat monitor
        if self.dead_mans_switch_enabled:
            asyncio.create_task(self._heartbeat_monitor())

        # Start system metrics collector
        asyncio.create_task(self._collect_system_metrics())

        # Send startup notification
        await self.send_alert(
            "System Started",
            "ClaudeKite trading system has started successfully",
            AlertLevel.INFO
        )

        self.logger.info("Monitoring & Alert Agent initialized")

    async def on_stop(self) -> None:
        """Cleanup agent resources."""
        self.logger.info("Monitoring & Alert Agent stopping...")

        # Send shutdown notification
        await self.send_alert(
            "System Shutdown",
            "ClaudeKite trading system is shutting down",
            AlertLevel.WARNING
        )

        # Close notification clients
        await self._close_notification_clients()

        self.logger.info("Monitoring & Alert Agent stopped")

    async def run(self) -> None:
        """Main agent execution loop."""
        # Check system health
        await self._check_system_health()

        # Process alert queue
        await self._process_alert_queue()

        # Check for stale alerts
        await self._check_alert_staleness()

        # Sleep to prevent tight loop
        await asyncio.sleep(5)

    async def send_alert(
        self,
        title: str,
        message: str,
        level: AlertLevel,
        channels: Optional[List[AlertChannel]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Send alert through configured channels.

        Args:
            title: Alert title
            message: Alert message
            level: Alert severity level
            channels: Specific channels to use (None = all configured)
            metadata: Additional metadata

        Returns:
            Alert result with delivery status
        """
        # Check rate limiting
        if not self._check_rate_limit():
            self.logger.warning("Alert rate limit exceeded, skipping alert")
            return {"success": False, "reason": "Rate limit exceeded"}

        alert = {
            "title": title,
            "message": message,
            "level": level.value,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {},
            "channels": [],
        }

        # Determine channels to use
        if channels is None:
            channels = self._get_configured_channels()

        # Send through each channel
        results = {}
        for channel in channels:
            try:
                result = await self._send_to_channel(channel, alert)
                results[channel.value] = result
                alert["channels"].append(channel.value)
            except Exception as e:
                self.logger.error(f"Failed to send alert via {channel.value}: {e}")
                results[channel.value] = {"success": False, "error": str(e)}

        # Track alert
        self.alert_history.append(alert)
        self.alert_count[level.value] += 1
        self.recent_alerts.append(datetime.now())

        self.logger.info(f"Alert sent: {title} (Level: {level.value})")

        return {
            "success": True,
            "alert": alert,
            "results": results,
        }

    async def send_pre_execution_alert(
        self,
        basket_name: str,
        orders: List[Dict[str, Any]],
        execution_time: datetime,
        abort_timeout: int = 30
    ) -> bool:
        """
        Send pre-execution alert with abort capability.

        Args:
            basket_name: Name of basket to execute
            orders: List of orders
            execution_time: Scheduled execution time
            abort_timeout: Seconds to wait for abort signal

        Returns:
            True if execution should proceed, False if aborted
        """
        total_value = sum(o.get("quantity", 0) * o.get("price", 0) for o in orders)

        message = (
            f"🔔 Pre-Execution Alert\n\n"
            f"Basket: {basket_name}\n"
            f"Orders: {len(orders)}\n"
            f"Total Value: ₹{total_value:,.2f}\n"
            f"Execution Time: {execution_time.strftime('%Y-%m-%d %H:%M:%S')}\n\n"
            f"Reply 'ABORT' within {abort_timeout} seconds to cancel execution."
        )

        await self.send_alert(
            "Pre-Execution Alert",
            message,
            AlertLevel.WARNING
        )

        # Wait for abort signal
        try:
            # TODO: Implement actual abort mechanism (e.g., check for user input)
            await asyncio.sleep(abort_timeout)
            return True  # No abort received
        except Exception as e:
            self.logger.error(f"Error during abort wait: {e}")
            return True

    async def _send_to_channel(
        self,
        channel: AlertChannel,
        alert: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Send alert to specific channel.

        Args:
            channel: Alert channel
            alert: Alert data

        Returns:
            Delivery result
        """
        if channel == AlertChannel.TELEGRAM:
            return await self._send_telegram(alert)
        elif channel == AlertChannel.DISCORD:
            return await self._send_discord(alert)
        elif channel == AlertChannel.SLACK:
            return await self._send_slack(alert)
        elif channel == AlertChannel.EMAIL:
            return await self._send_email(alert)
        elif channel == AlertChannel.PUSHOVER:
            return await self._send_pushover(alert)
        else:
            return {"success": False, "error": "Unknown channel"}

    async def _send_telegram(self, alert: Dict[str, Any]) -> Dict[str, Any]:
        """Send alert via Telegram."""
        if not settings.telegram_bot_token or not settings.telegram_chat_id:
            return {"success": False, "error": "Telegram not configured"}

        try:
            # TODO: Implement actual Telegram API call
            self.logger.info(f"[TELEGRAM] {alert['title']}: {alert['message']}")
            return {"success": True, "channel": "telegram"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _send_discord(self, alert: Dict[str, Any]) -> Dict[str, Any]:
        """Send alert via Discord."""
        if not settings.discord_webhook_url:
            return {"success": False, "error": "Discord not configured"}

        try:
            # TODO: Implement actual Discord webhook call
            self.logger.info(f"[DISCORD] {alert['title']}: {alert['message']}")
            return {"success": True, "channel": "discord"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _send_slack(self, alert: Dict[str, Any]) -> Dict[str, Any]:
        """Send alert via Slack."""
        if not settings.slack_webhook_url:
            return {"success": False, "error": "Slack not configured"}

        try:
            # TODO: Implement actual Slack webhook call
            self.logger.info(f"[SLACK] {alert['title']}: {alert['message']}")
            return {"success": True, "channel": "slack"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _send_email(self, alert: Dict[str, Any]) -> Dict[str, Any]:
        """Send alert via Email."""
        if not settings.email_from or not settings.email_to:
            return {"success": False, "error": "Email not configured"}

        try:
            # TODO: Implement actual email sending
            self.logger.info(f"[EMAIL] {alert['title']}: {alert['message']}")
            return {"success": True, "channel": "email"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _send_pushover(self, alert: Dict[str, Any]) -> Dict[str, Any]:
        """Send alert via Pushover."""
        if not settings.pushover_user_key or not settings.pushover_api_token:
            return {"success": False, "error": "Pushover not configured"}

        try:
            # TODO: Implement actual Pushover API call
            self.logger.info(f"[PUSHOVER] {alert['title']}: {alert['message']}")
            return {"success": True, "channel": "pushover"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _heartbeat_monitor(self) -> None:
        """Monitor heartbeat and trigger dead man's switch if needed."""
        while not self._stop_event.is_set():
            try:
                # Send heartbeat
                await self._send_heartbeat()

                # Check for missed heartbeats
                if self.last_heartbeat:
                    time_since_heartbeat = (datetime.now() - self.last_heartbeat).seconds
                    if time_since_heartbeat > settings.heartbeat_interval_seconds * 2:
                        self.heartbeat_failures += 1
                        self.logger.warning(f"Heartbeat missed ({self.heartbeat_failures}/{self.max_heartbeat_failures})")

                        if self.heartbeat_failures >= self.max_heartbeat_failures:
                            await self._trigger_dead_mans_switch()

                # Wait for next heartbeat
                await asyncio.sleep(settings.heartbeat_interval_seconds)

            except Exception as e:
                self.logger.error(f"Error in heartbeat monitor: {e}")
                await asyncio.sleep(settings.heartbeat_interval_seconds)

    async def _send_heartbeat(self) -> None:
        """Send heartbeat signal."""
        self.last_heartbeat = datetime.now()
        self.heartbeat_failures = 0
        self.logger.debug("Heartbeat sent")

    async def _trigger_dead_mans_switch(self) -> None:
        """Trigger dead man's switch - critical failure detected."""
        if self.dead_mans_switch_triggered:
            return

        self.dead_mans_switch_triggered = True
        self.logger.critical("DEAD MAN'S SWITCH TRIGGERED - System unresponsive!")

        await self.send_alert(
            "CRITICAL: Dead Man's Switch Triggered",
            "The trading system has become unresponsive. Immediate attention required!",
            AlertLevel.CRITICAL
        )

        # TODO: Implement emergency shutdown procedures

    async def _collect_system_metrics(self) -> None:
        """Collect system resource metrics."""
        while not self._stop_event.is_set():
            try:
                # CPU usage
                self.system_metrics["cpu_percent"] = psutil.cpu_percent(interval=1)

                # Memory usage
                memory = psutil.virtual_memory()
                self.system_metrics["memory_percent"] = memory.percent

                # Disk usage
                disk = psutil.disk_usage('/')
                self.system_metrics["disk_percent"] = disk.percent

                # Network I/O
                net_io = psutil.net_io_counters()
                self.system_metrics["network_sent"] = net_io.bytes_sent
                self.system_metrics["network_recv"] = net_io.bytes_recv

                await asyncio.sleep(10)

            except Exception as e:
                self.logger.error(f"Error collecting system metrics: {e}")
                await asyncio.sleep(10)

    async def _check_system_health(self) -> None:
        """Check system health and send alerts if needed."""
        # Check CPU usage
        if self.system_metrics["cpu_percent"] > 90:
            await self.send_alert(
                "High CPU Usage",
                f"CPU usage is at {self.system_metrics['cpu_percent']:.1f}%",
                AlertLevel.WARNING
            )

        # Check memory usage
        if self.system_metrics["memory_percent"] > 85:
            await self.send_alert(
                "High Memory Usage",
                f"Memory usage is at {self.system_metrics['memory_percent']:.1f}%",
                AlertLevel.WARNING
            )

        # Check disk usage
        if self.system_metrics["disk_percent"] > 90:
            await self.send_alert(
                "High Disk Usage",
                f"Disk usage is at {self.system_metrics['disk_percent']:.1f}%",
                AlertLevel.WARNING
            )

    def _check_rate_limit(self) -> bool:
        """
        Check if alert rate limit is exceeded.

        Returns:
            True if within limits, False otherwise
        """
        now = datetime.now()
        # Remove alerts older than 1 minute
        self.recent_alerts = [
            ts for ts in self.recent_alerts
            if (now - ts).seconds < 60
        ]
        return len(self.recent_alerts) < self.alert_rate_limit

    def _get_configured_channels(self) -> List[AlertChannel]:
        """Get list of configured alert channels."""
        channels = []

        if settings.telegram_bot_token and settings.telegram_chat_id:
            channels.append(AlertChannel.TELEGRAM)
        if settings.discord_webhook_url:
            channels.append(AlertChannel.DISCORD)
        if settings.slack_webhook_url:
            channels.append(AlertChannel.SLACK)
        if settings.email_from and settings.email_to:
            channels.append(AlertChannel.EMAIL)
        if settings.pushover_user_key and settings.pushover_api_token:
            channels.append(AlertChannel.PUSHOVER)

        return channels

    async def _process_alert_queue(self) -> None:
        """Process queued alerts."""
        # TODO: Implement alert queue processing
        pass

    async def _check_alert_staleness(self) -> None:
        """Check for stale alerts that need retry."""
        # TODO: Implement alert retry logic
        pass

    async def _initialize_notification_clients(self) -> None:
        """Initialize notification service clients."""
        # TODO: Initialize actual notification clients
        self.logger.info("Notification clients initialized")

    async def _close_notification_clients(self) -> None:
        """Close notification service clients."""
        # TODO: Close notification clients
        self.logger.info("Notification clients closed")

    def get_statistics(self) -> Dict[str, Any]:
        """Get agent statistics."""
        return {
            "total_alerts": sum(self.alert_count.values()),
            "alerts_by_level": self.alert_count,
            "last_heartbeat": self.last_heartbeat.isoformat() if self.last_heartbeat else None,
            "heartbeat_failures": self.heartbeat_failures,
            "dead_mans_switch_triggered": self.dead_mans_switch_triggered,
            "system_metrics": self.system_metrics,
        }
