"""
Exit Manager Module
===================

Handles all exit conditions for open trades including take profit levels,
stop loss, breakeven stops, time-based exits, and daily close exits.
"""

import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta, time
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, asdict
from enum import Enum


class ExitReason(Enum):
    """Exit reason enumeration."""
    TP1_HIT = "TP1 Hit - 50% closed"
    TP2_HIT = "TP2 Hit - Remaining closed"
    STOP_LOSS_HIT = "Stop Loss Hit"
    BREAKEVEN_STOP_HIT = "Breakeven Stop Hit"
    TIME_BASED_20H = "20 Hours - No profit - Moved to breakeven"
    TIME_BASED_48H = "48 Hours - No profit - Closed at market"
    DAILY_CLOSE = "Daily Close (23:00-00:00 UTC)"


@dataclass
class Trade:
    """
    Trade data structure.
    
    Attributes:
        symbol: Trading pair symbol
        entry_price: Entry price
        entry_time: Entry timestamp
        size: Total position size
        stop_loss: Initial stop loss price
        atr: ATR value at entry
        tp1_price: Take profit 1 (entry + 1× ATR)
        tp2_price: Take profit 2 (entry + 2× ATR)
        breakeven_triggered: Whether breakeven stop has been triggered
        remaining_size: Remaining position size (after TP1 partial close)
        current_stop_loss: Current stop loss (may be updated to breakeven)
    """
    symbol: str
    entry_price: float
    entry_time: datetime
    size: float
    stop_loss: float
    atr: float
    tp1_price: float
    tp2_price: float
    breakeven_triggered: bool = False
    remaining_size: float = None
    current_stop_loss: float = None
    
    def __post_init__(self):
        """Initialize calculated fields."""
        if self.remaining_size is None:
            self.remaining_size = self.size
        if self.current_stop_loss is None:
            self.current_stop_loss = self.stop_loss
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert trade to dictionary."""
        return {
            'symbol': self.symbol,
            'entry_price': self.entry_price,
            'entry_time': self.entry_time.isoformat() if isinstance(self.entry_time, datetime) else self.entry_time,
            'size': self.size,
            'stop_loss': self.stop_loss,
            'atr': self.atr,
            'tp1_price': self.tp1_price,
            'tp2_price': self.tp2_price,
            'breakeven_triggered': self.breakeven_triggered,
            'remaining_size': self.remaining_size,
            'current_stop_loss': self.current_stop_loss
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Trade':
        """Create Trade from dictionary."""
        # Convert entry_time back to datetime if it's a string
        if isinstance(data.get('entry_time'), str):
            data['entry_time'] = datetime.fromisoformat(data['entry_time'])
        
        return cls(**data)


class ExitManager:
    """
    Manages exit conditions for all open trades.
    
    Handles:
    - Take profit levels (TP1: 50% close, TP2: remainder)
    - Stop loss exits
    - Breakeven stop updates and exits
    - Time-based exits (20h breakeven, 48h market close)
    - Daily close exits (23:00-00:00 UTC)
    """
    
    def __init__(
        self,
        trades_log_file: str = "trades_log.csv",
        logger: Optional[logging.Logger] = None
    ):
        """
        Initialize ExitManager.
        
        Args:
            trades_log_file: Path to CSV file for logging closed trades
            logger: Optional logger instance
        """
        self.trades_log_file = trades_log_file
        self.logger = logger or logging.getLogger(__name__)
        self.closed_trades: List[Dict[str, Any]] = []
        
        # Create trades log file if it doesn't exist
        self._initialize_trades_log()
        
        self.logger.info("ExitManager initialized")
    
    def _initialize_trades_log(self):
        """Initialize trades log CSV file with headers."""
        if not Path(self.trades_log_file).exists():
            df = pd.DataFrame(columns=[
                'timestamp', 'symbol', 'entry_price', 'exit_price',
                'size', 'pnl_pct', 'pnl_usd', 'reason'
            ])
            Path(self.trades_log_file).parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(self.trades_log_file, index=False)
            self.logger.info(f"Initialized trades log: {self.trades_log_file}")
    
    def check_take_profit(
        self,
        trade: Trade,
        current_price: float,
        current_high: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Check take profit levels and execute partial/full exits.
        
        TP1: Close 50% of position, trigger breakeven stop
        TP2: Close remaining position
        
        Args:
            trade: Trade object
            current_price: Current price (or last candle close)
            current_high: Current high price (for checking if TP was hit)
        
        Returns:
            Dictionary with action details
        """
        price_to_check = current_high if current_high is not None else current_price
        
        action = {
            'action': None,
            'close_size': 0.0,
            'close_price': current_price,
            'reason': None,
            'pnl': 0.0,
            'pnl_pct': 0.0
        }
        
        try:
            # Check TP2 first (highest target)
            if price_to_check >= trade.tp2_price and trade.remaining_size > 0:
                # Close remaining position at TP2
                close_size = trade.remaining_size
                close_price = trade.tp2_price
                pnl = (close_price - trade.entry_price) * close_size
                pnl_pct = ((close_price - trade.entry_price) / trade.entry_price) * 100
                
                action = {
                    'action': 'close_all',
                    'close_size': close_size,
                    'close_price': close_price,
                    'reason': ExitReason.TP2_HIT.value,
                    'pnl': pnl,
                    'pnl_pct': pnl_pct,
                    'tp_level': 'TP2'
                }
                
                self.logger.info(
                    f"TP2 Hit for {trade.symbol}: Closing {close_size:.6f} at ${close_price:.2f}, "
                    f"P&L=${pnl:.2f} ({pnl_pct:.2f}%)"
                )
            
            # Check TP1 if TP2 not hit and position not yet partially closed
            elif price_to_check >= trade.tp1_price and trade.remaining_size >= trade.size * 0.99:
                # Close 50% at TP1
                close_size = trade.size * 0.5
                close_price = trade.tp1_price
                pnl = (close_price - trade.entry_price) * close_size
                pnl_pct = ((close_price - trade.entry_price) / trade.entry_price) * 100
                
                action = {
                    'action': 'close_partial',
                    'close_size': close_size,
                    'close_price': close_price,
                    'reason': ExitReason.TP1_HIT.value,
                    'pnl': pnl,
                    'pnl_pct': pnl_pct,
                    'tp_level': 'TP1',
                    'trigger_breakeven': True
                }
                
                self.logger.info(
                    f"TP1 Hit for {trade.symbol}: Closing 50% ({close_size:.6f}) at ${close_price:.2f}, "
                    f"P&L=${pnl:.2f} ({pnl_pct:.2f}%), Triggering breakeven stop"
                )
        
        except Exception as e:
            self.logger.error(f"Error checking take profit for {trade.symbol}: {e}")
            action['error'] = str(e)
        
        return action
    
    def check_stop_loss(
        self,
        trade: Trade,
        current_price: float,
        current_low: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Check stop loss and execute exit if hit.
        
        Args:
            trade: Trade object
            current_price: Current price (or last candle close)
            current_low: Current low price (for checking if SL was hit)
        
        Returns:
            Dictionary with action details
        """
        price_to_check = current_low if current_low is not None else current_price
        
        action = {
            'action': None,
            'close_size': 0.0,
            'close_price': current_price,
            'reason': None,
            'pnl': 0.0,
            'pnl_pct': 0.0
        }
        
        try:
            # Check if stop loss was hit
            if price_to_check <= trade.current_stop_loss:
                close_size = trade.remaining_size
                close_price = trade.current_stop_loss
                pnl = (close_price - trade.entry_price) * close_size
                pnl_pct = ((close_price - trade.entry_price) / trade.entry_price) * 100
                
                # Determine which stop loss was hit
                if trade.breakeven_triggered and trade.current_stop_loss >= trade.entry_price:
                    reason = ExitReason.BREAKEVEN_STOP_HIT.value
                else:
                    reason = ExitReason.STOP_LOSS_HIT.value
                
                action = {
                    'action': 'close_all',
                    'close_size': close_size,
                    'close_price': close_price,
                    'reason': reason,
                    'pnl': pnl,
                    'pnl_pct': pnl_pct,
                    'stop_type': 'breakeven' if trade.breakeven_triggered else 'initial'
                }
                
                self.logger.info(
                    f"Stop Loss Hit for {trade.symbol}: Closing {close_size:.6f} at ${close_price:.2f}, "
                    f"P&L=${pnl:.2f} ({pnl_pct:.2f}%), Type: {action['stop_type']}"
                )
        
        except Exception as e:
            self.logger.error(f"Error checking stop loss for {trade.symbol}: {e}")
            action['error'] = str(e)
        
        return action
    
    def update_breakeven_stop(
        self,
        trade: Trade,
        current_price: float,
        candle_high: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Update stop loss to breakeven if profit >= 0.75× ATR.
        
        Args:
            trade: Trade object
            current_price: Current price (or last candle close)
            candle_high: High of last closed candle
        
        Returns:
            Dictionary with update details
        """
        update = {
            'updated': False,
            'old_stop': trade.current_stop_loss,
            'new_stop': trade.current_stop_loss,
            'reason': None
        }
        
        try:
            # Only update if breakeven not already triggered
            if trade.breakeven_triggered:
                return update
            
            # Check if profit >= 0.75× ATR
            price_to_check = candle_high if candle_high is not None else current_price
            profit = price_to_check - trade.entry_price
            profit_threshold = 0.75 * trade.atr
            
            if profit >= profit_threshold:
                # Move stop to entry price (breakeven)
                old_stop = trade.current_stop_loss
                trade.current_stop_loss = trade.entry_price
                trade.breakeven_triggered = True
                
                update = {
                    'updated': True,
                    'old_stop': old_stop,
                    'new_stop': trade.entry_price,
                    'reason': f"Profit {profit:.2f} >= 0.75×ATR ({profit_threshold:.2f})"
                }
                
                self.logger.info(
                    f"Breakeven Stop Triggered for {trade.symbol}: "
                    f"Stop moved from ${old_stop:.2f} to ${trade.entry_price:.2f} "
                    f"(Profit: ${profit:.2f} >= ${profit_threshold:.2f})"
                )
        
        except Exception as e:
            self.logger.error(f"Error updating breakeven stop for {trade.symbol}: {e}")
            update['error'] = str(e)
        
        return update
    
    def check_time_based_exits(
        self,
        trade: Trade,
        current_time: datetime
    ) -> Dict[str, Any]:
        """
        Check time-based exit conditions.
        
        - 20 hours: Move stop to breakeven if no profit
        - 48 hours: Close at market if no profit
        
        Args:
            trade: Trade object
            current_time: Current timestamp
        
        Returns:
            Dictionary with action details
        """
        action = {
            'action': None,
            'close_size': 0.0,
            'close_price': None,
            'reason': None,
            'pnl': 0.0,
            'pnl_pct': 0.0
        }
        
        try:
            # Calculate trade duration
            duration = current_time - trade.entry_time
            duration_hours = duration.total_seconds() / 3600
            
            # Check if position is profitable
            # Note: We need current price, but for time-based exits we check if breakeven is triggered
            # If breakeven is triggered, position has seen profit
            has_profit = trade.breakeven_triggered
            
            # 48 hours with no profit: close at market
            if duration_hours >= 48 and not has_profit:
                # Note: We'll need current price, but for now we'll mark it
                # The actual close price will be set when processing
                close_size = trade.remaining_size
                
                action = {
                    'action': 'close_all',
                    'close_size': close_size,
                    'close_price': None,  # Will be set to market price
                    'reason': ExitReason.TIME_BASED_48H.value,
                    'pnl': 0.0,  # Will be calculated with actual price
                    'pnl_pct': 0.0,
                    'duration_hours': duration_hours
                }
                
                self.logger.warning(
                    f"Time-based Exit (48h) for {trade.symbol}: "
                    f"Trade open for {duration_hours:.1f} hours with no profit - Closing at market"
                )
            
            # 20 hours with no profit: move stop to breakeven
            elif duration_hours >= 20 and not has_profit and not trade.breakeven_triggered:
                old_stop = trade.current_stop_loss
                trade.current_stop_loss = trade.entry_price
                trade.breakeven_triggered = True
                
                action = {
                    'action': 'move_to_breakeven',
                    'old_stop': old_stop,
                    'new_stop': trade.entry_price,
                    'reason': ExitReason.TIME_BASED_20H.value,
                    'duration_hours': duration_hours
                }
                
                self.logger.info(
                    f"Time-based Stop Update (20h) for {trade.symbol}: "
                    f"Trade open for {duration_hours:.1f} hours with no profit - "
                    f"Moving stop to breakeven (${old_stop:.2f} → ${trade.entry_price:.2f})"
                )
        
        except Exception as e:
            self.logger.error(f"Error checking time-based exits for {trade.symbol}: {e}")
            action['error'] = str(e)
        
        return action
    
    def check_daily_close_exit(self, current_time: datetime) -> bool:
        """
        Check if within daily close window (23:00-00:00 UTC).
        
        Args:
            current_time: Current timestamp
        
        Returns:
            True if within daily close window
        """
        # Convert to UTC if needed
        if current_time.tzinfo is None:
            # Assume UTC if no timezone info
            utc_time = current_time
        else:
            utc_time = current_time.astimezone(tz=None).replace(tzinfo=None)
        
        current_utc_time = utc_time.time()
        
        # Check if between 23:00 and 00:00 UTC
        # This covers the hour before midnight
        close_window_start = time(23, 0)
        close_window_end = time(0, 0)
        
        in_window = current_utc_time >= close_window_start or current_utc_time < close_window_end
        
        if in_window:
            self.logger.info(f"Daily close window active: {current_utc_time}")
        
        return in_window
    
    def process_all_exits(
        self,
        trades_list: List[Trade],
        current_prices: Dict[str, Dict[str, float]],
        current_time: datetime,
        candle_data: Optional[Dict[str, Dict[str, float]]] = None
    ) -> List[Dict[str, Any]]:
        """
        Process all exit conditions for all open trades.
        
        Checks in order:
        1. Take Profit (TP1, TP2)
        2. Stop Loss
        3. Breakeven stop update
        4. Time-based exits
        5. Daily close exit
        
        Args:
            trades_list: List of open Trade objects
            current_prices: Dict of {symbol: {'close': price, 'high': high, 'low': low}}
            current_time: Current timestamp
            candle_data: Optional dict with OHLC data per symbol
        
        Returns:
            List of exit orders to execute
        """
        exit_orders = []
        
        # Check daily close first (affects all trades)
        daily_close_active = self.check_daily_close_exit(current_time)
        
        for trade in trades_list:
            try:
                if trade.symbol not in current_prices:
                    self.logger.warning(f"No price data for {trade.symbol}, skipping exit checks")
                    continue
                
                price_data = current_prices[trade.symbol]
                current_price = price_data.get('close', price_data.get('price', 0))
                current_high = price_data.get('high', current_price)
                current_low = price_data.get('low', current_price)
                
                # Get candle data if available
                candle_info = candle_data.get(trade.symbol, {}) if candle_data else {}
                candle_high = candle_info.get('high', current_high)
                candle_low = candle_info.get('low', current_low)
                
                # 1. Check Take Profit (highest priority)
                tp_action = self.check_take_profit(trade, current_price, current_high)
                if tp_action['action']:
                    if tp_action['action'] == 'close_all':
                        # Full exit - remove from trades list
                        exit_orders.append({
                            'symbol': trade.symbol,
                            'action': 'close',
                            'size': tp_action['close_size'],
                            'price': tp_action['close_price'],
                            'reason': tp_action['reason'],
                            'pnl': tp_action['pnl'],
                            'pnl_pct': tp_action['pnl_pct'],
                            'trade': trade
                        })
                        continue  # Trade fully closed, skip other checks
                    elif tp_action['action'] == 'close_partial':
                        # Partial exit at TP1
                        trade.remaining_size -= tp_action['close_size']
                        if tp_action.get('trigger_breakeven'):
                            trade.breakeven_triggered = True
                            trade.current_stop_loss = trade.entry_price
                        
                        exit_orders.append({
                            'symbol': trade.symbol,
                            'action': 'close_partial',
                            'size': tp_action['close_size'],
                            'price': tp_action['close_price'],
                            'reason': tp_action['reason'],
                            'pnl': tp_action['pnl'],
                            'pnl_pct': tp_action['pnl_pct'],
                            'trade': trade
                        })
                        # Continue to check other conditions
                
                # 2. Check Stop Loss
                sl_action = self.check_stop_loss(trade, current_price, current_low)
                if sl_action['action'] == 'close_all':
                    exit_orders.append({
                        'symbol': trade.symbol,
                        'action': 'close',
                        'size': sl_action['close_size'],
                        'price': sl_action['close_price'],
                        'reason': sl_action['reason'],
                        'pnl': sl_action['pnl'],
                        'pnl_pct': sl_action['pnl_pct'],
                        'trade': trade
                    })
                    continue
                
                # 3. Update breakeven stop (if profit threshold reached)
                breakeven_update = self.update_breakeven_stop(trade, current_price, candle_high)
                if breakeven_update['updated']:
                    # Log the update but don't create exit order
                    pass
                
                # 4. Check time-based exits
                time_action = self.check_time_based_exits(trade, current_time)
                if time_action['action'] == 'close_all':
                    # Use current price for market close
                    close_price = current_price
                    close_size = trade.remaining_size
                    pnl = (close_price - trade.entry_price) * close_size
                    pnl_pct = ((close_price - trade.entry_price) / trade.entry_price) * 100
                    
                    exit_orders.append({
                        'symbol': trade.symbol,
                        'action': 'close',
                        'size': close_size,
                        'price': close_price,
                        'reason': time_action['reason'],
                        'pnl': pnl,
                        'pnl_pct': pnl_pct,
                        'trade': trade
                    })
                    continue
                
                # 5. Check daily close exit
                if daily_close_active:
                    close_price = current_price
                    close_size = trade.remaining_size
                    pnl = (close_price - trade.entry_price) * close_size
                    pnl_pct = ((close_price - trade.entry_price) / trade.entry_price) * 100
                    
                    exit_orders.append({
                        'symbol': trade.symbol,
                        'action': 'close',
                        'size': close_size,
                        'price': close_price,
                        'reason': ExitReason.DAILY_CLOSE.value,
                        'pnl': pnl,
                        'pnl_pct': pnl_pct,
                        'trade': trade
                    })
                    self.logger.info(
                        f"Daily Close Exit for {trade.symbol}: Closing {close_size:.6f} at ${close_price:.2f}"
                    )
            
            except Exception as e:
                self.logger.error(f"Error processing exits for {trade.symbol}: {e}", exc_info=True)
        
        return exit_orders
    
    def calculate_realized_pnl(
        self,
        trade: Trade,
        exit_price: float,
        exit_size: float
    ) -> Dict[str, float]:
        """
        Calculate realized P&L for a trade exit.
        
        Args:
            trade: Trade object
            exit_price: Exit price
            exit_size: Size being closed
        
        Returns:
            Dictionary with P&L metrics
        """
        pnl = (exit_price - trade.entry_price) * exit_size
        pnl_pct = ((exit_price - trade.entry_price) / trade.entry_price) * 100
        
        return {
            'pnl': pnl,
            'pnl_pct': pnl_pct,
            'exit_price': exit_price,
            'exit_size': exit_size,
            'entry_price': trade.entry_price
        }
    
    def log_closed_trade(
        self,
        trade: Trade,
        exit_price: float,
        exit_size: float,
        reason: str,
        pnl: float,
        pnl_pct: float,
        timestamp: Optional[datetime] = None
    ):
        """
        Log closed trade to CSV file.
        
        Args:
            trade: Trade object
            exit_price: Exit price
            exit_size: Size closed
            reason: Exit reason
            pnl: Profit/loss in USD
            pnl_pct: Profit/loss percentage
            timestamp: Exit timestamp (defaults to now)
        """
        if timestamp is None:
            timestamp = datetime.now()
        
        trade_record = {
            'timestamp': timestamp.isoformat(),
            'symbol': trade.symbol,
            'entry_price': trade.entry_price,
            'exit_price': exit_price,
            'size': exit_size,
            'pnl_pct': pnl_pct,
            'pnl_usd': pnl,
            'reason': reason
        }
        
        self.closed_trades.append(trade_record)
        
        # Append to CSV file
        try:
            df = pd.DataFrame([trade_record])
            df.to_csv(
                self.trades_log_file,
                mode='a',
                header=not Path(self.trades_log_file).exists(),
                index=False
            )
            
            self.logger.info(
                f"Logged closed trade: {trade.symbol} - "
                f"Entry=${trade.entry_price:.2f}, Exit=${exit_price:.2f}, "
                f"Size={exit_size:.6f}, P&L=${pnl:.2f} ({pnl_pct:.2f}%), "
                f"Reason: {reason}"
            )
        
        except Exception as e:
            self.logger.error(f"Error logging closed trade: {e}")


def calculate_weighted_entry(
    entry1_price: float,
    entry1_size: float,
    entry2_price: float,
    entry2_size: float
) -> float:
    """
    Calculate weighted average entry price for multiple entries.
    
    Formula:
    weighted_entry = (entry1_price × entry1_size + entry2_price × entry2_size) / (entry1_size + entry2_size)
    
    Args:
        entry1_price: First entry price
        entry1_size: First entry size
        entry2_price: Second entry price
        entry2_size: Second entry size
    
    Returns:
        Weighted average entry price
    """
    total_size = entry1_size + entry2_size
    
    if total_size == 0:
        return 0.0
    
    weighted_price = (entry1_price * entry1_size + entry2_price * entry2_size) / total_size
    
    return float(weighted_price)

