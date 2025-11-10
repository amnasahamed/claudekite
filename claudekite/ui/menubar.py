"""
macOS Menu Bar Application using rumps.
Provides quick access to system status and controls.
"""

import asyncio
import threading
from typing import Optional

try:
    import rumps
    RUMPS_AVAILABLE = True
except ImportError:
    RUMPS_AVAILABLE = False
    print("Warning: rumps not available. Menu bar app will not work.")

from claudekite import __version__
from claudekite.services.agent_orchestrator import AgentOrchestrator


class ClaudeKiteMenuBarApp(rumps.App if RUMPS_AVAILABLE else object):
    """macOS menu bar application for ClaudeKite."""

    def __init__(self):
        """Initialize menu bar app."""
        if not RUMPS_AVAILABLE:
            raise ImportError("rumps is required for menu bar app (macOS only)")

        super().__init__(
            "ClaudeKite",
            icon="📈",  # Trading chart emoji as icon
            quit_button="Quit",
        )

        self.orchestrator: Optional[AgentOrchestrator] = None
        self.running = False

        # Create menu items
        self.menu = [
            rumps.MenuItem("Status: Stopped", callback=None),
            rumps.separator,
            rumps.MenuItem("Start System", callback=self.start_system),
            rumps.MenuItem("Stop System", callback=self.stop_system),
            rumps.separator,
            rumps.MenuItem("View Dashboard", callback=self.open_dashboard),
            rumps.MenuItem("Scheduled Baskets", callback=self.show_baskets),
            rumps.separator,
            rumps.MenuItem("Dry Run Mode", callback=self.toggle_dry_run),
            rumps.separator,
            rumps.MenuItem(f"Version {__version__}", callback=None),
        ]

        # Start background thread for async operations
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self._run_event_loop, daemon=True)
        self.thread.start()

    def _run_event_loop(self):
        """Run event loop in background thread."""
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    def _run_async(self, coro):
        """Run async coroutine in background event loop."""
        future = asyncio.run_coroutine_threadsafe(coro, self.loop)
        return future.result()

    @rumps.clicked("Start System")
    def start_system(self, _):
        """Start the trading system."""
        if self.running:
            rumps.alert("Already Running", "The system is already running.")
            return

        try:
            rumps.notification(
                "ClaudeKite",
                "Starting System",
                "Initializing all agents..."
            )

            # Initialize and start orchestrator
            if not self.orchestrator:
                self.orchestrator = AgentOrchestrator()

            self._run_async(self.orchestrator.start())

            self.running = True
            self.menu["Status: Stopped"].title = "Status: Running ✓"
            self.icon = "📊"  # Change icon to indicate running

            rumps.notification(
                "ClaudeKite",
                "System Started",
                "All agents are running successfully!"
            )

        except Exception as e:
            rumps.alert("Error", f"Failed to start system: {e}")

    @rumps.clicked("Stop System")
    def stop_system(self, _):
        """Stop the trading system."""
        if not self.running:
            rumps.alert("Not Running", "The system is not running.")
            return

        try:
            rumps.notification(
                "ClaudeKite",
                "Stopping System",
                "Shutting down agents..."
            )

            if self.orchestrator:
                self._run_async(self.orchestrator.stop())

            self.running = False
            self.menu["Status: Running ✓"].title = "Status: Stopped"
            self.icon = "📈"  # Change icon back

            rumps.notification(
                "ClaudeKite",
                "System Stopped",
                "All agents stopped successfully."
            )

        except Exception as e:
            rumps.alert("Error", f"Failed to stop system: {e}")

    @rumps.clicked("View Dashboard")
    def open_dashboard(self, _):
        """Open web dashboard in browser."""
        import webbrowser
        from claudekite.core.config import settings

        url = f"http://{settings.api_host}:{settings.api_port}/docs"
        webbrowser.open(url)

    @rumps.clicked("Scheduled Baskets")
    def show_baskets(self, _):
        """Show scheduled baskets."""
        if not self.orchestrator or not self.running:
            rumps.alert("Not Running", "Please start the system first.")
            return

        try:
            baskets = self.orchestrator.scheduler.get_scheduled_baskets()

            if not baskets:
                rumps.alert("No Baskets", "No baskets are currently scheduled.")
                return

            basket_list = "\n".join([
                f"• {b.basket_name} ({b.schedule_type.value} at {b.execution_time})"
                for b in baskets
            ])

            rumps.alert(
                "Scheduled Baskets",
                basket_list,
                ok="OK"
            )

        except Exception as e:
            rumps.alert("Error", f"Failed to fetch baskets: {e}")

    @rumps.clicked("Dry Run Mode")
    def toggle_dry_run(self, sender):
        """Toggle dry run mode."""
        from claudekite.core.config import settings

        settings.dry_run_mode = not settings.dry_run_mode

        if settings.dry_run_mode:
            sender.state = 1
            rumps.notification(
                "ClaudeKite",
                "Dry Run Enabled",
                "No actual orders will be placed"
            )
        else:
            sender.state = 0
            rumps.notification(
                "ClaudeKite",
                "Dry Run Disabled",
                "Live trading enabled"
            )


def main():
    """Run the menu bar application."""
    if not RUMPS_AVAILABLE:
        print("Error: rumps is not available. This app only works on macOS.")
        print("Install with: pip install rumps")
        return

    try:
        app = ClaudeKiteMenuBarApp()
        app.run()
    except Exception as e:
        print(f"Failed to start menu bar app: {e}")


if __name__ == "__main__":
    main()
