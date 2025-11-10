#!/usr/bin/env python3
"""
Zerodha Kite Circuit Trading Automation
Single-file application with GUI and 3 agents for automated trading

Strategy:
- Pick upper circuit stocks (5%+ from previous day)
- Place orders at market open (9:00 AM)
- Auto SL at lower circuit for held positions (9:15 AM)

Agents:
1. Stock Screener Agent - Screens upper circuit stocks daily
2. Order Placer Agent - Places orders at 9:00 AM sharp
3. SL Manager Agent - Manages stop-loss orders for positions
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import queue
import json
import os
import logging
from datetime import datetime, time, timedelta
import time as time_module
from typing import Dict, List, Optional
import webbrowser
from urllib.parse import urlparse, parse_qs

# Zerodha Kite Connect
try:
    from kiteconnect import KiteConnect
except ImportError:
    print("Installing kiteconnect...")
    os.system("pip install kiteconnect")
    from kiteconnect import KiteConnect

# Configuration file path
CONFIG_FILE = os.path.expanduser("~/.zerodha_circuit_trader_config.json")
LOG_FILE = os.path.expanduser("~/.zerodha_circuit_trader.log")

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class Config:
    """Configuration manager"""

    def __init__(self):
        self.api_key = ""
        self.api_secret = ""
        self.access_token = ""
        self.trade_amount = 10000  # Default amount per trade
        self.max_positions = 5
        self.entry_time = "09:00"
        self.sl_time = "09:15"
        self.screen_time = "18:00"  # Screen after market close
        self.min_market_cap = 100  # Crores
        self.max_pe_ratio = 50
        self.load()

    def load(self):
        """Load configuration from file"""
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, 'r') as f:
                    data = json.load(f)
                    self.__dict__.update(data)
                logger.info("Configuration loaded")
        except Exception as e:
            logger.error(f"Error loading config: {e}")

    def save(self):
        """Save configuration to file"""
        try:
            with open(CONFIG_FILE, 'w') as f:
                json.dump(self.__dict__, f, indent=2)
            logger.info("Configuration saved")
        except Exception as e:
            logger.error(f"Error saving config: {e}")


class StockScreener:
    """Agent 1: Stock Screener - Finds upper circuit stocks"""

    def __init__(self, kite: KiteConnect, config: Config):
        self.kite = kite
        self.config = config
        self.screened_stocks = []

    def screen_stocks(self) -> List[Dict]:
        """
        Screen stocks that hit 5%+ upper circuit previous day
        Returns list of stock symbols with metadata
        """
        logger.info("Starting stock screening...")
        screened = []

        try:
            # Get all NSE stocks
            instruments = self.kite.instruments("NSE")

            # Get previous trading day
            prev_day = datetime.now() - timedelta(days=1)
            # If Monday, go back to Friday
            if prev_day.weekday() == 6:  # Sunday
                prev_day -= timedelta(days=2)
            elif prev_day.weekday() == 5:  # Saturday
                prev_day -= timedelta(days=1)

            from_date = prev_day.date()
            to_date = prev_day.date()

            # Filter for equity stocks only
            equity_stocks = [i for i in instruments if i['segment'] == 'NSE' and i['instrument_type'] == 'EQ']

            logger.info(f"Screening {len(equity_stocks)} equity stocks...")

            for idx, stock in enumerate(equity_stocks[:100]):  # Limit to first 100 for demo
                try:
                    symbol = stock['tradingsymbol']
                    instrument_token = stock['instrument_token']

                    # Get historical data for previous day
                    ohlc = self.kite.historical_data(
                        instrument_token,
                        from_date,
                        to_date,
                        interval='day'
                    )

                    if not ohlc:
                        continue

                    day_data = ohlc[0]
                    open_price = day_data['open']
                    close_price = day_data['close']
                    high_price = day_data['high']

                    # Calculate percentage change
                    pct_change = ((close_price - open_price) / open_price) * 100

                    # Check if hit upper circuit (5%+)
                    # Upper circuit usually means close = high and 5%+ gain
                    is_upper_circuit = (close_price == high_price) and (pct_change >= 4.5)

                    if is_upper_circuit:
                        # Get quote for more details
                        quote = self.kite.quote([f"NSE:{symbol}"])[f"NSE:{symbol}"]

                        # Get order book depth (buy orders)
                        depth = quote.get('depth', {})
                        buy_orders = depth.get('buy', [])
                        total_buy_quantity = sum([order['quantity'] for order in buy_orders])

                        # Basic fundamental check
                        # Note: Kite doesn't provide PE directly, you'd need to integrate another API
                        # For now, we'll use available data

                        stock_data = {
                            'symbol': symbol,
                            'instrument_token': instrument_token,
                            'prev_close': open_price,
                            'prev_high': high_price,
                            'pct_change': round(pct_change, 2),
                            'buy_quantity': total_buy_quantity,
                            'ltp': quote.get('last_price', close_price),
                            'volume': quote.get('volume', 0),
                            'screened_at': datetime.now().isoformat()
                        }

                        screened.append(stock_data)
                        logger.info(f"Found upper circuit stock: {symbol} ({pct_change:.2f}%)")

                    # Rate limiting
                    if idx % 10 == 0:
                        time_module.sleep(0.5)

                except Exception as e:
                    logger.debug(f"Error screening {stock.get('tradingsymbol', 'unknown')}: {e}")
                    continue

            self.screened_stocks = screened
            logger.info(f"Screening complete. Found {len(screened)} stocks")
            return screened

        except Exception as e:
            logger.error(f"Error in stock screening: {e}")
            return []

    def get_circuit_limits(self, symbol: str) -> tuple:
        """Calculate upper and lower circuit limits for a symbol"""
        try:
            quote = self.kite.quote([f"NSE:{symbol}"])[f"NSE:{symbol}"]
            ltp = quote['last_price']

            # NSE circuit limits are typically ±5%, 10%, or 20%
            # For most stocks it's ±5% or ±10%
            upper_circuit = quote.get('upper_circuit_limit', ltp * 1.05)
            lower_circuit = quote.get('lower_circuit_limit', ltp * 0.95)

            return upper_circuit, lower_circuit

        except Exception as e:
            logger.error(f"Error getting circuit limits for {symbol}: {e}")
            return None, None


class OrderPlacer:
    """Agent 2: Order Placer - Places orders at market open"""

    def __init__(self, kite: KiteConnect, config: Config):
        self.kite = kite
        self.config = config
        self.pending_orders = []
        self.placed_orders = []

    def add_to_basket(self, symbol: str, quantity: int, order_type: str = "MARKET"):
        """Add order to basket"""
        order = {
            'symbol': symbol,
            'quantity': quantity,
            'order_type': order_type,
            'transaction_type': 'BUY',
            'product': 'MIS',  # Intraday
            'added_at': datetime.now().isoformat()
        }
        self.pending_orders.append(order)
        logger.info(f"Added to basket: {symbol} x {quantity}")

    def place_basket_orders(self) -> List[Dict]:
        """Place all orders in basket at market open"""
        logger.info(f"Placing {len(self.pending_orders)} basket orders...")
        results = []

        for order in self.pending_orders:
            try:
                order_id = self.kite.place_order(
                    variety=self.kite.VARIETY_REGULAR,
                    exchange=self.kite.EXCHANGE_NSE,
                    tradingsymbol=order['symbol'],
                    transaction_type=self.kite.TRANSACTION_TYPE_BUY,
                    quantity=order['quantity'],
                    product=self.kite.PRODUCT_MIS,
                    order_type=self.kite.ORDER_TYPE_MARKET
                )

                result = {
                    'order_id': order_id,
                    'symbol': order['symbol'],
                    'status': 'PLACED',
                    'placed_at': datetime.now().isoformat()
                }

                self.placed_orders.append(result)
                results.append(result)
                logger.info(f"Order placed: {order['symbol']} - Order ID: {order_id}")

                # Small delay between orders
                time_module.sleep(0.2)

            except Exception as e:
                logger.error(f"Error placing order for {order['symbol']}: {e}")
                results.append({
                    'symbol': order['symbol'],
                    'status': 'FAILED',
                    'error': str(e)
                })

        # Clear pending orders after placement
        self.pending_orders = []
        return results

    def calculate_quantity(self, symbol: str, amount: float) -> int:
        """Calculate quantity based on available amount"""
        try:
            quote = self.kite.quote([f"NSE:{symbol}"])[f"NSE:{symbol}"]
            ltp = quote['last_price']
            quantity = int(amount / ltp)
            return max(1, quantity)  # At least 1 share
        except Exception as e:
            logger.error(f"Error calculating quantity for {symbol}: {e}")
            return 1


class SLManager:
    """Agent 3: SL Manager - Manages stop-loss orders"""

    def __init__(self, kite: KiteConnect, config: Config):
        self.kite = kite
        self.config = config
        self.sl_orders = []

    def get_positions(self) -> List[Dict]:
        """Get current open positions"""
        try:
            positions = self.kite.positions()
            day_positions = positions['day']

            # Filter for positions with quantity > 0
            open_positions = [p for p in day_positions if p['quantity'] > 0]
            return open_positions

        except Exception as e:
            logger.error(f"Error getting positions: {e}")
            return []

    def create_sl_basket(self) -> List[Dict]:
        """Create SL basket for all open positions at lower circuit"""
        logger.info("Creating SL basket for open positions...")
        sl_basket = []

        positions = self.get_positions()

        for position in positions:
            symbol = position['tradingsymbol']
            quantity = position['quantity']

            try:
                # Get lower circuit limit
                quote = self.kite.quote([f"NSE:{symbol}"])[f"NSE:{symbol}"]
                lower_circuit = quote.get('lower_circuit_limit')
                ltp = quote['last_price']

                if not lower_circuit:
                    # Calculate 5% lower circuit if not available
                    lower_circuit = ltp * 0.95

                sl_order = {
                    'symbol': symbol,
                    'quantity': quantity,
                    'trigger_price': lower_circuit,
                    'price': lower_circuit * 0.99,  # Slightly below trigger
                    'product': position['product'],
                    'exchange': position['exchange']
                }

                sl_basket.append(sl_order)
                logger.info(f"SL created: {symbol} @ {lower_circuit:.2f}")

            except Exception as e:
                logger.error(f"Error creating SL for {symbol}: {e}")

        self.sl_orders = sl_basket
        return sl_basket

    def place_sl_orders(self) -> List[Dict]:
        """Place all SL orders"""
        logger.info(f"Placing {len(self.sl_orders)} SL orders...")
        results = []

        for sl_order in self.sl_orders:
            try:
                order_id = self.kite.place_order(
                    variety=self.kite.VARIETY_REGULAR,
                    exchange=sl_order['exchange'],
                    tradingsymbol=sl_order['symbol'],
                    transaction_type=self.kite.TRANSACTION_TYPE_SELL,
                    quantity=sl_order['quantity'],
                    product=sl_order['product'],
                    order_type=self.kite.ORDER_TYPE_SL,
                    price=sl_order['price'],
                    trigger_price=sl_order['trigger_price']
                )

                result = {
                    'order_id': order_id,
                    'symbol': sl_order['symbol'],
                    'trigger_price': sl_order['trigger_price'],
                    'status': 'PLACED',
                    'placed_at': datetime.now().isoformat()
                }

                results.append(result)
                logger.info(f"SL order placed: {sl_order['symbol']} - Order ID: {order_id}")

                time_module.sleep(0.2)

            except Exception as e:
                logger.error(f"Error placing SL for {sl_order['symbol']}: {e}")
                results.append({
                    'symbol': sl_order['symbol'],
                    'status': 'FAILED',
                    'error': str(e)
                })

        return results


class AgentScheduler:
    """Scheduler for running agents at specific times"""

    def __init__(self, screener: StockScreener, placer: OrderPlacer, sl_manager: SLManager, config: Config):
        self.screener = screener
        self.placer = placer
        self.sl_manager = sl_manager
        self.config = config
        self.running = False
        self.thread = None

    def start(self):
        """Start the scheduler"""
        if not self.running:
            self.running = True
            self.thread = threading.Thread(target=self._scheduler_loop, daemon=True)
            self.thread.start()
            logger.info("Scheduler started")

    def stop(self):
        """Stop the scheduler"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
        logger.info("Scheduler stopped")

    def _scheduler_loop(self):
        """Main scheduler loop"""
        while self.running:
            try:
                now = datetime.now()
                current_time = now.strftime("%H:%M")

                # Screen stocks after market close
                if current_time == self.config.screen_time:
                    logger.info("Running scheduled stock screening...")
                    self.screener.screen_stocks()
                    time_module.sleep(60)  # Wait 1 minute to avoid re-trigger

                # Place entry orders at market open
                elif current_time == self.config.entry_time:
                    logger.info("Running scheduled order placement...")
                    if self.placer.pending_orders:
                        self.placer.place_basket_orders()
                    time_module.sleep(60)

                # Place SL orders after market open
                elif current_time == self.config.sl_time:
                    logger.info("Running scheduled SL placement...")
                    self.sl_manager.create_sl_basket()
                    self.sl_manager.place_sl_orders()
                    time_module.sleep(60)

                # Check every 30 seconds
                time_module.sleep(30)

            except Exception as e:
                logger.error(f"Scheduler error: {e}")
                time_module.sleep(60)


