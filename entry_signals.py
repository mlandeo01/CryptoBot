"""
Entry Signals Module
====================

Detects valid entry setups for trading based on multiple technical criteria.
All checks must pass for a valid entry signal.

Entry Signal Requirements:
1. Price touched 3-5 day low
2. RSI < 30 OR price touched lower Bollinger Band
3. Reversal candle (hammer OR bullish engulfing)
4. Volume spike (> 1.5× average of previous 3 candles)
5. Candle range < 4× ATR(14)
6. Zero volume candles check (≤ 2 in last 10 candles)
"""

import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, Optional, Any, List, Tuple
from collections import defaultdict

from technical_indicators import (
    calculate_rsi,
    calculate_bollinger_bands,
    calculate_atr,
    detect_hammer_candle,
    detect_bullish_engulfing
)


def check_price_low(
    df: pd.DataFrame,
    lookback_range: Tuple[int, int] = (3, 5),
    logger: Optional[logging.Logger] = None
) -> Tuple[bool, str]:
    """
    Check if current close touched a low within the lookback range.
    
    Args:
        df: DataFrame with OHLCV columns
        lookback_range: Tuple of (min_days, max_days) to check (default: (3, 5))
        logger: Optional logger instance
    
    Returns:
        Tuple of (passed: bool, reason: str)
    """
    if logger is None:
        logger = logging.getLogger(__name__)
    
    try:
        if df is None or len(df) < lookback_range[1] + 1:
            reason = f"Insufficient data (need {lookback_range[1] + 1} candles, got {len(df) if df is not None else 0})"
            logger.warning(f"Price Low Check: {reason}")
            return False, reason
        
        if 'close' not in df.columns or 'low' not in df.columns:
            reason = "Missing required columns (close, low)"
            logger.warning(f"Price Low Check: {reason}")
            return False, reason
        
        current_close = df['close'].iloc[-1]
        current_low = df['low'].iloc[-1]
        min_days, max_days = lookback_range
        
        # Check if current low touched a low within the 3-5 day range
        # Look at lows from min_days to max_days ago
        lookback_start = -(max_days + 1)  # Exclude current candle
        lookback_end = -(min_days + 1)
        
        # Get lows from the lookback range
        lookback_lows = df['low'].iloc[lookback_start:lookback_end]
        
        if len(lookback_lows) == 0:
            reason = "Could not determine lookback range"
            logger.warning(f"Price Low Check: {reason}")
            return False, reason
        
        # Find the minimum low in the 3-5 day range
        min_low_in_range = lookback_lows.min()
        
        # Check if current low touched or is near the min low (within 0.1% tolerance)
        tolerance = current_close * 0.001
        touched_low = current_low <= (min_low_in_range + tolerance)
        
        # Also check that we're not making a new low (should be at or near recent low)
        all_recent_lows = df['low'].iloc[-(max_days + 1):-1]
        absolute_min = all_recent_lows.min()
        
        # Pass if current low is within tolerance of the 3-5 day range minimum
        passed = touched_low or (current_low <= absolute_min + tolerance)
        
        if passed:
            reason = f"Price touched {min_days}-{max_days} day low at ${current_low:.2f} (min in range: ${min_low_in_range:.2f})"
            logger.info(f"Price Low Check: PASSED - {reason}")
        else:
            reason = f"Price ${current_low:.2f} did not touch {min_days}-{max_days} day low (min in range: ${min_low_in_range:.2f}, absolute min: ${absolute_min:.2f})"
            logger.info(f"Price Low Check: FAILED - {reason}")
        
        return passed, reason
    
    except Exception as e:
        reason = f"Error: {e}"
        logger.error(f"Price Low Check: {reason}")
        return False, reason


