"""
Technical Indicators Module
===========================

Calculates various technical indicators on OHLCV (Open, High, Low, Close, Volume) data.
All functions use pandas and numpy - no external TA-Lib dependency.

All functions expect a DataFrame with columns:
- timestamp: Unix timestamp or datetime
- open: Opening price
- high: Highest price
- low: Lowest price
- close: Closing price
- volume: Trading volume
"""

import numpy as np
import pandas as pd
from typing import Optional, Tuple, Dict


def calculate_adx(df: pd.DataFrame, period: int = 14) -> Optional[float]:
    """
    Calculate Average Directional Index (ADX).
    
    ADX measures trend strength regardless of direction (0-100 scale).
    Higher values indicate stronger trends.
    
    Formula:
    1. Calculate True Range (TR)
    2. Calculate +DM and -DM (Directional Movement)
    3. Smooth TR, +DM, -DM using Wilder's smoothing
    4. Calculate +DI and -DI (Directional Indicators)
    5. Calculate DX = 100 * |+DI - -DI| / (+DI + -DI)
    6. ADX = Wilder's smoothing of DX
    
    Args:
        df: DataFrame with OHLCV columns (high, low, close)
        period: Period for ADX calculation (default: 14)
    
    Returns:
        ADX value (0-100) or None if insufficient data
    """
    if df is None or len(df) < period + 1:
        return None
    
    if 'high' not in df.columns or 'low' not in df.columns or 'close' not in df.columns:
        return None
    
    try:
        high = df['high'].values
        low = df['low'].values
        close = df['close'].values
        
        # Calculate True Range
        tr_list = []
        for i in range(1, len(df)):
            tr = max(
                high[i] - low[i],
                abs(high[i] - close[i-1]),
                abs(low[i] - close[i-1])
            )
            tr_list.append(tr)
        
        # Calculate Directional Movement
        plus_dm_list = []
        minus_dm_list = []
        
        for i in range(1, len(df)):
            up_move = high[i] - high[i-1]
            down_move = low[i-1] - low[i]
            
            if up_move > down_move and up_move > 0:
                plus_dm_list.append(up_move)
            else:
                plus_dm_list.append(0)
            
            if down_move > up_move and down_move > 0:
                minus_dm_list.append(down_move)
            else:
                minus_dm_list.append(0)
        
        # Initial values (sum of first period)
        atr = sum(tr_list[:period]) / period
        plus_di_sum = sum(plus_dm_list[:period])
        minus_di_sum = sum(minus_dm_list[:period])
        
        # Wilder's smoothing for subsequent values
        di_plus_list = []
        di_minus_list = []
        
        for i in range(period, len(tr_list)):
            # Smooth ATR
            atr = (atr * (period - 1) + tr_list[i]) / period
            
            # Smooth +DM and -DM
            plus_di_sum = (plus_di_sum * (period - 1) + plus_dm_list[i]) / period
            minus_di_sum = (minus_di_sum * (period - 1) + minus_dm_list[i]) / period
            
            # Calculate +DI and -DI
            if atr != 0:
                di_plus = 100 * (plus_di_sum / atr)
                di_minus = 100 * (minus_di_sum / atr)
            else:
                di_plus = 0
                di_minus = 0
            
            di_plus_list.append(di_plus)
            di_minus_list.append(di_minus)
        
        # Calculate DX values
        dx_list = []
        for i in range(len(di_plus_list)):
            di_sum = di_plus_list[i] + di_minus_list[i]
            if di_sum != 0:
                dx = 100 * abs(di_plus_list[i] - di_minus_list[i]) / di_sum
            else:
                dx = 0
            dx_list.append(dx)
        
        # ADX is the smoothed average of DX using Wilder's smoothing
        if len(dx_list) < period:
            return None
        
        # Initial ADX is average of first period DX values
        adx = sum(dx_list[:period]) / period
        
        # Apply Wilder's smoothing for subsequent DX values
        for i in range(period, len(dx_list)):
            adx = (adx * (period - 1) + dx_list[i]) / period
        
        return float(adx)
    
    except Exception as e:
        return None


