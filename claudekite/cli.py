"""
Command-line interface for ClaudeKite trading system.
Provides commands for system management and basket execution.
"""

import asyncio
import sys
from typing import Optional
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import print as rprint

from claudekite import __version__
from claudekite.core.config import settings
from claudekite.services.agent_orchestrator import AgentOrchestrator

app = typer.Typer(
    name="claudekite",
    help="ClaudeKite - Production-ready automated trading system for Zerodha",
    add_completion=False,
)

console = Console()


@app.command()
def version():
    """Show version information."""
    rprint(f"[bold cyan]ClaudeKite[/bold cyan] version [bold green]{__version__}[/bold green]")


@app.command()
def start(
    background: bool = typer.Option(False, "--background", "-b", help="Run in background"),
    dry_run: bool = typer.Option(False, "--dry-run", "-d", help="Enable dry run mode"),
):
    """Start the trading system."""
    console.print("[bold green]Starting ClaudeKite Trading System...[/bold green]")

    if dry_run:
        console.print("[yellow]⚠️  DRY RUN MODE ENABLED - No actual orders will be placed[/yellow]")
        settings.dry_run_mode = True

    try:
        orchestrator = AgentOrchestrator()

        async def run():
            await orchestrator.start()

            console.print("[bold green]✓ System started successfully![/bold green]")
            console.print("\n[cyan]Press Ctrl+C to stop[/cyan]\n")

            # Keep running
            try:
                while True:
                    await asyncio.sleep(1)
            except KeyboardInterrupt:
                console.print("\n[yellow]Stopping system...[/yellow]")
                await orchestrator.stop()
                console.print("[green]✓ System stopped[/green]")

        asyncio.run(run())

    except Exception as e:
        console.print(f"[bold red]✗ Failed to start system: {e}[/bold red]")
        sys.exit(1)


@app.command()
def status():
    """Show system status."""
    console.print("[bold]Fetching system status...[/bold]")

    # TODO: Connect to running instance via API
    console.print("[yellow]Not implemented - please use the API or web dashboard[/yellow]")


@app.command()
def execute(
    basket_file: Path = typer.Argument(..., help="Path to basket JSON file"),
    dry_run: bool = typer.Option(False, "--dry-run", "-d", help="Dry run mode"),
):
    """Execute a basket from a JSON file."""
    if not basket_file.exists():
        console.print(f"[bold red]✗ Basket file not found: {basket_file}[/bold red]")
        sys.exit(1)

    console.print(f"[bold]Executing basket: {basket_file}[/bold]")

    if dry_run:
        console.print("[yellow]⚠️  DRY RUN MODE[/yellow]")

    # TODO: Implement basket execution
    console.print("[yellow]Not implemented yet[/yellow]")


@app.command()
def schedule(
    basket_file: Path = typer.Argument(..., help="Path to basket JSON file"),
    time: str = typer.Option("09:15:00", "--time", "-t", help="Execution time (HH:MM:SS)"),
    type: str = typer.Option("daily", "--type", help="Schedule type (daily, weekly, monthly)"),
):
    """Schedule a basket for automatic execution."""
    if not basket_file.exists():
        console.print(f"[bold red]✗ Basket file not found: {basket_file}[/bold red]")
        sys.exit(1)

    console.print(f"[bold]Scheduling basket: {basket_file}[/bold]")
    console.print(f"Schedule: {type} at {time}")

    # TODO: Implement basket scheduling
    console.print("[yellow]Not implemented yet[/yellow]")


@app.command()
def list():
    """List all scheduled baskets."""
    console.print("[bold]Scheduled Baskets[/bold]\n")

    # TODO: Fetch from API
    console.print("[yellow]Not implemented - please use the API or web dashboard[/yellow]")


