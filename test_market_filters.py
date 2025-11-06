"""
Unit Tests for Market Filters Module
=====================================

Tests all market regime filters with sample data.
"""

import unittest
import logging
import pandas as pd
import numpy as np
from market_filters import (
    FilterState,
    adx_filter,
    ema_trend_filter,
    lower_low_filter,
    bollinger_contraction_filter,
    btc_dominance_filter,
    volume_filter,
    btc_volatility_filter,
    check_all_filters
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


def create_sample_btc_dominance_data(n: int = 10) -> pd.DataFrame:
    """Create sample BTC dominance data."""
    np.random.seed(42)
    
    base_dom = 50.0
    data = []
    
    for i in range(n):
        change = np.random.normal(0, 0.1)
        base_dom = max(30, min(70, base_dom + change))
        data.append({
            'timestamp': i,
            'close': base_dom,
            'value': base_dom  # Alternative column name
        })
    
    return pd.DataFrame(data)


class TestMarketFilters(unittest.TestCase):
    """Test cases for market filters."""
    
    def setUp(self):
        """Set up test data."""
        logging.basicConfig(level=logging.WARNING)  # Reduce log noise in tests
        self.df = create_sample_ohlcv_data(n=250)
        self.df_4h = create_sample_ohlcv_data(n=250)
        self.btc_df_4h = create_sample_ohlcv_data(n=250)
        self.btc_dom_data = create_sample_btc_dominance_data(n=10)
    
    def test_adx_filter(self):
        """Test ADX filter."""
        # Test with sufficient data
        result = adx_filter(self.df, threshold=25.0)
        self.assertIsInstance(result, bool)
        
        # Test with insufficient data
        small_df = self.df.head(10)
        result_small = adx_filter(small_df, threshold=25.0)
        self.assertFalse(result_small)  # Should block on insufficient data
        
        # Test with None
        result_none = adx_filter(None, threshold=25.0)
        self.assertFalse(result_none)
    
    def test_ema_trend_filter(self):
        """Test EMA trend filter."""
        # Test with sufficient data
        result = ema_trend_filter(self.df_4h)
        self.assertIsInstance(result, bool)
        
        # Test with insufficient data
        small_df = self.df_4h.head(100)
        result_small = ema_trend_filter(small_df)
        self.assertFalse(result_small)  # Should block on insufficient data
        
        # Test with None
        result_none = ema_trend_filter(None)
        self.assertFalse(result_none)
    
    def test_lower_low_filter(self):
        """Test lower low filter."""
        # Test with sufficient data
        result = lower_low_filter(self.df, lookback=5)
        self.assertIsInstance(result, bool)
        
        # Create data making new low
        new_low_df = self.df.copy()
        new_low_df.iloc[-1, new_low_df.columns.get_loc('low')] = new_low_df['low'].iloc[:-1].min() - 100
        result_new_low = lower_low_filter(new_low_df, lookback=5)
        self.assertFalse(result_new_low)  # Should block when making new low
        
        # Test with insufficient data
        small_df = self.df.head(3)
        result_small = lower_low_filter(small_df, lookback=5)
        self.assertFalse(result_small)
    
    def test_bollinger_contraction_filter(self):
        """Test Bollinger contraction filter."""
        # Test with sufficient data
        result = bollinger_contraction_filter(self.df, percentile=40.0, window=60)
        self.assertIsInstance(result, bool)
        
        # Test with insufficient data
        small_df = self.df.head(50)
        result_small = bollinger_contraction_filter(small_df, window=60)
        self.assertFalse(result_small)
    
    def test_btc_dominance_filter(self):
        """Test BTC dominance filter."""
        # Test with sufficient data
        result = btc_dominance_filter(self.btc_dom_data, max_change=0.5, days=7)
        self.assertIsInstance(result, bool)
        
        # Create data with high dominance change
        high_change_df = self.btc_dom_data.copy()
        high_change_df.iloc[-1, high_change_df.columns.get_loc('close')] = \
            high_change_df['close'].iloc[-7] * 1.01  # +1% change
        result_high_change = btc_dominance_filter(high_change_df, max_change=0.5, days=7)
        self.assertFalse(result_high_change)  # Should block on high change
        
        # Test with insufficient data
        small_df = self.btc_dom_data.head(5)
        result_small = btc_dominance_filter(small_df, days=7)
        self.assertFalse(result_small)
    
    def test_volume_filter(self):
        """Test volume filter."""
        # Test with sufficient data
        result = volume_filter(self.df, threshold=0.7, window=20)
        self.assertIsInstance(result, bool)
        
        # Create data with low volume
        low_volume_df = self.df.copy()
        low_volume_df.iloc[-1, low_volume_df.columns.get_loc('volume')] = 1000  # Very low
        result_low_volume = volume_filter(low_volume_df, threshold=0.7, window=20)
        # May or may not block depending on threshold
        
        # Test with insufficient data
        small_df = self.df.head(10)
        result_small = volume_filter(small_df, window=20)
        self.assertFalse(result_small)
    
    def test_btc_volatility_filter(self):
        """Test BTC volatility filter."""
        # Test with sufficient data
        result = btc_volatility_filter(self.btc_df_4h, max_move=5.0)
        self.assertIsInstance(result, bool)
        
        # Create data with high volatility
        high_vol_df = self.btc_df_4h.copy()
        last_candle = high_vol_df.iloc[-1]
        high_vol_df.iloc[-1, high_vol_df.columns.get_loc('close')] = \
            last_candle['open'] * 1.06  # +6% move
        result_high_vol = btc_volatility_filter(high_vol_df, max_move=5.0)
        self.assertFalse(result_high_vol)  # Should block on high volatility
        
        # Test with None
        result_none = btc_volatility_filter(None)
        self.assertFalse(result_none)
    
    def test_filter_state(self):
        """Test FilterState class."""
        state = FilterState()
        
        # Add some results
        state.add_result(
            timestamp=pd.Timestamp.now(),
            symbol='BTC/USDT',
            filter_results={'adx_filter': True, 'ema_trend_filter': False},
            filter_reasons={'adx_filter': 'Passed', 'ema_trend_filter': 'Blocked'}
        )
        
        # Get history
        history = state.get_history()
        self.assertFalse(history.empty)
        self.assertEqual(len(history), 1)
        
        # Get pass rate
        pass_rate = state.get_pass_rate('adx_filter')
        self.assertGreaterEqual(pass_rate, 0)
        self.assertLessEqual(pass_rate, 1)
        
        # Export to CSV
        import tempfile
        import os
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            temp_path = f.name
        
        try:
            state.export_to_csv(temp_path)
            self.assertTrue(os.path.exists(temp_path))
            
            # Verify CSV content
            df = pd.read_csv(temp_path)
            self.assertFalse(df.empty)
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)
    
    def test_check_all_filters(self):
        """Test check_all_filters function."""
        data_dict = {
            'df': self.df,
            'df_4h': self.df_4h,
            'btc_df_4h': self.btc_df_4h,
            'btc_dom_data': self.btc_dom_data,
            'symbol': 'BTC/USDT'
        }
        
        results = check_all_filters(data_dict)
        
        self.assertIsInstance(results, dict)
        self.assertIn('overall_pass', results)
        self.assertIn('adx_filter', results)
        self.assertIn('ema_trend_filter', results)
        self.assertIn('lower_low_filter', results)
        self.assertIn('bollinger_contraction_filter', results)
        self.assertIn('btc_dominance_filter', results)
        self.assertIn('volume_filter', results)
        self.assertIn('btc_volatility_filter', results)
        self.assertIn('reasons', results)
        
        # Test with FilterState
        state = FilterState()
        results_with_state = check_all_filters(data_dict, filter_state=state)
        self.assertFalse(state.get_history().empty)
    
    def test_check_all_filters_missing_data(self):
        """Test check_all_filters with missing data."""
        data_dict = {
            'df': self.df,
            'symbol': 'BTC/USDT'
            # Missing other data
        }
        
        results = check_all_filters(data_dict)
        
        self.assertIsInstance(results, dict)
        self.assertFalse(results['overall_pass'])  # Should block when data missing
    
    def test_edge_cases(self):
        """Test edge cases."""
        # Empty DataFrame
        empty_df = pd.DataFrame()
        self.assertFalse(adx_filter(empty_df))
        self.assertFalse(ema_trend_filter(empty_df))
        self.assertFalse(lower_low_filter(empty_df))
        
        # DataFrame with missing columns
        df_no_close = self.df.drop(columns=['close'])
        self.assertFalse(ema_trend_filter(df_no_close))
        
        # DataFrame with missing volume
        df_no_volume = self.df.drop(columns=['volume'])
        self.assertFalse(volume_filter(df_no_volume))


if __name__ == '__main__':
    unittest.main()

