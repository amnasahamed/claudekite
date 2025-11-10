#!/usr/bin/env python3
"""
Interactive setup wizard for ClaudeKite.
Helps users configure the system for first-time use.
"""

import sys
from pathlib import Path
from typing import Optional

try:
    from rich.console import Console
    from rich.prompt import Prompt, Confirm
    from rich.panel import Panel
except ImportError:
    print("Please install rich: pip install rich")
    sys.exit(1)

console = Console()


def main():
    """Run the setup wizard."""
    console.print(Panel.fit(
        "[bold cyan]ClaudeKite Setup Wizard[/bold cyan]\n"
        "This wizard will help you configure ClaudeKite for first-time use.",
        border_style="cyan"
    ))
    console.print()

    # Check if .env already exists
    env_file = Path(".env")
    if env_file.exists():
        if not Confirm.ask("⚠️  .env file already exists. Overwrite?", default=False):
            console.print("[yellow]Setup cancelled[/yellow]")
            return

    # Zerodha API Credentials
    console.print("[bold]1. Zerodha API Credentials[/bold]")
    console.print("Get your API credentials from: https://kite.trade/docs/connect/v3/")
    console.print()

    api_key = Prompt.ask("API Key", password=False)
    api_secret = Prompt.ask("API Secret", password=True)

    console.print()

    # Application Settings
    console.print("[bold]2. Application Settings[/bold]")
    console.print()

    env = Prompt.ask(
        "Environment",
        choices=["production", "development"],
        default="production"
    )

    dry_run = Confirm.ask("Enable Dry Run Mode (recommended for testing)?", default=True)

    console.print()

    # Database
    console.print("[bold]3. Database Configuration[/bold]")
    console.print()

    db_type = Prompt.ask(
        "Database type",
        choices=["sqlite", "postgresql"],
        default="sqlite"
    )

    if db_type == "sqlite":
        db_url = "sqlite+aiosqlite:///./data/db/claudekite.db"
    else:
        db_host = Prompt.ask("PostgreSQL host", default="localhost")
        db_port = Prompt.ask("PostgreSQL port", default="5432")
        db_name = Prompt.ask("Database name", default="claudekite")
        db_user = Prompt.ask("Database user", default="postgres")
        db_pass = Prompt.ask("Database password", password=True)
        db_url = f"postgresql+asyncpg://{db_user}:{db_pass}@{db_host}:{db_port}/{db_name}"

    console.print()

    # Notifications (Optional)
    console.print("[bold]4. Notifications (Optional)[/bold]")
    console.print("Configure notification channels. Skip any you don't want to use.")
    console.print()

    telegram_token = ""
    telegram_chat = ""
    if Confirm.ask("Configure Telegram notifications?", default=False):
        telegram_token = Prompt.ask("Telegram Bot Token")
        telegram_chat = Prompt.ask("Telegram Chat ID")

    discord_webhook = ""
    if Confirm.ask("Configure Discord notifications?", default=False):
        discord_webhook = Prompt.ask("Discord Webhook URL")

    slack_webhook = ""
    if Confirm.ask("Configure Slack notifications?", default=False):
        slack_webhook = Prompt.ask("Slack Webhook URL")

    email_from = ""
    email_to = ""
    smtp_user = ""
    smtp_pass = ""
    if Confirm.ask("Configure Email notifications?", default=False):
        email_from = Prompt.ask("From Email Address")
        email_to = Prompt.ask("To Email Address")
        smtp_user = Prompt.ask("SMTP Username")
        smtp_pass = Prompt.ask("SMTP Password", password=True)

    console.print()

    # Risk Management
    console.print("[bold]5. Risk Management[/bold]")
    console.print()

    max_position_size = Prompt.ask(
        "Maximum position size (% of portfolio)",
        default="10.0"
    )
    max_daily_loss = Prompt.ask(
        "Maximum daily loss (% of portfolio)",
        default="5.0"
    )
    max_order_value = Prompt.ask(
        "Maximum order value (INR)",
        default="1000000"
    )

    console.print()

    # Generate .env file
    env_content = f"""# Zerodha Kite API Credentials
ZERODHA_API_KEY={api_key}
ZERODHA_API_SECRET={api_secret}
ZERODHA_ACCESS_TOKEN=

# Application Settings
APP_ENV={env}
APP_DEBUG=false
LOG_LEVEL=INFO

# Database Configuration
DATABASE_URL={db_url}

# Redis Configuration
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0
REDIS_PASSWORD=

# API Server
API_HOST=0.0.0.0
API_PORT=8000
API_WORKERS=4
API_SECRET_KEY={"".join([str(ord(c)) for c in api_key])}_change_this

# WebSocket
WS_HOST=0.0.0.0
WS_PORT=8001

# Telegram Notifications
TELEGRAM_BOT_TOKEN={telegram_token}
TELEGRAM_CHAT_ID={telegram_chat}

# Discord Notifications
DISCORD_WEBHOOK_URL={discord_webhook}

# Slack Notifications
SLACK_WEBHOOK_URL={slack_webhook}
SLACK_BOT_TOKEN=

# Email Notifications
EMAIL_FROM={email_from}
EMAIL_TO={email_to}
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER={smtp_user}
SMTP_PASSWORD={smtp_pass}

# Pushover Notifications
PUSHOVER_USER_KEY=
PUSHOVER_API_TOKEN=

# Risk Management
MAX_POSITION_SIZE_PERCENT={max_position_size}
MAX_DAILY_LOSS_PERCENT={max_daily_loss}
MAX_ORDER_VALUE={max_order_value}
ENABLE_CIRCUIT_BREAKER=true

# Trading Settings
DRY_RUN_MODE={str(dry_run).lower()}
ENABLE_PRE_TRADE_CHECKS=true
ENABLE_POST_TRADE_RECONCILIATION=true
ORDER_TIMEOUT_SECONDS=30

# Performance Settings
CONNECTION_POOL_SIZE=10
REQUEST_TIMEOUT_SECONDS=10
MAX_RETRIES=3
CACHE_TTL_SECONDS=300

# Monitoring
ENABLE_HEARTBEAT=true
HEARTBEAT_INTERVAL_SECONDS=60
ENABLE_METRICS=true
METRICS_PORT=9090

# Backup Settings
ENABLE_AUTO_BACKUP=true
BACKUP_INTERVAL_HOURS=24
BACKUP_RETENTION_DAYS=30
ICLOUD_PATH=~/Library/Mobile Documents/com~apple~CloudDocs/ClaudeKite
"""

    # Write .env file
    env_file.write_text(env_content)

    console.print()
    console.print(Panel.fit(
        "[bold green]✓ Configuration saved to .env[/bold green]\n\n"
        "Next steps:\n"
        "1. Get your access token from Zerodha and add it to ZERODHA_ACCESS_TOKEN in .env\n"
        "2. Review and adjust settings in .env as needed\n"
        "3. Start the system: claudekite start\n\n"
        "For more help, see: https://github.com/yourusername/claudekite",
        border_style="green"
    ))


if __name__ == "__main__":
    main()
