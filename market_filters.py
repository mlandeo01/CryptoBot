"""
Market Regime Filters Module
============================

Implements various market regime filters to determine if trading conditions are favorable.
Each filter returns True (pass/allow trade) or False (block trade).

Filters:
1. ADX Filter - Check trend strength
2. EMA Trend Filter - Check if price is above 200 EMA
3. Lower Low Filter - Check if not making new lows
4. Bollinger Contraction Filter - Check volatility contraction
5. BTC Dominance Filter - Check BTC dominance change
6. Volume Filter - Check volume threshold
7. BTC Volatility Filter - Check BTC volatility
"""

import logging
import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, Optional, Any, List
from pathlib import Path

from technical_indicators import (
    calculate_adx,
    calculate_ema,
    calculate_bollinger_bands,
    calculate_bb_width_percentile,
    calculate_volume_analysis
)


class FilterState:
    """
    Tracks filter history and results over time.
    
    Attributes:
        history: List of filter results dictionaries
        current_state: Current filter state dictionary
    """
    
    def __init__(self):
        """Initialize FilterState."""
        self.history: List[Dict[str, Any]] = []
        self.current_state: Dict[str, Any] = {}
    
    def add_result(
        self,
        timestamp: datetime,
        symbol: str,
        filter_results: Dict[str, bool],
        filter_reasons: Dict[str, str]
    ):
        """
        Add a filter result to history.
        
        Args:
            timestamp: Timestamp of the filter check
            symbol: Trading pair symbol
            filter_results: Dictionary of filter_name -> pass/fail
            filter_reasons: Dictionary of filter_name -> reason string
        """
        result = {
            'timestamp': timestamp,
            'symbol': symbol,
            'overall_pass': all(filter_results.values()),
            **filter_results,
            **{f"{k}_reason": v for k, v in filter_reasons.items()}
        }
        
        self.history.append(result)
        self.current_state = result
    
    def get_history(self, symbol: Optional[str] = None) -> pd.DataFrame:
        """
        Get filter history as DataFrame.
        
        Args:
            symbol: Optional symbol to filter by
        
        Returns:
            DataFrame with filter history
        """
        if len(self.history) == 0:
            return pd.DataFrame()
        
        df = pd.DataFrame(self.history)
        
        if symbol:
            df = df[df['symbol'] == symbol]
        
        return df
    
    def export_to_csv(self, filepath: str, symbol: Optional[str] = None):
        """
        Export filter history to CSV file.
        
        Args:
            filepath: Path to save CSV file
            symbol: Optional symbol to filter by
        """
        df = self.get_history(symbol)
        
        if df.empty:
            logging.warning("No filter history to export")
            return
        
        # Create directory if it doesn't exist
        Path(filepath).parent.mkdir(parents=True, exist_ok=True)
        
        df.to_csv(filepath, index=False)
        logging.info(f"Exported {len(df)} filter results to {filepath}")
    
    def get_pass_rate(self, filter_name: Optional[str] = None) -> float:
        """
        Calculate pass rate for a filter or overall.
        
        Args:
            filter_name: Optional filter name to calculate pass rate for
        
        Returns:
            Pass rate as float (0.0 to 1.0)
        """
        if len(self.history) == 0:
            return 0.0
        
        df = pd.DataFrame(self.history)
        
        if filter_name:
            if filter_name not in df.columns:
                return 0.0
            return df[filter_name].mean()
        else:
            return df['overall_pass'].mean()


def adx_filter(df: pd.DataFrame, threshold: float = 25.0, logger: Optional[logging.Logger] = None) -> bool:
    """
    ADX Filter: Check if ADX(14) < threshold.
    
    This filter blocks trades when ADX is too high (strong trend), 
    as we want to trade in ranging/weak trend conditions.
    
    Args:
        df: DataFrame with OHLCV data
        threshold: ADX threshold (default: 25.0)
        logger: Optional logger instance
    
    Returns:
        True if ADX < threshold (pass), False otherwise (block)
    """
    if logger is None:
        logger = logging.getLogger(__name__)
    
    try:
        adx = calculate_adx(df, period=14)
        
        if adx is None:
            logger.warning("ADX Filter: Insufficient data - BLOCKING")
            return False
        
        passed = adx < threshold
        reason = f"ADX={adx:.2f} {'<' if passed else '>='} threshold={threshold}"
        
        if passed:
            logger.info(f"ADX Filter: PASSED - {reason}")
        else:
            logger.info(f"ADX Filter: BLOCKED - {reason} (trend too strong)")
        
        return passed
    
    except Exception as e:
        logger.error(f"ADX Filter: Error - {e} - BLOCKING")
        return False


