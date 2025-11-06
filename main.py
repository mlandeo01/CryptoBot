"""
Crypto Trading Bot - Main Trading Loop
=======================================

Orchestrates all modules to create a complete automated trading system.
Handles initialization, main event loop, graceful shutdown, and auto-restart.

HOW THE BOT WORKS:
------------------
1. Connects to Binance to get real-time price data
2. Calculates technical indicators (RSI, ADX, etc.) to analyze the market
3. Checks if market conditions are good for trading (filters)
4. Looks for entry signals (price patterns that suggest a good buy point)
5. Calculates how much to buy based on risk (position sizing)
6. Places buy orders when signals are found
7. Monitors open trades and exits when:
   - Price hits take-profit levels (lock in profits)
   - Price hits stop-loss (limit losses)
   - Trade has been open too long (time-based exit)
8. Tracks performance and sends alerts

FINANCIAL CONCEPTS:
------------------
- Entry: When we buy a cryptocurrency
- Exit: When we sell it (either at profit or loss)
- Position Size: How much we buy (calculated to limit risk)
- Stop Loss: Price level where we'll sell if price goes down (to limit losses)
- Take Profit: Price level where we'll sell to lock in profits
- Equity: Your total capital (starting money + profits - losses)
- Drawdown: How much your capital has dropped from its peak
"""

# Standard library imports - Python's built-in modules
import asyncio  # For asynchronous operations (not currently used but available)
import json  # For reading/writing JSON files (config, state)
import logging  # For logging messages to console and files
import os  # For accessing environment variables (API keys, etc.)
import signal  # For handling shutdown signals (Ctrl+C)
import sys  # For system operations (exiting, stdout)
import time  # For time operations (sleep, timestamps)
import traceback  # For detailed error information
from datetime import datetime, time as dt_time, timedelta  # For date/time operations
from pathlib import Path  # For file path operations
from logging.handlers import RotatingFileHandler  # For log file rotation
from typing import Dict, Any, Optional, List  # For type hints (code documentation)

# Third-party library imports - External packages
import pandas as pd  # For data manipulation (tables, price data)
import numpy as np  # For numerical calculations

import ccxt  # Exchange API library (not currently used but available)
from dotenv import load_dotenv  # For loading environment variables from .env file

# Import all trading modules - Our custom modules
from websocket_handler import BinanceWebSocketHandler  # Gets real-time price data from Binance
from technical_indicators import get_all_indicators  # Calculates RSI, ADX, Bollinger Bands, etc.
from market_filters import check_all_filters, FilterState  # Checks if market is good for trading
from entry_signals import detect_entry_signal, EntryManager, Trade  # Detects when to enter trades
from risk_manager import RiskManager  # Calculates position sizes and manages risk limits
from exit_manager import ExitManager  # Manages when to exit trades (take-profit, stop-loss)
from performance_monitor import PerformanceMonitor, AlertManager  # Tracks performance and sends alerts


class ConfigLoader:
    """
    Handles loading and validation of configuration files.
    
    This class reads the config.json file which contains all the bot's settings:
    - Which cryptocurrencies to trade (trading pairs)
    - How much risk to take per trade
    - Trading hours (when the bot should trade)
    - Maximum positions allowed
    """
    
    def __init__(self, config_path: str = "config.json"):
        """
        Initialize the config loader.
        
        Args:
            config_path: Path to the config.json file (default: "config.json")
        """
        self.config_path = Path(config_path)  # Convert string path to Path object
        self.config: Dict[str, Any] = {}  # Dictionary to store loaded config
    
    def load(self) -> Dict[str, Any]:
        """
        Load configuration from config.json file.
        
        This reads the JSON file and validates that all required sections exist.
        Required sections:
        - exchange: Which exchange to use (Binance)
        - trading_pairs: Which cryptocurrencies to trade (BTC/USDT, ETH/USDT, etc.)
        - risk_parameters: Risk management settings (equity, risk per trade, etc.)
        - trading_hours: When the bot should trade (start/end times)
        
        Returns:
            Dictionary containing all configuration settings
            
        Raises:
            FileNotFoundError: If config.json doesn't exist
            ValueError: If required sections are missing
        """
        # Check if config file exists
        if not self.config_path.exists():
            raise FileNotFoundError(f"Configuration file not found: {self.config_path}")
        
        try:
            # Open and read the JSON file
            with open(self.config_path, 'r', encoding='utf-8') as f:
                self.config = json.load(f)  # Parse JSON into Python dictionary
            
            # Validate that all required sections exist in the config
            # These are the minimum settings needed for the bot to work
            required_sections = ['exchange', 'trading_pairs', 'risk_parameters', 'trading_hours']
            for section in required_sections:
                if section not in self.config:
                    raise ValueError(f"Missing required configuration section: {section}")
            
            return self.config
        
        except json.JSONDecodeError as e:
            # If JSON file is malformed (syntax error), raise clear error
            raise json.JSONDecodeError(f"Invalid JSON in config.json: {e.msg}", e.doc, e.pos)
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get a configuration value by key (supports nested keys with dot notation)."""
        keys = key.split('.')
        value = self.config
        
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
                if value is None:
                    return default
            else:
                return default
        
        return value if value is not None else default


class LoggerSetup:
    """Handles logging configuration."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.log_config = config.get('logging', {})
        self.logger = None
    
    def setup(self) -> logging.Logger:
        """Setup logger with console and rotating file handlers."""
        logs_dir = Path("logs")
        logs_dir.mkdir(exist_ok=True)
        
        self.logger = logging.getLogger("CryptoBot")
        log_level = getattr(logging, self.log_config.get('level', 'INFO').upper(), logging.INFO)
        self.logger.setLevel(log_level)
        
        self.logger.handlers.clear()
        
        # Console handler
        if self.log_config.get('console_output', True):
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(log_level)
            console_formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            console_handler.setFormatter(console_formatter)
            self.logger.addHandler(console_handler)
        
        # Rotating file handler
        if self.log_config.get('file_output', True):
            max_bytes = self.log_config.get('max_file_size_mb', 10) * 1024 * 1024
            backup_count = self.log_config.get('backup_count', 5)
            
            file_handler = RotatingFileHandler(
                logs_dir / "crypto_bot.log",
                maxBytes=max_bytes,
                backupCount=backup_count,
                encoding='utf-8'
            )
            file_handler.setLevel(log_level)
            file_formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            file_handler.setFormatter(file_formatter)
            self.logger.addHandler(file_handler)
        
        return self.logger


