"""
WebSocket Handler for Binance Streams
======================================

Handles WebSocket connections to Binance for multiple trading pairs.
Subscribes to kline/candlestick data, 24-hour ticker, and order book depth.
Stores data in pandas DataFrames with thread-safe access.
"""

import json
import logging
import threading
import time
from datetime import datetime
from typing import Dict, List, Optional, Any
from collections import defaultdict

import pandas as pd
import websocket


class BinanceWebSocketHandler:
    """
    WebSocket handler for Binance streams with automatic reconnection,
    data storage, and health monitoring.
    """
    
    def __init__(
        self,
        trading_pairs: List[str],
        logger: logging.Logger,
        reconnect_max_retries: int = 5,
        health_check_interval: int = 60
    ):
        """
        Initialize WebSocket handler.
        
        Args:
            trading_pairs: List of trading pairs (e.g., ['BTC/USDT', 'ETH/USDT'])
            logger: Logger instance
            reconnect_max_retries: Maximum number of reconnection attempts
            health_check_interval: Seconds before considering connection unhealthy
        """
        self.trading_pairs = trading_pairs
        self.logger = logger
        self.reconnect_max_retries = reconnect_max_retries
        self.health_check_interval = health_check_interval
        
        # Convert trading pairs to Binance format (lowercase, no separator)
        self.binance_symbols = [pair.replace('/', '').upper() for pair in trading_pairs]
        
        # WebSocket connection
        self.ws = None
        self.is_connected = False
        self.reconnect_attempts = 0
        self.reconnect_timer = None
        self.kill_switch = False
        
        # Data storage - thread-safe with locks
        self.data_lock = threading.Lock()
        
        # Kline data storage: {symbol: {timeframe: DataFrame}}
        # DataFrame columns: timestamp, open, high, low, close, volume
        self.kline_data: Dict[str, Dict[str, pd.DataFrame]] = defaultdict(dict)
        
        # 24-hour ticker data: {symbol: {timestamp, volume, ...}}
        self.ticker_data: Dict[str, Dict[str, Any]] = {}
        
        # Order book data: {symbol: {bids: [], asks: [], timestamp}}
        self.orderbook_data: Dict[str, Dict[str, Any]] = {}
        
        # Last update timestamps for health check: {symbol: {channel: timestamp}}
        self.last_update: Dict[str, Dict[str, float]] = defaultdict(dict)
        
        # WebSocket thread
        self.ws_thread = None
        
        # Timeframes for kline subscriptions
        self.timeframes = ['1m', '1h', '4h']
        
        self.logger.info(
            f"Initialized WebSocket handler for pairs: {trading_pairs}, "
            f"timeframes: {self.timeframes}"
        )
    
    def _build_streams_list(self) -> List[str]:
        """
        Build list of Binance stream names for all subscriptions.
        
        Returns:
            List of stream names in format: symbol@stream_type
        """
        streams = []
        
        for symbol in self.binance_symbols:
            symbol_lower = symbol.lower()
            
            # Kline streams for each timeframe
            for timeframe in self.timeframes:
                streams.append(f"{symbol_lower}@kline_{timeframe}")
            
            # 24-hour ticker
            streams.append(f"{symbol_lower}@ticker")
            
            # Order book depth (20 levels)
            streams.append(f"{symbol_lower}@depth20")
        
        return streams
    
    def _on_message(self, ws, message):
        """Handle incoming WebSocket messages."""
        try:
            data = json.loads(message)
            
            # Handle stream data format
            if 'stream' in data and 'data' in data:
                stream = data['stream']
                stream_data = data['data']
                self._process_stream_data(stream, stream_data)
            
            # Handle ping/pong (keep-alive)
            elif 'result' in data or 'id' in data:
                self.logger.debug(f"WebSocket response: {data}")
            
        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse JSON message: {e}. Message: {message[:100]}")
        except Exception as e:
            self.logger.error(f"Error processing WebSocket message: {e}", exc_info=True)
    
    def _process_stream_data(self, stream: str, data: Dict[str, Any]):
        """
        Process incoming stream data and update storage.
        
        Args:
            stream: Stream name (e.g., 'btcusdt@kline_1m')
            data: Stream data dictionary
        """
        try:
            # Parse stream name to extract symbol and type
            parts = stream.split('@')
            if len(parts) != 2:
                return
            
            symbol = parts[0].upper()
            stream_type = parts[1]
            
            current_time = time.time()
            
            with self.data_lock:
                # Update last update timestamp
                self.last_update[symbol][stream_type] = current_time
                
                # Process kline data
                if stream_type.startswith('kline_'):
                    self._process_kline_data(symbol, stream_type, data)
                
                # Process 24-hour ticker
                elif stream_type == 'ticker':
                    self._process_ticker_data(symbol, data)
                
                # Process order book
                elif stream_type.startswith('depth'):
                    self._process_orderbook_data(symbol, data)
        
        except Exception as e:
            self.logger.error(f"Error processing stream data for {stream}: {e}", exc_info=True)
    
    def _process_kline_data(self, symbol: str, stream_type: str, data: Dict[str, Any]):
        """Process kline/candlestick data."""
        try:
            kline = data.get('k', {})
            if not kline:
                return
            
            # Extract kline information
            is_closed = kline.get('x', False)  # True if candle is closed
            
            if not is_closed:
                # Update ongoing candle
                kline_data = {
                    'timestamp': kline.get('t', 0),
                    'open': float(kline.get('o', 0)),
                    'high': float(kline.get('h', 0)),
                    'low': float(kline.get('l', 0)),
                    'close': float(kline.get('c', 0)),
                    'volume': float(kline.get('v', 0))
                }
            else:
                # Closed candle - append to DataFrame
                kline_data = {
                    'timestamp': kline.get('t', 0),
                    'open': float(kline.get('o', 0)),
                    'high': float(kline.get('h', 0)),
                    'low': float(kline.get('l', 0)),
                    'close': float(kline.get('c', 0)),
                    'volume': float(kline.get('v', 0))
                }
            
            # Extract timeframe from stream_type (e.g., 'kline_1m' -> '1m')
            timeframe = stream_type.replace('kline_', '')
            
            # Initialize DataFrame if it doesn't exist
            if timeframe not in self.kline_data[symbol]:
                self.kline_data[symbol][timeframe] = pd.DataFrame(
                    columns=['timestamp', 'open', 'high', 'low', 'close', 'volume']
                )
            
            df = self.kline_data[symbol][timeframe]
            
            # Check if this timestamp already exists
            existing = df[df['timestamp'] == kline_data['timestamp']]
            
            if not existing.empty:
                # Update existing row
                idx = existing.index[0]
                df.loc[idx] = kline_data
            else:
                # Append new row
                new_row = pd.DataFrame([kline_data])
                self.kline_data[symbol][timeframe] = pd.concat([df, new_row], ignore_index=True)
                
                # Keep only last 1000 candles per timeframe to manage memory
                if len(self.kline_data[symbol][timeframe]) > 1000:
                    self.kline_data[symbol][timeframe] = self.kline_data[symbol][timeframe].tail(1000)
            
            self.logger.debug(
                f"Kline update - {symbol} {timeframe}: "
                f"O={kline_data['open']:.2f}, H={kline_data['high']:.2f}, "
                f"L={kline_data['low']:.2f}, C={kline_data['close']:.2f}, "
                f"V={kline_data['volume']:.2f}"
            )
        
        except Exception as e:
            self.logger.error(f"Error processing kline data for {symbol}: {e}", exc_info=True)
    
    def _process_ticker_data(self, symbol: str, data: Dict[str, Any]):
        """Process 24-hour ticker data."""
        try:
            ticker_data = {
                'timestamp': data.get('E', int(time.time() * 1000)),
                'symbol': data.get('s', symbol),
                'price': float(data.get('c', 0)),
                'volume': float(data.get('v', 0)),
                'high_24h': float(data.get('h', 0)),
                'low_24h': float(data.get('l', 0)),
                'open_24h': float(data.get('o', 0)),
                'change_24h': float(data.get('P', 0)),
                'trade_count': int(data.get('n', 0))
            }
            
            self.ticker_data[symbol] = ticker_data
            
            self.logger.debug(
                f"Ticker update - {symbol}: Price={ticker_data['price']:.2f}, "
                f"Volume={ticker_data['volume']:.2f}, Change={ticker_data['change_24h']:.2f}%"
            )
        
        except Exception as e:
            self.logger.error(f"Error processing ticker data for {symbol}: {e}", exc_info=True)
    
    def _process_orderbook_data(self, symbol: str, data: Dict[str, Any]):
        """Process order book depth data."""
        try:
            orderbook_data = {
                'timestamp': data.get('E', int(time.time() * 1000)),
                'bids': [[float(bid[0]), float(bid[1])] for bid in data.get('bids', [])],
                'asks': [[float(ask[0]), float(ask[1])] for ask in data.get('asks', [])],
                'last_update_id': data.get('lastUpdateId', 0)
            }
            
            self.orderbook_data[symbol] = orderbook_data
            
            # Calculate spread
            if orderbook_data['asks'] and orderbook_data['bids']:
                best_ask = orderbook_data['asks'][0][0]
                best_bid = orderbook_data['bids'][0][0]
                spread = best_ask - best_bid
                spread_pct = (spread / best_bid) * 100
                
                self.logger.debug(
                    f"Orderbook update - {symbol}: "
                    f"Bid={best_bid:.2f}, Ask={best_ask:.2f}, "
                    f"Spread={spread:.2f} ({spread_pct:.4f}%)"
                )
        
        except Exception as e:
            self.logger.error(f"Error processing orderbook data for {symbol}: {e}", exc_info=True)
    
    def _on_error(self, ws, error):
        """Handle WebSocket errors."""
        self.logger.error(f"WebSocket error: {error}")
        self.is_connected = False
    
    def _on_close(self, ws, close_status_code, close_msg):
        """Handle WebSocket close events."""
        self.is_connected = False
        self.logger.warning(
            f"WebSocket connection closed. Status: {close_status_code}, "
            f"Message: {close_msg or 'No message'}"
        )
        
        # Attempt reconnection if not killed and under max retries
        if not self.kill_switch and self.reconnect_attempts < self.reconnect_max_retries:
            self._schedule_reconnect()
        elif self.reconnect_attempts >= self.reconnect_max_retries:
            self.logger.error(
                f"Max reconnection attempts ({self.reconnect_max_retries}) reached. "
                "Stopping reconnection attempts."
            )
    
    def _on_open(self, ws):
        """Handle WebSocket open events."""
        self.is_connected = True
        self.reconnect_attempts = 0
        self.logger.info("WebSocket connection established successfully")
    
    def _schedule_reconnect(self):
        """Schedule reconnection with exponential backoff."""
        if self.kill_switch:
            return
        
        self.reconnect_attempts += 1
        # Exponential backoff: 2^attempt seconds (2, 4, 8, 16, 32 seconds)
        backoff_time = min(2 ** self.reconnect_attempts, 32)
        
        self.logger.info(
            f"Attempting to reconnect in {backoff_time} seconds "
            f"(attempt {self.reconnect_attempts}/{self.reconnect_max_retries})..."
        )
        
        # Cancel existing reconnect timer if any
        if self.reconnect_timer:
            self.reconnect_timer.cancel()
        
        self.reconnect_timer = threading.Timer(backoff_time, self.connect)
        self.reconnect_timer.daemon = True
        self.reconnect_timer.start()
    
    def connect(self):
        """Establish WebSocket connection to Binance."""
        if self.kill_switch:
            self.logger.warning("Kill switch is active, cannot connect")
            return
        
        try:
            # Build streams list
            streams = self._build_streams_list()
            streams_str = '/'.join(streams)
            
            # Binance WebSocket URL for combined streams
            ws_url = f"wss://stream.binance.com:9443/stream?streams={streams_str}"
            
            self.logger.info(
                f"Connecting to Binance WebSocket (attempt {self.reconnect_attempts + 1}): "
                f"{len(streams)} streams"
            )
            self.logger.debug(f"WebSocket URL: {ws_url}")
            
            # Create WebSocket app
            self.ws = websocket.WebSocketApp(
                ws_url,
                on_message=self._on_message,
                on_error=self._on_error,
                on_close=self._on_close,
                on_open=self._on_open
            )
            
            # Run WebSocket in a separate thread
            self.ws.run_forever()
        
        except Exception as e:
            self.logger.error(f"Failed to establish WebSocket connection: {e}", exc_info=True)
            self.is_connected = False
            
            # Schedule reconnection if not killed
            if not self.kill_switch:
                self._schedule_reconnect()
    
    def start(self):
        """Start WebSocket connection in a separate thread."""
        if self.ws_thread and self.ws_thread.is_alive():
            self.logger.warning("WebSocket thread is already running")
            return
        
        self.kill_switch = False
        self.ws_thread = threading.Thread(target=self.connect, daemon=True)
        self.ws_thread.start()
        self.logger.info("WebSocket handler thread started")
    
    def stop(self):
        """Stop WebSocket connection and close gracefully."""
        self.logger.info("Stopping WebSocket handler...")
        self.kill_switch = True
        
        # Cancel reconnect timer if any
        if self.reconnect_timer:
            self.reconnect_timer.cancel()
            self.reconnect_timer = None
        
        # Close WebSocket connection
        if self.ws:
            try:
                self.ws.close()
            except Exception as e:
                self.logger.error(f"Error closing WebSocket: {e}")
        
        self.is_connected = False
        self.logger.info("WebSocket handler stopped")
    
    def get_last_candles(
        self,
        symbol: str,
        timeframe: str,
        n: int = 100
    ) -> Optional[pd.DataFrame]:
        """
        Retrieve the last N candles for a symbol and timeframe.
        
        Args:
            symbol: Trading pair symbol (e.g., 'BTC/USDT' or 'BTCUSDT')
            timeframe: Timeframe (e.g., '1m', '1h', '4h')
            n: Number of candles to retrieve
        
        Returns:
            DataFrame with columns: timestamp, open, high, low, close, volume
            Returns None if no data available
        """
        # Normalize symbol format
        symbol = symbol.replace('/', '').upper()
        
        with self.data_lock:
            if symbol not in self.kline_data:
                self.logger.warning(f"No kline data found for symbol: {symbol}")
                return None
            
            if timeframe not in self.kline_data[symbol]:
                self.logger.warning(
                    f"No kline data found for symbol {symbol} timeframe {timeframe}"
                )
                return None
            
            df = self.kline_data[symbol][timeframe]
            
            if df.empty:
                return None
            
            # Return last N candles
            result = df.tail(n).copy()
            return result
    
    def health_check(self) -> bool:
        """
        Check if WebSocket is healthy.
        
        Returns:
            True if healthy (connected and receiving data within last 60 seconds),
            False otherwise
        """
        if not self.is_connected:
            return False
        
        current_time = time.time()
        
        with self.data_lock:
            # Check if we've received any data recently
            for symbol in self.binance_symbols:
                symbol_updates = self.last_update.get(symbol, {})
                
                # Check if we have at least one recent update
                for channel, timestamp in symbol_updates.items():
                    if current_time - timestamp < self.health_check_interval:
                        return True
            
            # If we have symbols but no recent updates, consider unhealthy
            if self.binance_symbols:
                self.logger.warning(
                    f"No data received for {self.health_check_interval} seconds - "
                    "connection may be unhealthy"
                )
                return False
        
        return True
    
    def get_ticker_data(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Get 24-hour ticker data for a symbol.
        
        Args:
            symbol: Trading pair symbol (e.g., 'BTC/USDT' or 'BTCUSDT')
        
        Returns:
            Dictionary with ticker data, or None if not available
        """
        symbol = symbol.replace('/', '').upper()
        
        with self.data_lock:
            return self.ticker_data.get(symbol)
    
    def get_orderbook_data(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Get order book data for a symbol.
        
        Args:
            symbol: Trading pair symbol (e.g., 'BTC/USDT' or 'BTCUSDT')
        
        Returns:
            Dictionary with orderbook data (bids, asks, timestamp), or None if not available
        """
        symbol = symbol.replace('/', '').upper()
        
        with self.data_lock:
            return self.orderbook_data.get(symbol)
    
    def get_spread(self, symbol: str) -> Optional[float]:
        """
        Calculate current spread for a symbol.
        
        Args:
            symbol: Trading pair symbol (e.g., 'BTC/USDT' or 'BTCUSDT')
        
        Returns:
            Spread (ask - bid) or None if orderbook data not available
        """
        orderbook = self.get_orderbook_data(symbol)
        
        if not orderbook:
            return None
        
        bids = orderbook.get('bids', [])
        asks = orderbook.get('asks', [])
        
        if not bids or not asks:
            return None
        
        best_bid = bids[0][0]
        best_ask = asks[0][0]
        
        return best_ask - best_bid