def ema_trend_filter(df_4h: pd.DataFrame, logger: Optional[logging.Logger] = None) -> bool:
    """
    EMA Trend Filter: Check if current price > 200 EMA on 4-hour data.
    
    This filter ensures we're trading in an uptrend.
    
    Args:
        df_4h: DataFrame with 4-hour OHLCV data
        logger: Optional logger instance
    
    Returns:
        True if price > EMA(200) (pass), False otherwise (block)
    """
    if logger is None:
        logger = logging.getLogger(__name__)
    
    try:
        if df_4h is None or len(df_4h) < 200:
            logger.warning("EMA Trend Filter: Insufficient 4h data - BLOCKING")
            return False
        
        ema_series = calculate_ema(df_4h, period=200)
        
        if ema_series is None or len(ema_series) == 0:
            logger.warning("EMA Trend Filter: Could not calculate EMA(200) - BLOCKING")
            return False
        
        current_price = df_4h['close'].iloc[-1]
        current_ema = ema_series.iloc[-1]
        
        passed = current_price > current_ema
        reason = f"Price=${current_price:.2f} {'>' if passed else '<='} EMA(200)=${current_ema:.2f}"
        
        if passed:
            logger.info(f"EMA Trend Filter: PASSED - {reason}")
        else:
            logger.info(f"EMA Trend Filter: BLOCKED - {reason} (not in uptrend)")
        
        return passed
    
    except Exception as e:
        logger.error(f"EMA Trend Filter: Error - {e} - BLOCKING")
        return False


def lower_low_filter(df: pd.DataFrame, lookback: int = 5, logger: Optional[logging.Logger] = None) -> bool:
    """
    Lower Low Filter: Check if current low is NOT a new lookback-day low.
    
    This filter blocks trades when price is making new lows.
    
    Args:
        df: DataFrame with OHLCV data
        lookback: Number of days to look back (default: 5)
        logger: Optional logger instance
    
    Returns:
        True if NOT making new low (pass), False if making new low (block)
    """
    if logger is None:
        logger = logging.getLogger(__name__)
    
    try:
        if df is None or len(df) < lookback + 1:
            logger.warning(f"Lower Low Filter: Insufficient data (need {lookback + 1} candles) - BLOCKING")
            return False
        
        if 'low' not in df.columns:
            logger.warning("Lower Low Filter: Missing 'low' column - BLOCKING")
            return False
        
        current_low = df['low'].iloc[-1]
        previous_lows = df['low'].iloc[-(lookback + 1):-1]  # Exclude current candle
        min_low = previous_lows.min()
        
        passed = current_low >= min_low
        reason = f"Current low={current_low:.2f}, Min low ({lookback} days)={min_low:.2f}"
        
        if passed:
            logger.info(f"Lower Low Filter: PASSED - {reason} (not making new low)")
        else:
            logger.info(f"Lower Low Filter: BLOCKED - {reason} (making new low)")
        
        return passed
    
    except Exception as e:
        logger.error(f"Lower Low Filter: Error - {e} - BLOCKING")
        return False