@app.command()
def config(
    show: bool = typer.Option(False, "--show", help="Show current configuration"),
    setup: bool = typer.Option(False, "--setup", help="Run setup wizard"),
):
    """Manage configuration."""
    if show:
        table = Table(title="ClaudeKite Configuration")
        table.add_column("Setting", style="cyan")
        table.add_column("Value", style="green")

        table.add_row("Environment", settings.app_env)
        table.add_row("Debug Mode", str(settings.app_debug))
        table.add_row("Dry Run Mode", str(settings.dry_run_mode))
        table.add_row("Database URL", settings.database_url)
        table.add_row("API Host", f"{settings.api_host}:{settings.api_port}")

        console.print(table)

    elif setup:
        console.print("[bold cyan]ClaudeKite Setup Wizard[/bold cyan]\n")
        run_setup_wizard()

    else:
        console.print("[yellow]Use --show or --setup[/yellow]")


def run_setup_wizard():
    """Run interactive setup wizard."""
    console.print("This wizard will help you configure ClaudeKite.\n")

    # API credentials
    console.print("[bold]Zerodha API Credentials[/bold]")
    api_key = typer.prompt("API Key")
    api_secret = typer.prompt("API Secret", hide_input=True)

    # Notifications
    console.print("\n[bold]Notifications (optional)[/bold]")
    telegram_token = typer.prompt("Telegram Bot Token (leave blank to skip)", default="")
    telegram_chat = typer.prompt("Telegram Chat ID (leave blank to skip)", default="")

    # Create .env file
    env_content = f"""# Zerodha Kite API Credentials
ZERODHA_API_KEY={api_key}
ZERODHA_API_SECRET={api_secret}

# Telegram Notifications
TELEGRAM_BOT_TOKEN={telegram_token}
TELEGRAM_CHAT_ID={telegram_chat}

# Application Settings
APP_ENV=production
APP_DEBUG=false
LOG_LEVEL=INFO
DRY_RUN_MODE=false
"""

    env_file = Path(".env")
    env_file.write_text(env_content)

    console.print(f"\n[bold green]✓ Configuration saved to {env_file}[/bold green]")
    console.print("\n[cyan]You can now start the system with: claudekite start[/cyan]")


@app.command()
def doctor():
    """Run system diagnostics."""
    console.print("[bold cyan]ClaudeKite System Diagnostics[/bold cyan]\n")

    checks = []

    # Check Python version
    import sys
    py_version = sys.version_info
    checks.append(("Python Version", f"{py_version.major}.{py_version.minor}.{py_version.micro}", py_version >= (3, 11)))

    # Check .env file
    env_exists = Path(".env").exists()
    checks.append((".env File", "Found" if env_exists else "Missing", env_exists))

    # Check dependencies
    try:
        import fastapi
        checks.append(("FastAPI", fastapi.__version__, True))
    except ImportError:
        checks.append(("FastAPI", "Not installed", False))

    try:
        import kiteconnect
        checks.append(("Kiteconnect", kiteconnect.__version__, True))
    except ImportError:
        checks.append(("Kiteconnect", "Not installed", False))

    # Display results
    table = Table(title="System Check")
    table.add_column("Component", style="cyan")
    table.add_column("Status", style="white")
    table.add_column("Result")

    for name, status, passed in checks:
        result = "[green]✓ PASS[/green]" if passed else "[red]✗ FAIL[/red]"
        table.add_row(name, status, result)

    console.print(table)

    if all(check[2] for check in checks):
        console.print("\n[bold green]✓ All checks passed![/bold green]")
    else:
        console.print("\n[bold red]✗ Some checks failed. Please fix the issues above.[/bold red]")


@app.command()
def logs(
    follow: bool = typer.Option(False, "--follow", "-f", help="Follow log output"),
    lines: int = typer.Option(50, "--lines", "-n", help="Number of lines to show"),
):
    """Show system logs."""
    log_file = settings.logs_dir / "claudekite.log"

    if not log_file.exists():
        console.print("[yellow]No log file found[/yellow]")
        return

    if follow:
        console.print("[cyan]Following logs (Ctrl+C to stop)...[/cyan]\n")
        # TODO: Implement tail -f functionality
        console.print("[yellow]Not fully implemented yet[/yellow]")
    else:
        # Show last N lines
        with open(log_file) as f:
            all_lines = f.readlines()
            for line in all_lines[-lines:]:
                console.print(line.rstrip())


def main():
    """Main entry point."""
    app()


if __name__ == "__main__":
    main()
