"""
Comprehensive Test Suite for Trading Bot
=========================================

Validates the entire system before going live.
Uses pytest framework for testing.
"""

import pytest
import pandas as pd
import numpy as np
import logging
import time
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import shutil
import json

# Import all modules to test
from websocket_handler import BinanceWebSocketHandler
from technical_indicators import (
    calculate_adx, calculate_ema, calculate_rsi, calculate_bollinger_bands,
    calculate_atr, calculate_volume_analysis, detect_hammer_candle,
    detect_bullish_engulfing, get_all_indicators
)
from market_filters import check_all_filters
from entry_signals import (
    detect_entry_signal, check_price_low, check_rsi_or_bb,
    check_reversal_candle, check_volume_spike, check_candle_range,
    check_zero_volume_candles
)
from risk_manager import RiskManager
from exit_manager import ExitManager, Trade
from performance_monitor import PerformanceMonitor, AlertManager
from trade_logger import TradeLogger


# Test configuration
TEST_CONFIG = {
    'equity': 10000.0,
    'risk_per_trade': 0.0075,
    'daily_loss_cap': 0.025,
    'max_portfolio_exposure': 0.03
}


@pytest.fixture
def temp_dir():
    """Create temporary directory for test files."""
    temp_path = Path(tempfile.mkdtemp())
    yield temp_path
    shutil.rmtree(temp_path)


@pytest.fixture
def sample_ohlcv_data():
    """Generate sample OHLCV data for testing."""
    np.random.seed(42)
    n = 300
    base_price = 50000
    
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


@pytest.fixture
def logger():
    """Setup test logger."""
    logging.basicConfig(level=logging.WARNING)
    return logging.getLogger("TestSuite")


def test_data_pipeline(sample_ohlcv_data, logger):
    """Test data pipeline with WebSocket simulation."""
    logger.info("Testing data pipeline...")
    
    # Simulate 1 hour of data (60 minutes)
    df = sample_ohlcv_data.head(60).copy()
    
    # Test 1: Verify all indicators calculate correctly
    indicators = get_all_indicators(df)
    
    assert indicators is not None, "Indicators should not be None"
    assert 'adx_14' in indicators, "ADX should be calculated"
    assert 'rsi_14' in indicators, "RSI should be calculated"
    assert 'bollinger_bands' in indicators, "Bollinger Bands should be calculated"
    assert 'atr_14' in indicators, "ATR should be calculated"
    
    # Test 2: Check no NaN values in critical columns
    assert not df['close'].isna().any(), "Close prices should not have NaN"
    assert not df['high'].isna().any(), "High prices should not have NaN"
    assert not df['low'].isna().any(), "Low prices should not have NaN"
    assert not df['volume'].isna().any(), "Volume should not have NaN"
    
    # Test 3: Verify indicator values are reasonable
    if indicators['adx_14'] is not None:
        assert 0 <= indicators['adx_14'] <= 100, "ADX should be 0-100"
    
    if indicators['rsi_14'] is not None:
        assert 0 <= indicators['rsi_14'] <= 100, "RSI should be 0-100"
    
    if indicators['atr_14'] is not None:
        assert indicators['atr_14'] > 0, "ATR should be positive"
    
    logger.info("✓ Data pipeline test passed")


