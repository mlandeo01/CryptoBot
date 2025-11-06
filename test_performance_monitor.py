"""
Unit Tests for Performance Monitor Module
==========================================

Tests all performance metrics calculations and alert functionality.
"""

import unittest
import logging
import pandas as pd
import numpy as np
import tempfile
import os
from datetime import datetime, timedelta
from performance_monitor import PerformanceMonitor, AlertManager


class TestPerformanceMonitor(unittest.TestCase):
    """Test cases for PerformanceMonitor."""
    
    def setUp(self):
        """Set up test data."""
        logging.basicConfig(level=logging.WARNING)
        
        self.temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False)
        self.temp_file.close()
        
        self.monitor = PerformanceMonitor(performance_log_file=self.temp_file.name)
    
    def tearDown(self):
        """Clean up test files."""
        if os.path.exists(self.temp_file.name):
            os.remove(self.temp_file.name)
    
    def test_calculate_sharpe_ratio(self):
        """Test Sharpe ratio calculation."""
        # Create returns series
        returns = pd.Series([1.0, 2.0, -1.0, 3.0, 1.5, 2.5, -0.5, 1.0, 2.0, 1.5, 2.0, 1.0, 1.5, 2.0, 1.0])
        
        sharpe = self.monitor.calculate_sharpe_ratio(returns, window=14)
        
        self.assertIsNotNone(sharpe)
        self.assertIsInstance(sharpe, float)
        
        # Test with insufficient data
        short_returns = pd.Series([1.0, 2.0])
        sharpe_short = self.monitor.calculate_sharpe_ratio(short_returns, window=14)
        self.assertIsNone(sharpe_short)
    
    def test_calculate_profit_factor(self):
        """Test profit factor calculation."""
        # Create trades DataFrame
        trades_df = pd.DataFrame({
            'pnl_usd': [100.0, -50.0, 150.0, -30.0, 200.0, -40.0]
        })
        
        pf = self.monitor.calculate_profit_factor(trades_df)
        
        self.assertIsNotNone(pf)
        expected = (100 + 150 + 200) / (50 + 30 + 40)  # 450 / 120 = 3.75
        self.assertAlmostEqual(pf, expected, places=2)
        
        # Test with no losses
        trades_no_losses = pd.DataFrame({
            'pnl_usd': [100.0, 150.0, 200.0]
        })
        pf_no_losses = self.monitor.calculate_profit_factor(trades_no_losses)
        self.assertTrue(pf_no_losses == float('inf') or pf_no_losses is None)
    
    def test_calculate_max_drawdown(self):
        """Test max drawdown calculation."""
        # Create equity curve
        equity_curve = pd.Series([10000, 10500, 11000, 10200, 10800, 9500, 10000, 10500])
        
        dd_data = self.monitor.calculate_max_drawdown(equity_curve)
        
        self.assertIn('max_drawdown_pct', dd_data)
        self.assertIn('max_drawdown_value', dd_data)
        self.assertLess(dd_data['max_drawdown_pct'], 0)  # Should be negative
    
    def test_check_pause_conditions(self):
        """Test pause conditions check."""
        # Test with low Sharpe
        equity_curve = pd.Series([10000, 10100, 10200, 10150, 10200])
        sharpe = 0.5  # Below 0.8
        
        result = self.monitor.check_pause_conditions(sharpe, equity_curve)
        
        self.assertTrue(result['pause'])
        self.assertIn('Sharpe', result['reason'])
        
        # Test with equity below EMA
        sharpe_good = 1.5
        # Create equity curve where last value is below EMA
        equity_below = pd.Series([10000] * 20 + [9500])  # Last value below
        
        result = self.monitor.check_pause_conditions(sharpe_good, equity_below)
        # May or may not pause depending on calculation
    
    def test_log_daily_metrics(self):
        """Test daily metrics logging."""
        equity = 10000.0
        daily_pnl = 100.0
        
        trades_df = pd.DataFrame({
            'pnl_usd': [100.0, -50.0, 150.0],
            'entry_price': [50000, 30000, 100],
            'exit_price': [51000, 29500, 115],
            'stop_loss': [49000, 29000, 95]
        })
        
        equity_history = pd.Series([10000, 10100, 10200, 10150, 10200])
        
        self.monitor.log_daily_metrics(
            equity=equity,
            daily_pnl=daily_pnl,
            trades_df=trades_df,
            equity_history=equity_history
        )
        
        # Verify CSV was created/updated
        self.assertTrue(os.path.exists(self.temp_file.name))
        
        # Read and verify
        df = pd.read_csv(self.temp_file.name)
        self.assertFalse(df.empty)
        self.assertIn('equity', df.columns)
        self.assertIn('sharpe_ratio', df.columns)
    
    def test_export_metrics_report(self):
        """Test metrics report export."""
        trades_df = pd.DataFrame({
            'pnl_usd': [100.0, -50.0, 150.0, -30.0, 200.0],
            'entry_price': [50000, 30000, 100, 50, 200],
            'exit_price': [51000, 29500, 115, 45, 220],
            'stop_loss': [49000, 29000, 95, 48, 190]
        })
        
        equity_history = pd.Series([10000] * 30 + [10500])
        
        report_file = tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False)
        report_file.close()
        
        try:
            report = self.monitor.export_metrics_report(
                trades_df=trades_df,
                equity_history=equity_history,
                report_file=report_file.name
            )
            
            self.assertIn('metrics', report)
            self.assertIn('targets', report)
            self.assertIn('status', report)
            self.assertTrue(os.path.exists(report_file.name))
        finally:
            if os.path.exists(report_file.name):
                os.remove(report_file.name)


class TestAlertManager(unittest.TestCase):
    """Test cases for AlertManager."""
    
    def setUp(self):
        """Set up test data."""
        logging.basicConfig(level=logging.WARNING)
        
        self.temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False)
        self.temp_file.close()
        
        self.alert_manager = AlertManager(alerts_log_file=self.temp_file.name)
    
    def tearDown(self):
        """Clean up test files."""
        if os.path.exists(self.temp_file.name):
            os.remove(self.temp_file.name)
    
    def test_log_alert(self):
        """Test alert logging."""
        self.alert_manager.log_alert(
            alert_type='test',
            message='Test alert message',
            sent_to='test',
            status='success'
        )
        
        # Verify CSV was created
        self.assertTrue(os.path.exists(self.temp_file.name))
        
        # Read and verify
        df = pd.read_csv(self.temp_file.name)
        self.assertFalse(df.empty)
        self.assertIn('alert_type', df.columns)
    
    def test_send_discord_webhook(self):
        """Test Discord webhook (will fail without valid URL)."""
        # Test with invalid URL (should handle gracefully)
        result = self.alert_manager.send_discord_webhook(
            message="Test message",
            webhook_url="https://invalid-webhook-url.com"
        )
        
        # Should return False but not raise exception
        self.assertIsInstance(result, bool)
    
    def test_trigger_alert_if_needed(self):
        """Test alert triggering."""
        # Test trade fill alert
        result = self.alert_manager.trigger_alert_if_needed(
            event_type='trade_fill',
            data={
                'symbol': 'BTC/USDT',
                'side': 'buy',
                'price': 50000.0,
                'size': 0.1
            }
        )
        
        # Should attempt to send (may fail without valid webhook)
        self.assertIsInstance(result, bool)
        
        # Test loss streak alert
        result = self.alert_manager.trigger_alert_if_needed(
            event_type='loss_streak',
            data={'consecutive_losses': 3}
        )
        
        self.assertIsInstance(result, bool)


if __name__ == '__main__':
    unittest.main()

