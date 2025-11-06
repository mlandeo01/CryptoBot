"""
Example Usage of Technical Indicators Module
=============================================

Demonstrates how to use the technical indicators module with OHLCV data.
"""

import pandas as pd
import numpy as np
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


def create_example_data():
    """Create example OHLCV data."""
    # Generate sample price data
    np.random.seed(42)
    n = 300
    base_price = 50000
    
    prices = []
    current_price = base_price
    for i in range(n):
        change = np.random.normal(0, 200)
        current_price = max(100, current_price + change)
        prices.append(current_price)
    
    # Create OHLCV DataFrame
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


def main():
    """Main example function."""
    print("=" * 70)
    print("Technical Indicators Example Usage")
    print("=" * 70)
    
    # Create sample data
    print("\n1. Creating sample OHLCV data...")
    df = create_example_data()
    print(f"   Created DataFrame with {len(df)} candles")
    print(f"   Columns: {list(df.columns)}")
    print(f"   Price range: ${df['close'].min():.2f} - ${df['close'].max():.2f}")
    
    # Calculate ADX(14)
    print("\n2. Calculating ADX(14)...")
    adx = calculate_adx(df, period=14)
    if adx is not None:
        print(f"   ADX(14): {adx:.2f}")
        if adx > 25:
            print("   → Strong trend detected")
        elif adx > 20:
            print("   → Moderate trend detected")
        else:
            print("   → Weak trend or ranging market")
    else:
        print("   Insufficient data for ADX calculation")
    
    # Calculate EMA(200)
    print("\n3. Calculating EMA(200)...")
    ema_series = calculate_ema(df, period=200)
    if ema_series is not None:
        current_price = df['close'].iloc[-1]
        current_ema = ema_series.iloc[-1]
        print(f"   Current Price: ${current_price:.2f}")
        print(f"   EMA(200): ${current_ema:.2f}")
        if current_price > current_ema:
            print("   → Price is above EMA (bullish)")
        else:
            print("   → Price is below EMA (bearish)")
    else:
        print("   Insufficient data for EMA(200) calculation")
    
    # Calculate RSI(14)
    print("\n4. Calculating RSI(14)...")
    rsi = calculate_rsi(df, period=14)
    if rsi is not None:
        print(f"   RSI(14): {rsi:.2f}")
        if rsi > 70:
            print("   → Overbought condition")
        elif rsi < 30:
            print("   → Oversold condition")
        else:
            print("   → Neutral condition")
    else:
        print("   Insufficient data for RSI calculation")
    
    # Calculate Bollinger Bands
    print("\n5. Calculating Bollinger Bands (20, 2)...")
    bb = calculate_bollinger_bands(df, period=20, num_std=2.0)
    if bb is not None:
        current_price = df['close'].iloc[-1]
        print(f"   Current Price: ${current_price:.2f}")
        print(f"   Upper Band: ${bb['upper']:.2f}")
        print(f"   Middle Band (SMA): ${bb['middle']:.2f}")
        print(f"   Lower Band: ${bb['lower']:.2f}")
        print(f"   Band Width: {bb['band_width']:.4f}")
        
        if current_price > bb['upper']:
            print("   → Price above upper band (potential sell signal)")
        elif current_price < bb['lower']:
            print("   → Price below lower band (potential buy signal)")
        else:
            print("   → Price within bands")
    else:
        print("   Insufficient data for Bollinger Bands calculation")
    
    # Calculate BB Width Percentile
    print("\n6. Calculating 40th percentile of BB width over 60 days...")
    bb_percentile = calculate_bb_width_percentile(df, percentile=40.0, days=60)
    if bb_percentile is not None:
        print(f"   40th Percentile BB Width: {bb_percentile:.4f}")
        if bb is not None:
            current_bb_width = bb['band_width']
            print(f"   Current BB Width: {current_bb_width:.4f}")
            if current_bb_width > bb_percentile:
                print("   → Current volatility is above 40th percentile")
            else:
                print("   → Current volatility is below 40th percentile")
    else:
        print("   Insufficient data for BB width percentile calculation")
    
    # Calculate ATR(14)
    print("\n7. Calculating ATR(14)...")
    atr = calculate_atr(df, period=14)
    if atr is not None:
        current_price = df['close'].iloc[-1]
        atr_percent = (atr / current_price) * 100
        print(f"   ATR(14): ${atr:.2f}")
        print(f"   ATR as % of price: {atr_percent:.2f}%")
        if atr_percent > 2:
            print("   → High volatility")
        elif atr_percent < 1:
            print("   → Low volatility")
        else:
            print("   → Moderate volatility")
    else:
        print("   Insufficient data for ATR calculation")
    
    # Calculate ATR Median (60 days)
    print("\n8. Calculating 60-day median ATR (ATR_ref)...")
    atr_median = calculate_atr_median(df, period=14, days=60)
    if atr_median is not None:
        print(f"   ATR Median (60 days): ${atr_median:.2f}")
        if atr is not None:
            print(f"   Current ATR: ${atr:.2f}")
            if atr > atr_median:
                print("   → Current volatility is above median")
            else:
                print("   → Current volatility is below median")
    else:
        print("   Insufficient data for ATR median calculation")
    
    # Volume Analysis
    print("\n9. Volume Analysis...")
    volume_analysis = calculate_volume_analysis(df)
    if volume_analysis is not None:
        current_volume = df['volume'].iloc[-1]
        print(f"   Current Volume: {current_volume:,.0f}")
        print(f"   20-day Average Volume: {volume_analysis['avg_volume_20']:,.0f}")
        print(f"   3-candle Rolling Average: {volume_analysis['rolling_avg_volume_3']:,.0f}")
        
        if current_volume > volume_analysis['avg_volume_20'] * 1.5:
            print("   → High volume (above average)")
        elif current_volume < volume_analysis['avg_volume_20'] * 0.5:
            print("   → Low volume (below average)")
        else:
            print("   → Normal volume")
    else:
        print("   Insufficient data for volume analysis")
    
    # Price Patterns
    print("\n10. Price Pattern Detection...")
    is_hammer = detect_hammer_candle(df)
    is_bullish_engulfing = detect_bullish_engulfing(df)
    
    print(f"   Hammer Candle: {is_hammer}")
    if is_hammer:
        print("   → Hammer pattern detected (potential reversal)")
    
    print(f"   Bullish Engulfing: {is_bullish_engulfing}")
    if is_bullish_engulfing:
        print("   → Bullish engulfing pattern detected (potential reversal)")
    
    if not is_hammer and not is_bullish_engulfing:
        print("   → No bullish patterns detected")
    
    # Get All Indicators
    print("\n11. Getting All Indicators...")
    all_indicators = get_all_indicators(df)
    print(f"   Calculated {len(all_indicators)} indicator groups")
    print("\n   Summary:")
    print(f"   - ADX(14): {all_indicators['adx_14']:.2f if all_indicators['adx_14'] else 'N/A'}")
    print(f"   - EMA(200): {all_indicators['ema_200']:.2f if all_indicators['ema_200'] else 'N/A'}")
    print(f"   - RSI(14): {all_indicators['rsi_14']:.2f if all_indicators['rsi_14'] else 'N/A'}")
    if all_indicators['bollinger_bands']:
        print(f"   - BB Upper: ${all_indicators['bollinger_bands']['upper']:.2f}")
        print(f"   - BB Middle: ${all_indicators['bollinger_bands']['middle']:.2f}")
        print(f"   - BB Lower: ${all_indicators['bollinger_bands']['lower']:.2f}")
    print(f"   - ATR(14): ${all_indicators['atr_14']:.2f if all_indicators['atr_14'] else 'N/A'}")
    print(f"   - Hammer: {all_indicators['hammer_candle']}")
    print(f"   - Bullish Engulfing: {all_indicators['bullish_engulfing']}")
    
    print("\n" + "=" * 70)
    print("Example completed successfully!")
    print("=" * 70)


if __name__ == '__main__':
    main()