def test_entry_signal_detection(logger, temp_dir):
    """Test entry signal detection with known setups."""
    logger.info("Testing entry signal detection...")
    
    # Create test data with known setup
    # Setup: RSI < 30, hammer candle, price at low, volume spike
    np.random.seed(42)
    base_price = 50000
    
    # Create declining price to trigger RSI < 30
    prices = []
    current_price = base_price
    for i in range(20):
        current_price -= 200  # Declining
        prices.append(current_price)
    
    # Last candle: hammer pattern
    last_price = prices[-1]
    body_size = 50
    prices[-1] = last_price + body_size  # Close higher
    low_price = last_price - body_size * 2.5  # Long lower wick
    
    data = []
    for i, close in enumerate(prices):
        if i == len(prices) - 1:
            # Hammer candle
            high = close + body_size * 0.3
            low = low_price
            open_price = close - body_size
        else:
            high = close * 1.01
            low = close * 0.99
            open_price = prices[i-1] if i > 0 else close
        
        # Volume spike on last candle
        volume = 20000 if i == len(prices) - 1 else 8000
        
        data.append({
            'timestamp': i,
            'open': open_price,
            'high': high,
            'low': low,
            'close': close,
            'volume': volume
        })
    
    df = pd.DataFrame(data)
    
    # Test 1: Verify signal detection
    signal_result = detect_entry_signal(df, market_filters_passed=True, logger=logger)
    
    assert signal_result is not None, "Signal result should not be None"
    assert 'signal' in signal_result, "Signal result should have 'signal' key"
    assert 'checks' in signal_result, "Signal result should have 'checks' key"
    
    # Test 2: Test individual checks
    price_low_passed, _ = check_price_low(df, lookback_range=(3, 5), logger=logger)
    rsi_bb_passed, _ = check_rsi_or_bb(df, logger=logger)
    reversal_passed, _ = check_reversal_candle(df, logger=logger)
    volume_spike_passed, _ = check_volume_spike(df, logger=logger)
    
    # Test 3: Test filter rejection
    # Create data that should fail filters
    bad_data = df.copy()
    bad_data.iloc[-1, bad_data.columns.get_loc('volume')] = 100  # Very low volume
    
    volume_check_passed, _ = check_volume_spike(bad_data, logger=logger)
    assert not volume_check_passed, "Volume spike check should fail with low volume"
    
    logger.info("✓ Entry signal detection test passed")


def test_position_sizing(logger, temp_dir):
    """Test position sizing with different scenarios."""
    logger.info("Testing position sizing...")
    
    risk_manager = RiskManager(
        total_equity=TEST_CONFIG['equity'],
        risk_per_trade=TEST_CONFIG['risk_per_trade'],
        max_portfolio_exposure=TEST_CONFIG['max_portfolio_exposure'],
        data_file=str(temp_dir / "risk_data.json")
    )
    
    # Test 1: Normal position sizing
    entry_price = 50000.0
    stop_loss = 49000.0
    atr_current = 500.0
    atr_ref = 600.0
    
    size, details = risk_manager.calculate_position_size(
        entry_price=entry_price,
        stop_loss_price=stop_loss,
        atr_current=atr_current,
        atr_ref=atr_ref
    )
    
    assert size > 0, "Position size should be positive"
    assert 'volatility_adjustment' in details, "Should include volatility adjustment"
    
    # Expected size: (10000 * 0.0075) / (50000 - 49000) = 75 / 1000 = 0.075
    # With volatility adjustment: 0.075 * (600/500) = 0.09
    expected_base_size = (TEST_CONFIG['equity'] * TEST_CONFIG['risk_per_trade']) / (entry_price - stop_loss)
    assert abs(size - expected_base_size * (atr_ref / atr_current)) < 0.01, "Size calculation should match formula"
    
    # Test 2: Verify size never exceeds 3% of equity
    position_value = size * entry_price
    max_value = TEST_CONFIG['equity'] * TEST_CONFIG['max_portfolio_exposure']
    
    assert position_value <= max_value, f"Position value ${position_value:.2f} should not exceed ${max_value:.2f}"
    
    # Test 3: Test with different ATR values
    test_cases = [
        (500.0, 400.0),  # Current > Ref (reduce size)
        (500.0, 600.0),  # Current < Ref (increase size)
        (500.0, 500.0),  # Equal (no adjustment)
    ]
    
    for atr_curr, atr_ref in test_cases:
        size_test, _ = risk_manager.calculate_position_size(
            entry_price=entry_price,
            stop_loss_price=stop_loss,
            atr_current=atr_curr,
            atr_ref=atr_ref
        )
        
        assert size_test > 0, f"Size should be positive for ATR: {atr_curr}/{atr_ref}"
        
        # Verify volatility weighting
        if atr_curr != atr_ref:
            base_size = (TEST_CONFIG['equity'] * TEST_CONFIG['risk_per_trade']) / (entry_price - stop_loss)
            expected_adjustment = atr_ref / atr_curr
            if atr_curr > atr_ref:
                assert size_test < base_size, "Size should be reduced when current ATR > ref"
            else:
                assert size_test > base_size, "Size should be increased when current ATR < ref"
    
    logger.info("✓ Position sizing test passed")


