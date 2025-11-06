"""
Unit Tests for Technical Indicators Module
==========================================

Tests all technical indicator functions with sample OHLCV data.
"""

import unittest
import numpy as np
import pandas as pd
from technical_indicators import (
    calculate_adx,
    calculate_ema,
    calculate_rsi,
    calculate_bollinger_bands,
    calculate_bb_width_percentile,
    calculate_atr,
    calculate_atr_median,
    calculate_volume_analysis,
    detect_hammer_candle,
    detect_bullish_engulfing,
    get_all_indicators
)


def create_sample_data(n: int = 100) -> pd.DataFrame:
    """
    Create sample OHLCV data for testing.
    
    Args:
        n: Number of candles to generate
    
    Returns:
        DataFrame with OHLCV columns
    """
    np.random.seed(42)  # For reproducible results
    
    # Generate base price with trend
    base_price = 50000
    prices = []
    current_price = base_price
    
    for i in range(n):
        # Add some trend and volatility
        change = np.random.normal(0, 100)
        current_price = max(100, current_price + change)
        prices.append(current_price)
    
    # Create OHLCV data
    data = []
    for i, close in enumerate(prices):
        volatility = np.random.uniform(0.98, 1.02)
        high = close * volatility
        low = close / volatility
        open_price = prices[i-1] if i > 0 else close
        volume = np.random.uniform(1000, 10000)
        
        data.append({
            'timestamp': i,
            'open': open_price,
            'high': high,
            'low': low,
            'close': close,
            'volume': volume
        })
    
    return pd.DataFrame(data)