class CircuitTraderGUI:
    """Main GUI Application"""

    def __init__(self, root):
        self.root = root
        self.root.title("Zerodha Circuit Trading Automation")
        self.root.geometry("1200x800")

        self.config = Config()
        self.kite = None
        self.screener = None
        self.placer = None
        self.sl_manager = None
        self.scheduler = None

        self.setup_gui()
        self.status_queue = queue.Queue()
        self.check_status_queue()

    def setup_gui(self):
        """Setup the GUI layout"""
        # Create menu bar
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Save Config", command=self.save_config)
        file_menu.add_command(label="Exit", command=self.root.quit)

        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="About", command=self.show_about)

        # Create notebook for tabs
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill='both', expand=True, padx=5, pady=5)

        # Create tabs
        self.create_login_tab()
        self.create_screener_tab()
        self.create_basket_tab()
        self.create_positions_tab()
        self.create_settings_tab()
        self.create_logs_tab()

        # Status bar
        self.status_bar = tk.Label(self.root, text="Not Connected", bd=1, relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

    def create_login_tab(self):
        """Create login/authentication tab"""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Login")

        # Login frame
        login_frame = ttk.LabelFrame(tab, text="Zerodha Kite Connect Authentication", padding=20)
        login_frame.pack(padx=20, pady=20, fill='both', expand=True)

        # API Key
        ttk.Label(login_frame, text="API Key:").grid(row=0, column=0, sticky='w', pady=5)
        self.api_key_entry = ttk.Entry(login_frame, width=40)
        self.api_key_entry.grid(row=0, column=1, pady=5, padx=5)
        self.api_key_entry.insert(0, self.config.api_key)

        # API Secret
        ttk.Label(login_frame, text="API Secret:").grid(row=1, column=0, sticky='w', pady=5)
        self.api_secret_entry = ttk.Entry(login_frame, width=40, show="*")
        self.api_secret_entry.grid(row=1, column=1, pady=5, padx=5)
        self.api_secret_entry.insert(0, self.config.api_secret)

        # Buttons
        ttk.Button(login_frame, text="Generate Login URL", command=self.generate_login_url).grid(row=2, column=0, pady=10)
        ttk.Button(login_frame, text="Save API Credentials", command=self.save_api_credentials).grid(row=2, column=1, pady=10)

        # Request Token
        ttk.Label(login_frame, text="Request Token:").grid(row=3, column=0, sticky='w', pady=5)
        self.request_token_entry = ttk.Entry(login_frame, width=40)
        self.request_token_entry.grid(row=3, column=1, pady=5, padx=5)

        ttk.Button(login_frame, text="Generate Access Token", command=self.generate_access_token).grid(row=4, column=1, pady=10)

        # Access Token Display
        ttk.Label(login_frame, text="Access Token:").grid(row=5, column=0, sticky='w', pady=5)
        self.access_token_display = ttk.Entry(login_frame, width=40, state='readonly')
        self.access_token_display.grid(row=5, column=1, pady=5, padx=5)

        if self.config.access_token:
            self.access_token_display.config(state='normal')
            self.access_token_display.delete(0, tk.END)
            self.access_token_display.insert(0, self.config.access_token[:20] + "...")
            self.access_token_display.config(state='readonly')

        # Connect button
        ttk.Button(login_frame, text="Connect to Kite", command=self.connect_kite,
                  style='Accent.TButton').grid(row=6, column=0, columnspan=2, pady=20)

        # Instructions
        instructions = """
Instructions:
1. Get your API Key and Secret from https://developers.kite.trade/
2. Enter API Key and Secret above
3. Click 'Generate Login URL' - this will open browser for login
4. After login, copy the 'request_token' from URL
5. Paste request token and click 'Generate Access Token'
6. Click 'Connect to Kite' to start trading

Note: Access token is valid until next day 7:30 AM
        """
        ttk.Label(login_frame, text=instructions, justify='left', foreground='blue').grid(
            row=7, column=0, columnspan=2, pady=10)

    def create_screener_tab(self):
        """Create stock screener tab"""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Stock Screener")

        # Control frame
        control_frame = ttk.Frame(tab)
        control_frame.pack(fill='x', padx=10, pady=10)

        ttk.Button(control_frame, text="Screen Stocks Now", command=self.run_screener).pack(side='left', padx=5)
        ttk.Button(control_frame, text="Add Selected to Basket", command=self.add_selected_to_basket).pack(side='left', padx=5)
        ttk.Button(control_frame, text="Refresh", command=self.refresh_screener).pack(side='left', padx=5)

        # Screened stocks table
        table_frame = ttk.Frame(tab)
        table_frame.pack(fill='both', expand=True, padx=10, pady=10)

        # Scrollbars
        vsb = ttk.Scrollbar(table_frame, orient="vertical")
        hsb = ttk.Scrollbar(table_frame, orient="horizontal")

        # Treeview
        columns = ('Symbol', 'Prev Close', '% Change', 'LTP', 'Buy Qty', 'Volume', 'Screened At')
        self.screener_tree = ttk.Treeview(table_frame, columns=columns, show='headings',
                                          yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        vsb.config(command=self.screener_tree.yview)
        hsb.config(command=self.screener_tree.xview)

        for col in columns:
            self.screener_tree.heading(col, text=col)
            self.screener_tree.column(col, width=120)

        vsb.pack(side='right', fill='y')
        hsb.pack(side='bottom', fill='x')
        self.screener_tree.pack(fill='both', expand=True)

    def create_basket_tab(self):
        """Create basket management tab"""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Entry Basket")

        # Control frame
        control_frame = ttk.Frame(tab)
        control_frame.pack(fill='x', padx=10, pady=10)

        ttk.Button(control_frame, text="Place Orders Now", command=self.place_basket_orders).pack(side='left', padx=5)
        ttk.Button(control_frame, text="Clear Basket", command=self.clear_basket).pack(side='left', padx=5)
        ttk.Button(control_frame, text="Refresh", command=self.refresh_basket).pack(side='left', padx=5)

        # Basket table
        table_frame = ttk.Frame(tab)
        table_frame.pack(fill='both', expand=True, padx=10, pady=10)

        vsb = ttk.Scrollbar(table_frame, orient="vertical")
        columns = ('Symbol', 'Quantity', 'Order Type', 'Transaction', 'Product', 'Added At')
        self.basket_tree = ttk.Treeview(table_frame, columns=columns, show='headings',
                                       yscrollcommand=vsb.set)

        vsb.config(command=self.basket_tree.yview)

        for col in columns:
            self.basket_tree.heading(col, text=col)
            self.basket_tree.column(col, width=120)

        vsb.pack(side='right', fill='y')
        self.basket_tree.pack(fill='both', expand=True)

    def create_positions_tab(self):
        """Create positions and SL management tab"""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Positions & SL")

        # Control frame
        control_frame = ttk.Frame(tab)
        control_frame.pack(fill='x', padx=10, pady=10)

        ttk.Button(control_frame, text="Refresh Positions", command=self.refresh_positions).pack(side='left', padx=5)
        ttk.Button(control_frame, text="Create SL Basket", command=self.create_sl_basket).pack(side='left', padx=5)
        ttk.Button(control_frame, text="Place SL Orders", command=self.place_sl_orders).pack(side='left', padx=5)

        # Positions table
        pos_frame = ttk.LabelFrame(tab, text="Current Positions", padding=10)
        pos_frame.pack(fill='both', expand=True, padx=10, pady=10)

        vsb1 = ttk.Scrollbar(pos_frame, orient="vertical")
        columns = ('Symbol', 'Quantity', 'Avg Price', 'LTP', 'P&L', 'Product')
        self.positions_tree = ttk.Treeview(pos_frame, columns=columns, show='headings',
                                          yscrollcommand=vsb1.set)

        vsb1.config(command=self.positions_tree.yview)

        for col in columns:
            self.positions_tree.heading(col, text=col)
            self.positions_tree.column(col, width=120)

        vsb1.pack(side='right', fill='y')
        self.positions_tree.pack(fill='both', expand=True)

        # SL Orders table
        sl_frame = ttk.LabelFrame(tab, text="SL Orders", padding=10)
        sl_frame.pack(fill='both', expand=True, padx=10, pady=10)

        vsb2 = ttk.Scrollbar(sl_frame, orient="vertical")
        columns = ('Symbol', 'Quantity', 'Trigger Price', 'Price', 'Status')
        self.sl_tree = ttk.Treeview(sl_frame, columns=columns, show='headings',
                                   yscrollcommand=vsb2.set)

        vsb2.config(command=self.sl_tree.yview)

        for col in columns:
            self.sl_tree.heading(col, text=col)
            self.sl_tree.column(col, width=120)

        vsb2.pack(side='right', fill='y')
        self.sl_tree.pack(fill='both', expand=True)

    def create_settings_tab(self):
        """Create settings tab"""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Settings")

        settings_frame = ttk.LabelFrame(tab, text="Trading Settings", padding=20)
        settings_frame.pack(padx=20, pady=20, fill='both', expand=True)

        # Trade Amount
        ttk.Label(settings_frame, text="Trade Amount per Stock (₹):").grid(row=0, column=0, sticky='w', pady=5)
        self.trade_amount_entry = ttk.Entry(settings_frame, width=20)
        self.trade_amount_entry.grid(row=0, column=1, pady=5, padx=5)
        self.trade_amount_entry.insert(0, str(self.config.trade_amount))

        # Max Positions
        ttk.Label(settings_frame, text="Max Positions:").grid(row=1, column=0, sticky='w', pady=5)
        self.max_positions_entry = ttk.Entry(settings_frame, width=20)
        self.max_positions_entry.grid(row=1, column=1, pady=5, padx=5)
        self.max_positions_entry.insert(0, str(self.config.max_positions))

        # Entry Time
        ttk.Label(settings_frame, text="Entry Time (HH:MM):").grid(row=2, column=0, sticky='w', pady=5)
        self.entry_time_entry = ttk.Entry(settings_frame, width=20)
        self.entry_time_entry.grid(row=2, column=1, pady=5, padx=5)
        self.entry_time_entry.insert(0, self.config.entry_time)

        # SL Time
        ttk.Label(settings_frame, text="SL Time (HH:MM):").grid(row=3, column=0, sticky='w', pady=5)
        self.sl_time_entry = ttk.Entry(settings_frame, width=20)
        self.sl_time_entry.grid(row=3, column=1, pady=5, padx=5)
        self.sl_time_entry.insert(0, self.config.sl_time)

        # Screen Time
        ttk.Label(settings_frame, text="Screen Time (HH:MM):").grid(row=4, column=0, sticky='w', pady=5)
        self.screen_time_entry = ttk.Entry(settings_frame, width=20)
        self.screen_time_entry.grid(row=4, column=1, pady=5, padx=5)
        self.screen_time_entry.insert(0, self.config.screen_time)

        # Scheduler control
        ttk.Label(settings_frame, text="Automated Scheduler:").grid(row=5, column=0, sticky='w', pady=5)
        self.scheduler_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(settings_frame, text="Enable Auto-Trading",
                       variable=self.scheduler_var,
                       command=self.toggle_scheduler).grid(row=5, column=1, pady=5, padx=5)

        # Save button
        ttk.Button(settings_frame, text="Save Settings", command=self.save_settings).grid(
            row=6, column=0, columnspan=2, pady=20)

    def create_logs_tab(self):
        """Create logs tab"""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Logs")

        # Log display
        self.log_text = scrolledtext.ScrolledText(tab, wrap=tk.WORD, height=30)
        self.log_text.pack(fill='both', expand=True, padx=10, pady=10)

        # Load existing logs
        try:
            if os.path.exists(LOG_FILE):
                with open(LOG_FILE, 'r') as f:
                    logs = f.read()
                    self.log_text.insert('1.0', logs)
                    self.log_text.see(tk.END)
        except Exception as e:
            logger.error(f"Error loading logs: {e}")

    # GUI Action Methods

    def generate_login_url(self):
        """Generate Kite login URL"""
        api_key = self.api_key_entry.get().strip()
        if not api_key:
            messagebox.showerror("Error", "Please enter API Key first")
            return

        kite = KiteConnect(api_key=api_key)
        login_url = kite.login_url()

        webbrowser.open(login_url)
        messagebox.showinfo("Login",
            "Browser opened for login.\nAfter login, copy the 'request_token' from URL and paste below.")

    def save_api_credentials(self):
        """Save API credentials"""
        self.config.api_key = self.api_key_entry.get().strip()
        self.config.api_secret = self.api_secret_entry.get().strip()
        self.config.save()
        messagebox.showinfo("Success", "API credentials saved")

    def generate_access_token(self):
        """Generate access token from request token"""
        api_key = self.api_key_entry.get().strip()
        api_secret = self.api_secret_entry.get().strip()
        request_token = self.request_token_entry.get().strip()

        if not all([api_key, api_secret, request_token]):
            messagebox.showerror("Error", "Please fill all fields")
            return

        try:
            kite = KiteConnect(api_key=api_key)
            data = kite.generate_session(request_token, api_secret=api_secret)
            access_token = data["access_token"]

            self.config.access_token = access_token
            self.config.save()

            self.access_token_display.config(state='normal')
            self.access_token_display.delete(0, tk.END)
            self.access_token_display.insert(0, access_token[:20] + "...")
            self.access_token_display.config(state='readonly')

            messagebox.showinfo("Success", "Access token generated and saved!")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to generate access token: {e}")

    def connect_kite(self):
        """Connect to Kite with access token"""
        if not self.config.api_key or not self.config.access_token:
            messagebox.showerror("Error", "Please complete authentication first")
            return

        try:
            self.kite = KiteConnect(api_key=self.config.api_key)
            self.kite.set_access_token(self.config.access_token)

            # Test connection
            profile = self.kite.profile()

            # Initialize agents
            self.screener = StockScreener(self.kite, self.config)
            self.placer = OrderPlacer(self.kite, self.config)
            self.sl_manager = SLManager(self.kite, self.config)
            self.scheduler = AgentScheduler(self.screener, self.placer, self.sl_manager, self.config)

            self.status_bar.config(text=f"Connected as: {profile['user_name']} ({profile['email']})")
            messagebox.showinfo("Success", f"Connected to Kite!\nUser: {profile['user_name']}")

            logger.info(f"Connected to Kite as {profile['user_name']}")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to connect: {e}")
            logger.error(f"Connection failed: {e}")

    def run_screener(self):
        """Run stock screener"""
        if not self.screener:
            messagebox.showerror("Error", "Please connect to Kite first")
            return

        def screen():
            try:
                self.status_bar.config(text="Screening stocks...")
                stocks = self.screener.screen_stocks()
                self.status_queue.put(('screener_done', stocks))
            except Exception as e:
                self.status_queue.put(('error', str(e)))

        threading.Thread(target=screen, daemon=True).start()

    def refresh_screener(self):
        """Refresh screener display"""
        self.screener_tree.delete(*self.screener_tree.get_children())

        if self.screener and self.screener.screened_stocks:
            for stock in self.screener.screened_stocks:
                self.screener_tree.insert('', 'end', values=(
                    stock['symbol'],
                    f"₹{stock['prev_close']:.2f}",
                    f"{stock['pct_change']:.2f}%",
                    f"₹{stock['ltp']:.2f}",
                    stock['buy_quantity'],
                    stock['volume'],
                    stock['screened_at'][:19]
                ))

    def add_selected_to_basket(self):
        """Add selected stocks to basket"""
        if not self.placer:
            messagebox.showerror("Error", "Please connect to Kite first")
            return

        selected = self.screener_tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "Please select stocks to add")
            return

        count = 0
        for item in selected:
            values = self.screener_tree.item(item)['values']
            symbol = values[0]

            # Calculate quantity
            quantity = self.placer.calculate_quantity(symbol, self.config.trade_amount)
            self.placer.add_to_basket(symbol, quantity)
            count += 1

        messagebox.showinfo("Success", f"Added {count} stocks to basket")
        self.refresh_basket()

    def refresh_basket(self):
        """Refresh basket display"""
        self.basket_tree.delete(*self.basket_tree.get_children())

        if self.placer:
            for order in self.placer.pending_orders:
                self.basket_tree.insert('', 'end', values=(
                    order['symbol'],
                    order['quantity'],
                    order['order_type'],
                    order['transaction_type'],
                    order['product'],
                    order['added_at'][:19]
                ))

    def place_basket_orders(self):
        """Place all basket orders"""
        if not self.placer:
            messagebox.showerror("Error", "Please connect to Kite first")
            return

        if not self.placer.pending_orders:
            messagebox.showwarning("Warning", "Basket is empty")
            return

        result = messagebox.askyesno("Confirm",
            f"Place {len(self.placer.pending_orders)} orders?\n\nThis will execute real trades!")

        if result:
            def place():
                try:
                    self.status_bar.config(text="Placing orders...")
                    results = self.placer.place_basket_orders()
                    self.status_queue.put(('orders_placed', results))
                except Exception as e:
                    self.status_queue.put(('error', str(e)))

            threading.Thread(target=place, daemon=True).start()

    def clear_basket(self):
        """Clear basket"""
        if self.placer:
            self.placer.pending_orders = []
            self.refresh_basket()
            messagebox.showinfo("Success", "Basket cleared")

    def refresh_positions(self):
        """Refresh positions display"""
        if not self.sl_manager:
            messagebox.showerror("Error", "Please connect to Kite first")
            return

        self.positions_tree.delete(*self.positions_tree.get_children())

        try:
            positions = self.sl_manager.get_positions()

            for pos in positions:
                pnl = pos.get('pnl', 0)
                pnl_color = 'green' if pnl > 0 else 'red'

                self.positions_tree.insert('', 'end', values=(
                    pos['tradingsymbol'],
                    pos['quantity'],
                    f"₹{pos['average_price']:.2f}",
                    f"₹{pos['last_price']:.2f}",
                    f"₹{pnl:.2f}",
                    pos['product']
                ))

            self.status_bar.config(text=f"Positions refreshed: {len(positions)} positions")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to refresh positions: {e}")

    def create_sl_basket(self):
        """Create SL basket"""
        if not self.sl_manager:
            messagebox.showerror("Error", "Please connect to Kite first")
            return

        try:
            sl_basket = self.sl_manager.create_sl_basket()

            self.sl_tree.delete(*self.sl_tree.get_children())

            for sl_order in sl_basket:
                self.sl_tree.insert('', 'end', values=(
                    sl_order['symbol'],
                    sl_order['quantity'],
                    f"₹{sl_order['trigger_price']:.2f}",
                    f"₹{sl_order['price']:.2f}",
                    'PENDING'
                ))

            messagebox.showinfo("Success", f"Created SL basket with {len(sl_basket)} orders")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to create SL basket: {e}")

    def place_sl_orders(self):
        """Place SL orders"""
        if not self.sl_manager:
            messagebox.showerror("Error", "Please connect to Kite first")
            return

        if not self.sl_manager.sl_orders:
            messagebox.showwarning("Warning", "Please create SL basket first")
            return

        result = messagebox.askyesno("Confirm",
            f"Place {len(self.sl_manager.sl_orders)} SL orders?\n\nThis will execute real trades!")

        if result:
            def place():
                try:
                    self.status_bar.config(text="Placing SL orders...")
                    results = self.sl_manager.place_sl_orders()
                    self.status_queue.put(('sl_placed', results))
                except Exception as e:
                    self.status_queue.put(('error', str(e)))

            threading.Thread(target=place, daemon=True).start()

    def save_settings(self):
        """Save settings"""
        try:
            self.config.trade_amount = float(self.trade_amount_entry.get())
            self.config.max_positions = int(self.max_positions_entry.get())
            self.config.entry_time = self.entry_time_entry.get()
            self.config.sl_time = self.sl_time_entry.get()
            self.config.screen_time = self.screen_time_entry.get()
            self.config.save()

            messagebox.showinfo("Success", "Settings saved")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to save settings: {e}")

    def toggle_scheduler(self):
        """Toggle automated scheduler"""
        if self.scheduler_var.get():
            if not self.scheduler:
                messagebox.showerror("Error", "Please connect to Kite first")
                self.scheduler_var.set(False)
                return

            self.scheduler.start()
            messagebox.showinfo("Scheduler", "Automated trading enabled!\n\n"
                              f"Stock screening: {self.config.screen_time}\n"
                              f"Order placement: {self.config.entry_time}\n"
                              f"SL placement: {self.config.sl_time}")
        else:
            if self.scheduler:
                self.scheduler.stop()
                messagebox.showinfo("Scheduler", "Automated trading disabled")

    def save_config(self):
        """Save configuration"""
        self.config.save()
        messagebox.showinfo("Success", "Configuration saved")

    def show_about(self):
        """Show about dialog"""
        about_text = """
Zerodha Circuit Trading Automation
Version 1.0

A comprehensive trading automation tool for Zerodha Kite
with 3 intelligent agents:

Agent 1: Stock Screener - Finds upper circuit opportunities
Agent 2: Order Placer - Executes trades at market open
Agent 3: SL Manager - Protects positions with stop-loss

Created for automated upper circuit trading strategy

⚠️ USE AT YOUR OWN RISK ⚠️
Trading involves significant financial risk.
        """
        messagebox.showinfo("About", about_text)

    def check_status_queue(self):
        """Check status queue for updates from background threads"""
        try:
            while True:
                msg_type, data = self.status_queue.get_nowait()

                if msg_type == 'screener_done':
                    self.status_bar.config(text=f"Screening complete: {len(data)} stocks found")
                    self.refresh_screener()

                elif msg_type == 'orders_placed':
                    success = len([r for r in data if r['status'] == 'PLACED'])
                    self.status_bar.config(text=f"Orders placed: {success}/{len(data)} successful")
                    self.refresh_basket()
                    messagebox.showinfo("Orders Placed", f"{success}/{len(data)} orders placed successfully")

                elif msg_type == 'sl_placed':
                    success = len([r for r in data if r['status'] == 'PLACED'])
                    self.status_bar.config(text=f"SL orders placed: {success}/{len(data)} successful")
                    messagebox.showinfo("SL Orders Placed", f"{success}/{len(data)} SL orders placed successfully")

                elif msg_type == 'error':
                    self.status_bar.config(text=f"Error: {data}")
                    messagebox.showerror("Error", data)

        except queue.Empty:
            pass

        # Schedule next check
        self.root.after(100, self.check_status_queue)


def main():
    """Main entry point"""
    root = tk.Tk()
    app = CircuitTraderGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