def test_exit_logic(logger, temp_dir):
    """Test all exit scenarios."""
    logger.info("Testing exit logic...")
    
    exit_manager = ExitManager(trades_log_file=str(temp_dir / "trades_log.csv"), logger=logger)
    
    # Create test trade
    entry_price = 50000.0
    atr = 500.0
    trade = Trade(
        symbol='BTC/USDT',
        entry_price=entry_price,
        entry_time=datetime.now() - timedelta(hours=1),
        size=0.1,
        stop_loss=49000.0,
        atr=atr,
        tp1_price=entry_price + atr,      # 50500
        tp2_price=entry_price + (2 * atr)  # 51000
    )
    
    # Test 1: TP1 Hit - Partial Close
    tp1_action = exit_manager.check_take_profit(
        trade,
        current_price=50500.0,
        current_high=50500.0
    )
    
    assert tp1_action['action'] == 'close_partial', "TP1 should trigger partial close"
    assert tp1_action['close_size'] == trade.size * 0.5, "Should close 50% at TP1"
    assert tp1_action.get('trigger_breakeven'), "TP1 should trigger breakeven"
    
    # Update trade after TP1
    trade.remaining_size -= tp1_action['close_size']
    trade.breakeven_triggered = True
    trade.current_stop_loss = trade.entry_price
    
    # Test 2: TP2 Hit - Full Close
    tp2_action = exit_manager.check_take_profit(
        trade,
        current_price=51000.0,
        current_high=51000.0
    )
    
    assert tp2_action['action'] == 'close_all', "TP2 should trigger full close"
    assert tp2_action['close_size'] == trade.remaining_size, "Should close remaining"
    
    # Test 3: Stop Loss Hit
    trade2 = Trade(
        symbol='ETH/USDT',
        entry_price=3000.0,
        entry_time=datetime.now() - timedelta(hours=1),
        size=1.0,
        stop_loss=2900.0,
        atr=50.0,
        tp1_price=3050.0,
        tp2_price=3100.0
    )
    
    sl_action = exit_manager.check_stop_loss(
        trade2,
        current_price=2900.0,
        current_low=2900.0
    )
    
    assert sl_action['action'] == 'close_all', "Stop loss should trigger full close"
    assert sl_action['close_price'] == trade2.stop_loss, "Should close at stop loss price"
    
    # Verify P&L calculation
    expected_pnl = (2900.0 - 3000.0) * 1.0  # -100
    assert abs(sl_action['pnl'] - expected_pnl) < 0.01, "P&L calculation should be correct"
    
    # Test 4: 48-Hour Timeout Exit
    old_trade = Trade(
        symbol='SOL/USDT',
        entry_price=100.0,
        entry_time=datetime.now() - timedelta(hours=49),
        size=10.0,
        stop_loss=95.0,
        atr=5.0,
        tp1_price=105.0,
        tp2_price=110.0
    )
    
    time_action = exit_manager.check_time_based_exits(old_trade, datetime.now())
    
    assert time_action['action'] == 'close_all', "48h timeout should trigger close"
    assert time_action['reason'] == "48 Hours - No profit - Closed at market", "Should have correct reason"
    
    logger.info("✓ Exit logic test passed")


def test_risk_limits(logger, temp_dir):
    """Test risk limit enforcement."""
    logger.info("Testing risk limits...")
    
    risk_manager = RiskManager(
        total_equity=TEST_CONFIG['equity'],
        risk_per_trade=TEST_CONFIG['risk_per_trade'],
        daily_loss_cap=TEST_CONFIG['daily_loss_cap'],
        data_file=str(temp_dir / "risk_data.json")
    )
    
    # Test 1: 3 Consecutive Losses → Pause
    for i in range(3):
        risk_manager.record_trade_result(
            symbol=f'COIN{i}/USDT',
            entry_price=100.0,
            exit_price=95.0,
            size=1.0,
            pnl=-5.0,
            pnl_percentage=-5.0
        )
    
    assert risk_manager.consecutive_losses == 3, "Should have 3 consecutive losses"
    
    should_pause, reason = risk_manager.should_pause_trading()
    assert should_pause, "Should pause after 3 consecutive losses"
    assert 'consecutive losses' in reason.lower(), "Reason should mention consecutive losses"
    
    # Reset for next test
    risk_manager.consecutive_losses = 0
    
    # Test 2: 2.5% Daily Loss → Trading Stops
    # Add losses until we hit 2.5% of equity
    daily_loss_target = TEST_CONFIG['equity'] * TEST_CONFIG['daily_loss_cap']  # 250
    
    current_loss = 0
    trade_count = 0
    while current_loss < daily_loss_target and trade_count < 10:
        loss_amount = 30.0  # Each trade loses $30
        risk_manager.record_trade_result(
            symbol=f'LOSS{trade_count}/USDT',
            entry_price=100.0,
            exit_price=97.0,
            size=1.0,
            pnl=-loss_amount,
            pnl_percentage=-3.0
        )
        current_loss += loss_amount
        trade_count += 1
    
    # Check daily loss limit
    daily_check_passed, daily_reason = risk_manager.check_daily_loss_limit()
    
    # Should fail if we've exceeded the limit
    if current_loss >= daily_loss_target:
        assert not daily_check_passed, "Daily loss check should fail when limit exceeded"
    
    logger.info("✓ Risk limits test passed")


