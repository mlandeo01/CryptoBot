"""
Example Usage of Market Filters Module
======================================

Demonstrates how to use the market filters module to check trading conditions.
"""

import pandas as pd
import numpy as np
import logging
from datetime import datetime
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


def create_example_data():
    """Create example OHLCV data for testing."""
    np.random.seed(42)
    n = 300
    base_price = 50000
    
    prices = []
    current_price = base_price
    for i in range(n):
        change = np.random.normal(0, 200)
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


def create_btc_dominance_data():
    """Create example BTC dominance data."""
    np.random.seed(42)
    n = 10
    base_dom = 50.0
    
    data = []
    for i in range(n):
        change = np.random.normal(0, 0.1)
        base_dom = max(30, min(70, base_dom + change))
        data.append({
            'timestamp': i,
            'close': base_dom,
            'value': base_dom
        })
    
    return pd.DataFrame(data)


def main():
    """Main example function."""
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    logger = logging.getLogger("MarketFiltersExample")
    
    print("=" * 70)
    print("Market Filters Example Usage")
    print("=" * 70)
    
    # Create sample data
    print("\n1. Creating sample data...")
    df = create_example_data()
    df_4h = create_example_data()  # Same data for simplicity
    btc_df_4h = create_example_data()
    btc_dom_data = create_btc_dominance_data()
    
    print(f"   Created OHLCV data: {len(df)} candles")
    print(f"   Created BTC dominance data: {len(btc_dom_data)} days")
    
    # Test individual filters
    print("\n2. Testing Individual Filters")
    print("-" * 70)
    
    # ADX Filter
    print("\n   ADX Filter:")
    adx_result = adx_filter(df, threshold=25.0, logger=logger)
    print(f"   Result: {'PASS' if adx_result else 'BLOCK'}")
    
    # EMA Trend Filter
    print("\n   EMA Trend Filter:")
    ema_result = ema_trend_filter(df_4h, logger=logger)
    print(f"   Result: {'PASS' if ema_result else 'BLOCK'}")
    
    # Lower Low Filter
    print("\n   Lower Low Filter:")
    lower_low_result = lower_low_filter(df, lookback=5, logger=logger)
    print(f"   Result: {'PASS' if lower_low_result else 'BLOCK'}")
    
    # Bollinger Contraction Filter
    print("\n   Bollinger Contraction Filter:")
    bb_result = bollinger_contraction_filter(df, percentile=40.0, window=60, logger=logger)
    print(f"   Result: {'PASS' if bb_result else 'BLOCK'}")
    
    # BTC Dominance Filter
    print("\n   BTC Dominance Filter:")
    btc_dom_result = btc_dominance_filter(btc_dom_data, max_change=0.5, days=7, logger=logger)
    print(f"   Result: {'PASS' if btc_dom_result else 'BLOCK'}")
    
    # Volume Filter
    print("\n   Volume Filter:")
    volume_result = volume_filter(df, threshold=0.7, window=20, logger=logger)
    print(f"   Result: {'PASS' if volume_result else 'BLOCK'}")
    
    # BTC Volatility Filter
    print("\n   BTC Volatility Filter:")
    btc_vol_result = btc_volatility_filter(btc_df_4h, max_move=5.0, logger=logger)
    print(f"   Result: {'PASS' if btc_vol_result else 'BLOCK'}")
    
    # Test all filters together
    print("\n3. Testing All Filters Together")
    print("-" * 70)
    
    data_dict = {
        'df': df,
        'df_4h': df_4h,
        'btc_df_4h': btc_df_4h,
        'btc_dom_data': btc_dom_data,
        'symbol': 'BTC/USDT'
    }
    
    # Create FilterState to track history
    filter_state = FilterState()
    
    results = check_all_filters(data_dict, logger=logger, filter_state=filter_state)
    
    print("\n   Filter Results:")
    print(f"   {'Filter':<30} {'Result':<10} {'Reason'}")
    print("   " + "-" * 70)
    
    for filter_name, passed in results.items():
        if filter_name in ['overall_pass', 'reasons']:
            continue
        
        reason = results['reasons'].get(filter_name, 'N/A')
        status = 'PASS' if passed else 'BLOCK'
        print(f"   {filter_name:<30} {status:<10} {reason}")
    
    print(f"\n   Overall Result: {'PASS - Trading allowed' if results['overall_pass'] else 'BLOCK - Trading blocked'}")
    
    # Demonstrate FilterState tracking
    print("\n4. FilterState History Tracking")
    print("-" * 70)
    
    # Add multiple results
    for i in range(3):
        # Modify data slightly for each iteration
        df_copy = df.copy()
        df_copy.iloc[-1, df_copy.columns.get_loc('close')] += np.random.normal(0, 100)
        
        data_dict['df'] = df_copy
        data_dict['symbol'] = f'BTC/USDT_{i}'
        
        check_all_filters(data_dict, logger=logger, filter_state=filter_state)
    
    # Get history
    history = filter_state.get_history()
    print(f"\n   Tracked {len(history)} filter checks")
    print(f"\n   History DataFrame shape: {history.shape}")
    print(f"   Columns: {list(history.columns)}")
    
    # Calculate pass rates
    print("\n   Filter Pass Rates:")
    for filter_name in ['adx_filter', 'ema_trend_filter', 'volume_filter']:
        if filter_name in history.columns:
            pass_rate = filter_state.get_pass_rate(filter_name)
            print(f"   {filter_name}: {pass_rate:.2%}")
    
    overall_pass_rate = filter_state.get_pass_rate()
    print(f"   Overall: {overall_pass_rate:.2%}")
    
    # Export to CSV
    print("\n5. Exporting Filter History to CSV")
    print("-" * 70)
    
    csv_path = "filter_history_example.csv"
    filter_state.export_to_csv(csv_path)
    print(f"   Exported to: {csv_path}")
    
    # Read back and verify
    df_exported = pd.read_csv(csv_path)
    print(f"   Exported {len(df_exported)} records")
    print(f"   Columns: {list(df_exported.columns)}")
    
    # Example of using filters in trading logic
    print("\n6. Example Trading Logic")
    print("-" * 70)
    
    def should_enter_trade(data_dict: dict) -> bool:
        """Example function using filters to decide if trade should be entered."""
        results = check_all_filters(data_dict)
        
        if results['overall_pass']:
            print("   ✓ All filters passed - Trade can be entered")
            return True
        else:
            print("   ✗ Some filters blocked - Trade should not be entered")
            blocked_filters = [k for k, v in results.items() 
                             if k not in ['overall_pass', 'reasons'] and not v]
            print(f"   Blocked filters: {', '.join(blocked_filters)}")
            return False
    
    # Test with current data
    should_enter = should_enter_trade(data_dict)
    print(f"\n   Trade Entry Decision: {'ENTER' if should_enter else 'DO NOT ENTER'}")
    
    print("\n" + "=" * 70)
    print("Example completed successfully!")
    print("=" * 70)


if __name__ == '__main__':
    main()

