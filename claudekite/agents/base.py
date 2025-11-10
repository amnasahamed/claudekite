"""
Base Agent class for all specialized agents.
Provides common functionality and interface for agent lifecycle management.
"""

import asyncio
from abc import ABC, abstractmethod
from datetime import datetime
from enum import Enum
from typing import Any, Dict, Optional
from loguru import logger


class AgentStatus(Enum):
    """Agent status enumeration."""
    IDLE = "idle"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    STOPPED = "stopped"
    ERROR = "error"


class BaseAgent(ABC):
    """
    Base class for all agents in the system.
    Provides lifecycle management and common functionality.
    """

    def __init__(self, name: str, config: Optional[Dict[str, Any]] = None):
        """
        Initialize the agent.

        Args:
            name: Agent name
            config: Agent-specific configuration
        """
        self.name = name
        self.config = config or {}
        self.status = AgentStatus.IDLE
        self.started_at: Optional[datetime] = None
        self.stopped_at: Optional[datetime] = None
        self.error_message: Optional[str] = None
        self._task: Optional[asyncio.Task] = None
        self._stop_event = asyncio.Event()
        self.logger = logger.bind(agent=name)

    async def start(self) -> None:
        """Start the agent."""
        if self.status == AgentStatus.RUNNING:
            self.logger.warning(f"Agent {self.name} is already running")
            return

        self.logger.info(f"Starting agent: {self.name}")
        self.status = AgentStatus.STARTING
        self.started_at = datetime.now()
        self.stopped_at = None
        self.error_message = None
        self._stop_event.clear()

        try:
            await self.on_start()
            self.status = AgentStatus.RUNNING
            self._task = asyncio.create_task(self._run_loop())
            self.logger.info(f"Agent {self.name} started successfully")
        except Exception as e:
            self.status = AgentStatus.ERROR
            self.error_message = str(e)
            self.logger.error(f"Failed to start agent {self.name}: {e}")
            raise

    async def stop(self) -> None:
        """Stop the agent."""
        if self.status not in [AgentStatus.RUNNING, AgentStatus.STARTING]:
            self.logger.warning(f"Agent {self.name} is not running")
            return

        self.logger.info(f"Stopping agent: {self.name}")
        self.status = AgentStatus.STOPPING
        self._stop_event.set()

        try:
            if self._task and not self._task.done():
                await asyncio.wait_for(self._task, timeout=30.0)
        except asyncio.TimeoutError:
            self.logger.warning(f"Agent {self.name} stop timeout, cancelling task")
            if self._task:
                self._task.cancel()

        try:
            await self.on_stop()
        except Exception as e:
            self.logger.error(f"Error during agent {self.name} shutdown: {e}")

        self.status = AgentStatus.STOPPED
        self.stopped_at = datetime.now()
        self.logger.info(f"Agent {self.name} stopped")

    async def restart(self) -> None:
        """Restart the agent."""
        self.logger.info(f"Restarting agent: {self.name}")
        await self.stop()
        await asyncio.sleep(1)
        await self.start()

    async def _run_loop(self) -> None:
        """Internal run loop for the agent."""
        try:
            while not self._stop_event.is_set():
                try:
                    await self.run()
                except Exception as e:
                    self.logger.error(f"Error in agent {self.name} run loop: {e}")
                    await self.on_error(e)

                    # Check if we should stop on error
                    if self.config.get("stop_on_error", False):
                        self.status = AgentStatus.ERROR
                        self.error_message = str(e)
                        break

                # Small sleep to prevent tight loop
                await asyncio.sleep(0.1)
        except asyncio.CancelledError:
            self.logger.info(f"Agent {self.name} task cancelled")
        except Exception as e:
            self.logger.error(f"Fatal error in agent {self.name}: {e}")
            self.status = AgentStatus.ERROR
            self.error_message = str(e)

    def get_status(self) -> Dict[str, Any]:
        """
        Get agent status information.

        Returns:
            Status dictionary
        """
        uptime = None
        if self.started_at:
            end_time = self.stopped_at or datetime.now()
            uptime = (end_time - self.started_at).total_seconds()

        return {
            "name": self.name,
            "status": self.status.value,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "stopped_at": self.stopped_at.isoformat() if self.stopped_at else None,
            "uptime_seconds": uptime,
            "error_message": self.error_message,
        }

    @abstractmethod
    async def on_start(self) -> None:
        """
        Called when the agent starts.
        Override in subclasses for initialization logic.
        """
        pass

    @abstractmethod
    async def on_stop(self) -> None:
        """
        Called when the agent stops.
        Override in subclasses for cleanup logic.
        """
        pass

    @abstractmethod
    async def run(self) -> None:
        """
        Main agent logic.
        Override in subclasses with agent-specific implementation.
        """
        pass

    async def on_error(self, error: Exception) -> None:
        """
        Called when an error occurs in the run loop.
        Override in subclasses for custom error handling.

        Args:
            error: The exception that occurred
        """
        self.logger.error(f"Error in agent {self.name}: {error}")

    def is_running(self) -> bool:
        """Check if agent is running."""
        return self.status == AgentStatus.RUNNING

    def is_healthy(self) -> bool:
        """
        Check if agent is healthy.
        Override in subclasses for custom health checks.
        """
        return self.status == AgentStatus.RUNNING and self.error_message is None