def check_rsi_or_bb(df: pd.DataFrame, logger: Optional[logging.Logger] = None) -> Tuple[bool, str]:
    """
    Check if RSI < 30 OR price touched lower Bollinger Band.
    
    Args:
        df: DataFrame with OHLCV columns
        logger: Optional logger instance
    
    Returns:
        Tuple of (passed: bool, reason: str)
    """
    if logger is None:
        logger = logging.getLogger(__name__)
    
    try:
        if df is None or len(df) < 20:
            reason = "Insufficient data (need at least 20 candles)"
            logger.warning(f"RSI/BB Check: {reason}")
            return False, reason
        
        if 'close' not in df.columns or 'low' not in df.columns:
            reason = "Missing required columns (close, low)"
            logger.warning(f"RSI/BB Check: {reason}")
            return False, reason
        
        reasons = []
        passed = False
        
        # Check RSI
        rsi = calculate_rsi(df, period=14)
        if rsi is not None:
            rsi_passed = rsi < 30
            rsi_reason = f"RSI={rsi:.2f} {'<' if rsi_passed else '>='} 30"
            reasons.append(rsi_reason)
            if rsi_passed:
                passed = True
        else:
            reasons.append("RSI calculation failed")
        
        # Check Bollinger Band
        bb = calculate_bollinger_bands(df, period=20, num_std=2.0)
        if bb is not None:
            current_low = df['low'].iloc[-1]
            lower_band = bb['lower']
            bb_tolerance = current_low * 0.001  # 0.1% tolerance
            bb_touched = current_low <= (lower_band + bb_tolerance)
            
            bb_reason = f"Lower BB=${lower_band:.2f}, Current Low=${current_low:.2f}, Touched={'Yes' if bb_touched else 'No'}"
            reasons.append(bb_reason)
            if bb_touched:
                passed = True
        else:
            reasons.append("BB calculation failed")
        
        combined_reason = " | ".join(reasons)
        
        if passed:
            logger.info(f"RSI/BB Check: PASSED - {combined_reason}")
        else:
            logger.info(f"RSI/BB Check: FAILED - {combined_reason}")
        
        return passed, combined_reason
    
    except Exception as e:
        reason = f"Error: {e}"
        logger.error(f"RSI/BB Check: {reason}")
        return False, reason


def check_reversal_candle(df: pd.DataFrame, logger: Optional[logging.Logger] = None) -> Tuple[bool, str]:
    """
    Check if last candle is a hammer OR bullish engulfing.
    
    Args:
        df: DataFrame with OHLCV columns
        logger: Optional logger instance
    
    Returns:
        Tuple of (passed: bool, reason: str)
    """
    if logger is None:
        logger = logging.getLogger(__name__)
    
    try:
        if df is None or len(df) < 2:
            reason = "Insufficient data (need at least 2 candles for reversal check)"
            logger.warning(f"Reversal Candle Check: {reason}")
            return False, reason
        
        # Check for hammer
        is_hammer = detect_hammer_candle(df)
        hammer_reason = f"Hammer: {'Yes' if is_hammer else 'No'}"
        
        # Check for bullish engulfing
        is_bullish_engulfing = detect_bullish_engulfing(df)
        engulfing_reason = f"Bullish Engulfing: {'Yes' if is_bullish_engulfing else 'No'}"
        
        passed = is_hammer or is_bullish_engulfing
        reason = f"{hammer_reason} | {engulfing_reason}"
        
        if passed:
            logger.info(f"Reversal Candle Check: PASSED - {reason}")
        else:
            logger.info(f"Reversal Candle Check: FAILED - {reason}")
        
        return passed, reason
    
    except Exception as e:
        reason = f"Error: {e}"
        logger.error(f"Reversal Candle Check: {reason}")
        return False, reason


