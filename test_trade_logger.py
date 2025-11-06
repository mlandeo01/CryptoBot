"""
Unit Tests for Trade Logger Module
===================================

Tests all trade logging functionality.
"""

import unittest
import logging
import pandas as pd
import tempfile
import os
from datetime import datetime, timedelta
from trade_logger import TradeLogger


class TestTradeLogger(unittest.TestCase):
    """Test cases for TradeLogger."""
    
    def setUp(self):
        """Set up test data."""
        logging.basicConfig(level=logging.WARNING)
        
        # Use temporary directory for testing
        self.temp_dir = tempfile.mkdtemp()
        self.logger = TradeLogger(data_dir=self.temp_dir)
    
    def tearDown(self):
        """Clean up test files."""
        import shutil
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
    
    def test_log_trade_entry(self):
        """Test trade entry logging."""
        success = self.logger.log_trade_entry(
            symbol='BTC/USDT',
            entry_price=50000.0,
            size=0.1,
            stop_loss=49000.0,
            atr=500.0
        )
        
        self.assertTrue(success)
        
        # Verify file was created
        self.assertTrue(self.logger.trades_open_file.exists())
        
        # Read and verify
        df = pd.read_csv(self.logger.trades_open_file)
        self.assertEqual(len(df), 1)
        self.assertEqual(df.iloc[0]['symbol'], 'BTC/USDT')
        self.assertEqual(df.iloc[0]['entry_price'], 50000.0)
    
    def test_log_trade_exit(self):
        """Test trade exit logging."""
        # First log an entry
        entry_time = datetime.utcnow() - timedelta(hours=2)
        self.logger.log_trade_entry(
            symbol='BTC/USDT',
            entry_price=50000.0,
            size=0.1,
            stop_loss=49000.0,
            atr=500.0,
            timestamp=entry_time
        )
        
        # Then log exit
        exit_time = datetime.utcnow()
        success = self.logger.log_trade_exit(
            symbol='BTC/USDT',
            exit_price=51000.0,
            pnl_pct=2.0,
            pnl_usd=100.0,
            reason='TP2 Hit',
            timestamp=exit_time,
            entry_timestamp=entry_time,
            entry_price=50000.0,
            size=0.1,
            stop_loss=49000.0
        )
        
        self.assertTrue(success)
        
        # Verify trade moved from open to closed
        open_trades = self.logger.get_open_trades()
        self.assertEqual(len(open_trades), 0)
        
        closed_trades = self.logger.get_closed_trades()
        self.assertEqual(len(closed_trades), 1)
        self.assertEqual(closed_trades.iloc[0]['symbol'], 'BTC/USDT')
        self.assertEqual(closed_trades.iloc[0]['pnl_usd'], 100.0)
        self.assertIn('rr_ratio', closed_trades.columns)
    
    def test_log_signal(self):
        """Test signal logging."""
        success = self.logger.log_signal(
            symbol='BTC/USDT',
            signal_type='entry_signal',
            passed_filters=['adx_filter', 'ema_trend_filter'],
            reasons={'adx_filter': 'ADX < 25', 'signal': 'Entry signal detected'},
            signal_accepted=True,
            entry_price=50000.0,
            atr=500.0,
            calculated_size=0.1
        )
        
        self.assertTrue(success)
        
        # Verify signal was logged
        signals = self.logger.get_signals()
        self.assertEqual(len(signals), 1)
        self.assertEqual(signals.iloc[0]['symbol'], 'BTC/USDT')
        self.assertTrue(signals.iloc[0]['signal_accepted'])
    
    def test_generate_daily_summary(self):
        """Test daily summary generation."""
        # Create some test trades
        today = datetime.utcnow()
        
        for i in range(3):
            entry_time = today - timedelta(hours=2)
            exit_time = today
            self.logger.log_trade_exit(
                symbol=f'COIN{i}/USDT',
                exit_price=100.0 + i,
                pnl_pct=1.0 + i,
                pnl_usd=10.0 + i,
                reason='TP1 Hit',
                timestamp=exit_time,
                entry_timestamp=entry_time,
                entry_price=100.0,
                size=0.1,
                stop_loss=95.0
            )
        
        # Generate summary
        summary = self.logger.generate_daily_summary(today)
        
        self.assertIsNotNone(summary)
        self.assertEqual(summary['total_trades'], 3)
        self.assertGreater(summary['win_rate_pct'], 0)
        self.assertIn('total_pnl_usd', summary)
        self.assertIn('avg_rr_ratio', summary)
    
    def test_export_backtest_format(self):
        """Test backtest format export."""
        # Create a test trade
        entry_time = datetime.utcnow() - timedelta(hours=1)
        exit_time = datetime.utcnow()
        
        self.logger.log_trade_exit(
            symbol='BTC/USDT',
            exit_price=51000.0,
            pnl_pct=2.0,
            pnl_usd=100.0,
            reason='TP2 Hit',
            timestamp=exit_time,
            entry_timestamp=entry_time,
            entry_price=50000.0,
            size=0.1,
            stop_loss=49000.0
        )
        
        # Export
        output_file = self.logger.export_backtest_format()
        
        self.assertNotEqual(output_file, "")
        self.assertTrue(os.path.exists(output_file))
        
        # Verify format
        df = pd.read_csv(output_file)
        self.assertIn('entry_time', df.columns)
        self.assertIn('exit_time', df.columns)
        self.assertIn('side', df.columns)
        self.assertIn('pnl', df.columns)
    
    def test_archive_old_logs(self):
        """Test log archiving."""
        # Create old trades
        old_date = datetime.utcnow() - timedelta(days=100)
        
        for i in range(2):
            self.logger.log_trade_exit(
                symbol=f'OLD{i}/USDT',
                exit_price=100.0,
                pnl_pct=1.0,
                pnl_usd=10.0,
                reason='TP1',
                timestamp=old_date,
                entry_timestamp=old_date - timedelta(hours=1),
                entry_price=99.0,
                size=0.1,
                stop_loss=95.0
            )
        
        # Archive
        archived_count = self.logger.archive_old_logs(days=90, compress=True)
        
        self.assertGreater(archived_count, 0)
        
        # Verify archive directory exists
        archive_dir = self.logger.data_dir / "archive"
        self.assertTrue(archive_dir.exists())
    
    def test_get_open_trades(self):
        """Test getting open trades."""
        # Log some entries
        self.logger.log_trade_entry('BTC/USDT', 50000.0, 0.1, 49000.0, 500.0)
        self.logger.log_trade_entry('ETH/USDT', 3000.0, 1.0, 2900.0, 50.0)
        
        open_trades = self.logger.get_open_trades()
        
        self.assertEqual(len(open_trades), 2)
        self.assertIn('BTC/USDT', open_trades['symbol'].values)
        self.assertIn('ETH/USDT', open_trades['symbol'].values)


if __name__ == '__main__':
    unittest.main()