def bollinger_contraction_filter(
    df: pd.DataFrame,
    percentile: float = 40.0,
    window: int = 60,
    logger: Optional[logging.Logger] = None
) -> bool:
    """
    Bollinger Contraction Filter: Check if current BB width < percentile of last window days.
    
    This filter ensures we're trading in low volatility (contraction) conditions.
    
    Args:
        df: DataFrame with OHLCV data
        percentile: Percentile threshold (default: 40.0)
        window: Number of days to look back (default: 60)
        logger: Optional logger instance
    
    Returns:
        True if BB width < percentile (pass), False otherwise (block)
    """
    if logger is None:
        logger = logging.getLogger(__name__)
    
    try:
        if df is None or len(df) < window:
            logger.warning(f"Bollinger Contraction Filter: Insufficient data (need {window} candles) - BLOCKING")
            return False
        
        # Get current BB width
        current_bb = calculate_bollinger_bands(df, period=20, num_std=2.0)
        
        if current_bb is None:
            logger.warning("Bollinger Contraction Filter: Could not calculate current BB - BLOCKING")
            return False
        
        current_bb_width = current_bb['band_width']
        
        # Get percentile of BB width over window
        bb_percentile = calculate_bb_width_percentile(df, percentile=percentile, days=window)
        
        if bb_percentile is None:
            logger.warning("Bollinger Contraction Filter: Could not calculate BB percentile - BLOCKING")
            return False
        
        passed = current_bb_width < bb_percentile
        reason = f"Current BB width={current_bb_width:.4f}, {percentile}th percentile={bb_percentile:.4f}"
        
        if passed:
            logger.info(f"Bollinger Contraction Filter: PASSED - {reason} (low volatility)")
        else:
            logger.info(f"Bollinger Contraction Filter: BLOCKED - {reason} (volatility too high)")
        
        return passed
    
    except Exception as e:
        logger.error(f"Bollinger Contraction Filter: Error - {e} - BLOCKING")
        return False


def btc_dominance_filter(
    btc_dom_data: pd.DataFrame,
    max_change: float = 0.5,
    days: int = 7,
    logger: Optional[logging.Logger] = None
) -> bool:
    """
    BTC Dominance Filter: Check if BTC.D change < max_change% over last days.
    
    This filter blocks trades when BTC dominance is rising too fast.
    
    Args:
        btc_dom_data: DataFrame with BTC dominance data (must have 'close' or 'value' column)
        max_change: Maximum allowed change percentage (default: 0.5)
        days: Number of days to look back (default: 7)
        logger: Optional logger instance
    
    Returns:
        True if change < max_change% (pass), False otherwise (block)
    """
    if logger is None:
        logger = logging.getLogger(__name__)
    
    try:
        if btc_dom_data is None or len(btc_dom_data) < days:
            logger.warning(f"BTC Dominance Filter: Insufficient data (need {days} days) - BLOCKING")
            return False
        
        # Determine which column to use for dominance value
        value_col = None
        for col in ['close', 'value', 'dominance', 'btc_dominance']:
            if col in btc_dom_data.columns:
                value_col = col
                break
        
        if value_col is None:
            logger.warning("BTC Dominance Filter: No valid dominance column found - BLOCKING")
            return False
        
        current_value = btc_dom_data[value_col].iloc[-1]
        past_value = btc_dom_data[value_col].iloc[-days]
        
        change_pct = ((current_value - past_value) / past_value) * 100
        
        passed = change_pct < max_change
        reason = f"BTC.D change={change_pct:.2f}% over {days} days, max allowed={max_change}%"
        
        if passed:
            logger.info(f"BTC Dominance Filter: PASSED - {reason}")
        else:
            logger.info(f"BTC Dominance Filter: BLOCKED - {reason} (dominance rising too fast)")
        
        return passed
    
    except Exception as e:
        logger.error(f"BTC Dominance Filter: Error - {e} - BLOCKING")
        return False