class OrderExecutor:
    """
    Handles order execution and management.
    
    This class manages buy and sell orders. In paper trading mode, orders are simulated
    (not actually placed on the exchange). Orders are tracked in memory.
    
    FINANCIAL CONCEPTS:
    - Limit Order: An order to buy/sell at a specific price or better
      Example: "Buy BTC at $50,000" - only executes if price reaches $50,000 or lower
    - Order Fill: When an order is executed (bought/sold)
    - Pending Order: An order that hasn't been filled yet (waiting for price)
    """
    
    def __init__(self, logger: logging.Logger, config: Dict[str, Any]):
        """
        Initialize the order executor.
        
        Args:
            logger: Logger instance for logging order activities
            config: Configuration dictionary
        """
        self.logger = logger  # Logger for writing messages
        self.config = config  # Bot configuration
        self.pending_orders: Dict[str, Dict[str, Any]] = {}  # Orders waiting to be filled
        self.filled_orders: List[Dict[str, Any]] = []  # Orders that have been executed
        self.api_errors: List[datetime] = []  # Track when API errors occur
    
    def place_limit_order(
        self,
        symbol: str,
        side: str,
        price: float,
        size: float,
        order_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Place a limit order (paper trading).
        
        A limit order is an instruction to buy or sell at a specific price.
        In paper trading, this is simulated - the order is tracked but not actually
        placed on the exchange.
        
        FINANCIAL EXPLANATION:
        - Limit Order: "Buy X amount of BTC only if price drops to $Y or below"
        - This is safer than market orders because you control the price
        - Example: If BTC is $50,100 and you place limit at $50,000, you'll only
          buy if price drops to $50,000 (saving $100 per BTC)
        
        Args:
            symbol: Trading pair (e.g., 'BTC/USDT')
            side: 'buy' or 'sell'
            price: Price at which to execute the order
            size: How much to buy/sell (in base currency, e.g., 0.1 BTC)
            order_id: Optional order ID (auto-generated if not provided)
        
        Returns:
            Dictionary containing order details
        """
        # Generate unique order ID if not provided
        # Format: "BTC/USDT_buy_1234567890" (symbol_side_timestamp)
        order_id = order_id or f"{symbol}_{side}_{int(time.time())}"
        
        # Create order dictionary with all order information
        order = {
            'id': order_id,  # Unique identifier for this order
            'symbol': symbol,  # What we're trading (BTC/USDT, ETH/USDT, etc.)
            'side': side,  # 'buy' (we want to buy) or 'sell' (we want to sell)
            'price': price,  # Price at which we want to execute (e.g., $50,000)
            'size': size,  # How much we want to buy (e.g., 0.1 BTC)
            'status': 'pending',  # Order hasn't been filled yet
            'timestamp': datetime.now(),  # When order was placed
            'type': 'limit'  # Type of order (limit = at specific price)
        }
        
        # Store order in pending_orders dictionary (keyed by order_id)
        self.pending_orders[order_id] = order
        
        # Log the order placement
        self.logger.info(
            f"Order Placed: {order_id} - {side.upper()} {size:.6f} {symbol} @ ${price:.2f}"
        )
        
        return order
    
    def check_order_fills(
        self,
        order_id: str,
        current_price: float,
        current_high: Optional[float] = None,
        current_low: Optional[float] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Check if order has been filled (simulated).
        In real implementation, would check exchange API.
        """
        if order_id not in self.pending_orders:
            return None
        
        order = self.pending_orders[order_id]
        
        # Simulate fill if price touched order price
        high = current_high or current_price
        low = current_low or current_price
        
        if order['side'] == 'buy':
            # Buy order filled if price went down to or below limit
            if low <= order['price']:
                order['status'] = 'filled'
                order['fill_price'] = order['price']
                order['fill_time'] = datetime.now()
                
                filled_order = self.pending_orders.pop(order_id)
                self.filled_orders.append(filled_order)
                
                self.logger.info(f"Order Filled: {order_id} @ ${order['price']:.2f}")
                return filled_order
        
        elif order['side'] == 'sell':
            # Sell order filled if price went up to or above limit
            if high >= order['price']:
                order['status'] = 'filled'
                order['fill_price'] = order['price']
                order['fill_time'] = datetime.now()
                
                filled_order = self.pending_orders.pop(order_id)
                self.filled_orders.append(filled_order)
                
                self.logger.info(f"Order Filled: {order_id} @ ${order['price']:.2f}")
                return filled_order
        
        # Check for timeout (5 minutes)
        if (datetime.now() - order['timestamp']).total_seconds() > 300:
            order['status'] = 'timeout'
            self.logger.warning(f"Order Timeout: {order_id}")
            return None
        
        return None
    
    def cancel_order(self, order_id: str) -> bool:
        """Cancel a pending order."""
        if order_id in self.pending_orders:
            order = self.pending_orders.pop(order_id)
            order['status'] = 'cancelled'
            self.logger.info(f"Order Cancelled: {order_id}")
            return True
        return False
    
    def cancel_all_orders(self, symbol: Optional[str] = None):
        """Cancel all pending orders (optionally for a specific symbol)."""
        to_cancel = []
        for order_id, order in self.pending_orders.items():
            if symbol is None or order['symbol'] == symbol:
                to_cancel.append(order_id)
        
        for order_id in to_cancel:
            self.cancel_order(order_id)
    
    def get_pending_orders(self, symbol: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get all pending orders."""
        if symbol is None:
            return list(self.pending_orders.values())
        return [o for o in self.pending_orders.values() if o['symbol'] == symbol]
    
    def record_api_error(self):
        """Record an API error timestamp."""
        self.api_errors.append(datetime.now())
        # Keep only last hour of errors
        cutoff = datetime.now() - timedelta(hours=1)
        self.api_errors = [e for e in self.api_errors if e > cutoff]
    
    def get_recent_api_errors(self, minutes: int = 5) -> int:
        """Get count of API errors in last N minutes."""
        cutoff = datetime.now() - timedelta(minutes=minutes)
        return len([e for e in self.api_errors if e > cutoff])


class TradingBot:
    """Main trading bot class that orchestrates all components."""
    
    def __init__(self):
        """Initialize the trading bot."""
        self.config_loader = ConfigLoader()
        self.config = None
        self.logger = None
        self.running = False
        self.shutdown_requested = False
        
        # Core modules
        self.websocket_handler = None
        self.filter_state = None
        self.entry_manager = None
        self.risk_manager = None
        self.exit_manager = None
        self.performance_monitor = None
        self.alert_manager = None
        self.order_executor = None
        
        # State management
        self.state_file = "bot_state.json"
        self.kill_switch_file = "STOP.txt"
        self.open_trades: Dict[str, Trade] = {}
        self.equity_history: List[float] = []
        self.last_daily_reset = None
        self.last_metrics_log = None
    
    def initialize(self):
        """
        Initialize all bot components.
        
        This method sets up all the modules needed for trading:
        - Loads configuration and environment variables (API keys)
        - Initializes WebSocket handler (for price data)
        - Initializes risk manager (for position sizing)
        - Initializes entry/exit managers (for trade management)
        - Initializes performance monitor (for tracking results)
        - Loads previous state (if bot was restarted)
        """
        try:
            # Load environment variables from .env file
            # This includes API keys, Discord webhook, email settings
            load_dotenv()
            
            # Load configuration from config.json file
            # This contains trading pairs, risk parameters, trading hours, etc.
            self.config = self.config_loader.load()
            
            # Setup logging system (console and file logging)
            self.logger = LoggerSetup(self.config).setup()
            
            # Log initialization header
            self.logger.info("=" * 70)
            self.logger.info("Crypto Trading Bot - Initializing")
            self.logger.info("=" * 70)
            
            # ============================================================
            # INITIALIZE WEBSOCKET HANDLER
            # ============================================================
            # This connects to Binance to get real-time price data
            # WebSocket is like a live stream of prices (updates every second)
            trading_pairs = self.config.get('trading_pairs', [])  # Which cryptos to monitor
            ws_config = self.config.get('websocket', {})  # WebSocket settings
            
            self.websocket_handler = BinanceWebSocketHandler(
                trading_pairs=trading_pairs,  # List of trading pairs (BTC/USDT, ETH/USDT, etc.)
                logger=self.logger,
                reconnect_max_retries=ws_config.get('max_reconnect_attempts', 5),  # Auto-reconnect attempts
                health_check_interval=60  # Check connection health every 60 seconds
            )
            
            # Initialize filter state (tracks filter history over time)
            self.filter_state = FilterState()
            
            # Initialize entry manager (tracks active positions and pending scale-in orders)
            self.entry_manager = EntryManager(logger=self.logger)
            
            # ============================================================
            # INITIALIZE RISK MANAGER
            # ============================================================
            # This is CRITICAL - manages position sizing and risk limits
            # FINANCIAL CONCEPT: Risk management prevents large losses
            # It ensures we never risk more than we can afford to lose
            risk_params = self.config.get('risk_parameters', {})
            self.risk_manager = RiskManager(
                total_equity=risk_params.get('equity', 10000.0),  # Starting capital (e.g., $10,000)
                risk_per_trade=risk_params.get('risk_per_trade', 0.0075),  # Risk 0.75% per trade
                daily_loss_cap=risk_params.get('daily_loss_cap', 0.025),  # Stop after 2.5% daily loss
                max_portfolio_exposure=risk_params.get('max_position_size_percent', 0.03),  # Max 3% per position
                logger=self.logger
            )
            
            # Initialize exit manager (handles take-profit, stop-loss, time-based exits)
            self.exit_manager = ExitManager(logger=self.logger)
            
            # Initialize performance monitor (tracks Sharpe ratio, profit factor, drawdown)
            self.performance_monitor = PerformanceMonitor(logger=self.logger)
            
            # ============================================================
            # INITIALIZE ALERT MANAGER
            # ============================================================
            # Sets up Discord and email alerts for trade notifications
            discord_webhook = os.getenv('DISCORD_WEBHOOK_URL')  # Discord webhook URL (optional)
            
            # Email configuration (optional)
            # Used to send daily summaries and important alerts
            email_config = {
                'smtp_server': os.getenv('SMTP_SERVER', 'smtp.gmail.com'),  # Email server
                'smtp_port': os.getenv('SMTP_PORT', '587'),  # Email server port
                'sender': os.getenv('EMAIL_SENDER'),  # Your email address
                'password': os.getenv('EMAIL_PASSWORD'),  # Your email password (or app password)
                'recipient': os.getenv('EMAIL_RECIPIENT')  # Where to send alerts
            } if os.getenv('EMAIL_SENDER') else None
            
            self.alert_manager = AlertManager(
                discord_webhook_url=discord_webhook,
                email_config=email_config,
                logger=self.logger
            )
            
            # Initialize order executor (manages buy/sell orders)
            self.order_executor = OrderExecutor(self.logger, self.config)
            
            # Load previous state from bot_state.json (if bot was restarted)
            # This preserves open trades and equity so bot can resume where it left off
            self.load_state()
            
            # Load trade history from CSV and update risk manager
            # This ensures risk manager knows about all past trades
            self.load_trade_history()
            
            # Start WebSocket connections (begin receiving price data)
            self.websocket_handler.start()
            
            # Wait 3 seconds for initial connection to establish
            time.sleep(3)
            
            self.logger.info("Bot initialization completed successfully")
            
            # Send startup alert to notify that bot has started
            self.alert_manager.trigger_alert_if_needed('api_error', {
                'symbol': 'SYSTEM',
                'error': 'Bot started successfully'
            })
        
        except Exception as e:
            # If initialization fails, log error and re-raise
            if self.logger:
                self.logger.error(f"Failed to initialize bot: {e}", exc_info=True)
            else:
                print(f"Critical error during initialization: {e}")
            raise
    
    def load_state(self):
        """Load bot state from JSON file."""
        if Path(self.state_file).exists():
            try:
                with open(self.state_file, 'r') as f:
                    state = json.load(f)
                
                # Load open trades
                if 'open_trades' in state:
                    for symbol, trade_data in state['open_trades'].items():
                        self.open_trades[symbol] = Trade.from_dict(trade_data)
                
                # Load equity history
                if 'equity_history' in state:
                    self.equity_history = state['equity_history']
                
                self.logger.info(f"Loaded state: {len(self.open_trades)} open trades")
            
            except Exception as e:
                self.logger.error(f"Error loading state: {e}")
    
    def save_state(self):
        """Save bot state to JSON file."""
        try:
            state = {
                'timestamp': datetime.now().isoformat(),
                'open_trades': {k: v.to_dict() for k, v in self.open_trades.items()},
                'equity_history': self.equity_history,
                'equity': self.risk_manager.total_equity
            }
            
            with open(self.state_file, 'w') as f:
                json.dump(state, f, indent=2)
            
            self.logger.debug("State saved")
        
        except Exception as e:
            self.logger.error(f"Error saving state: {e}")
    
    def load_trade_history(self):
        """Load trade history from CSV and update risk manager."""
        trades_log = Path("trades_log.csv")
        if trades_log.exists():
            try:
                df = pd.read_csv(trades_log)
                if len(df) > 0:
                    # Replay trades to risk manager
                    for _, row in df.iterrows():
                        self.risk_manager.record_trade_result(
                            symbol=row['symbol'],
                            entry_price=row['entry_price'],
                            exit_price=row['exit_price'],
                            size=row['size'],
                            pnl=row['pnl_usd'],
                            pnl_pct=row['pnl_pct']
                        )
                    
                    self.logger.info(f"Loaded {len(df)} historical trades")
            
            except Exception as e:
                self.logger.error(f"Error loading trade history: {e}")
    
    def check_kill_switch(self) -> bool:
        """Check if kill switch file exists."""
        if Path(self.kill_switch_file).exists():
            self.logger.warning(f"Kill switch detected: {self.kill_switch_file}")
            return True
        return False
    
    def is_trading_hours(self) -> bool:
        """Check if current time is within trading hours."""
        trading_hours_config = self.config.get('trading_hours', {})
        
        if not trading_hours_config.get('enabled', True):
            return True
        
        try:
            start_time_str = trading_hours_config.get('start_time', '08:00')
            end_time_str = trading_hours_config.get('end_time', '22:00')
            
            start_hour, start_min = map(int, start_time_str.split(':'))
            end_hour, end_min = map(int, end_time_str.split(':'))
            
            start_time = dt_time(start_hour, start_min)
            end_time = dt_time(end_hour, end_min)
            current_time = datetime.utcnow().time()
            
            return start_time <= current_time <= end_time
        
        except Exception as e:
            self.logger.error(f"Error checking trading hours: {e}")
            return True
    
    def check_system_health(self) -> Tuple[bool, str]:
        """Check system health conditions."""
        # Check WebSocket
        if not self.websocket_handler.health_check():
            return False, "WebSocket not healthy"
        
        # Check API errors
        recent_errors = self.order_executor.get_recent_api_errors(minutes=5)
        if recent_errors >= 3:
            return False, f"Too many API errors: {recent_errors} in last 5 minutes"
        
        # Check trading hours
        if not self.is_trading_hours():
            return False, "Outside trading hours"
        
        return True, "System healthy"
    
    def update_equity_history(self):
        """Update equity history for performance monitoring."""
        current_equity = self.risk_manager.total_equity
        self.equity_history.append(current_equity)
        
        # Keep only last 1000 entries
        if len(self.equity_history) > 1000:
            self.equity_history = self.equity_history[-1000:]
    
    def reset_daily_counters(self):
        """Reset daily counters at UTC 00:00."""
        current_time = datetime.utcnow()
        if self.last_daily_reset is None or current_time.date() > self.last_daily_reset.date():
            self.risk_manager.reset_daily_counters()
            self.last_daily_reset = current_time
            self.logger.info("Daily counters reset (UTC 00:00)")
    
    def main_loop(self):
        """
        Main trading loop - runs every 1 minute.
        
        This is the heart of the trading bot. It runs continuously, checking market conditions,
        looking for entry signals, managing open trades, and tracking performance.
        
        THE LOOP PROCESS:
        1. Check if bot should keep running (no shutdown requested)
        2. Check system health (WebSocket connected, API working, trading hours)
        3. Get latest price data and calculate technical indicators
        4. Check if trading should be paused (loss limits, performance issues)
        5. Process exits for open trades (take-profit, stop-loss, time-based)
        6. Look for new entry signals if we have available positions
        7. Manage pending orders (check if filled, cancel timeouts)
        8. Update performance metrics and log daily summaries
        9. Save state and wait 60 seconds before next iteration
        
        FINANCIAL CONCEPT:
        The bot runs in a loop because the market is constantly changing. Prices update every second,
        so we need to check frequently (every minute) to:
        - Catch good entry opportunities when they appear
        - Exit trades quickly when take-profit or stop-loss is hit
        - React to changing market conditions
        """
        self.running = True  # Flag to indicate bot is running
        self.logger.info("Starting main trading loop...")
        
        iteration = 0  # Counter to track how many times the loop has run
        
        try:
            # Main loop - runs continuously until shutdown requested
            while self.running and not self.shutdown_requested:
                iteration += 1  # Increment iteration counter
                loop_start = datetime.now()  # Record when this iteration started
                
                # Log iteration start with timestamp
                self.logger.info(f"\n{'='*70}")
                self.logger.info(f"Main Loop Iteration #{iteration} - {loop_start.strftime('%Y-%m-%d %H:%M:%S')}")
                self.logger.info(f"{'='*70}")
                
                # Check kill switch - if STOP.txt file exists, pause trading
                # This is a safety feature: create STOP.txt to pause without stopping the bot
                if self.check_kill_switch():
                    self.logger.warning("Kill switch activated - pausing trading")
                    time.sleep(60)  # Wait 60 seconds before checking again
                    continue  # Skip rest of loop, go to next iteration
                
                # ============================================================
                # STEP 1: CHECK SYSTEM HEALTH
                # ============================================================
                # Before doing anything, verify the system is working properly
                # - WebSocket connection is alive (getting price data)
                # - API is responding (not too many errors)
                # - We're within trading hours (if configured)
                self.logger.info("\n[Step 1] Checking system health...")
                health_ok, health_msg = self.check_system_health()
                
                # If health check fails, skip this iteration and wait
                if not health_ok:
                    self.logger.warning(f"System health check failed: {health_msg}")
                    time.sleep(60)  # Wait 60 seconds
                    continue  # Skip to next iteration
                
                self.logger.info(f"✓ System health: {health_msg}")
                
                # ============================================================
                # STEP 2: UPDATE DATA AND CALCULATE INDICATORS
                # ============================================================
                # Get the latest price data and calculate technical indicators
                # Technical indicators help us understand market conditions:
                # - RSI: Is price overbought (>70) or oversold (<30)?
                # - ADX: Is there a strong trend or choppy market?
                # - Bollinger Bands: Is price at extreme levels?
                # - ATR: How volatile is the market?
                self.logger.info("\n[Step 2] Updating data and indicators...")
                
                current_prices = {}  # Dictionary to store current prices for each trading pair
                indicators_data = {}  # Dictionary to store calculated indicators for each pair
                
                # Loop through each trading pair we're monitoring (e.g., BTC/USDT, ETH/USDT)
                for symbol in self.config.get('trading_pairs', []):
                    try:
                        # Get candlestick data (price history)
                        # Candles show: open, high, low, close prices for each time period
                        # 1m = 1-minute candles (100 candles = last 100 minutes)
                        # 4h = 4-hour candles (100 candles = last 400 hours / ~16 days)
                        df_1m = self.websocket_handler.get_last_candles(symbol, '1m', n=100)
                        df_4h = self.websocket_handler.get_last_candles(symbol, '4h', n=100)
                        
                        # Check if we have valid data
                        if df_1m is not None and len(df_1m) > 0:
                            # Get the most recent price data (last row in the DataFrame)
                            # iloc[-1] means "last row"
                            current_price = df_1m['close'].iloc[-1]  # Current closing price
                            current_high = df_1m['high'].iloc[-1]  # Highest price in last candle
                            current_low = df_1m['low'].iloc[-1]  # Lowest price in last candle
                            
                            # Store current price information
                            current_prices[symbol] = {
                                'close': current_price,  # Current price (most recent close)
                                'high': current_high,  # Highest price in current candle
                                'low': current_low,  # Lowest price in current candle
                                'price': current_price  # Alias for current price
                            }
                            
                            # Calculate all technical indicators on the 1-minute data
                            # This analyzes the price history to understand market conditions
                            indicators = get_all_indicators(df_1m)
                            indicators_data[symbol] = {
                                '1m': indicators,  # Indicators calculated on 1-minute data
                                'df': df_1m,  # Raw 1-minute price data
                                'df_4h': df_4h  # Raw 4-hour price data (for trend analysis)
                            }
                            
                            # Log current price for debugging
                            self.logger.debug(f"{symbol}: Price=${current_price:.2f}")
                    
                    except Exception as e:
                        # If there's an error getting data for this symbol, log it and continue
                        self.logger.error(f"Error updating data for {symbol}: {e}")
                
                # If we don't have any price data, skip this iteration
                if not current_prices:
                    self.logger.warning("No price data available, skipping iteration")
                    time.sleep(60)  # Wait 60 seconds
                    continue  # Skip to next iteration
                
                self.logger.info(f"✓ Updated data for {len(current_prices)} symbols")
                
                # ============================================================
                # STEP 3: CHECK PAUSE CONDITIONS
                # ============================================================
                # Before trading, check if we should pause trading due to:
                # - Too many losses (3 consecutive losses)
                # - Daily loss limit exceeded (2.5% of capital)
                # - Poor performance (Sharpe ratio < 0.8)
                # This is a safety feature to prevent further losses
                self.logger.info("\n[Step 3] Checking pause conditions...")
                
                # Update equity history (track how our capital changes over time)
                # Equity = starting capital + profits - losses
                # This is used to calculate performance metrics
                self.update_equity_history()
                
                # Check risk manager pause conditions
                # Risk manager tracks: consecutive losses, daily losses, etc.
                pause_check = self.risk_manager.should_pause_trading()
                
                # Check performance monitor pause conditions
                # We need at least 20 data points to calculate meaningful performance metrics
                if len(self.equity_history) >= 20:
                    # Convert equity history list to pandas Series for calculations
                    equity_series = pd.Series(self.equity_history)
                    
                    # Calculate returns (percentage change in equity over time)
                    # Example: If equity goes from $10,000 to $10,100, that's a 1% return
                    returns = equity_series.pct_change().dropna() * 100  # Convert to percentage
                    
                    # Calculate Sharpe ratio (risk-adjusted returns)
                    # Sharpe ratio = (Average Return) / (Volatility of Returns)
                    # Higher Sharpe = better (good strategies have > 1.0)
                    # Sharpe < 0.8 means strategy is performing poorly
                    sharpe = self.performance_monitor.calculate_sharpe_ratio(returns, window=14)
                    
                    # Get last 30 trades for performance check
                    # We check recent trades to see if performance is declining
                    trades_log = Path("trades_log.csv")
                    last_30_trades = None
                    if trades_log.exists():
                        try:
                            trades_df = pd.read_csv(trades_log)  # Read all closed trades
                            # Get last 30 trades (or all if less than 30)
                            last_30_trades = trades_df.tail(30) if len(trades_df) >= 30 else trades_df
                        except:
                            pass  # If file can't be read, skip this check
                    
                    # Check if performance conditions suggest we should pause
                    # This checks if equity is declining below the 20-day moving average
                    perf_pause = self.performance_monitor.check_pause_conditions(
                        sharpe, equity_series, last_30_trades
                    )
                    
                    # If performance monitor says pause, combine with risk manager pause
                    if perf_pause['pause']:
                        pause_check['pause'] = True
                        pause_check['reason'] += f" | {perf_pause['reason']}"
                
                # If any pause condition is met, pause trading and send alert
                if pause_check['pause']:
                    self.logger.warning(f"⚠️ Trading PAUSED: {pause_check['reason']}")
                    # Send alert (Discord/email) to notify that trading is paused
                    self.alert_manager.trigger_alert_if_needed('pause_triggered', pause_check)
                    # Skip to step 7 (skip entry signals and order management)
                else:
                    self.logger.info("✓ Trading active - no pause conditions")
                
                # ============================================================
                # STEP 4: PROCESS EXITS FOR OPEN TRADES
                # ============================================================
                # Check all open trades to see if any exit conditions are met:
                # - Take Profit 1: Price reached entry + 1× ATR (close 50%, move stop to breakeven)
                # - Take Profit 2: Price reached entry + 2× ATR (close remaining 50%)
                # - Stop Loss: Price hit stop loss level (close all, limit loss)
                # - Time-based: Trade open too long without profit (close to free capital)
                # - Daily Close: Within 1 hour of UTC 00:00 (close all positions)
                if not pause_check['pause']:
                    self.logger.info("\n[Step 4] Processing exits for open trades...")
                    
                    # Check if we have any open trades
                    if self.open_trades:
                        # Convert open trades dictionary to list for processing
                        trades_list = list(self.open_trades.values())
                        
                        # Get candle data (high/low) for exit checks
                        # We need high/low to check if price touched take-profit or stop-loss
                        candle_data = {}
                        for symbol in self.open_trades.keys():
                            if symbol in indicators_data:
                                df = indicators_data[symbol]['df']
                                if df is not None and len(df) > 0:
                                    # Store the high and low of the most recent candle
                                    candle_data[symbol] = {
                                        'high': df['high'].iloc[-1],  # Highest price in current candle
                                        'low': df['low'].iloc[-1]  # Lowest price in current candle
                                    }
                        
                        # Process all exit conditions for all open trades
                        # This checks each trade against all exit criteria
                        exit_orders = self.exit_manager.process_all_exits(
                            trades_list=trades_list,  # All open trades
                            current_prices=current_prices,  # Current prices for each symbol
                            current_time=datetime.now(),  # Current time (for time-based exits)
                            candle_data=candle_data  # High/low prices for exit checks
                        )
                        
                        # Execute any exit orders that were generated
                        for exit_order in exit_orders:
                            symbol = exit_order['symbol']  # Which cryptocurrency
                            trade = exit_order['trade']  # The trade object being closed
                            
                            # FINANCIAL EXPLANATION:
                            # When we exit a trade, we're selling what we bought
                            # P&L (Profit & Loss) = (Exit Price - Entry Price) × Size
                            # Example: Bought 0.1 BTC at $50,000, selling at $51,000
                            # P&L = ($51,000 - $50,000) × 0.1 = $100 profit
                            
                            # Log the closed trade to CSV file
                            self.exit_manager.log_closed_trade(
                                trade=trade,
                                exit_price=exit_order['price'],  # Price at which we sold
                                exit_size=exit_order['size'],  # How much we sold
                                reason=exit_order['reason'],  # Why we exited (TP1, TP2, SL, etc.)
                                pnl=exit_order['pnl'],  # Profit or loss in USD
                                pnl_pct=exit_order['pnl_pct']  # Profit or loss as percentage
                            )
                            
                            # Update risk manager with trade result
                            # This updates our equity (capital) and tracks losses
                            self.risk_manager.record_trade_result(
                                symbol=symbol,
                                entry_price=trade.entry_price,  # Price we bought at
                                exit_price=exit_order['price'],  # Price we sold at
                                size=exit_order['size'],  # Amount we sold
                                pnl=exit_order['pnl'],  # Profit/loss amount
                                pnl_pct=exit_order['pnl_pct']  # Profit/loss percentage
                            )
                            
                            # Remove trade from open_trades dictionary (it's now closed)
                            if symbol in self.open_trades:
                                del self.open_trades[symbol]
                            
                            # Send alert notification (Discord/email) about trade closure
                            self.alert_manager.trigger_alert_if_needed('trade_fill', {
                                'symbol': symbol,
                                'side': 'sell',  # We're selling (exiting)
                                'price': exit_order['price'],
                                'size': exit_order['size']
                            })
                            
                            # Log trade closure with P&L information
                            self.logger.info(
                                f"✓ Trade closed: {symbol} @ ${exit_order['price']:.2f}, "
                                f"P&L=${exit_order['pnl']:.2f} ({exit_order['pnl_pct']:.2f}%)"
                            )
                        
                        # If no exits were needed, log that all trades are still open
                        if not exit_orders:
                            self.logger.info(f"✓ No exits needed for {len(self.open_trades)} open trades")
                    else:
                        self.logger.info("✓ No open trades to process")
                
                # ============================================================
                # STEP 5: CHECK ENTRY SIGNALS
                # ============================================================
                # Look for opportunities to enter new trades
                # Only check if we have available positions (not at max positions)
                # This prevents overexposure (having too much capital in trades)
                if not pause_check['pause']:
                    self.logger.info("\n[Step 5] Checking entry signals...")
                    
                    # Count how many trades we currently have open
                    num_open_positions = len(self.open_trades)
                    
                    # Get maximum number of positions from config (default: 3)
                    # This limits how many trades we can have at once
                    max_positions = self.config.get('risk_parameters', {}).get('max_open_positions', 3)
                    
                    # Only look for new entries if we have room (not at max positions)
                    # FINANCIAL CONCEPT: Diversification - Don't put all capital in one trade
                    # Having multiple positions spreads risk across different cryptocurrencies
                    if num_open_positions < max_positions:
                        self.logger.info(f"Open positions: {num_open_positions}/{max_positions} - Checking for entries")
                        
                        # Check each trading pair we're monitoring (BTC/USDT, ETH/USDT, etc.)
                        for symbol in self.config.get('trading_pairs', []):
                            # Skip if we already have a position in this symbol
                            # We only want one position per cryptocurrency at a time
                            if symbol in self.open_trades:
                                continue  # Already have position, skip this symbol
                            
                            # Skip if we don't have indicator data for this symbol
                            if symbol not in indicators_data:
                                continue
                            
                            try:
                                # Get price data for this symbol
                                df_1m = indicators_data[symbol]['df']  # 1-minute data
                                df_4h = indicators_data[symbol]['df_4h']  # 4-hour data
                                
                                # Need at least 20 candles to calculate indicators reliably
                                if df_1m is None or len(df_1m) < 20:
                                    continue
                                
                                # ============================================================
                                # MARKET FILTERS: Check if market conditions are favorable
                                # ============================================================
                                # Before entering a trade, check if overall market conditions are good
                                # Examples: Is volatility low? Is trend up? Is volume sufficient?
                                # These filters prevent trading in bad market conditions
                                
                                # Get BTC dominance data (how much of crypto market is Bitcoin)
                                # BTC dominance affects other cryptocurrencies
                                # If BTC is volatile, other coins tend to be volatile too
                                btc_dom_data = pd.DataFrame({
                                    'close': [50.0] * 10,  # Simplified - would fetch from API
                                    'value': [50.0] * 10
                                })
                                
                                # Get BTC 4h data for BTC volatility filter
                                # We check if BTC (the market leader) is too volatile
                                btc_df_4h = self.websocket_handler.get_last_candles('BTC/USDT', '4h', n=100)
                                if btc_df_4h is None:
                                    btc_df_4h = df_4h  # Fallback to current symbol's 4h data
                                
                                # Prepare data dictionary for filter checking
                                data_dict = {
                                    'df': df_1m,  # 1-minute price data
                                    'df_4h': df_4h,  # 4-hour price data (for trend analysis)
                                    'btc_df_4h': btc_df_4h,  # BTC 4h data (for market volatility)
                                    'btc_dom_data': btc_dom_data,  # BTC dominance data
                                    'symbol': symbol  # Which cryptocurrency we're checking
                                }
                                
                                # Run all market filters
                                # These check: ADX (trend strength), EMA (trend direction),
                                # volume, volatility, etc.
                                filter_results = check_all_filters(
                                    data_dict,
                                    logger=self.logger,
                                    filter_state=self.filter_state  # Track filter history
                                )
                                
                                # If all filters pass, market conditions are favorable
                                if filter_results['overall_pass']:
                                    self.logger.info(f"✓ Market filters passed for {symbol}")
                                    
                                    # ============================================================
                                    # ENTRY SIGNAL DETECTION
                                    # ============================================================
                                    # Look for specific price patterns that indicate a good entry point
                                    # Requirements: Price near low, RSI oversold, reversal candle, volume spike
                                    signal_result = detect_entry_signal(
                                        df_1m,  # Price data to analyze
                                        market_filters_passed=True,  # Filters already passed
                                        logger=self.logger
                                    )
                                    
                                    # If entry signal detected, we have a potential trade
                                    if signal_result['signal']:
                                        self.logger.info(f"✓ Entry signal detected for {symbol}")
                                        
                                        # ============================================================
                                        # POSITION SIZING
                                        # ============================================================
                                        # Calculate how much to buy based on risk management
                                        # This is CRITICAL - we never risk more than we can afford to lose
                                        
                                        entry_price = signal_result['entry_price']  # Price we'll buy at
                                        atr = signal_result['atr']  # Average True Range (volatility measure)
                                        
                                        # Calculate stop loss price (where we'll exit if price goes down)
                                        # Stop loss = 2% below entry price
                                        # Example: Entry at $50,000, stop loss at $49,000 (2% below)
                                        # This limits our loss if the trade goes against us
                                        stop_loss = entry_price * 0.98
                                        
                                        # FINANCIAL EXPLANATION OF POSITION SIZING:
                                        # We want to risk a fixed percentage of our capital (0.75%)
                                        # Formula: Position Size = (Capital × Risk %) / (Entry Price - Stop Loss Price)
                                        # Example: $10,000 capital, 0.75% risk, entry $50,000, stop $49,000
                                        # Position Size = ($10,000 × 0.0075) / ($50,000 - $49,000) = $75 / $1,000 = 0.075 BTC
                                        # This means if stop loss hits, we lose $75 (0.75% of capital)
                                        
                                        position_size, size_details = self.risk_manager.calculate_position_size(
                                            entry_price=entry_price,  # Price we're buying at
                                            stop_loss_price=stop_loss,  # Price where we'll exit if it goes down
                                            atr_current=atr,  # Current volatility
                                            atr_ref=atr * 1.2  # Reference volatility (for adjustment)
                                        )
                                        
                                        # Check if position size calculation succeeded
                                        if position_size > 0:
                                            # ============================================================
                                            # PORTFOLIO EXPOSURE CHECK
                                            # ============================================================
                                            # Make sure we're not putting too much capital into trades
                                            # Maximum portfolio exposure: 3% of total capital
                                            
                                            # Get current positions (what we already have)
                                            current_positions = {
                                                k: {
                                                    'size': v.size,  # How much we own
                                                    'entry_price': v.entry_price  # Price we bought at
                                                }
                                                for k, v in self.open_trades.items()
                                            }
                                            
                                            # Check if adding this new position would exceed exposure limit
                                            # Exposure = (Position Size × Entry Price) / Total Capital
                                            # Example: If we have $300 in trades and capital is $10,000, exposure = 3%
                                            exposure_check, exposure_reason = self.risk_manager.check_portfolio_exposure(
                                                current_positions=current_positions,  # Existing trades
                                                new_position_size=position_size,  # Size of new trade
                                                new_position_price=entry_price  # Price of new trade
                                            )
                                            
                                            # If exposure check passes, proceed with order
                                            if exposure_check:
                                                # ============================================================
                                                # SPREAD/SLIPPAGE CHECK
                                                # ============================================================
                                                # Spread = difference between buy and sell prices
                                                # Slippage = difference between expected price and actual price
                                                # We want to avoid high spreads (they cost money)
                                                
                                                spread = self.websocket_handler.get_spread(symbol)
                                                # Maximum acceptable slippage: 0.1% of entry price
                                                # Example: Entry $50,000, max slippage = $50
                                                if spread is None or spread < entry_price * 0.001:  # 0.1% max slippage
                                                    
                                                    # ============================================================
                                                    # PLACE ENTRY ORDER
                                                    # ============================================================
                                                    # All checks passed! Place the buy order
                                                    
                                                    # Place limit order (buy at specific price)
                                                    order = self.order_executor.place_limit_order(
                                                        symbol=symbol,  # What we're buying (BTC/USDT)
                                                        side='buy',  # We're buying (entering long position)
                                                        price=entry_price,  # Price we want to buy at
                                                        size=position_size  # How much to buy
                                                    )
                                                    
                                                    # Create trade object to track this position
                                                    trade = Trade(
                                                        symbol=symbol,  # Trading pair
                                                        entry_price=entry_price,  # Price we bought at
                                                        entry_time=datetime.now(),  # When we entered
                                                        size=position_size,  # How much we bought
                                                        stop_loss=stop_loss,  # Stop loss price
                                                        atr=atr,  # Volatility for take-profit calculation
                                                        tp1_price=entry_price + atr,  # Take Profit 1: entry + 1× ATR
                                                        tp2_price=entry_price + (2 * atr)  # Take Profit 2: entry + 2× ATR
                                                    )
                                                    
                                                    # FINANCIAL EXPLANATION OF TAKE PROFIT LEVELS:
                                                    # TP1 = Entry + 1× ATR (close 50% of position, lock in profit)
                                                    # TP2 = Entry + 2× ATR (close remaining 50%, maximize profit)
                                                    # Example: Entry $50,000, ATR $500
                                                    # TP1 = $50,500 (close 50% here, move stop to breakeven)
                                                    # TP2 = $51,000 (close remaining 50% here)
                                                    
                                                    # Register position with entry manager
                                                    self.entry_manager.enter_position(
                                                        symbol=symbol,
                                                        entry_price=entry_price,
                                                        atr=atr,
                                                        size=position_size,
                                                        stop_loss=stop_loss
                                                    )
                                                    
                                                    # Store trade in open_trades dictionary
                                                    self.open_trades[symbol] = trade
                                                    
                                                    # Log successful order placement
                                                    self.logger.info(
                                                        f"✓ Entry order placed: {symbol} @ ${entry_price:.2f}, "
                                                        f"Size={position_size:.6f}"
                                                    )
                                                    
                                                    # Send alert notification (Discord/email) about new trade
                                                    self.alert_manager.trigger_alert_if_needed('trade_fill', {
                                                        'symbol': symbol,
                                                        'side': 'buy',  # We're buying
                                                        'price': entry_price,
                                                        'size': position_size
                                                    })
                                                else:
                                                    # Spread too high - would cost too much to enter
                                                    self.logger.warning(f"Spread too high for {symbol}: {spread:.4f}")
                                            else:
                                                # Portfolio exposure check failed - would exceed limit
                                                self.logger.warning(f"Portfolio exposure check failed: {exposure_reason}")
                                        else:
                                            # Position size calculation failed (likely insufficient capital)
                                            self.logger.warning(f"Position size calculation failed for {symbol}")
                                    else:
                                        # No entry signal detected (price patterns not met)
                                        self.logger.debug(f"No entry signal for {symbol}")
                                else:
                                    # Market filters failed (market conditions not favorable)
                                    self.logger.debug(f"Market filters failed for {symbol}")
                            
                            except Exception as e:
                                self.logger.error(f"Error checking entry signal for {symbol}: {e}", exc_info=True)
                    else:
                        self.logger.info(f"Max positions reached ({num_open_positions}/{max_positions})")
                
                # ============================================================
                # STEP 6: MANAGE PENDING ORDERS
                # ============================================================
                # Check if any pending orders have been filled or need to be cancelled
                # A pending order is an order we placed but hasn't executed yet
                # Example: We placed "Buy BTC at $50,000" but price is still $50,100
                if not pause_check['pause']:
                    self.logger.info("\n[Step 6] Managing pending orders...")
                    
                    # Get all orders that are waiting to be filled
                    pending_orders = self.order_executor.get_pending_orders()
                    
                    # Check each pending order to see if it was filled
                    for order in pending_orders:
                        symbol = order['symbol']  # Which cryptocurrency
                        
                        # If we have current price data for this symbol
                        if symbol in current_prices:
                            price_data = current_prices[symbol]
                            
                            # FINANCIAL CONCEPT: ORDER FILL
                            # An order is "filled" when the price reaches our limit price
                            # For buy orders: Filled if price dropped to or below our limit
                            # For sell orders: Filled if price rose to or above our limit
                            
                            # Check if order was filled (price reached limit price)
                            filled = self.order_executor.check_order_fills(
                                order['id'],  # Order identifier
                                price_data['close'],  # Current price
                                price_data.get('high'),  # Highest price in current candle
                                price_data.get('low')  # Lowest price in current candle
                            )
                            
                            # If order was filled, log it and send alert
                            if filled:
                                self.logger.info(f"✓ Order filled: {order['id']}")
                                
                                # Send alert notification about filled order
                                self.alert_manager.trigger_alert_if_needed('trade_fill', {
                                    'symbol': symbol,
                                    'side': order['side'],  # 'buy' or 'sell'
                                    'price': filled['fill_price'],  # Price at which it was filled
                                    'size': filled['size']  # Amount that was filled
                                })
                    
                    # Cancel orders that have been pending too long (5 minutes)
                    # FINANCIAL CONCEPT: ORDER TIMEOUT
                    # If an order hasn't filled after 5 minutes, cancel it
                    # This prevents capital from being tied up in orders that won't execute
                    for order in self.order_executor.get_pending_orders():
                        # Calculate how long order has been pending
                        order_age_seconds = (datetime.now() - order['timestamp']).total_seconds()
                        if order_age_seconds > 300:  # 300 seconds = 5 minutes
                            self.order_executor.cancel_order(order['id'])
                            self.logger.info(f"✓ Cancelled timed-out order: {order['id']}")
                    
                    # Log how many orders are still pending
                    self.logger.info(f"✓ Pending orders: {len(self.order_executor.get_pending_orders())}")
                
                # ============================================================
                # STEP 7: UPDATE PERFORMANCE METRICS
                # ============================================================
                # Track how well the bot is performing
                # Calculate metrics like win rate, Sharpe ratio, daily P&L
                self.logger.info("\n[Step 7] Updating performance metrics...")
                
                # Reset daily counters at UTC 00:00 (midnight)
                # This resets daily loss tracking and other daily metrics
                self.reset_daily_counters()
                
                # Log daily metrics once per day (at UTC 00:00)
                current_time_utc = datetime.utcnow()
                # Check if it's a new day (last log was yesterday or never logged)
                if (self.last_metrics_log is None or 
                    current_time_utc.date() > self.last_metrics_log.date()):
                    
                    # Calculate daily P&L (profit/loss for today)
                    # FINANCIAL CONCEPT: Daily P&L
                    # This is the sum of all profits and losses from trades closed today
                    # Example: Closed 3 trades today: +$50, +$30, -$20 = Daily P&L = +$60
                    daily_pnl = 0.0
                    trades_log = Path("trades_log.csv")
                    if trades_log.exists():
                        try:
                            trades_df = pd.read_csv(trades_log)  # Read all closed trades
                            if len(trades_df) > 0:
                                # Filter trades closed today
                                today_trades = trades_df[
                                    pd.to_datetime(trades_df['timestamp']).dt.date == current_time_utc.date()
                                ]
                                # Sum up all P&L from today's trades
                                daily_pnl = today_trades['pnl_usd'].sum() if len(today_trades) > 0 else 0.0
                        except:
                            pass  # If error reading file, skip
                    
                    # Get all trades for performance metrics calculation
                    trades_df = None
                    if trades_log.exists():
                        try:
                            trades_df = pd.read_csv(trades_log)
                        except:
                            pass
                    
                    # Convert equity history to pandas Series for calculations
                    equity_series = pd.Series(self.equity_history) if self.equity_history else None
                    
                    # Log daily performance metrics to CSV file
                    # This includes: equity, daily P&L, win rate, Sharpe ratio, etc.
                    self.performance_monitor.log_daily_metrics(
                        equity=self.risk_manager.total_equity,  # Current total capital
                        daily_pnl=daily_pnl,  # Today's profit/loss
                        trades_df=trades_df,  # All closed trades
                        equity_history=equity_series  # History of capital over time
                    )
                    
                    # Calculate win rate (percentage of winning trades)
                    # FINANCIAL CONCEPT: WIN RATE
                    # Win rate = (Number of winning trades) / (Total trades) × 100
                    # Example: 20 winning trades out of 30 total = 66.7% win rate
                    win_rate = 0.0
                    if trades_df is not None and len(trades_df) > 0:
                        winning = len(trades_df[trades_df['pnl_usd'] > 0])  # Count winning trades (P&L > 0)
                        win_rate = (winning / len(trades_df) * 100) if len(trades_df) > 0 else 0.0
                    
                    # Calculate Sharpe ratio (risk-adjusted returns)
                    # FINANCIAL CONCEPT: SHARPE RATIO
                    # Sharpe = (Average Return) / (Volatility of Returns)
                    # Higher Sharpe = better (means good returns with low volatility)
                    # Good strategies have Sharpe > 1.0
                    returns = equity_series.pct_change().dropna() * 100 if equity_series is not None else None
                    sharpe = self.performance_monitor.calculate_sharpe_ratio(returns, window=14) if returns is not None and len(returns) >= 14 else None
                    
                    # Send daily summary email with performance metrics
                    # This gives you a daily report of how the bot performed
                    self.alert_manager.trigger_alert_if_needed('daily_summary', {
                        'equity': self.risk_manager.total_equity,  # Current capital
                        'daily_pnl': daily_pnl,  # Today's profit/loss
                        'win_rate': win_rate,  # Win rate percentage
                        'sharpe': sharpe  # Sharpe ratio
                    })
                    
                    # Update last metrics log time
                    self.last_metrics_log = current_time_utc
                    self.logger.info("✓ Daily metrics logged and summary sent")
                
                # Save bot state to JSON file
                # This allows the bot to resume after restart (preserves open trades, equity, etc.)
                self.save_state()
                
                # ============================================================
                # STEP 8: SLEEP AND LOOP
                # ============================================================
                # Calculate how long this iteration took and sleep until next minute
                # The loop runs every 60 seconds to check market conditions
                loop_duration = (datetime.now() - loop_start).total_seconds()  # How long loop took
                sleep_time = max(0, 60 - loop_duration)  # Sleep remaining time (60 seconds total)
                
                self.logger.info(f"\n[Step 8] Loop completed in {loop_duration:.2f}s, sleeping {sleep_time:.2f}s")
                
                # Sleep until next iteration (60 seconds from loop start)
                if sleep_time > 0:
                    time.sleep(sleep_time)
        
        except KeyboardInterrupt:
            self.logger.info("Received keyboard interrupt, shutting down...")
            self.shutdown_requested = True
        except Exception as e:
            self.logger.error(f"Error in main loop: {e}", exc_info=True)
            self.alert_manager.trigger_alert_if_needed('api_error', {
                'symbol': 'SYSTEM',
                'error': f"Main loop error: {str(e)}"
            })
            # Auto-restart after error
            time.sleep(60)
            raise
    
    def shutdown(self):
        """Graceful shutdown."""
        self.logger.info("Shutting down bot...")
        self.running = False
        self.shutdown_requested = True
        
        try:
            # Close WebSocket
            if self.websocket_handler:
                self.websocket_handler.stop()
            
            # Cancel all pending orders
            if self.order_executor:
                self.order_executor.cancel_all_orders()
            
            # Save state
            self.save_state()
            
            # Export performance report
            if self.performance_monitor:
                trades_log = Path("trades_log.csv")
                trades_df = None
                if trades_log.exists():
                    try:
                        trades_df = pd.read_csv(trades_log)
                    except:
                        pass
                
                equity_series = pd.Series(self.equity_history) if self.equity_history else None
                
                self.performance_monitor.export_metrics_report(
                    trades_df=trades_df,
                    equity_history=equity_series
                )
            
            self.logger.info("Bot shutdown complete")
        
        except Exception as e:
            self.logger.error(f"Error during shutdown: {e}", exc_info=True)
    
    def run(self):
        """Run the trading bot with auto-restart."""
        max_restarts = 5
        restart_count = 0
        
        while restart_count < max_restarts:
            try:
                self.initialize()
                self.main_loop()
                break  # Normal exit
            
            except Exception as e:
                restart_count += 1
                self.logger.error(f"Bot crashed (restart {restart_count}/{max_restarts}): {e}", exc_info=True)
                
                # Send alert
                if self.alert_manager:
                    self.alert_manager.trigger_alert_if_needed('api_error', {
                        'symbol': 'SYSTEM',
                        'error': f"Bot crashed: {str(e)}. Restarting..."
                    })
                
                # Cleanup
                self.shutdown()
                
                if restart_count < max_restarts:
                    wait_time = min(60 * restart_count, 300)  # Exponential backoff, max 5 min
                    self.logger.info(f"Waiting {wait_time}s before restart...")
                    time.sleep(wait_time)
                else:
                    self.logger.error("Max restart attempts reached. Stopping bot.")
                    break


def signal_handler(signum, frame):
    """Handle shutdown signals."""
    print("\nShutdown signal received...")
    if 'bot' in globals():
        bot.shutdown()
    sys.exit(0)


if __name__ == "__main__":
    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    bot = TradingBot()
    
    try:
        bot.run()
    except KeyboardInterrupt:
        print("\nBot stopped by user")
    except Exception as e:
        print(f"Fatal error: {e}")
        traceback.print_exc()
        sys.exit(1)