def calculate_ema(df: pd.DataFrame, period: int = 200) -> Optional[pd.Series]:
    """
    Calculate Exponential Moving Average (EMA).
    
    EMA gives more weight to recent prices than SMA.
    
    Formula:
    EMA = (Price(t) * k) + (EMA(t-1) * (1 - k))
    where k = 2 / (period + 1)
    
    Args:
        df: DataFrame with 'close' column
        period: Period for EMA calculation (default: 200)
    
    Returns:
        Series with EMA values or None if insufficient data
    """
    if df is None or len(df) < period:
        return None
    
    if 'close' not in df.columns:
        return None
    
    try:
        # Calculate smoothing factor
        k = 2.0 / (period + 1)
        
        # Initialize EMA series
        ema = pd.Series(index=df.index, dtype=float)
        
        # First EMA value is SMA
        ema.iloc[period - 1] = df['close'].iloc[:period].mean()
        
        # Calculate subsequent EMA values
        for i in range(period, len(df)):
            ema.iloc[i] = (df['close'].iloc[i] * k) + (ema.iloc[i - 1] * (1 - k))
        
        return ema
    
    except Exception as e:
        return None


def calculate_rsi(df: pd.DataFrame, period: int = 14) -> Optional[float]:
    """
    Calculate Relative Strength Index (RSI).
    
    RSI measures momentum and identifies overbought/oversold conditions (0-100 scale).
    RSI > 70 typically indicates overbought, RSI < 30 indicates oversold.
    
    Formula:
    1. Calculate price changes: delta = close(t) - close(t-1)
    2. Separate gains and losses
    3. Calculate average gain and average loss over period
    4. RS = Average Gain / Average Loss
    5. RSI = 100 - (100 / (1 + RS))
    
    Args:
        df: DataFrame with 'close' column
        period: Period for RSI calculation (default: 14)
    
    Returns:
        RSI value (0-100) or None if insufficient data
    """
    if df is None or len(df) < period + 1:
        return None
    
    if 'close' not in df.columns:
        return None
    
    try:
        close = df['close'].values
        
        # Calculate price changes
        deltas = np.diff(close)
        
        # Separate gains and losses
        gains = np.where(deltas > 0, deltas, 0)
        losses = np.where(deltas < 0, -deltas, 0)
        
        # Calculate initial average gain and loss
        avg_gain = np.mean(gains[:period])
        avg_loss = np.mean(losses[:period])
        
        # Handle edge case where avg_loss is 0
        if avg_loss == 0:
            return 100.0
        
        # Calculate RS and RSI for first period
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        
        # Use Wilder's smoothing for subsequent periods
        for i in range(period, len(gains)):
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period
            
            if avg_loss == 0:
                rsi = 100.0
            else:
                rs = avg_gain / avg_loss
                rsi = 100 - (100 / (1 + rs))
        
        return float(rsi)
    
    except Exception as e:
        return None


def calculate_bollinger_bands(
    df: pd.DataFrame,
    period: int = 20,
    num_std: float = 2.0
) -> Optional[Dict[str, float]]:
    """
    Calculate Bollinger Bands.
    
    Bollinger Bands consist of:
    - Middle Band: Simple Moving Average (SMA)
    - Upper Band: SMA + (num_std * standard deviation)
    - Lower Band: SMA - (num_std * standard deviation)
    - Band Width: (Upper - Lower) / Middle
    
    Args:
        df: DataFrame with 'close' column
        period: Period for SMA calculation (default: 20)
        num_std: Number of standard deviations (default: 2.0)
    
    Returns:
        Dictionary with keys: 'upper', 'middle', 'lower', 'band_width'
        or None if insufficient data
    """
    if df is None or len(df) < period:
        return None
    
    if 'close' not in df.columns:
        return None
    
    try:
        close = df['close'].tail(period)
        
        # Calculate SMA (middle band)
        middle = close.mean()
        
        # Calculate standard deviation
        std = close.std()
        
        # Calculate upper and lower bands
        upper = middle + (num_std * std)
        lower = middle - (num_std * std)
        
        # Calculate band width
        band_width = (upper - lower) / middle if middle != 0 else 0
        
        return {
            'upper': float(upper),
            'middle': float(middle),
            'lower': float(lower),
            'band_width': float(band_width)
        }
    
    except Exception as e:
        return None