def volume_filter(
    df: pd.DataFrame,
    threshold: float = 0.7,
    window: int = 20,
    logger: Optional[logging.Logger] = None
) -> bool:
    """
    Volume Filter: Check if today's volume ≥ threshold × 20-day average.
    
    This filter ensures sufficient liquidity.
    
    Args:
        df: DataFrame with OHLCV data
        threshold: Volume threshold multiplier (default: 0.7 = 70%)
        window: Number of days for average calculation (default: 20)
        logger: Optional logger instance
    
    Returns:
        True if volume >= threshold × average (pass), False otherwise (block)
    """
    if logger is None:
        logger = logging.getLogger(__name__)
    
    try:
        if df is None or len(df) < window + 1:
            logger.warning(f"Volume Filter: Insufficient data (need {window + 1} candles) - BLOCKING")
            return False
        
        if 'volume' not in df.columns:
            logger.warning("Volume Filter: Missing 'volume' column - BLOCKING")
            return False
        
        # Get current volume
        current_volume = df['volume'].iloc[-1]
        
        # Calculate average volume
        volume_analysis = calculate_volume_analysis(df)
        
        if volume_analysis is None:
            logger.warning("Volume Filter: Could not calculate volume analysis - BLOCKING")
            return False
        
        avg_volume = volume_analysis['avg_volume_20']
        threshold_volume = avg_volume * threshold
        
        passed = current_volume >= threshold_volume
        reason = f"Current volume={current_volume:,.0f}, Threshold ({threshold*100}% of avg)={threshold_volume:,.0f}, Avg={avg_volume:,.0f}"
        
        if passed:
            logger.info(f"Volume Filter: PASSED - {reason}")
        else:
            logger.info(f"Volume Filter: BLOCKED - {reason} (insufficient volume)")
        
        return passed
    
    except Exception as e:
        logger.error(f"Volume Filter: Error - {e} - BLOCKING")
        return False


def btc_volatility_filter(btc_df_4h: pd.DataFrame, max_move: float = 5.0, logger: Optional[logging.Logger] = None) -> bool:
    """
    BTC Volatility Filter: Check if BTC's last 4-hour candle moved < ±max_move%.
    
    This filter blocks trades when BTC is too volatile.
    
    Args:
        btc_df_4h: DataFrame with BTC 4-hour OHLCV data
        max_move: Maximum allowed move percentage (default: 5.0)
        logger: Optional logger instance
    
    Returns:
        True if move < ±max_move% (pass), False otherwise (block)
    """
    if logger is None:
        logger = logging.getLogger(__name__)
    
    try:
        if btc_df_4h is None or len(btc_df_4h) < 1:
            logger.warning("BTC Volatility Filter: No data - BLOCKING")
            return False
        
        if 'open' not in btc_df_4h.columns or 'close' not in btc_df_4h.columns:
            logger.warning("BTC Volatility Filter: Missing OHLC columns - BLOCKING")
            return False
        
        # Get last candle
        last_candle = btc_df_4h.iloc[-1]
        open_price = last_candle['open']
        close_price = last_candle['close']
        
        # Calculate move percentage
        move_pct = abs((close_price - open_price) / open_price) * 100
        
        passed = move_pct < max_move
        reason = f"BTC 4h move={move_pct:.2f}%, max allowed=±{max_move}%"
        
        if passed:
            logger.info(f"BTC Volatility Filter: PASSED - {reason}")
        else:
            logger.info(f"BTC Volatility Filter: BLOCKED - {reason} (BTC too volatile)")
        
        return passed
    
    except Exception as e:
        logger.error(f"BTC Volatility Filter: Error - {e} - BLOCKING")
        return False