def check_volume_spike(df: pd.DataFrame, logger: Optional[logging.Logger] = None) -> Tuple[bool, str]:
    """
    Check if last candle volume > 1.5× average of previous 3 candles.
    
    Args:
        df: DataFrame with OHLCV columns
        logger: Optional logger instance
    
    Returns:
        Tuple of (passed: bool, reason: str)
    """
    if logger is None:
        logger = logging.getLogger(__name__)
    
    try:
        if df is None or len(df) < 4:
            reason = "Insufficient data (need at least 4 candles)"
            logger.warning(f"Volume Spike Check: {reason}")
            return False, reason
        
        if 'volume' not in df.columns:
            reason = "Missing 'volume' column"
            logger.warning(f"Volume Spike Check: {reason}")
            return False, reason
        
        current_volume = df['volume'].iloc[-1]
        previous_3_avg = df['volume'].iloc[-4:-1].mean()
        
        threshold = previous_3_avg * 1.5
        passed = current_volume > threshold
        
        reason = f"Current volume={current_volume:,.0f}, Previous 3 avg={previous_3_avg:,.0f}, Threshold={threshold:,.0f} (1.5×)"
        
        if passed:
            logger.info(f"Volume Spike Check: PASSED - {reason}")
        else:
            logger.info(f"Volume Spike Check: FAILED - {reason}")
        
        return passed, reason
    
    except Exception as e:
        reason = f"Error: {e}"
        logger.error(f"Volume Spike Check: {reason}")
        return False, reason


def check_candle_range(df: pd.DataFrame, logger: Optional[logging.Logger] = None) -> Tuple[bool, str]:
    """
    Check if last candle range < 4× ATR(14).
    
    Args:
        df: DataFrame with OHLCV columns
        logger: Optional logger instance
    
    Returns:
        Tuple of (passed: bool, reason: str)
    """
    if logger is None:
        logger = logging.getLogger(__name__)
    
    try:
        if df is None or len(df) < 15:
            reason = "Insufficient data (need at least 15 candles for ATR)"
            logger.warning(f"Candle Range Check: {reason}")
            return False, reason
        
        if 'high' not in df.columns or 'low' not in df.columns:
            reason = "Missing required columns (high, low)"
            logger.warning(f"Candle Range Check: {reason}")
            return False, reason
        
        # Calculate ATR
        atr = calculate_atr(df, period=14)
        if atr is None:
            reason = "Could not calculate ATR(14)"
            logger.warning(f"Candle Range Check: {reason}")
            return False, reason
        
        # Get last candle range
        last_candle = df.iloc[-1]
        candle_range = last_candle['high'] - last_candle['low']
        
        threshold = atr * 4
        passed = candle_range < threshold
        
        reason = f"Candle range=${candle_range:.2f}, ATR(14)=${atr:.2f}, Threshold=${threshold:.2f} (4×ATR)"
        
        if passed:
            logger.info(f"Candle Range Check: PASSED - {reason}")
        else:
            logger.info(f"Candle Range Check: FAILED - {reason}")
        
        return passed, reason
    
    except Exception as e:
        reason = f"Error: {e}"
        logger.error(f"Candle Range Check: {reason}")
        return False, reason


def check_zero_volume_candles(
    df: pd.DataFrame,
    lookback: int = 10,
    max_zeros: int = 2,
    logger: Optional[logging.Logger] = None
) -> Tuple[bool, str]:
    """
    Check if last lookback candles have ≤ max_zeros zero-volume bars.
    
    Args:
        df: DataFrame with OHLCV columns
        lookback: Number of candles to look back (default: 10)
        max_zeros: Maximum allowed zero-volume candles (default: 2)
        logger: Optional logger instance
    
    Returns:
        Tuple of (passed: bool, reason: str)
    """
    if logger is None:
        logger = logging.getLogger(__name__)
    
    try:
        if df is None or len(df) < lookback:
            reason = f"Insufficient data (need {lookback} candles, got {len(df) if df is not None else 0})"
            logger.warning(f"Zero Volume Check: {reason}")
            return False, reason
        
        if 'volume' not in df.columns:
            reason = "Missing 'volume' column"
            logger.warning(f"Zero Volume Check: {reason}")
            return False, reason
        
        # Count zero-volume candles in lookback period
        lookback_volumes = df['volume'].iloc[-lookback:]
        zero_count = (lookback_volumes == 0).sum()
        
        passed = zero_count <= max_zeros
        
        reason = f"Zero-volume candles in last {lookback}: {zero_count}/{max_zeros} allowed"
        
        if passed:
            logger.info(f"Zero Volume Check: PASSED - {reason}")
        else:
            logger.info(f"Zero Volume Check: FAILED - {reason}")
        
        return passed, reason
    
    except Exception as e:
        reason = f"Error: {e}"
        logger.error(f"Zero Volume Check: {reason}")
        return False, reason