def calculate_bb_width_percentile(df: pd.DataFrame, percentile: float = 40.0, days: int = 60) -> Optional[float]:
    """
    Calculate percentile of Bollinger Band width over specified days.
    
    Args:
        df: DataFrame with 'close' column
        percentile: Percentile to calculate (default: 40.0)
        days: Number of days to look back (default: 60)
    
    Returns:
        Percentile value of BB width or None if insufficient data
    """
    if df is None or len(df) < days:
        return None
    
    if 'close' not in df.columns:
        return None
    
    try:
        # Calculate BB width for each period
        bb_widths = []
        period = 20  # Standard Bollinger Band period
        
        for i in range(period, min(len(df), period + days)):
            sub_df = df.iloc[:i+1]
            bb = calculate_bollinger_bands(sub_df, period=period)
            if bb:
                bb_widths.append(bb['band_width'])
        
        if len(bb_widths) == 0:
            return None
        
        # Calculate percentile
        percentile_value = np.percentile(bb_widths, percentile)
        return float(percentile_value)
    
    except Exception as e:
        return None


def calculate_atr(df: pd.DataFrame, period: int = 14) -> Optional[float]:
    """
    Calculate Average True Range (ATR).
    
    ATR measures market volatility by calculating the average of true ranges.
    
    Formula:
    1. True Range = max(high-low, abs(high-prev_close), abs(low-prev_close))
    2. ATR = EMA of True Range (using Wilder's smoothing)
    
    Args:
        df: DataFrame with OHLC columns (high, low, close)
        period: Period for ATR calculation (default: 14)
    
    Returns:
        ATR value or None if insufficient data
    """
    if df is None or len(df) < period + 1:
        return None
    
    if 'high' not in df.columns or 'low' not in df.columns or 'close' not in df.columns:
        return None
    
    try:
        high = df['high'].values
        low = df['low'].values
        close = df['close'].values
        
        # Calculate True Range
        tr_list = []
        for i in range(1, len(df)):
            tr = max(
                high[i] - low[i],
                abs(high[i] - close[i-1]),
                abs(low[i] - close[i-1])
            )
            tr_list.append(tr)
        
        if len(tr_list) < period:
            return None
        
        # Calculate ATR using Wilder's smoothing (EMA-like)
        # Initial ATR is average of first period
        atr = np.mean(tr_list[:period])
        
        # Apply Wilder's smoothing for subsequent values
        for i in range(period, len(tr_list)):
            atr = (atr * (period - 1) + tr_list[i]) / period
        
        return float(atr)
    
    except Exception as e:
        return None


def calculate_atr_median(df: pd.DataFrame, period: int = 14, days: int = 60) -> Optional[float]:
    """
    Calculate median ATR (ATR_ref) over specified days.
    
    Args:
        df: DataFrame with OHLC columns
        period: Period for ATR calculation (default: 14)
        days: Number of days to look back (default: 60)
    
    Returns:
        Median ATR value or None if insufficient data
    """
    if df is None or len(df) < days:
        return None
    
    try:
        # Calculate ATR for each period
        atr_values = []
        
        for i in range(period + 1, min(len(df), period + 1 + days)):
            sub_df = df.iloc[:i+1]
            atr = calculate_atr(sub_df, period=period)
            if atr is not None:
                atr_values.append(atr)
        
        if len(atr_values) == 0:
            return None
        
        # Calculate median
        median_atr = np.median(atr_values)
        return float(median_atr)
    
    except Exception as e:
        return None


def calculate_volume_analysis(df: pd.DataFrame) -> Optional[Dict[str, float]]:
    """
    Calculate volume analysis metrics.
    
    Returns:
        Dictionary with keys:
        - 'avg_volume_20': 20-day average volume
        - 'rolling_avg_volume_3': 3-candle rolling average volume
        or None if insufficient data
    """
    if df is None or len(df) < 20:
        return None
    
    if 'volume' not in df.columns:
        return None
    
    try:
        volume = df['volume'].values
        
        # 20-day average volume
        avg_volume_20 = np.mean(volume[-20:])
        
        # 3-candle rolling average volume (last 3 candles)
        rolling_avg_volume_3 = np.mean(volume[-3:]) if len(volume) >= 3 else None
        
        result = {
            'avg_volume_20': float(avg_volume_20)
        }
        
        if rolling_avg_volume_3 is not None:
            result['rolling_avg_volume_3'] = float(rolling_avg_volume_3)
        
        return result
    
    except Exception as e:
        return None