def check_all_filters(
    data_dict: Dict[str, Any],
    logger: Optional[logging.Logger] = None,
    filter_state: Optional[FilterState] = None
) -> Dict[str, Any]:
    """
    Run all filters and return results.
    
    Expected data_dict structure:
    {
        'df': DataFrame with OHLCV data (for symbol being checked),
        'df_4h': DataFrame with 4-hour OHLCV data,
        'btc_df_4h': DataFrame with BTC 4-hour OHLCV data,
        'btc_dom_data': DataFrame with BTC dominance data,
        'symbol': Trading pair symbol (optional)
    }
    
    Args:
        data_dict: Dictionary containing all required data
        logger: Optional logger instance
        filter_state: Optional FilterState instance to track history
    
    Returns:
        Dictionary with filter results:
        {
            'overall_pass': bool,
            'adx_filter': bool,
            'ema_trend_filter': bool,
            'lower_low_filter': bool,
            'bollinger_contraction_filter': bool,
            'btc_dominance_filter': bool,
            'volume_filter': bool,
            'btc_volatility_filter': bool,
            'reasons': {filter_name: reason_string}
        }
    """
    if logger is None:
        logger = logging.getLogger(__name__)
    
    symbol = data_dict.get('symbol', 'UNKNOWN')
    logger.info(f"Checking all filters for {symbol}")
    
    # Get data
    df = data_dict.get('df')
    df_4h = data_dict.get('df_4h')
    btc_df_4h = data_dict.get('btc_df_4h')
    btc_dom_data = data_dict.get('btc_dom_data')
    
    # Initialize results
    results = {}
    reasons = {}
    
    # Run each filter
    try:
        # ADX Filter
        if df is not None:
            results['adx_filter'] = adx_filter(df, threshold=25.0, logger=logger)
            reasons['adx_filter'] = f"ADX filter {'passed' if results['adx_filter'] else 'blocked'}"
        else:
            results['adx_filter'] = False
            reasons['adx_filter'] = "No data provided"
        
        # EMA Trend Filter
        if df_4h is not None:
            results['ema_trend_filter'] = ema_trend_filter(df_4h, logger=logger)
            reasons['ema_trend_filter'] = f"EMA trend filter {'passed' if results['ema_trend_filter'] else 'blocked'}"
        else:
            results['ema_trend_filter'] = False
            reasons['ema_trend_filter'] = "No 4h data provided"
        
        # Lower Low Filter
        if df is not None:
            results['lower_low_filter'] = lower_low_filter(df, lookback=5, logger=logger)
            reasons['lower_low_filter'] = f"Lower low filter {'passed' if results['lower_low_filter'] else 'blocked'}"
        else:
            results['lower_low_filter'] = False
            reasons['lower_low_filter'] = "No data provided"
        
        # Bollinger Contraction Filter
        if df is not None:
            results['bollinger_contraction_filter'] = bollinger_contraction_filter(
                df, percentile=40.0, window=60, logger=logger
            )
            reasons['bollinger_contraction_filter'] = f"BB contraction filter {'passed' if results['bollinger_contraction_filter'] else 'blocked'}"
        else:
            results['bollinger_contraction_filter'] = False
            reasons['bollinger_contraction_filter'] = "No data provided"
        
        # BTC Dominance Filter
        if btc_dom_data is not None:
            results['btc_dominance_filter'] = btc_dominance_filter(
                btc_dom_data, max_change=0.5, days=7, logger=logger
            )
            reasons['btc_dominance_filter'] = f"BTC dominance filter {'passed' if results['btc_dominance_filter'] else 'blocked'}"
        else:
            results['btc_dominance_filter'] = False
            reasons['btc_dominance_filter'] = "No BTC dominance data provided"
        
        # Volume Filter
        if df is not None:
            results['volume_filter'] = volume_filter(df, threshold=0.7, window=20, logger=logger)
            reasons['volume_filter'] = f"Volume filter {'passed' if results['volume_filter'] else 'blocked'}"
        else:
            results['volume_filter'] = False
            reasons['volume_filter'] = "No data provided"
        
        # BTC Volatility Filter
        if btc_df_4h is not None:
            results['btc_volatility_filter'] = btc_volatility_filter(btc_df_4h, max_move=5.0, logger=logger)
            reasons['btc_volatility_filter'] = f"BTC volatility filter {'passed' if results['btc_volatility_filter'] else 'blocked'}"
        else:
            results['btc_volatility_filter'] = False
            reasons['btc_volatility_filter'] = "No BTC 4h data provided"
        
        # Calculate overall pass
        results['overall_pass'] = all(results.values())
        
        # Log summary
        passed_count = sum(1 for v in results.values() if v is True)
        total_count = len([k for k in results.keys() if k != 'overall_pass'])
        
        logger.info(
            f"Filter Summary for {symbol}: {passed_count}/{total_count} passed, "
            f"Overall: {'PASS' if results['overall_pass'] else 'BLOCK'}"
        )
        
        # Add to filter state if provided
        if filter_state is not None:
            filter_state.add_result(
                timestamp=datetime.now(),
                symbol=symbol,
                filter_results=results,
                filter_reasons=reasons
            )
        
        results['reasons'] = reasons
        return results
    
    except Exception as e:
        logger.error(f"Error checking filters: {e}", exc_info=True)
        results['overall_pass'] = False
        results['error'] = str(e)
        return results

