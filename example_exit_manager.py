"""
Example Usage of Exit Manager Module
=====================================

Demonstrates complete trade lifecycle with all exit conditions.
"""

import logging
from datetime import datetime, timedelta
from exit_manager import (
    Trade,
    ExitManager,
    ExitReason,
    calculate_weighted_entry
)


def main():
    """Main example function."""
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    logger = logging.getLogger("ExitManagerExample")
    
    print("=" * 70)
    print("Exit Manager Example - Complete Trade Lifecycle")
    print("=" * 70)
    
    # Initialize ExitManager
    print("\n1. Initializing ExitManager...")
    exit_manager = ExitManager(trades_log_file="trades_log_example.csv")
    
    # Create a trade
    print("\n2. Creating a Trade")
    print("-" * 70)
    
    entry_price = 50000.0
    stop_loss = 49000.0
    atr = 500.0
    
    trade = Trade(
        symbol='BTC/USDT',
        entry_price=entry_price,
        entry_time=datetime.now() - timedelta(hours=1),
        size=0.1,
        stop_loss=stop_loss,
        atr=atr,
        tp1_price=entry_price + atr,      # 50500
        tp2_price=entry_price + (2 * atr)  # 51000
    )
    
    print(f"   Symbol: {trade.symbol}")
    print(f"   Entry Price: ${trade.entry_price:,.2f}")
    print(f"   Entry Time: {trade.entry_time}")
    print(f"   Size: {trade.size:.6f}")
    print(f"   Stop Loss: ${trade.stop_loss:,.2f}")
    print(f"   ATR: ${trade.atr:.2f}")
    print(f"   TP1: ${trade.tp1_price:,.2f} (entry + 1× ATR)")
    print(f"   TP2: ${trade.tp2_price:,.2f} (entry + 2× ATR)")
    print(f"   Remaining Size: {trade.remaining_size:.6f}")
    
    # Example 1: TP1 Hit - Partial Close
    print("\n3. Example 1: TP1 Hit - Partial Close (50%)")
    print("-" * 70)
    
    current_price = 50500.0
    current_high = 50500.0
    
    tp_action = exit_manager.check_take_profit(trade, current_price, current_high)
    
    if tp_action['action'] == 'close_partial':
        print(f"\n   ✓ TP1 Hit!")
        print(f"   Closing 50%: {tp_action['close_size']:.6f} at ${tp_action['close_price']:,.2f}")
        print(f"   P&L: ${tp_action['pnl']:.2f} ({tp_action['pnl_pct']:.2f}%)")
        
        # Update trade
        trade.remaining_size -= tp_action['close_size']
        trade.breakeven_triggered = True
        trade.current_stop_loss = trade.entry_price
        
        print(f"   Remaining Size: {trade.remaining_size:.6f}")
        print(f"   Stop moved to breakeven: ${trade.current_stop_loss:,.2f}")
        
        # Log the partial close
        exit_manager.log_closed_trade(
            trade=trade,
            exit_price=tp_action['close_price'],
            exit_size=tp_action['close_size'],
            reason=tp_action['reason'],
            pnl=tp_action['pnl'],
            pnl_pct=tp_action['pnl_pct']
        )
    
    # Example 2: Breakeven Stop Update
    print("\n4. Example 2: Breakeven Stop Update")
    print("-" * 70)
    
    # Create new trade for breakeven example
    trade2 = Trade(
        symbol='ETH/USDT',
        entry_price=3000.0,
        entry_time=datetime.now() - timedelta(hours=2),
        size=1.0,
        stop_loss=2900.0,
        atr=50.0,
        tp1_price=3050.0,
        tp2_price=3100.0
    )
    
    # Profit >= 0.75× ATR (37.5)
    profit_threshold = 0.75 * trade2.atr
    current_price_breakeven = trade2.entry_price + profit_threshold
    
    print(f"\n   Current Price: ${current_price_breakeven:.2f}")
    print(f"   Profit: ${current_price_breakeven - trade2.entry_price:.2f}")
    print(f"   Threshold (0.75× ATR): ${profit_threshold:.2f}")
    
    update = exit_manager.update_breakeven_stop(
        trade2,
        current_price=current_price_breakeven,
        candle_high=current_price_breakeven
    )
    
    if update['updated']:
        print(f"\n   ✓ Breakeven Stop Triggered!")
        print(f"   Stop moved: ${update['old_stop']:,.2f} → ${update['new_stop']:,.2f}")
        print(f"   Reason: {update['reason']}")
    
    # Example 3: TP2 Hit - Full Close
    print("\n5. Example 3: TP2 Hit - Close Remaining")
    print("-" * 70)
    
    current_price_tp2 = 51000.0
    current_high_tp2 = 51000.0
    
    tp2_action = exit_manager.check_take_profit(trade, current_price_tp2, current_high_tp2)
    
    if tp2_action['action'] == 'close_all':
        print(f"\n   ✓ TP2 Hit!")
        print(f"   Closing remaining: {tp2_action['close_size']:.6f} at ${tp2_action['close_price']:,.2f}")
        print(f"   P&L: ${tp2_action['pnl']:.2f} ({tp2_action['pnl_pct']:.2f}%)")
        
        # Log the final close
        exit_manager.log_closed_trade(
            trade=trade,
            exit_price=tp2_action['close_price'],
            exit_size=tp2_action['close_size'],
            reason=tp2_action['reason'],
            pnl=tp2_action['pnl'],
            pnl_pct=tp2_action['pnl_pct']
        )
    
    # Example 4: Stop Loss Hit
    print("\n6. Example 4: Stop Loss Hit")
    print("-" * 70)
    
    trade3 = Trade(
        symbol='SOL/USDT',
        entry_price=100.0,
        entry_time=datetime.now() - timedelta(hours=3),
        size=10.0,
        stop_loss=95.0,
        atr=5.0,
        tp1_price=105.0,
        tp2_price=110.0
    )
    
    current_price_sl = 95.0
    current_low_sl = 95.0
    
    sl_action = exit_manager.check_stop_loss(trade3, current_price_sl, current_low_sl)
    
    if sl_action['action'] == 'close_all':
        print(f"\n   ✗ Stop Loss Hit!")
        print(f"   Closing: {sl_action['close_size']:.6f} at ${sl_action['close_price']:,.2f}")
        print(f"   P&L: ${sl_action['pnl']:.2f} ({sl_action['pnl_pct']:.2f}%)")
        print(f"   Reason: {sl_action['reason']}")
        
        exit_manager.log_closed_trade(
            trade=trade3,
            exit_price=sl_action['close_price'],
            exit_size=sl_action['close_size'],
            reason=sl_action['reason'],
            pnl=sl_action['pnl'],
            pnl_pct=sl_action['pnl_pct']
        )
    
    # Example 5: Time-Based Exits
    print("\n7. Example 5: Time-Based Exits")
    print("-" * 70)
    
    # 20-hour exit
    trade_20h = Trade(
        symbol='ADA/USDT',
        entry_price=1.0,
        entry_time=datetime.now() - timedelta(hours=21),
        size=100.0,
        stop_loss=0.95,
        atr=0.05,
        tp1_price=1.05,
        tp2_price=1.10
    )
    
    print(f"\n   Trade open for 21 hours with no profit")
    time_action = exit_manager.check_time_based_exits(trade_20h, datetime.now())
    
    if time_action['action'] == 'move_to_breakeven':
        print(f"   ✓ Stop moved to breakeven after 20 hours")
        print(f"   Stop: ${time_action['old_stop']:.2f} → ${time_action['new_stop']:.2f}")
    
    # 48-hour exit
    trade_48h = Trade(
        symbol='DOT/USDT',
        entry_price=10.0,
        entry_time=datetime.now() - timedelta(hours=49),
        size=50.0,
        stop_loss=9.5,
        atr=0.5,
        tp1_price=10.5,
        tp2_price=11.0
    )
    
    print(f"\n   Trade open for 49 hours with no profit")
    time_action = exit_manager.check_time_based_exits(trade_48h, datetime.now())
    
    if time_action['action'] == 'close_all':
        print(f"   ✗ Closing at market after 48 hours")
        print(f"   Reason: {time_action['reason']}")
    
    # Example 6: Daily Close Exit
    print("\n8. Example 6: Daily Close Exit")
    print("-" * 70)
    
    # Test at 23:30 UTC
    test_time = datetime.now().replace(hour=23, minute=30, second=0, microsecond=0)
    in_window = exit_manager.check_daily_close_exit(test_time)
    
    print(f"   Test time: {test_time}")
    print(f"   In daily close window: {'Yes' if in_window else 'No'}")
    
    # Example 7: Process All Exits
    print("\n9. Example 7: Process All Exits (Complete Workflow)")
    print("-" * 70)
    
    # Create multiple trades
    open_trades = [
        Trade(
            symbol='BTC/USDT',
            entry_price=50000.0,
            entry_time=datetime.now() - timedelta(hours=2),
            size=0.1,
            stop_loss=49000.0,
            atr=500.0,
            tp1_price=50500.0,
            tp2_price=51000.0
        ),
        Trade(
            symbol='ETH/USDT',
            entry_price=3000.0,
            entry_time=datetime.now() - timedelta(hours=1),
            size=1.0,
            stop_loss=2900.0,
            atr=50.0,
            tp1_price=3050.0,
            tp2_price=3100.0
        ),
        Trade(
            symbol='SOL/USDT',
            entry_price=100.0,
            entry_time=datetime.now() - timedelta(hours=22),
            size=10.0,
            stop_loss=95.0,
            atr=5.0,
            tp1_price=105.0,
            tp2_price=110.0
        )
    ]
    
    # Current prices
    current_prices = {
        'BTC/USDT': {'close': 51000.0, 'high': 51000.0, 'low': 49500.0},
        'ETH/USDT': {'close': 3020.0, 'high': 3030.0, 'low': 2950.0},
        'SOL/USDT': {'close': 100.5, 'high': 101.0, 'low': 99.0}
    }
    
    # Candle data
    candle_data = {
        'BTC/USDT': {'high': 51000.0, 'low': 49500.0},
        'ETH/USDT': {'high': 3030.0, 'low': 2950.0},
        'SOL/USDT': {'high': 101.0, 'low': 99.0}
    }
    
    print(f"\n   Processing {len(open_trades)} open trades...")
    
    exit_orders = exit_manager.process_all_exits(
        trades_list=open_trades,
        current_prices=current_prices,
        current_time=datetime.now(),
        candle_data=candle_data
    )
    
    print(f"\n   Exit Orders Generated: {len(exit_orders)}")
    
    for i, order in enumerate(exit_orders, 1):
        print(f"\n   Order {i}:")
        print(f"   - Symbol: {order['symbol']}")
        print(f"   - Action: {order['action']}")
        print(f"   - Size: {order['size']:.6f}")
        print(f"   - Price: ${order['price']:,.2f}")
        print(f"   - P&L: ${order['pnl']:.2f} ({order['pnl_pct']:.2f}%)")
        print(f"   - Reason: {order['reason']}")
        
        # Log the trade
        exit_manager.log_closed_trade(
            trade=order['trade'],
            exit_price=order['price'],
            exit_size=order['size'],
            reason=order['reason'],
            pnl=order['pnl'],
            pnl_pct=order['pnl_pct']
        )
    
    # Example 8: Calculate Weighted Entry
    print("\n10. Example 8: Calculate Weighted Entry Price")
    print("-" * 70)
    
    # Multiple entries
    entry1_price = 50000.0
    entry1_size = 0.05
    entry2_price = 49000.0
    entry2_size = 0.05
    
    weighted_entry = calculate_weighted_entry(
        entry1_price=entry1_price,
        entry1_size=entry1_size,
        entry2_price=entry2_price,
        entry2_size=entry2_size
    )
    
    print(f"\n   Entry 1: ${entry1_price:,.2f} × {entry1_size:.6f}")
    print(f"   Entry 2: ${entry2_price:,.2f} × {entry2_size:.6f}")
    print(f"   Weighted Entry: ${weighted_entry:,.2f}")
    
    # Example 9: Calculate Realized P&L
    print("\n11. Example 9: Calculate Realized P&L")
    print("-" * 70)
    
    test_trade = Trade(
        symbol='BTC/USDT',
        entry_price=50000.0,
        entry_time=datetime.now(),
        size=0.1,
        stop_loss=49000.0,
        atr=500.0,
        tp1_price=50500.0,
        tp2_price=51000.0
    )
    
    exit_price = 51000.0
    exit_size = 0.1
    
    pnl_data = exit_manager.calculate_realized_pnl(
        trade=test_trade,
        exit_price=exit_price,
        exit_size=exit_size
    )
    
    print(f"\n   Entry Price: ${test_trade.entry_price:,.2f}")
    print(f"   Exit Price: ${exit_price:,.2f}")
    print(f"   Size: {exit_size:.6f}")
    print(f"   P&L: ${pnl_data['pnl']:.2f}")
    print(f"   P&L %: {pnl_data['pnl_pct']:.2f}%")
    
    # Summary
    print("\n12. Summary")
    print("-" * 70)
    
    print(f"\n   Total Closed Trades Logged: {len(exit_manager.closed_trades)}")
    print(f"   Trades Log File: {exit_manager.trades_log_file}")
    
    if exit_manager.closed_trades:
        total_pnl = sum(t['pnl_usd'] for t in exit_manager.closed_trades)
        total_pnl_pct = sum(t['pnl_pct'] for t in exit_manager.closed_trades) / len(exit_manager.closed_trades)
        
        print(f"   Average P&L: ${total_pnl / len(exit_manager.closed_trades):.2f}")
        print(f"   Average P&L %: {total_pnl_pct:.2f}%")
    
    print("\n" + "=" * 70)
    print("Example completed successfully!")
    print("=" * 70)


if __name__ == '__main__':
    main()