def test_order_execution(logger):
    """Test order execution and filling."""
    logger.info("Testing order execution...")
    
    from main import OrderExecutor
    
    order_executor = OrderExecutor(logger, {})
    
    # Test 1: Place 100 limit orders
    orders_placed = []
    np.random.seed(42)
    
    for i in range(100):
        symbol = 'BTC/USDT'
        current_price = 50000.0
        # Random price within ±2% of current
        price_offset = np.random.uniform(-0.02, 0.02)
        order_price = current_price * (1 + price_offset)
        
        order = order_executor.place_limit_order(
            symbol=symbol,
            side='buy',
            price=order_price,
            size=0.1,
            order_id=f"test_order_{i}"
        )
        orders_placed.append(order)
    
    assert len(order_executor.get_pending_orders()) == 100, "Should have 100 pending orders"
    
    # Test 2: Simulate fills (price movements)
    filled_count = 0
    current_price = 50000.0
    
    for order in orders_placed:
        # Simulate price movement
        price_moved_down = np.random.uniform(0.95, 1.0) * current_price
        
        filled = order_executor.check_order_fills(
            order['id'],
            current_price=price_moved_down,
            current_low=price_moved_down * 0.99
        )
        
        if filled:
            filled_count += 1
    
    fill_rate = filled_count / len(orders_placed)
    logger.info(f"Fill rate: {fill_rate:.2%} ({filled_count}/100)")
    
    # Should have reasonable fill rate (not exactly 60%, but should be > 0)
    assert fill_rate > 0, "Should have some order fills"
    
    # Test 3: Verify timeouts work
    # Create an old order
    old_order = order_executor.place_limit_order(
        symbol='BTC/USDT',
        side='buy',
        price=49000.0,
        size=0.1,
        order_id="old_order"
    )
    
    # Manually set old timestamp
    order_executor.pending_orders['old_order']['timestamp'] = datetime.now() - timedelta(minutes=6)
    
    # Check fill (should timeout)
    filled = order_executor.check_order_fills(
        'old_order',
        current_price=50000.0,
        current_low=49500.0
    )
    
    # Order should be in timeout state or removed
    assert 'old_order' not in order_executor.pending_orders or \
           order_executor.pending_orders['old_order']['status'] == 'timeout', \
           "Old orders should timeout"
    
    logger.info("✓ Order execution test passed")


def test_performance_calculations(logger, temp_dir):
    """Test performance metric calculations."""
    logger.info("Testing performance calculations...")
    
    monitor = PerformanceMonitor(performance_log_file=str(temp_dir / "performance_log.csv"))
    
    # Generate 50 random trades
    np.random.seed(42)
    trades_data = []
    
    for i in range(50):
        pnl = np.random.normal(50, 100)  # Random P&L
        trades_data.append({
            'pnl_usd': pnl,
            'pnl_pct': pnl / 100  # Simplified
        })
    
    trades_df = pd.DataFrame(trades_data)
    
    # Test 1: Profit Factor
    profit_factor = monitor.calculate_profit_factor(trades_df)
    
    assert profit_factor is not None, "Profit factor should be calculated"
    wins = trades_df[trades_df['pnl_usd'] > 0]['pnl_usd'].sum()
    losses = abs(trades_df[trades_df['pnl_usd'] < 0]['pnl_usd'].sum())
    expected_pf = wins / losses if losses > 0 else float('inf')
    
    assert abs(profit_factor - expected_pf) < 0.01, "Profit factor calculation should be correct"
    
    # Test 2: Max Drawdown
    # Create equity curve
    equity_curve = pd.Series([10000.0])
    for pnl in trades_df['pnl_usd']:
        equity_curve = pd.concat([equity_curve, pd.Series([equity_curve.iloc[-1] + pnl])])
    
    dd_data = monitor.calculate_max_drawdown(equity_curve)
    
    assert 'max_drawdown_pct' in dd_data, "Should return max drawdown percentage"
    assert dd_data['max_drawdown_pct'] <= 0, "Max drawdown should be negative or zero"
    
    # Test 3: Sharpe Ratio
    returns = equity_curve.pct_change().dropna() * 100
    if len(returns) >= 14:
        sharpe = monitor.calculate_sharpe_ratio(returns, window=14)
        
        if sharpe is not None:
            assert isinstance(sharpe, float), "Sharpe should be a float"
    
    logger.info("✓ Performance calculations test passed")