def detect_hammer_candle(df: pd.DataFrame) -> bool:
    """
    Detect hammer candle pattern.
    
    Hammer pattern characteristics:
    - Lower wick >= 2× body size
    - Close is in upper 40% of the candle range
    - Small or no upper wick
    
    Args:
        df: DataFrame with OHLC columns (high, low, open, close)
    
    Returns:
        True if hammer pattern detected, False otherwise
    """
    if df is None or len(df) < 1:
        return False
    
    if 'high' not in df.columns or 'low' not in df.columns or \
       'open' not in df.columns or 'close' not in df.columns:
        return False
    
    try:
        # Get last candle
        candle = df.iloc[-1]
        
        high = candle['high']
        low = candle['low']
        open_price = candle['open']
        close = candle['close']
        
        # Calculate body size
        body = abs(close - open_price)
        
        # Calculate wick sizes
        upper_wick = high - max(open_price, close)
        lower_wick = min(open_price, close) - low
        
        # Calculate candle range
        candle_range = high - low
        
        if candle_range == 0:
            return False
        
        # Check conditions:
        # 1. Lower wick >= 2× body
        # 2. Close in upper 40% of range
        # 3. Small upper wick (less than body)
        condition1 = lower_wick >= 2 * body if body > 0 else lower_wick > 0
        condition2 = close >= low + 0.4 * candle_range
        condition3 = upper_wick < body
        
        return condition1 and condition2 and condition3
    
    except Exception as e:
        return False


def detect_bullish_engulfing(df: pd.DataFrame) -> bool:
    """
    Detect bullish engulfing pattern.
    
    Bullish engulfing pattern:
    - Current candle closes above previous candle's high
    - Current close > 110% of previous high (as per requirement)
    - Current candle body engulfs previous candle body
    
    Args:
        df: DataFrame with OHLC columns (high, low, open, close)
    
    Returns:
        True if bullish engulfing pattern detected, False otherwise
    """
    if df is None or len(df) < 2:
        return False
    
    if 'high' not in df.columns or 'low' not in df.columns or \
       'open' not in df.columns or 'close' not in df.columns:
        return False
    
    try:
        # Get last two candles
        prev_candle = df.iloc[-2]
        curr_candle = df.iloc[-1]
        
        prev_high = prev_candle['high']
        prev_open = prev_candle['open']
        prev_close = prev_candle['close']
        
        curr_open = curr_candle['open']
        curr_close = curr_candle['close']
        
        # Check if previous candle was bearish (close < open)
        prev_bearish = prev_close < prev_open
        
        # Check if current candle is bullish (close > open)
        curr_bullish = curr_close > curr_open
        
        # Check if current close > 110% of previous high
        condition1 = curr_close > 1.10 * prev_high
        
        # Check if current body engulfs previous body
        condition2 = curr_open < prev_close and curr_close > prev_open
        
        return prev_bearish and curr_bullish and condition1 and condition2
    
    except Exception as e:
        return False


def get_all_indicators(df: pd.DataFrame) -> Dict[str, any]:
    """
    Calculate all indicators on a DataFrame.
    
    This is a convenience function that calculates all indicators.
    Note: Some indicators require specific timeframes (e.g., EMA on 4h, ATR on 1h).
    
    Args:
        df: DataFrame with OHLCV columns
    
    Returns:
        Dictionary with all indicator values
    """
    results = {}
    
    # ADX(14)
    results['adx_14'] = calculate_adx(df, period=14)
    
    # EMA(200) - Note: should be calculated on 4h data
    ema_series = calculate_ema(df, period=200)
    results['ema_200'] = float(ema_series.iloc[-1]) if ema_series is not None and len(ema_series) > 0 else None
    
    # RSI(14)
    results['rsi_14'] = calculate_rsi(df, period=14)
    
    # Bollinger Bands (20, 2)
    results['bollinger_bands'] = calculate_bollinger_bands(df, period=20, num_std=2.0)
    
    # BB Width 40th percentile over 60 days
    results['bb_width_percentile_40'] = calculate_bb_width_percentile(df, percentile=40.0, days=60)
    
    # ATR(14) - Note: should be calculated on 1h data
    results['atr_14'] = calculate_atr(df, period=14)
    
    # ATR median over 60 days
    results['atr_median_60'] = calculate_atr_median(df, period=14, days=60)
    
    # Volume Analysis
    results['volume_analysis'] = calculate_volume_analysis(df)
    
    # Price Patterns
    results['hammer_candle'] = detect_hammer_candle(df)
    results['bullish_engulfing'] = detect_bullish_engulfing(df)
    
    return results