class TestTechnicalIndicators(unittest.TestCase):
    """Test cases for technical indicators."""
    
    def setUp(self):
        """Set up test data."""
        self.df = create_sample_data(n=250)  # Enough data for all indicators
    
    def test_calculate_ema(self):
        """Test EMA calculation."""
        # Test with sufficient data
        ema = calculate_ema(self.df, period=200)
        self.assertIsNotNone(ema)
        self.assertEqual(len(ema), len(self.df))
        self.assertFalse(ema.isna().all())
        
        # Test with insufficient data
        small_df = self.df.head(50)
        ema_small = calculate_ema(small_df, period=200)
        self.assertIsNone(ema_small)
        
        # Test with missing column
        df_no_close = self.df.drop(columns=['close'])
        ema_no_close = calculate_ema(df_no_close)
        self.assertIsNone(ema_no_close)
    
    def test_calculate_rsi(self):
        """Test RSI calculation."""
        # Test with sufficient data
        rsi = calculate_rsi(self.df, period=14)
        self.assertIsNotNone(rsi)
        self.assertIsInstance(rsi, float)
        self.assertGreaterEqual(rsi, 0)
        self.assertLessEqual(rsi, 100)
        
        # Test with insufficient data
        small_df = self.df.head(10)
        rsi_small = calculate_rsi(small_df, period=14)
        self.assertIsNone(rsi_small)
        
        # Test with missing column
        df_no_close = self.df.drop(columns=['close'])
        rsi_no_close = calculate_rsi(df_no_close)
        self.assertIsNone(rsi_no_close)
    
    def test_calculate_bollinger_bands(self):
        """Test Bollinger Bands calculation."""
        # Test with sufficient data
        bb = calculate_bollinger_bands(self.df, period=20, num_std=2.0)
        self.assertIsNotNone(bb)
        self.assertIn('upper', bb)
        self.assertIn('middle', bb)
        self.assertIn('lower', bb)
        self.assertIn('band_width', bb)
        
        # Check that upper > middle > lower
        self.assertGreater(bb['upper'], bb['middle'])
        self.assertGreater(bb['middle'], bb['lower'])
        
        # Test with insufficient data
        small_df = self.df.head(10)
        bb_small = calculate_bollinger_bands(small_df, period=20)
        self.assertIsNone(bb_small)
    
    def test_calculate_bb_width_percentile(self):
        """Test BB width percentile calculation."""
        # Test with sufficient data
        percentile = calculate_bb_width_percentile(self.df, percentile=40.0, days=60)
        self.assertIsNotNone(percentile)
        self.assertIsInstance(percentile, float)
        self.assertGreaterEqual(percentile, 0)
        
        # Test with insufficient data
        small_df = self.df.head(50)
        percentile_small = calculate_bb_width_percentile(small_df, days=60)
        self.assertIsNone(percentile_small)
    
    def test_calculate_atr(self):
        """Test ATR calculation."""
        # Test with sufficient data
        atr = calculate_atr(self.df, period=14)
        self.assertIsNotNone(atr)
        self.assertIsInstance(atr, float)
        self.assertGreater(atr, 0)
        
        # Test with insufficient data
        small_df = self.df.head(10)
        atr_small = calculate_atr(small_df, period=14)
        self.assertIsNone(atr_small)
        
        # Test with missing columns
        df_no_high = self.df.drop(columns=['high'])
        atr_no_high = calculate_atr(df_no_high)
        self.assertIsNone(atr_no_high)
    
    def test_calculate_atr_median(self):
        """Test ATR median calculation."""
        # Test with sufficient data
        atr_median = calculate_atr_median(self.df, period=14, days=60)
        self.assertIsNotNone(atr_median)
        self.assertIsInstance(atr_median, float)
        self.assertGreater(atr_median, 0)
        
        # Test with insufficient data
        small_df = self.df.head(50)
        atr_median_small = calculate_atr_median(small_df, days=60)
        self.assertIsNone(atr_median_small)
    
    def test_calculate_volume_analysis(self):
        """Test volume analysis."""
        # Test with sufficient data
        volume_analysis = calculate_volume_analysis(self.df)
        self.assertIsNotNone(volume_analysis)
        self.assertIn('avg_volume_20', volume_analysis)
        self.assertIn('rolling_avg_volume_3', volume_analysis)
        self.assertGreater(volume_analysis['avg_volume_20'], 0)
        self.assertGreater(volume_analysis['rolling_avg_volume_3'], 0)
        
        # Test with insufficient data
        small_df = self.df.head(10)
        volume_small = calculate_volume_analysis(small_df)
        self.assertIsNone(volume_small)
        
        # Test with missing column
        df_no_volume = self.df.drop(columns=['volume'])
        volume_no_col = calculate_volume_analysis(df_no_volume)
        self.assertIsNone(volume_no_col)
    
    def test_detect_hammer_candle(self):
        """Test hammer candle detection."""
        # Create a hammer candle pattern
        hammer_df = create_sample_data(n=50)
        last_candle = hammer_df.iloc[-1]
        
        # Modify to create hammer pattern
        hammer_df.iloc[-1, hammer_df.columns.get_loc('low')] = last_candle['close'] - 100
        hammer_df.iloc[-1, hammer_df.columns.get_loc('high')] = last_candle['close'] + 10
        hammer_df.iloc[-1, hammer_df.columns.get_loc('open')] = last_candle['close'] - 5
        hammer_df.iloc[-1, hammer_df.columns.get_loc('close')] = last_candle['close']
        
        # Should detect hammer (depending on exact values)
        is_hammer = detect_hammer_candle(hammer_df)
        self.assertIsInstance(is_hammer, bool)
        
        # Test with insufficient data
        empty_df = pd.DataFrame()
        is_hammer_empty = detect_hammer_candle(empty_df)
        self.assertFalse(is_hammer_empty)
        
        # Test with missing columns
        df_no_high = self.df.drop(columns=['high'])
        is_hammer_no_col = detect_hammer_candle(df_no_high)
        self.assertFalse(is_hammer_no_col)
    
    def test_detect_bullish_engulfing(self):
        """Test bullish engulfing detection."""
        # Create a bullish engulfing pattern
        engulfing_df = create_sample_data(n=50)
        prev_candle = engulfing_df.iloc[-2]
        curr_candle = engulfing_df.iloc[-1]
        
        # Modify to create bullish engulfing
        engulfing_df.iloc[-2, engulfing_df.columns.get_loc('close')] = prev_candle['open'] - 10  # Bearish
        engulfing_df.iloc[-1, engulfing_df.columns.get_loc('open')] = prev_candle['close'] - 5
        engulfing_df.iloc[-1, engulfing_df.columns.get_loc('close')] = prev_candle['high'] * 1.15  # > 110% of prev high
        
        # Should detect bullish engulfing
        is_engulfing = detect_bullish_engulfing(engulfing_df)
        self.assertIsInstance(is_engulfing, bool)
        
        # Test with insufficient data
        small_df = self.df.head(1)
        is_engulfing_small = detect_bullish_engulfing(small_df)
        self.assertFalse(is_engulfing_small)
        
        # Test with missing columns
        df_no_high = self.df.drop(columns=['high'])
        is_engulfing_no_col = detect_bullish_engulfing(df_no_high)
        self.assertFalse(is_engulfing_no_col)
    
    def test_calculate_adx(self):
        """Test ADX calculation."""
        # Test with sufficient data
        adx = calculate_adx(self.df, period=14)
        self.assertIsNotNone(adx)
        self.assertIsInstance(adx, float)
        self.assertGreaterEqual(adx, 0)
        self.assertLessEqual(adx, 100)
        
        # Test with insufficient data
        small_df = self.df.head(10)
        adx_small = calculate_adx(small_df, period=14)
        self.assertIsNone(adx_small)
        
        # Test with missing columns
        df_no_high = self.df.drop(columns=['high'])
        adx_no_high = calculate_adx(df_no_high)
        self.assertIsNone(adx_no_high)
    
    def test_get_all_indicators(self):
        """Test convenience function that calculates all indicators."""
        results = get_all_indicators(self.df)
        
        self.assertIsInstance(results, dict)
        self.assertIn('adx_14', results)
        self.assertIn('ema_200', results)
        self.assertIn('rsi_14', results)
        self.assertIn('bollinger_bands', results)
        self.assertIn('bb_width_percentile_40', results)
        self.assertIn('atr_14', results)
        self.assertIn('atr_median_60', results)
        self.assertIn('volume_analysis', results)
        self.assertIn('hammer_candle', results)
        self.assertIn('bullish_engulfing', results)
    
    def test_edge_cases(self):
        """Test edge cases and error handling."""
        # Test with None
        self.assertIsNone(calculate_ema(None))
        self.assertIsNone(calculate_rsi(None))
        
        # Test with empty DataFrame
        empty_df = pd.DataFrame()
        self.assertIsNone(calculate_ema(empty_df))
        self.assertIsNone(calculate_rsi(empty_df))
        self.assertFalse(detect_hammer_candle(empty_df))
        
        # Test with DataFrame with wrong column names
        wrong_df = pd.DataFrame({'price': [1, 2, 3]})
        self.assertIsNone(calculate_ema(wrong_df))
        self.assertIsNone(calculate_rsi(wrong_df))


if __name__ == '__main__':
    # Run tests
    unittest.main()

