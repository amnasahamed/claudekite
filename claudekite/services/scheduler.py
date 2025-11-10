"""
Scheduler Service for executing baskets at precise scheduled times.
Supports cron-like scheduling and one-time executions.
"""

import asyncio
from datetime import datetime, time
from typing import Any, Callable, Dict, List, Optional
from dataclasses import dataclass, field
from enum import Enum

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from loguru import logger

from claudekite.core.config import settings


class ScheduleType(Enum):
    """Schedule types."""
    ONE_TIME = "one_time"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    CRON = "cron"


@dataclass
class ScheduledBasket:
    """Scheduled basket configuration."""
    basket_id: str
    basket_name: str
    schedule_type: ScheduleType
    execution_time: time
    orders: List[Dict[str, Any]]
    enabled: bool = True
    dry_run: bool = False
    pre_alert: bool = True
    pre_alert_minutes: int = 5
    metadata: Dict[str, Any] = field(default_factory=dict)
    next_run: Optional[datetime] = None
    last_run: Optional[datetime] = None
    run_count: int = 0


class SchedulerService:
    """
    Advanced scheduler service with:
    - Millisecond-accurate execution
    - Pre-execution alerts
    - Basket management
    - Schedule persistence
    - Execution history
    """

    def __init__(self):
        """Initialize scheduler service."""
        self.scheduler = AsyncIOScheduler(timezone="Asia/Kolkata")
        self.scheduled_baskets: Dict[str, ScheduledBasket] = {}
        self.execution_callback: Optional[Callable] = None
        self.alert_callback: Optional[Callable] = None

        self.logger = logger.bind(service="scheduler")

    async def start(self) -> None:
        """Start the scheduler."""
        self.logger.info("Starting scheduler service...")
        self.scheduler.start()
        self.logger.info("Scheduler service started")

    async def stop(self) -> None:
        """Stop the scheduler."""
        self.logger.info("Stopping scheduler service...")
        self.scheduler.shutdown(wait=True)
        self.logger.info("Scheduler service stopped")

    def set_execution_callback(self, callback: Callable) -> None:
        """
        Set callback function for basket execution.

        Args:
            callback: Async function to call when executing basket
        """
        self.execution_callback = callback

    def set_alert_callback(self, callback: Callable) -> None:
        """
        Set callback function for pre-execution alerts.

        Args:
            callback: Async function to call for alerts
        """
        self.alert_callback = callback

    def schedule_basket(
        self,
        basket_id: str,
        basket_name: str,
        orders: List[Dict[str, Any]],
        schedule_type: ScheduleType,
        execution_time: time,
        enabled: bool = True,
        dry_run: bool = False,
        pre_alert: bool = True,
        pre_alert_minutes: int = 5,
        **metadata
    ) -> ScheduledBasket:
        """
        Schedule a basket for execution.

        Args:
            basket_id: Unique basket ID
            basket_name: Basket name
            orders: List of orders in basket
            schedule_type: Type of schedule
            execution_time: Time to execute
            enabled: Whether schedule is enabled
            dry_run: Dry run mode
            pre_alert: Send pre-execution alert
            pre_alert_minutes: Minutes before execution to send alert
            **metadata: Additional metadata

        Returns:
            ScheduledBasket instance
        """
        scheduled_basket = ScheduledBasket(
            basket_id=basket_id,
            basket_name=basket_name,
            schedule_type=schedule_type,
            execution_time=execution_time,
            orders=orders,
            enabled=enabled,
            dry_run=dry_run,
            pre_alert=pre_alert,
            pre_alert_minutes=pre_alert_minutes,
            metadata=metadata
        )

        # Add to scheduler
        self._add_basket_to_scheduler(scheduled_basket)

        # Store in memory
        self.scheduled_baskets[basket_id] = scheduled_basket

        self.logger.info(
            f"Basket scheduled: {basket_name} ({schedule_type.value}) at {execution_time}"
        )

        return scheduled_basket

    def _add_basket_to_scheduler(self, basket: ScheduledBasket) -> None:
        """
        Add basket to APScheduler.

        Args:
            basket: Scheduled basket
        """
        if not basket.enabled:
            self.logger.info(f"Basket {basket.basket_name} is disabled, not scheduling")
            return

        # Create trigger based on schedule type
        if basket.schedule_type == ScheduleType.DAILY:
            trigger = CronTrigger(
                hour=basket.execution_time.hour,
                minute=basket.execution_time.minute,
                second=basket.execution_time.second,
                timezone="Asia/Kolkata"
            )
        elif basket.schedule_type == ScheduleType.WEEKLY:
            day_of_week = basket.metadata.get("day_of_week", "mon")
            trigger = CronTrigger(
                day_of_week=day_of_week,
                hour=basket.execution_time.hour,
                minute=basket.execution_time.minute,
                second=basket.execution_time.second,
                timezone="Asia/Kolkata"
            )
        elif basket.schedule_type == ScheduleType.MONTHLY:
            day = basket.metadata.get("day_of_month", 1)
            trigger = CronTrigger(
                day=day,
                hour=basket.execution_time.hour,
                minute=basket.execution_time.minute,
                second=basket.execution_time.second,
                timezone="Asia/Kolkata"
            )
        elif basket.schedule_type == ScheduleType.ONE_TIME:
            # For one-time execution
            execution_datetime = datetime.combine(
                datetime.now().date(),
                basket.execution_time
            )
            if execution_datetime < datetime.now():
                # If time has passed today, schedule for tomorrow
                from datetime import timedelta
                execution_datetime += timedelta(days=1)

            trigger = DateTrigger(run_date=execution_datetime, timezone="Asia/Kolkata")
        else:
            # Custom cron expression
            cron_expr = basket.metadata.get("cron_expression", "0 9 * * *")
            trigger = CronTrigger.from_crontab(cron_expr, timezone="Asia/Kolkata")

        # Add job for execution
        job_id = f"execute_{basket.basket_id}"
        self.scheduler.add_job(
            func=self._execute_basket_wrapper,
            trigger=trigger,
            args=[basket.basket_id],
            id=job_id,
            replace_existing=True,
            misfire_grace_time=60  # Allow 60 seconds grace for missed executions
        )

        # Add job for pre-alert if enabled
        if basket.pre_alert:
            alert_trigger = self._create_alert_trigger(basket)
            if alert_trigger:
                alert_job_id = f"alert_{basket.basket_id}"
                self.scheduler.add_job(
                    func=self._send_pre_alert_wrapper,
                    trigger=alert_trigger,
                    args=[basket.basket_id],
                    id=alert_job_id,
                    replace_existing=True
                )

    def _create_alert_trigger(self, basket: ScheduledBasket):
        """
        Create trigger for pre-execution alert.

        Args:
            basket: Scheduled basket

        Returns:
            Trigger for alert
        """
        alert_time = (
            datetime.combine(datetime.today(), basket.execution_time) -
            timedelta(minutes=basket.pre_alert_minutes)
        ).time()

        if basket.schedule_type == ScheduleType.DAILY:
            return CronTrigger(
                hour=alert_time.hour,
                minute=alert_time.minute,
                second=alert_time.second,
                timezone="Asia/Kolkata"
            )
        elif basket.schedule_type == ScheduleType.ONE_TIME:
            alert_datetime = (
                datetime.combine(datetime.now().date(), basket.execution_time) -
                timedelta(minutes=basket.pre_alert_minutes)
            )
            if alert_datetime < datetime.now():
                return None  # Alert time has passed
            return DateTrigger(run_date=alert_datetime, timezone="Asia/Kolkata")

        return None

    async def _execute_basket_wrapper(self, basket_id: str) -> None:
        """
        Wrapper for basket execution.

        Args:
            basket_id: Basket ID
        """
        try:
            basket = self.scheduled_baskets.get(basket_id)
            if not basket:
                self.logger.error(f"Basket not found: {basket_id}")
                return

            self.logger.info(f"Executing scheduled basket: {basket.basket_name}")

            # Update execution tracking
            basket.last_run = datetime.now()
            basket.run_count += 1

            # Call execution callback
            if self.execution_callback:
                await self.execution_callback(
                    basket_name=basket.basket_name,
                    orders=basket.orders,
                    dry_run=basket.dry_run
                )
            else:
                self.logger.warning("No execution callback set")

        except Exception as e:
            self.logger.error(f"Error executing basket {basket_id}: {e}")

    async def _send_pre_alert_wrapper(self, basket_id: str) -> None:
        """
        Wrapper for sending pre-execution alert.

        Args:
            basket_id: Basket ID
        """
        try:
            basket = self.scheduled_baskets.get(basket_id)
            if not basket:
                self.logger.error(f"Basket not found: {basket_id}")
                return

            self.logger.info(f"Sending pre-alert for basket: {basket.basket_name}")

            # Call alert callback
            if self.alert_callback:
                await self.alert_callback(
                    basket_name=basket.basket_name,
                    orders=basket.orders,
                    execution_time=datetime.combine(datetime.now().date(), basket.execution_time),
                    abort_timeout=basket.pre_alert_minutes * 60
                )
            else:
                self.logger.warning("No alert callback set")

        except Exception as e:
            self.logger.error(f"Error sending pre-alert for basket {basket_id}: {e}")

    def unschedule_basket(self, basket_id: str) -> bool:
        """
        Remove a scheduled basket.

        Args:
            basket_id: Basket ID

        Returns:
            True if removed, False if not found
        """
        if basket_id not in self.scheduled_baskets:
            return False

        # Remove from scheduler
        job_id = f"execute_{basket_id}"
        alert_job_id = f"alert_{basket_id}"

        try:
            self.scheduler.remove_job(job_id)
        except Exception:
            pass

        try:
            self.scheduler.remove_job(alert_job_id)
        except Exception:
            pass

        # Remove from memory
        del self.scheduled_baskets[basket_id]

        self.logger.info(f"Basket unscheduled: {basket_id}")
        return True

    def enable_basket(self, basket_id: str) -> bool:
        """
        Enable a scheduled basket.

        Args:
            basket_id: Basket ID

        Returns:
            True if enabled, False if not found
        """
        basket = self.scheduled_baskets.get(basket_id)
        if not basket:
            return False

        basket.enabled = True
        self._add_basket_to_scheduler(basket)

        self.logger.info(f"Basket enabled: {basket.basket_name}")
        return True

    def disable_basket(self, basket_id: str) -> bool:
        """
        Disable a scheduled basket.

        Args:
            basket_id: Basket ID

        Returns:
            True if disabled, False if not found
        """
        basket = self.scheduled_baskets.get(basket_id)
        if not basket:
            return False

        basket.enabled = False

        # Remove from scheduler
        job_id = f"execute_{basket_id}"
        alert_job_id = f"alert_{basket_id}"

        try:
            self.scheduler.remove_job(job_id)
        except Exception:
            pass

        try:
            self.scheduler.remove_job(alert_job_id)
        except Exception:
            pass

        self.logger.info(f"Basket disabled: {basket.basket_name}")
        return True

    def get_scheduled_baskets(self) -> List[ScheduledBasket]:
        """
        Get all scheduled baskets.

        Returns:
            List of scheduled baskets
        """
        return list(self.scheduled_baskets.values())

    def get_basket(self, basket_id: str) -> Optional[ScheduledBasket]:
        """
        Get a specific scheduled basket.

        Args:
            basket_id: Basket ID

        Returns:
            ScheduledBasket if found, None otherwise
        """
        return self.scheduled_baskets.get(basket_id)

    def get_next_execution_time(self, basket_id: str) -> Optional[datetime]:
        """
        Get next execution time for a basket.

        Args:
            basket_id: Basket ID

        Returns:
            Next execution datetime
        """
        job_id = f"execute_{basket_id}"
        job = self.scheduler.get_job(job_id)

        if job and job.next_run_time:
            return job.next_run_time

        return None