def test_full_system_test(logger, temp_dir):
    """Run full system test with simulated tick data."""
    logger.info("Testing full system integration...")
    
    # Initialize all components
    risk_manager = RiskManager(
        total_equity=TEST_CONFIG['equity'],
        data_file=str(temp_dir / "risk_data.json")
    )
    
    exit_manager = ExitManager(trades_log_file=str(temp_dir / "trades_log.csv"))
    trade_logger = TradeLogger(data_dir=str(temp_dir / "trade_data"))
    
    # Simulate 1 day of trading
    start_time = datetime.utcnow()
    signals_detected = 0
    trades_entered = 0
    trades_exited = 0
    
    # Generate tick data for 24 hours (simplified - 24 data points)
    np.random.seed(42)
    base_price = 50000
    
    for hour in range(24):
        # Simulate price movement
        price_change = np.random.normal(0, 200)
        current_price = base_price + price_change
        
        # Create OHLCV data
        data_points = []
        for i in range(60):  # 60 minutes per hour
            close = current_price + np.random.normal(0, 50)
            high = close * 1.01
            low = close * 0.99
            open_price = close
            volume = np.random.uniform(5000, 15000)
            
            data_points.append({
                'timestamp': hour * 60 + i,
                'open': open_price,
                'high': high,
                'low': low,
                'close': close,
                'volume': volume
            })
        
        df = pd.DataFrame(data_points)
        
        # Check for entry signals (every 4 hours)
        if hour % 4 == 0:
            # Check market filters (simplified)
            btc_dom_data = pd.DataFrame({'close': [50.0] * 10, 'value': [50.0] * 10})
            
            data_dict = {
                'df': df,
                'df_4h': df.tail(4),  # Simplified
                'btc_df_4h': df.tail(4),
                'btc_dom_data': btc_dom_data,
                'symbol': 'BTC/USDT'
            }
            
            # Check filters (simplified - may pass or fail)
            try:
                filter_results = check_all_filters(data_dict, logger=logger)
                
                if filter_results.get('overall_pass'):
                    signal_result = detect_entry_signal(df, market_filters_passed=True, logger=logger)
                    
                    if signal_result.get('signal'):
                        signals_detected += 1
                        
                        # Log signal
                        trade_logger.log_signal(
                            symbol='BTC/USDT',
                            signal_type='entry_signal',
                            passed_filters=list(filter_results.keys()),
                            reasons=signal_result.get('reasons', {}),
                            signal_accepted=True
                        )
                        
                        # Enter trade (simplified)
                        if len(exit_manager.process_all_exits([], {}, datetime.now())) == 0:  # No exits
                            trades_entered += 1
                            
                            entry_price = signal_result['entry_price']
                            atr = signal_result.get('atr', 500.0)
                            
                            trade_logger.log_trade_entry(
                                symbol='BTC/USDT',
                                entry_price=entry_price,
                                size=0.1,
                                stop_loss=entry_price * 0.98,
                                atr=atr
                            )
            
            except Exception as e:
                logger.warning(f"Error in signal check: {e}")
        
        # Process exits (simplified)
        if trades_entered > trades_exited:
            # Simulate some exits
            if np.random.random() < 0.1:  # 10% chance of exit per hour
                trades_exited += 1
                
                trade_logger.log_trade_exit(
                    symbol='BTC/USDT',
                    exit_price=current_price * 1.02,
                    pnl_pct=2.0,
                    pnl_usd=100.0,
                    reason='TP2 Hit',
                    entry_timestamp=start_time,
                    entry_price=current_price * 0.98,
                    size=0.1,
                    stop_loss=current_price * 0.96
                )
    
    # Verify logs were created
    assert trade_logger.signals_log_file.exists(), "Signals log should exist"
    assert trade_logger.trades_closed_file.exists(), "Closed trades log should exist"
    
    # Verify we detected some signals
    signals = trade_logger.get_signals()
    assert len(signals) > 0, "Should have detected some signals"
    
    logger.info(f"✓ Full system test passed: {signals_detected} signals, {trades_entered} trades entered")


