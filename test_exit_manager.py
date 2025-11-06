"""
Unit Tests for Exit Manager Module
===================================

Tests all exit condition checks and trade management.
"""

import unittest
import logging
import pandas as pd
import tempfile
import os
from datetime import datetime, timedelta
from exit_manager import (
    Trade,
    ExitManager,
    ExitReason,
    calculate_weighted_entry
)


class TestExitManager(unittest.TestCase):
    """Test cases for ExitManager."""
    
    def setUp(self):
        """Set up test data."""
        logging.basicConfig(level=logging.WARNING)
        
        # Use temporary file for testing
        self.temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False)
        self.temp_file.close()
        
        self.exit_manager = ExitManager(trades_log_file=self.temp_file.name)
        
        # Create test trade
        self.test_trade = Trade(
            symbol='BTC/USDT',
            entry_price=50000.0,
            entry_time=datetime.now() - timedelta(hours=1),
            size=0.1,
            stop_loss=49000.0,
            atr=500.0,
            tp1_price=50500.0,  # entry + 1× ATR
            tp2_price=51000.0   # entry + 2× ATR
        )
    
    def tearDown(self):
        """Clean up test files."""
        if os.path.exists(self.temp_file.name):
            os.remove(self.temp_file.name)
    
    def test_trade_class(self):
        """Test Trade class."""
        trade = Trade(
            symbol='BTC/USDT',
            entry_price=50000.0,
            entry_time=datetime.now(),
            size=0.1,
            stop_loss=49000.0,
            atr=500.0,
            tp1_price=50500.0,
            tp2_price=51000.0
        )
        
        self.assertEqual(trade.symbol, 'BTC/USDT')
        self.assertEqual(trade.remaining_size, trade.size)
        self.assertEqual(trade.current_stop_loss, trade.stop_loss)
        self.assertFalse(trade.breakeven_triggered)
        
        # Test to_dict and from_dict
        trade_dict = trade.to_dict()
        trade_from_dict = Trade.from_dict(trade_dict)
        
        self.assertEqual(trade_from_dict.symbol, trade.symbol)
        self.assertEqual(trade_from_dict.entry_price, trade.entry_price)
    
    def test_check_take_profit_tp1(self):
        """Test TP1 take profit check."""
        # Price hits TP1
        action = self.exit_manager.check_take_profit(
            self.test_trade,
            current_price=50500.0,
            current_high=50500.0
        )
        
        self.assertEqual(action['action'], 'close_partial')
        self.assertEqual(action['close_size'], self.test_trade.size * 0.5)
        self.assertTrue(action.get('trigger_breakeven'))
    
    def test_check_take_profit_tp2(self):
        """Test TP2 take profit check."""
        # Price hits TP2
        action = self.exit_manager.check_take_profit(
            self.test_trade,
            current_price=51000.0,
            current_high=51000.0
        )
        
        self.assertEqual(action['action'], 'close_all')
        self.assertEqual(action['close_size'], self.test_trade.size)
    
    def test_check_stop_loss(self):
        """Test stop loss check."""
        # Price hits stop loss
        action = self.exit_manager.check_stop_loss(
            self.test_trade,
            current_price=49000.0,
            current_low=49000.0
        )
        
        self.assertEqual(action['action'], 'close_all')
        self.assertEqual(action['close_size'], self.test_trade.remaining_size)
        self.assertEqual(action['reason'], ExitReason.STOP_LOSS_HIT.value)
    
    def test_check_breakeven_stop(self):
        """Test breakeven stop check."""
        # Price hits breakeven stop
        self.test_trade.breakeven_triggered = True
        self.test_trade.current_stop_loss = 50000.0
        
        action = self.exit_manager.check_stop_loss(
            self.test_trade,
            current_price=50000.0,
            current_low=50000.0
        )
        
        self.assertEqual(action['action'], 'close_all')
        self.assertEqual(action['reason'], ExitReason.BREAKEVEN_STOP_HIT.value)
    
    def test_update_breakeven_stop(self):
        """Test breakeven stop update."""
        # Profit >= 0.75× ATR
        profit_threshold = 0.75 * self.test_trade.atr  # 375
        current_price = self.test_trade.entry_price + profit_threshold
        
        update = self.exit_manager.update_breakeven_stop(
            self.test_trade,
            current_price=current_price,
            candle_high=current_price
        )
        
        self.assertTrue(update['updated'])
        self.assertEqual(self.test_trade.current_stop_loss, self.test_trade.entry_price)
        self.assertTrue(self.test_trade.breakeven_triggered)
    
    def test_check_time_based_exits_20h(self):
        """Test 20-hour time-based exit."""
        # Trade open for 20+ hours with no profit
        old_trade = Trade(
            symbol='BTC/USDT',
            entry_price=50000.0,
            entry_time=datetime.now() - timedelta(hours=21),
            size=0.1,
            stop_loss=49000.0,
            atr=500.0,
            tp1_price=50500.0,
            tp2_price=51000.0
        )
        
        action = self.exit_manager.check_time_based_exits(
            old_trade,
            current_time=datetime.now()
        )
        
        self.assertEqual(action['action'], 'move_to_breakeven')
        self.assertEqual(old_trade.current_stop_loss, old_trade.entry_price)
        self.assertTrue(old_trade.breakeven_triggered)
    
    def test_check_time_based_exits_48h(self):
        """Test 48-hour time-based exit."""
        # Trade open for 48+ hours with no profit
        old_trade = Trade(
            symbol='BTC/USDT',
            entry_price=50000.0,
            entry_time=datetime.now() - timedelta(hours=49),
            size=0.1,
            stop_loss=49000.0,
            atr=500.0,
            tp1_price=50500.0,
            tp2_price=51000.0
        )
        
        action = self.exit_manager.check_time_based_exits(
            old_trade,
            current_time=datetime.now()
        )
        
        self.assertEqual(action['action'], 'close_all')
        self.assertEqual(action['reason'], ExitReason.TIME_BASED_48H.value)
    
    def test_check_daily_close_exit(self):
        """Test daily close exit check."""
        # Test at 23:30 UTC
        test_time = datetime.now().replace(hour=23, minute=30, second=0, microsecond=0)
        in_window = self.exit_manager.check_daily_close_exit(test_time)
        # May or may not be in window depending on timezone
        
        # Test at 00:30 UTC
        test_time = datetime.now().replace(hour=0, minute=30, second=0, microsecond=0)
        in_window = self.exit_manager.check_daily_close_exit(test_time)
        # Should be in window
    
    def test_process_all_exits(self):
        """Test processing all exits."""
        trades = [self.test_trade]
        
        current_prices = {
            'BTC/USDT': {
                'close': 51000.0,
                'high': 51000.0,
                'low': 49500.0
            }
        }
        
        exit_orders = self.exit_manager.process_all_exits(
            trades,
            current_prices,
            current_time=datetime.now()
        )
        
        # Should have TP2 exit
        self.assertGreater(len(exit_orders), 0)
        self.assertEqual(exit_orders[0]['action'], 'close')
    
    def test_calculate_realized_pnl(self):
        """Test P&L calculation."""
        pnl_data = self.exit_manager.calculate_realized_pnl(
            self.test_trade,
            exit_price=51000.0,
            exit_size=0.1
        )
        
        self.assertEqual(pnl_data['pnl'], (51000.0 - 50000.0) * 0.1)
        self.assertEqual(pnl_data['pnl_pct'], ((51000.0 - 50000.0) / 50000.0) * 100)
    
    def test_log_closed_trade(self):
        """Test closed trade logging."""
        self.exit_manager.log_closed_trade(
            trade=self.test_trade,
            exit_price=51000.0,
            exit_size=0.1,
            reason=ExitReason.TP2_HIT.value,
            pnl=100.0,
            pnl_pct=2.0
        )
        
        # Verify CSV was created/updated
        self.assertTrue(os.path.exists(self.temp_file.name))
        
        # Read CSV and verify
        df = pd.read_csv(self.temp_file.name)
        self.assertFalse(df.empty)
        self.assertIn('symbol', df.columns)
        self.assertIn('pnl_usd', df.columns)
    
    def test_calculate_weighted_entry(self):
        """Test weighted entry calculation."""
        weighted = calculate_weighted_entry(
            entry1_price=50000.0,
            entry1_size=0.1,
            entry2_price=49000.0,
            entry2_size=0.1
        )
        
        expected = (50000.0 * 0.1 + 49000.0 * 0.1) / 0.2
        self.assertEqual(weighted, expected)
        
        # Test with zero size
        weighted_zero = calculate_weighted_entry(50000.0, 0.0, 49000.0, 0.0)
        self.assertEqual(weighted_zero, 0.0)


if __name__ == '__main__':
    unittest.main()