def detect_entry_signal(
    df: pd.DataFrame,
    market_filters_passed: bool,
    logger: Optional[logging.Logger] = None
) -> Dict[str, Any]:
    """
    Combine all entry signal checks and return signal result.
    
    All checks must pass for signal = True.
    Market filters must also have passed.
    
    Args:
        df: DataFrame with OHLCV columns
        market_filters_passed: Whether market regime filters passed
        logger: Optional logger instance
    
    Returns:
        Dictionary with:
        - 'signal': True/False
        - 'timestamp': Current timestamp
        - 'checks': Dictionary of check results
        - 'reasons': List of all reasons
        - 'entry_price': Current close price
        - 'atr': Current ATR(14) value
        - 'market_filters_passed': Whether market filters passed
    """
    if logger is None:
        logger = logging.getLogger(__name__)
    
    timestamp = datetime.now()
    
    # Initialize result
    result = {
        'signal': False,
        'timestamp': timestamp,
        'checks': {},
        'reasons': [],
        'entry_price': None,
        'atr': None,
        'market_filters_passed': market_filters_passed
    }
    
    try:
        # Check market filters first
        if not market_filters_passed:
            result['reasons'].append("Market regime filters did not pass")
            logger.warning("Entry Signal Detection: BLOCKED - Market filters failed")
            return result
        
        if df is None or len(df) < 1:
            result['reasons'].append("No data provided")
            logger.warning("Entry Signal Detection: BLOCKED - No data")
            return result
        
        if 'close' not in df.columns:
            result['reasons'].append("Missing 'close' column")
            logger.warning("Entry Signal Detection: BLOCKED - Missing close column")
            return result
        
        # Get entry price and ATR
        result['entry_price'] = float(df['close'].iloc[-1])
        atr = calculate_atr(df, period=14)
        result['atr'] = float(atr) if atr is not None else None
        
        logger.info(f"Entry Signal Detection: Starting checks (Entry Price: ${result['entry_price']:.2f}, ATR: ${result['atr']:.2f if result['atr'] else 'N/A'})")
        
        # Run all checks
        checks = {}
        
        # 1. Price Low Check
        passed, reason = check_price_low(df, lookback_range=(3, 5), logger=logger)
        checks['price_low'] = passed
        result['reasons'].append(f"Price Low: {reason}")
        
        # 2. RSI/BB Check
        passed, reason = check_rsi_or_bb(df, logger=logger)
        checks['rsi_or_bb'] = passed
        result['reasons'].append(f"RSI/BB: {reason}")
        
        # 3. Reversal Candle Check
        passed, reason = check_reversal_candle(df, logger=logger)
        checks['reversal_candle'] = passed
        result['reasons'].append(f"Reversal Candle: {reason}")
        
        # 4. Volume Spike Check
        passed, reason = check_volume_spike(df, logger=logger)
        checks['volume_spike'] = passed
        result['reasons'].append(f"Volume Spike: {reason}")
        
        # 5. Candle Range Check
        passed, reason = check_candle_range(df, logger=logger)
        checks['candle_range'] = passed
        result['reasons'].append(f"Candle Range: {reason}")
        
        # 6. Zero Volume Check
        passed, reason = check_zero_volume_candles(df, lookback=10, max_zeros=2, logger=logger)
        checks['zero_volume'] = passed
        result['reasons'].append(f"Zero Volume: {reason}")
        
        result['checks'] = checks
        
        # All checks must pass
        all_passed = all(checks.values())
        result['signal'] = all_passed
        
        if all_passed:
            logger.info(f"Entry Signal Detection: SIGNAL DETECTED - All checks passed")
            logger.info(f"  Entry Price: ${result['entry_price']:.2f}")
            logger.info(f"  ATR(14): ${result['atr']:.2f if result['atr'] else 'N/A'}")
        else:
            failed_checks = [k for k, v in checks.items() if not v]
            logger.info(f"Entry Signal Detection: NO SIGNAL - Failed checks: {', '.join(failed_checks)}")
        
        return result
    
    except Exception as e:
        result['reasons'].append(f"Error: {e}")
        logger.error(f"Entry Signal Detection: Error - {e}", exc_info=True)
        return result