def run_test_suite():
    """Run all tests and generate report."""
    print("=" * 70)
    print("Trading Bot Test Suite")
    print("=" * 70)
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    results = []
    start_time = time.time()
    
    temp_dir = Path(tempfile.mkdtemp())
    logger = logging.getLogger("TestSuite")
    logger.setLevel(logging.INFO)
    
    # Generate sample data once
    np.random.seed(42)
    n = 300
    base_price = 50000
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
    sample_data = pd.DataFrame(data)
    
    # Test functions to run
    tests = [
        ('test_data_pipeline', test_data_pipeline, (sample_data, logger)),
        ('test_entry_signal_detection', test_entry_signal_detection, (logger, temp_dir)),
        ('test_position_sizing', test_position_sizing, (logger, temp_dir)),
        ('test_exit_logic', test_exit_logic, (logger, temp_dir)),
        ('test_risk_limits', test_risk_limits, (logger, temp_dir)),
        ('test_order_execution', test_order_execution, (logger,)),
        ('test_performance_calculations', test_performance_calculations, (logger, temp_dir)),
        ('test_full_system_test', test_full_system_test, (logger, temp_dir)),
    ]
    
    # Run tests
    for test_name, test_func, test_args in tests:
        try:
            test_start = time.time()
            print(f"Running {test_name}...", end=" ", flush=True)
            
            test_func(*test_args)
            
            test_duration = time.time() - test_start
            results.append({
                'test': test_name,
                'status': 'PASS',
                'duration': test_duration
            })
            print("PASS ✓")
        
        except AssertionError as e:
            test_duration = time.time() - test_start
            results.append({
                'test': test_name,
                'status': 'FAIL',
                'error': str(e),
                'duration': test_duration
            })
            print(f"FAIL ✗ - {e}")
        
        except Exception as e:
            test_duration = time.time() - test_start
            results.append({
                'test': test_name,
                'status': 'FAIL',
                'error': f"{type(e).__name__}: {str(e)}",
                'duration': test_duration
            })
            print(f"FAIL ✗ - {type(e).__name__}: {e}")
    
    # Cleanup
    if temp_dir.exists():
        shutil.rmtree(temp_dir)
    
    # Generate report
    duration = time.time() - start_time
    
    print("\n" + "=" * 70)
    print("Test Results Summary")
    print("=" * 70)
    
    passed = sum(1 for r in results if r['status'] == 'PASS')
    failed = sum(1 for r in results if r['status'] == 'FAIL')
    
    print(f"\nTotal Tests: {len(results)}")
    print(f"Passed: {passed} ✓")
    print(f"Failed: {failed} ✗")
    print(f"Duration: {duration:.2f} seconds")
    print(f"Status: {'ALL TESTS PASSED ✓' if failed == 0 else 'SOME TESTS FAILED ✗'}")
    
    print("\nDetailed Results:")
    print("-" * 70)
    for result in results:
        status_icon = "✓" if result['status'] == 'PASS' else "✗"
        duration_str = f" ({result['duration']:.2f}s)"
        print(f"{status_icon} {result['test']}: {result['status']}{duration_str}")
        if 'error' in result:
            print(f"   Error: {result['error']}")
    
    print("\n" + "=" * 70)
    
    # Save report to file
    report_file = "test_report.txt"
    with open(report_file, 'w') as f:
        f.write("=" * 70 + "\n")
        f.write("Trading Bot Test Suite Report\n")
        f.write("=" * 70 + "\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write(f"Total Tests: {len(results)}\n")
        f.write(f"Passed: {passed} ✓\n")
        f.write(f"Failed: {failed} ✗\n")
        f.write(f"Duration: {duration:.2f} seconds\n\n")
        f.write("Detailed Results:\n")
        f.write("-" * 70 + "\n")
        for result in results:
            status_icon = "✓" if result['status'] == 'PASS' else "✗"
            f.write(f"{status_icon} {result['test']}: {result['status']}\n")
            if 'error' in result:
                f.write(f"   Error: {result['error']}\n")
    
    print(f"\nReport saved to: {report_file}")
    
    return failed == 0


if __name__ == "__main__":
    success = run_test_suite()
    exit(0 if success else 1)

