"""
Configuration management with Pydantic Settings.
Loads configuration from environment variables and .env files.
"""

from typing import Optional
from pathlib import Path
from pydantic import Field, validator
from pydantic_settings import BaseSettings, SettingsConfigDict
import os


class Settings(BaseSettings):
    """Application settings with validation."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="allow"
    )

    # Application
    app_env: str = Field(default="production", description="Application environment")
    app_debug: bool = Field(default=False, description="Debug mode")
    log_level: str = Field(default="INFO", description="Logging level")

    # Zerodha API
    zerodha_api_key: str = Field(description="Zerodha API Key")
    zerodha_api_secret: str = Field(description="Zerodha API Secret")
    zerodha_access_token: Optional[str] = Field(default=None, description="Access token")

    # Database
    database_url: str = Field(
        default="sqlite+aiosqlite:///./claudekite.db",
        description="Database connection URL"
    )

    # Redis
    redis_host: str = Field(default="localhost", description="Redis host")
    redis_port: int = Field(default=6379, description="Redis port")
    redis_db: int = Field(default=0, description="Redis database number")
    redis_password: Optional[str] = Field(default=None, description="Redis password")

    # API Server
    api_host: str = Field(default="0.0.0.0", description="API host")
    api_port: int = Field(default=8000, description="API port")
    api_workers: int = Field(default=4, description="Number of API workers")
    api_secret_key: str = Field(
        default="change_this_to_a_random_secret_key",
        description="API secret key"
    )

    # WebSocket
    ws_host: str = Field(default="0.0.0.0", description="WebSocket host")
    ws_port: int = Field(default=8001, description="WebSocket port")

    # Notifications - Telegram
    telegram_bot_token: Optional[str] = Field(default=None, description="Telegram bot token")
    telegram_chat_id: Optional[str] = Field(default=None, description="Telegram chat ID")

    # Notifications - Discord
    discord_webhook_url: Optional[str] = Field(default=None, description="Discord webhook URL")

    # Notifications - Slack
    slack_webhook_url: Optional[str] = Field(default=None, description="Slack webhook URL")
    slack_bot_token: Optional[str] = Field(default=None, description="Slack bot token")

    # Notifications - Email
    email_from: Optional[str] = Field(default=None, description="Email from address")
    email_to: Optional[str] = Field(default=None, description="Email to address")
    smtp_host: str = Field(default="smtp.gmail.com", description="SMTP host")
    smtp_port: int = Field(default=587, description="SMTP port")
    smtp_user: Optional[str] = Field(default=None, description="SMTP user")
    smtp_password: Optional[str] = Field(default=None, description="SMTP password")

    # Notifications - Pushover
    pushover_user_key: Optional[str] = Field(default=None, description="Pushover user key")
    pushover_api_token: Optional[str] = Field(default=None, description="Pushover API token")

    # Risk Management
    max_position_size_percent: float = Field(
        default=10.0,
        description="Maximum position size as % of portfolio"
    )
    max_daily_loss_percent: float = Field(
        default=5.0,
        description="Maximum daily loss as % of portfolio"
    )
    max_order_value: float = Field(default=1000000, description="Maximum order value in INR")
    enable_circuit_breaker: bool = Field(
        default=True,
        description="Enable circuit breaker pattern"
    )

    # Trading Settings
    dry_run_mode: bool = Field(default=False, description="Dry run mode (no actual orders)")
    enable_pre_trade_checks: bool = Field(
        default=True,
        description="Enable pre-trade validation"
    )
    enable_post_trade_reconciliation: bool = Field(
        default=True,
        description="Enable post-trade reconciliation"
    )
    order_timeout_seconds: int = Field(default=30, description="Order timeout in seconds")

    # Performance Settings
    connection_pool_size: int = Field(default=10, description="HTTP connection pool size")
    request_timeout_seconds: int = Field(default=10, description="Request timeout in seconds")
    max_retries: int = Field(default=3, description="Maximum retry attempts")
    cache_ttl_seconds: int = Field(default=300, description="Cache TTL in seconds")

    # Monitoring
    enable_heartbeat: bool = Field(default=True, description="Enable heartbeat monitoring")
    heartbeat_interval_seconds: int = Field(
        default=60,
        description="Heartbeat interval in seconds"
    )
    enable_metrics: bool = Field(default=True, description="Enable Prometheus metrics")
    metrics_port: int = Field(default=9090, description="Metrics server port")

    # Backup Settings
    enable_auto_backup: bool = Field(default=True, description="Enable automatic backups")
    backup_interval_hours: int = Field(default=24, description="Backup interval in hours")
    backup_retention_days: int = Field(default=30, description="Backup retention in days")
    icloud_path: Optional[str] = Field(
        default="~/Library/Mobile Documents/com~apple~CloudDocs/ClaudeKite",
        description="iCloud backup path"
    )

    @validator("log_level")
    def validate_log_level(cls, v: str) -> str:
        """Validate log level."""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if v.upper() not in valid_levels:
            raise ValueError(f"Invalid log level. Must be one of {valid_levels}")
        return v.upper()

    @validator("max_position_size_percent", "max_daily_loss_percent")
    def validate_percentage(cls, v: float) -> float:
        """Validate percentage values."""
        if not 0 < v <= 100:
            raise ValueError("Percentage must be between 0 and 100")
        return v

    @property
    def base_dir(self) -> Path:
        """Get base directory."""
        return Path(__file__).parent.parent.parent

    @property
    def data_dir(self) -> Path:
        """Get data directory."""
        data_dir = self.base_dir / "data"
        data_dir.mkdir(exist_ok=True)
        return data_dir

    @property
    def logs_dir(self) -> Path:
        """Get logs directory."""
        logs_dir = self.data_dir / "logs"
        logs_dir.mkdir(exist_ok=True)
        return logs_dir

    @property
    def db_dir(self) -> Path:
        """Get database directory."""
        db_dir = self.data_dir / "db"
        db_dir.mkdir(exist_ok=True)
        return db_dir

    @property
    def backup_dir(self) -> Path:
        """Get backup directory."""
        backup_dir = self.data_dir / "backups"
        backup_dir.mkdir(exist_ok=True)
        return backup_dir

    @property
    def config_dir(self) -> Path:
        """Get config directory."""
        return self.base_dir / "config"

    @property
    def redis_url(self) -> str:
        """Get Redis URL."""
        if self.redis_password:
            return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}/{self.redis_db}"
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"


# Global settings instance
settings = Settings()