class EntryManager:
    """
    Manages entry positions and scale-in orders.
    
    Tracks:
    - Active positions per coin (max 1 per coin)
    - Pending scale-in orders
    - 4-hour window for scale-ins
    """
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """
        Initialize EntryManager.
        
        Args:
            logger: Optional logger instance
        """
        self.logger = logger or logging.getLogger(__name__)
        self.positions: Dict[str, Dict[str, Any]] = {}  # symbol -> position info
        self.scale_in_orders: Dict[str, List[Dict[str, Any]]] = defaultdict(list)  # symbol -> list of orders
        self.entry_signals: List[Dict[str, Any]] = []  # History of entry signals
    
    def add_entry_signal(self, symbol: str, signal_data: Dict[str, Any]):
        """
        Add an entry signal to history.
        
        Args:
            symbol: Trading pair symbol
            signal_data: Signal data from detect_entry_signal()
        """
        signal_record = {
            'symbol': symbol,
            'timestamp': signal_data.get('timestamp', datetime.now()),
            'signal': signal_data.get('signal', False),
            'entry_price': signal_data.get('entry_price'),
            'atr': signal_data.get('atr'),
            'checks': signal_data.get('checks', {}),
            'reasons': signal_data.get('reasons', [])
        }
        
        self.entry_signals.append(signal_record)
        self.logger.info(f"Entry Signal recorded for {symbol}: {'SIGNAL' if signal_record['signal'] else 'NO SIGNAL'}")
    
    def can_enter_position(self, symbol: str) -> bool:
        """
        Check if a new position can be entered for a symbol.
        
        Args:
            symbol: Trading pair symbol
        
        Returns:
            True if position can be entered (no active position exists)
        """
        if symbol in self.positions:
            self.logger.debug(f"Cannot enter position for {symbol}: Active position exists")
            return False
        
        return True
    
    def enter_position(
        self,
        symbol: str,
        entry_price: float,
        atr: Optional[float] = None,
        size: Optional[float] = None,
        stop_loss: Optional[float] = None,
        take_profit: Optional[float] = None
    ) -> bool:
        """
        Enter a new position.
        
        Args:
            symbol: Trading pair symbol
            entry_price: Entry price
            atr: ATR value for position sizing
            size: Position size (optional)
            stop_loss: Stop loss price (optional)
            take_profit: Take profit price (optional)
        
        Returns:
            True if position entered successfully, False otherwise
        """
        if not self.can_enter_position(symbol):
            self.logger.warning(f"Cannot enter position for {symbol}: Already has active position")
            return False
        
        position = {
            'symbol': symbol,
            'entry_time': datetime.now(),
            'entry_price': entry_price,
            'atr': atr,
            'size': size,
            'stop_loss': stop_loss,
            'take_profit': take_profit,
            'scale_in_window_start': datetime.now(),
            'scale_in_window_end': datetime.now() + timedelta(hours=4)
        }
        
        self.positions[symbol] = position
        self.logger.info(
            f"Position entered for {symbol}: "
            f"Price=${entry_price:.2f}, Size={size}, "
            f"ATR=${atr:.2f if atr else 'N/A'}, "
            f"Scale-in window: {position['scale_in_window_end']}"
        )
        
        return True
    
    def exit_position(self, symbol: str, exit_price: float) -> Optional[Dict[str, Any]]:
        """
        Exit an active position.
        
        Args:
            symbol: Trading pair symbol
            exit_price: Exit price
        
        Returns:
            Position data if exited, None if no position existed
        """
        if symbol not in self.positions:
            self.logger.warning(f"Cannot exit position for {symbol}: No active position")
            return None
        
        position = self.positions.pop(symbol)
        
        # Calculate P&L if entry price available
        if position.get('entry_price'):
            pnl = (exit_price - position['entry_price']) * (position.get('size', 1))
            pnl_pct = ((exit_price - position['entry_price']) / position['entry_price']) * 100
            position['exit_price'] = exit_price
            position['exit_time'] = datetime.now()
            position['pnl'] = pnl
            position['pnl_pct'] = pnl_pct
        
        # Clear scale-in orders for this symbol
        if symbol in self.scale_in_orders:
            del self.scale_in_orders[symbol]
        
        self.logger.info(
            f"Position exited for {symbol}: "
            f"Entry=${position.get('entry_price', 'N/A'):.2f}, "
            f"Exit=${exit_price:.2f}, "
            f"P&L=${position.get('pnl', 0):.2f} ({position.get('pnl_pct', 0):.2f}%)"
        )
        
        return position
    
    def add_scale_in_order(
        self,
        symbol: str,
        price: float,
        size: float,
        order_type: str = 'limit'
    ) -> bool:
        """
        Add a scale-in order.
        
        Args:
            symbol: Trading pair symbol
            price: Scale-in price
            size: Order size
            order_type: Order type ('limit' or 'market')
        
        Returns:
            True if order added successfully
        """
        if symbol not in self.positions:
            self.logger.warning(f"Cannot add scale-in order for {symbol}: No active position")
            return False
        
        position = self.positions[symbol]
        
        # Check if scale-in window has expired
        if datetime.now() > position['scale_in_window_end']:
            self.logger.warning(f"Cannot add scale-in order for {symbol}: 4-hour window expired")
            return False
        
        order = {
            'symbol': symbol,
            'price': price,
            'size': size,
            'type': order_type,
            'timestamp': datetime.now(),
            'status': 'pending'
        }
        
        self.scale_in_orders[symbol].append(order)
        self.logger.info(
            f"Scale-in order added for {symbol}: "
            f"Price=${price:.2f}, Size={size}, Type={order_type}"
        )
        
        return True
    
    def get_scale_in_orders(self, symbol: str) -> List[Dict[str, Any]]:
        """
        Get pending scale-in orders for a symbol.
        
        Args:
            symbol: Trading pair symbol
        
        Returns:
            List of scale-in orders
        """
        return self.scale_in_orders.get(symbol, [])
    
    def remove_scale_in_order(self, symbol: str, order_index: int) -> bool:
        """
        Remove a scale-in order.
        
        Args:
            symbol: Trading pair symbol
            order_index: Index of order to remove
        
        Returns:
            True if order removed successfully
        """
        if symbol not in self.scale_in_orders:
            return False
        
        if order_index >= len(self.scale_in_orders[symbol]):
            return False
        
        order = self.scale_in_orders[symbol].pop(order_index)
        self.logger.info(f"Scale-in order removed for {symbol}: Price=${order['price']:.2f}")
        
        return True
    
    def check_scale_in_window(self, symbol: str) -> bool:
        """
        Check if scale-in window is still open for a position.
        
        Args:
            symbol: Trading pair symbol
        
        Returns:
            True if window is open, False otherwise
        """
        if symbol not in self.positions:
            return False
        
        position = self.positions[symbol]
        is_open = datetime.now() <= position['scale_in_window_end']
        
        if not is_open:
            self.logger.info(f"Scale-in window expired for {symbol}")
        
        return is_open
    
    def get_active_positions(self) -> Dict[str, Dict[str, Any]]:
        """
        Get all active positions.
        
        Returns:
            Dictionary of active positions
        """
        return self.positions.copy()
    
    def has_position(self, symbol: str) -> bool:
        """
        Check if a position exists for a symbol.
        
        Args:
            symbol: Trading pair symbol
        
        Returns:
            True if position exists
        """
        return symbol in self.positions
    
    def get_position(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Get position data for a symbol.
        
        Args:
            symbol: Trading pair symbol
        
        Returns:
            Position data or None if not found
        """
        return self.positions.get(symbol)
    
    def get_entry_signals_history(self, symbol: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get entry signals history.
        
        Args:
            symbol: Optional symbol to filter by
        
        Returns:
            List of entry signal records
        """
        if symbol is None:
            return self.entry_signals.copy()
        
        return [s for s in self.entry_signals if s.get('symbol') == symbol]

