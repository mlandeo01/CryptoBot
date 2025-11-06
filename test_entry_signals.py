"""
Unit Tests for Entry Signals Module
====================================

Tests all entry signal detection functions and EntryManager class.
"""

import unittest
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from entry_signals import (
    check_price_low,
    check_rsi_or_bb,
    check_reversal_candle,
    check_volume_spike,
    check_candle_range,
    check_zero_volume_candles,
    detect_entry_signal,
    EntryManager
)


def create_sample_ohlcv_data(n: int = 100, base_price: float = 50000) -> pd.DataFrame:
    """Create sample OHLCV data."""
    np.random.seed(42)
    
    prices = []
    current_price = base_price
    
    for i in range(n):
        change = np.random.normal(0, 100)
        current_price = max(100, current_price + change)
        prices.append(current_price)
    
    data = []
    for i, close in enumerate(prices):
        volatility = np.random.uniform(0.98, 1.02)
        high = close * volatility
        low = close / volatility
        open_price = prices[i-1] if i > 0 else close
        volume = np.random.uniform(5000, 15000)
        
        data.append({
            'timestamp': i,
            'open': open_price,
            'high': high,
            'low': low,
            'close': close,
            'volume': volume
        })
    
    return pd.DataFrame(data)


class TestEntrySignals(unittest.TestCase):
    """Test cases for entry signals."""
    
    def setUp(self):
        """Set up test data."""
        logging.basicConfig(level=logging.WARNING)  # Reduce log noise
        self.df = create_sample_ohlcv_data(n=250)
    
    def test_check_price_low(self):
        """Test price low check."""
        # Test with sufficient data
        passed, reason = check_price_low(self.df, lookback_range=(3, 5))
        self.assertIsInstance(passed, bool)
        self.assertIsInstance(reason, str)
        
        # Create data that touches a low
        low_df = self.df.copy()
        # Make current low equal to min of last 5 days
        lookback_lows = low_df['low'].iloc[-6:-1]
        min_low = lookback_lows.min()
        low_df.iloc[-1, low_df.columns.get_loc('low')] = min_low
        low_df.iloc[-1, low_df.columns.get_loc('close')] = min_low + 10
        
        passed, reason = check_price_low(low_df, lookback_range=(3, 5))
        # May or may not pass depending on exact conditions
        
        # Test with insufficient data
        small_df = self.df.head(3)
        passed, reason = check_price_low(small_df, lookback_range=(3, 5))
        self.assertFalse(passed)
    
    def test_check_rsi_or_bb(self):
        """Test RSI or BB check."""
        # Test with sufficient data
        passed, reason = check_rsi_or_bb(self.df)
        self.assertIsInstance(passed, bool)
        self.assertIsInstance(reason, str)
        
        # Test with insufficient data
        small_df = self.df.head(10)
        passed, reason = check_rsi_or_bb(small_df)
        self.assertFalse(passed)
    
    def test_check_reversal_candle(self):
        """Test reversal candle check."""
        # Test with sufficient data
        passed, reason = check_reversal_candle(self.df)
        self.assertIsInstance(passed, bool)
        self.assertIsInstance(reason, str)
        
        # Test with insufficient data
        small_df = self.df.head(1)
        passed, reason = check_reversal_candle(small_df)
        self.assertFalse(passed)
    
    def test_check_volume_spike(self):
        """Test volume spike check."""
        # Test with sufficient data
        passed, reason = check_volume_spike(self.df)
        self.assertIsInstance(passed, bool)
        self.assertIsInstance(reason, str)
        
        # Create data with volume spike
        spike_df = self.df.copy()
        previous_3_avg = spike_df['volume'].iloc[-4:-1].mean()
        spike_df.iloc[-1, spike_df.columns.get_loc('volume')] = previous_3_avg * 2.0
        
        passed, reason = check_volume_spike(spike_df)
        self.assertTrue(passed)
        
        # Test with insufficient data
        small_df = self.df.head(2)
        passed, reason = check_volume_spike(small_df)
        self.assertFalse(passed)
    
    def test_check_candle_range(self):
        """Test candle range check."""
        # Test with sufficient data
        passed, reason = check_candle_range(self.df)
        self.assertIsInstance(passed, bool)
        self.assertIsInstance(reason, str)
        
        # Test with insufficient data
        small_df = self.df.head(10)
        passed, reason = check_candle_range(small_df)
        self.assertFalse(passed)
    
    def test_check_zero_volume_candles(self):
        """Test zero volume candles check."""
        # Test with sufficient data
        passed, reason = check_zero_volume_candles(self.df, lookback=10, max_zeros=2)
        self.assertIsInstance(passed, bool)
        self.assertIsInstance(reason, str)
        
        # Create data with too many zero-volume candles
        zeros_df = self.df.copy()
        zeros_df.iloc[-1, zeros_df.columns.get_loc('volume')] = 0
        zeros_df.iloc[-2, zeros_df.columns.get_loc('volume')] = 0
        zeros_df.iloc[-3, zeros_df.columns.get_loc('volume')] = 0
        
        passed, reason = check_zero_volume_candles(zeros_df, lookback=10, max_zeros=2)
        self.assertFalse(passed)
        
        # Test with insufficient data
        small_df = self.df.head(5)
        passed, reason = check_zero_volume_candles(small_df, lookback=10)
        self.assertFalse(passed)
    
    def test_detect_entry_signal(self):
        """Test entry signal detection."""
        # Test with market filters passed
        result = detect_entry_signal(self.df, market_filters_passed=True)
        
        self.assertIsInstance(result, dict)
        self.assertIn('signal', result)
        self.assertIn('timestamp', result)
        self.assertIn('checks', result)
        self.assertIn('reasons', result)
        self.assertIn('entry_price', result)
        self.assertIn('atr', result)
        self.assertIn('market_filters_passed', result)
        
        # Test with market filters not passed
        result_no_filters = detect_entry_signal(self.df, market_filters_passed=False)
        self.assertFalse(result_no_filters['signal'])
        
        # Test with None data
        result_none = detect_entry_signal(None, market_filters_passed=True)
        self.assertFalse(result_none['signal'])
    
    def test_entry_manager(self):
        """Test EntryManager class."""
        manager = EntryManager()
        
        # Test can_enter_position
        self.assertTrue(manager.can_enter_position('BTC/USDT'))
        
        # Test enter_position
        success = manager.enter_position(
            symbol='BTC/USDT',
            entry_price=50000.0,
            atr=500.0,
            size=1.0
        )
        self.assertTrue(success)
        
        # Test cannot enter duplicate
        self.assertFalse(manager.can_enter_position('BTC/USDT'))
        success_dup = manager.enter_position(
            symbol='BTC/USDT',
            entry_price=51000.0
        )
        self.assertFalse(success_dup)
        
        # Test has_position
        self.assertTrue(manager.has_position('BTC/USDT'))
        self.assertFalse(manager.has_position('ETH/USDT'))
        
        # Test get_position
        position = manager.get_position('BTC/USDT')
        self.assertIsNotNone(position)
        self.assertEqual(position['entry_price'], 50000.0)
        
        # Test add_scale_in_order
        success_order = manager.add_scale_in_order(
            symbol='BTC/USDT',
            price=49000.0,
            size=0.5
        )
        self.assertTrue(success_order)
        
        # Test get_scale_in_orders
        orders = manager.get_scale_in_orders('BTC/USDT')
        self.assertEqual(len(orders), 1)
        
        # Test check_scale_in_window
        is_open = manager.check_scale_in_window('BTC/USDT')
        self.assertTrue(is_open)
        
        # Test exit_position
        position_exit = manager.exit_position('BTC/USDT', exit_price=51000.0)
        self.assertIsNotNone(position_exit)
        self.assertIn('exit_price', position_exit)
        self.assertIn('pnl', position_exit)
        
        # Test scale-in orders cleared after exit
        orders_after = manager.get_scale_in_orders('BTC/USDT')
        self.assertEqual(len(orders_after), 0)
        
        # Test cannot add scale-in without position
        success_no_pos = manager.add_scale_in_order(
            symbol='ETH/USDT',
            price=3000.0,
            size=1.0
        )
        self.assertFalse(success_no_pos)
    
    def test_entry_manager_scale_in_window(self):
        """Test scale-in window expiration."""
        manager = EntryManager()
        
        # Enter position
        manager.enter_position(
            symbol='BTC/USDT',
            entry_price=50000.0,
            atr=500.0
        )
        
        # Manually expire the window
        position = manager.positions['BTC/USDT']
        position['scale_in_window_end'] = datetime.now() - timedelta(hours=1)
        
        # Try to add scale-in order
        success = manager.add_scale_in_order(
            symbol='BTC/USDT',
            price=49000.0,
            size=0.5
        )
        self.assertFalse(success)
    
    def test_entry_manager_add_entry_signal(self):
        """Test adding entry signals to history."""
        manager = EntryManager()
        
        signal_data = {
            'signal': True,
            'timestamp': datetime.now(),
            'entry_price': 50000.0,
            'atr': 500.0,
            'checks': {'price_low': True},
            'reasons': ['Test reason']
        }
        
        manager.add_entry_signal('BTC/USDT', signal_data)
        
        history = manager.get_entry_signals_history()
        self.assertEqual(len(history), 1)
        
        history_symbol = manager.get_entry_signals_history('BTC/USDT')
        self.assertEqual(len(history_symbol), 1)
        
        history_other = manager.get_entry_signals_history('ETH/USDT')
        self.assertEqual(len(history_other), 0)
    
    def test_edge_cases(self):
        """Test edge cases."""
        # Empty DataFrame
        empty_df = pd.DataFrame()
        passed, reason = check_price_low(empty_df)
        self.assertFalse(passed)
        
        # DataFrame with missing columns
        df_no_close = self.df.drop(columns=['close'])
        result = detect_entry_signal(df_no_close, market_filters_passed=True)
        self.assertFalse(result['signal'])


if __name__ == '__main__':
    unittest.main()

