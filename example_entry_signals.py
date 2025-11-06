"""
Example Usage of Entry Signals Module
======================================

Demonstrates complete workflow for detecting entry signals and managing positions.
"""

import pandas as pd
import numpy as np
import logging
from datetime import datetime
from entry_signals import (
    detect_entry_signal,
    EntryManager,
    check_price_low,
    check_rsi_or_bb,
    check_reversal_candle,
    check_volume_spike,
    check_candle_range,
    check_zero_volume_candles
)


def create_example_data():
    """Create example OHLCV data that might trigger entry signals."""
    np.random.seed(42)
    n = 250
    base_price = 50000
    
    # Create price data with a recent dip
    prices = []
    current_price = base_price
    
    for i in range(n):
        # Create a dip in the last 5 candles
        if i >= n - 5:
            change = np.random.normal(-50, 30)  # Downward pressure
        else:
            change = np.random.normal(0, 100)
        
        current_price = max(100, current_price + change)
        prices.append(current_price)
    
    # Create OHLCV data
    data = []
    for i, close in enumerate(prices):
        volatility = np.random.uniform(0.98, 1.02)
        high = close * volatility
        low = close / volatility
        
        # Create hammer pattern in last candle
        if i == n - 1:
            body_size = abs(close - prices[i-1]) if i > 0 else close * 0.01
            low = close - body_size * 2.5  # Long lower wick
            high = close + body_size * 0.3  # Small upper wick
        
        open_price = prices[i-1] if i > 0 else close
        
        # Increase volume in last candle
        if i == n - 1:
            volume = np.random.uniform(20000, 30000)  # Higher volume
        else:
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
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    logger = logging.getLogger("EntrySignalsExample")
    
    print("=" * 70)
    print("Entry Signals Example Usage")
    print("=" * 70)
    
    # Create sample data
    print("\n1. Creating sample OHLCV data...")
    df = create_example_data()
    print(f"   Created {len(df)} candles")
    print(f"   Current price: ${df['close'].iloc[-1]:.2f}")
    print(f"   Price range: ${df['low'].min():.2f} - ${df['high'].max():.2f}")
    
    # Test individual checks
    print("\n2. Testing Individual Entry Checks")
    print("-" * 70)
    
    # Price Low Check
    print("\n   Price Low Check (3-5 day low):")
    passed, reason = check_price_low(df, lookback_range=(3, 5), logger=logger)
    print(f"   Result: {'PASS' if passed else 'FAIL'}")
    print(f"   Reason: {reason}")
    
    # RSI/BB Check
    print("\n   RSI/BB Check (RSI < 30 OR touched lower BB):")
    passed, reason = check_rsi_or_bb(df, logger=logger)
    print(f"   Result: {'PASS' if passed else 'FAIL'}")
    print(f"   Reason: {reason}")
    
    # Reversal Candle Check
    print("\n   Reversal Candle Check (Hammer OR Bullish Engulfing):")
    passed, reason = check_reversal_candle(df, logger=logger)
    print(f"   Result: {'PASS' if passed else 'FAIL'}")
    print(f"   Reason: {reason}")
    
    # Volume Spike Check
    print("\n   Volume Spike Check (> 1.5× avg of previous 3):")
    passed, reason = check_volume_spike(df, logger=logger)
    print(f"   Result: {'PASS' if passed else 'FAIL'}")
    print(f"   Reason: {reason}")
    
    # Candle Range Check
    print("\n   Candle Range Check (< 4× ATR(14)):")
    passed, reason = check_candle_range(df, logger=logger)
    print(f"   Result: {'PASS' if passed else 'FAIL'}")
    print(f"   Reason: {reason}")
    
    # Zero Volume Check
    print("\n   Zero Volume Check (≤ 2 in last 10 candles):")
    passed, reason = check_zero_volume_candles(df, lookback=10, max_zeros=2, logger=logger)
    print(f"   Result: {'PASS' if passed else 'FAIL'}")
    print(f"   Reason: {reason}")
    
    # Test complete entry signal detection
    print("\n3. Complete Entry Signal Detection")
    print("-" * 70)
    
    # Simulate market filters passed
    market_filters_passed = True
    
    result = detect_entry_signal(df, market_filters_passed=market_filters_passed, logger=logger)
    
    print(f"\n   Entry Signal Result: {'SIGNAL DETECTED ✓' if result['signal'] else 'NO SIGNAL ✗'}")
    print(f"   Timestamp: {result['timestamp']}")
    print(f"   Entry Price: ${result['entry_price']:.2f}")
    print(f"   ATR(14): ${result['atr']:.2f if result['atr'] else 'N/A'}")
    print(f"   Market Filters Passed: {result['market_filters_passed']}")
    
    print("\n   Check Results:")
    for check_name, check_passed in result['checks'].items():
        status = '✓ PASS' if check_passed else '✗ FAIL'
        print(f"   - {check_name:<20} {status}")
    
    print("\n   Detailed Reasons:")
    for i, reason in enumerate(result['reasons'], 1):
        print(f"   {i}. {reason}")
    
    # Test EntryManager
    print("\n4. EntryManager Position Management")
    print("-" * 70)
    
    manager = EntryManager(logger=logger)
    
    # Check if we can enter
    symbol = 'BTC/USDT'
    if result['signal']:
        print(f"\n   Entry signal detected for {symbol}")
        
        if manager.can_enter_position(symbol):
            print(f"   ✓ Can enter position for {symbol}")
            
            # Enter position
            success = manager.enter_position(
                symbol=symbol,
                entry_price=result['entry_price'],
                atr=result['atr'],
                size=1.0,
                stop_loss=result['entry_price'] * 0.98,  # 2% stop loss
                take_profit=result['entry_price'] * 1.05  # 5% take profit
            )
            
            if success:
                print(f"   ✓ Position entered successfully")
                
                # Get position details
                position = manager.get_position(symbol)
                print(f"\n   Position Details:")
                print(f"   - Entry Price: ${position['entry_price']:.2f}")
                print(f"   - Entry Time: {position['entry_time']}")
                print(f"   - ATR: ${position['atr']:.2f}")
                print(f"   - Size: {position['size']}")
                print(f"   - Stop Loss: ${position['stop_loss']:.2f}")
                print(f"   - Take Profit: ${position['take_profit']:.2f}")
                print(f"   - Scale-in Window: {position['scale_in_window_end']}")
                
                # Add scale-in order
                scale_in_price = result['entry_price'] * 0.97  # 3% below entry
                scale_success = manager.add_scale_in_order(
                    symbol=symbol,
                    price=scale_in_price,
                    size=0.5,
                    order_type='limit'
                )
                
                if scale_success:
                    print(f"\n   ✓ Scale-in order added at ${scale_in_price:.2f}")
                    
                    # Get scale-in orders
                    orders = manager.get_scale_in_orders(symbol)
                    print(f"   Pending scale-in orders: {len(orders)}")
                    for i, order in enumerate(orders, 1):
                        print(f"   {i}. Price: ${order['price']:.2f}, Size: {order['size']}, Type: {order['type']}")
                else:
                    print(f"\n   ✗ Could not add scale-in order")
                
                # Check scale-in window
                window_open = manager.check_scale_in_window(symbol)
                print(f"\n   Scale-in window open: {'Yes' if window_open else 'No'}")
                
                # Simulate exiting position
                print("\n   Simulating position exit...")
                exit_price = result['entry_price'] * 1.03  # 3% profit
                exit_result = manager.exit_position(symbol, exit_price=exit_price)
                
                if exit_result:
                    print(f"   ✓ Position exited at ${exit_price:.2f}")
                    print(f"   P&L: ${exit_result['pnl']:.2f} ({exit_result['pnl_pct']:.2f}%)")
                    print(f"   Duration: {exit_result['exit_time'] - exit_result['entry_time']}")
            else:
                print(f"   ✗ Failed to enter position")
        else:
            print(f"   ✗ Cannot enter position (already exists)")
    else:
        print(f"\n   No entry signal - position not entered")
    
    # Track entry signals
    print("\n5. Entry Signal History Tracking")
    print("-" * 70)
    
    # Add signal to history
    manager.add_entry_signal(symbol, result)
    
    # Get history
    history = manager.get_entry_signals_history(symbol)
    print(f"\n   Tracked {len(history)} entry signals for {symbol}")
    
    if history:
        latest = history[-1]
        print(f"\n   Latest Signal:")
        print(f"   - Timestamp: {latest['timestamp']}")
        print(f"   - Signal: {'YES' if latest['signal'] else 'NO'}")
        print(f"   - Entry Price: ${latest['entry_price']:.2f}")
        print(f"   - ATR: ${latest['atr']:.2f if latest['atr'] else 'N/A'}")
    
    # Example workflow
    print("\n6. Complete Trading Workflow Example")
    print("-" * 70)
    
    def trading_workflow(symbol: str, df: pd.DataFrame, market_filters_passed: bool):
        """Example complete trading workflow."""
        logger.info(f"\n=== Trading Workflow for {symbol} ===")
        
        # 1. Check entry signal
        signal_result = detect_entry_signal(df, market_filters_passed, logger)
        
        # 2. Record signal
        manager.add_entry_signal(symbol, signal_result)
        
        # 3. Enter position if signal detected
        if signal_result['signal'] and manager.can_enter_position(symbol):
            manager.enter_position(
                symbol=symbol,
                entry_price=signal_result['entry_price'],
                atr=signal_result['atr'],
                size=1.0
            )
            logger.info(f"Position entered for {symbol} at ${signal_result['entry_price']:.2f}")
            return True
        
        return False
    
    # Run workflow
    entry_made = trading_workflow('ETH/USDT', df, market_filters_passed=True)
    print(f"\n   Workflow result: {'Position entered' if entry_made else 'No position entered'}")
    
    # Show active positions
    active_positions = manager.get_active_positions()
    print(f"\n   Active positions: {len(active_positions)}")
    for sym, pos in active_positions.items():
        print(f"   - {sym}: Entry=${pos['entry_price']:.2f}, Size={pos['size']}")
    
    print("\n" + "=" * 70)
    print("Example completed successfully!")
    print("=" * 70)


if __name__ == '__main__':
    main()

