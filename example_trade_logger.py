"""
Example Usage of Trade Logger Module
=====================================

Demonstrates how to use TradeLogger for logging trades and generating reports.
"""

import logging
from datetime import datetime, timedelta
from trade_logger import TradeLogger


def main():
    """Main example function."""
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    logger = logging.getLogger("TradeLoggerExample")
    
    print("=" * 70)
    print("Trade Logger Example Usage")
    print("=" * 70)
    
    # Initialize TradeLogger
    print("\n1. Initializing TradeLogger...")
    trade_logger = TradeLogger(data_dir="trade_data_example")
    
    print(f"   Data directory: {trade_logger.data_dir}")
    print(f"   Files initialized:")
    print(f"   - {trade_logger.trades_open_file.name}")
    print(f"   - {trade_logger.trades_closed_file.name}")
    print(f"   - {trade_logger.signals_log_file.name}")
    print(f"   - {trade_logger.daily_summary_file.name}")
    
    # Example 1: Log Trade Entry
    print("\n2. Example 1: Logging Trade Entry")
    print("-" * 70)
    
    entry_time = datetime.utcnow()
    
    success = trade_logger.log_trade_entry(
        symbol='BTC/USDT',
        entry_price=50000.0,
        size=0.1,
        stop_loss=49000.0,
        atr=500.0,
        timestamp=entry_time,
        tp1_price=50500.0,
        tp2_price=51000.0
    )
    
    print(f"   Trade entry logged: {'Success' if success else 'Failed'}")
    
    # Show open trades
    open_trades = trade_logger.get_open_trades()
    print(f"\n   Open trades: {len(open_trades)}")
    if len(open_trades) > 0:
        print(f"\n   Latest open trade:")
        latest = open_trades.iloc[-1]
        print(f"   - Symbol: {latest['symbol']}")
        print(f"   - Entry Price: ${latest['entry_price']:,.2f}")
        print(f"   - Size: {latest['size']:.6f}")
        print(f"   - Entry Value: ${latest['entry_value_usd']:,.2f}")
        print(f"   - Stop Loss: ${latest['stop_loss']:,.2f}")
        print(f"   - TP1: ${latest['tp1_price']:,.2f}")
        print(f"   - TP2: ${latest['tp2_price']:,.2f}")
    
    # Example 2: Log Trade Exit
    print("\n3. Example 2: Logging Trade Exit")
    print("-" * 70)
    
    exit_time = datetime.utcnow() + timedelta(hours=2)
    exit_price = 51000.0  # TP2 hit
    pnl = (exit_price - 50000.0) * 0.1
    pnl_pct = ((exit_price - 50000.0) / 50000.0) * 100
    
    success = trade_logger.log_trade_exit(
        symbol='BTC/USDT',
        exit_price=exit_price,
        pnl_pct=pnl_pct,
        pnl_usd=pnl,
        reason='TP2 Hit - Remaining closed',
        timestamp=exit_time,
        entry_timestamp=entry_time,
        entry_price=50000.0,
        size=0.1,
        stop_loss=49000.0
    )
    
    print(f"   Trade exit logged: {'Success' if success else 'Failed'}")
    print(f"   P&L: ${pnl:.2f} ({pnl_pct:.2f}%)")
    
    # Show closed trades
    closed_trades = trade_logger.get_closed_trades()
    print(f"\n   Closed trades: {len(closed_trades)}")
    if len(closed_trades) > 0:
        print(f"\n   Latest closed trade:")
        latest = closed_trades.iloc[-1]
        print(f"   - Symbol: {latest['symbol']}")
        print(f"   - Entry: ${latest['entry_price']:,.2f} @ {latest['entry_timestamp_utc']}")
        print(f"   - Exit: ${latest['exit_price']:,.2f} @ {latest['exit_timestamp_utc']}")
        print(f"   - P&L: ${latest['pnl_usd']:.2f} ({latest['pnl_pct']:.2f}%)")
        print(f"   - R:R Ratio: {latest['rr_ratio']:.2f}")
        print(f"   - Duration: {latest['duration_hours']:.2f} hours")
        print(f"   - Reason: {latest['exit_reason']}")
    
    # Verify trade moved from open to closed
    open_trades_after = trade_logger.get_open_trades()
    print(f"\n   Open trades after exit: {len(open_trades_after)}")
    
    # Example 3: Log Multiple Signals
    print("\n4. Example 3: Logging Entry Signals")
    print("-" * 70)
    
    # Accepted signal
    trade_logger.log_signal(
        symbol='ETH/USDT',
        signal_type='entry_signal',
        passed_filters=['adx_filter', 'ema_trend_filter', 'volume_filter'],
        reasons={
            'adx_filter': 'ADX=18.5 < 25',
            'ema_trend_filter': 'Price above EMA(200)',
            'signal': 'All checks passed'
        },
        signal_accepted=True,
        entry_price=3000.0,
        atr=50.0,
        calculated_size=1.0
    )
    
    # Rejected signal
    trade_logger.log_signal(
        symbol='SOL/USDT',
        signal_type='entry_signal',
        passed_filters=['adx_filter', 'ema_trend_filter'],
        reasons={
            'adx_filter': 'ADX=20.1 < 25',
            'volume_filter': 'Volume too low',
            'signal': 'Volume check failed'
        },
        signal_accepted=False
    )
    
    # Show signals
    signals = trade_logger.get_signals()
    print(f"\n   Total signals logged: {len(signals)}")
    print(f"\n   Signal breakdown:")
    accepted = len(signals[signals['signal_accepted'] == True])
    rejected = len(signals[signals['signal_accepted'] == False])
    print(f"   - Accepted: {accepted}")
    print(f"   - Rejected: {rejected}")
    
    if len(signals) > 0:
        print(f"\n   Latest signals:")
        for i, signal in signals.tail(3).iterrows():
            status = "ACCEPTED" if signal['signal_accepted'] else "REJECTED"
            print(f"   - {signal['symbol']}: {status} ({signal['signal_type']})")
    
    # Example 4: Generate Daily Summary
    print("\n5. Example 4: Generating Daily Summary")
    print("-" * 70)
    
    # Create more trades for summary
    today = datetime.utcnow()
    for i in range(5):
        trade_logger.log_trade_exit(
            symbol=f'COIN{i}/USDT',
            exit_price=100.0 + i * 2,
            pnl_pct=1.0 + i * 0.5,
            pnl_usd=10.0 + i * 5,
            reason='TP1 Hit' if i % 2 == 0 else 'TP2 Hit',
            timestamp=today,
            entry_timestamp=today - timedelta(hours=1),
            entry_price=100.0,
            size=0.1,
            stop_loss=95.0
        )
    
    # Generate summary
    summary = trade_logger.generate_daily_summary(today)
    
    if summary:
        print(f"\n   Daily Summary for {summary['date_utc']}:")
        print(f"   - Total Trades: {summary['total_trades']}")
        print(f"   - Winning Trades: {summary['winning_trades']}")
        print(f"   - Losing Trades: {summary['losing_trades']}")
        print(f"   - Win Rate: {summary['win_rate_pct']:.2f}%")
        print(f"   - Total P&L: ${summary['total_pnl_usd']:.2f} ({summary['total_pnl_pct']:.2f}%)")
        print(f"   - Avg P&L: ${summary['avg_pnl_usd']:.2f}")
        print(f"   - Avg R:R: {summary['avg_rr_ratio']:.2f}")
        print(f"   - Largest Win: ${summary['largest_win_usd']:.2f}")
        print(f"   - Largest Loss: ${summary['largest_loss_usd']:.2f}")
        print(f"   - Avg Duration: {summary['avg_trade_duration_hours']:.2f} hours")
        if summary.get('sharpe_ratio'):
            print(f"   - Sharpe Ratio: {summary['sharpe_ratio']:.2f}")
        if summary.get('profit_factor'):
            print(f"   - Profit Factor: {summary['profit_factor']:.2f}")
    
    # Example 5: Export Backtest Format
    print("\n6. Example 5: Exporting to Backtest Format")
    print("-" * 70)
    
    output_file = trade_logger.export_backtest_format()
    
    if output_file:
        print(f"   Exported to: {output_file}")
        
        # Read and show format
        import pandas as pd
        df = pd.read_csv(output_file)
        print(f"   Exported {len(df)} trades")
        print(f"\n   Backtest format columns:")
        for col in df.columns:
            print(f"   - {col}")
        
        if len(df) > 0:
            print(f"\n   Sample trade:")
            sample = df.iloc[0]
            print(f"   - Entry: {sample['entry_time']} @ ${sample['entry_price']:.2f}")
            print(f"   - Exit: {sample['exit_time']} @ ${sample['exit_price']:.2f}")
            print(f"   - P&L: ${sample['pnl']:.2f} ({sample['pnl_pct']:.2f}%)")
    
    # Example 6: Complete Trade Lifecycle
    print("\n7. Example 6: Complete Trade Lifecycle")
    print("-" * 70)
    
    def complete_trade_lifecycle():
        """Example complete trade lifecycle."""
        logger.info("=== Complete Trade Lifecycle ===")
        
        # 1. Signal detected
        trade_logger.log_signal(
            symbol='BTC/USDT',
            signal_type='entry_signal',
            passed_filters=['adx_filter', 'ema_trend_filter', 'volume_filter'],
            reasons={'signal': 'All checks passed'},
            signal_accepted=True,
            entry_price=50000.0,
            atr=500.0,
            calculated_size=0.1
        )
        
        # 2. Trade entered
        entry_time = datetime.utcnow()
        trade_logger.log_trade_entry(
            symbol='BTC/USDT',
            entry_price=50000.0,
            size=0.1,
            stop_loss=49000.0,
            atr=500.0,
            timestamp=entry_time
        )
        
        logger.info("Trade entered")
        
        # 3. Partial exit at TP1
        tp1_time = entry_time + timedelta(hours=1)
        trade_logger.log_trade_exit(
            symbol='BTC/USDT',
            exit_price=50500.0,
            pnl_pct=1.0,
            pnl_usd=50.0,
            reason='TP1 Hit - 50% closed',
            timestamp=tp1_time,
            entry_timestamp=entry_time,
            entry_price=50000.0,
            size=0.05,  # 50% of position
            stop_loss=49000.0
        )
        
        logger.info("Partial exit at TP1")
        
        # 4. Final exit at TP2
        tp2_time = tp1_time + timedelta(hours=1)
        trade_logger.log_trade_exit(
            symbol='BTC/USDT',
            exit_price=51000.0,
            pnl_pct=2.0,
            pnl_usd=50.0,
            reason='TP2 Hit - Remaining closed',
            timestamp=tp2_time,
            entry_timestamp=entry_time,
            entry_price=50000.0,
            size=0.05,  # Remaining 50%
            stop_loss=50000.0  # Breakeven stop
        )
        
        logger.info("Final exit at TP2")
    
    complete_trade_lifecycle()
    
    # Example 7: Archive Old Logs
    print("\n8. Example 7: Archiving Old Logs")
    print("-" * 70)
    
    # Create some old trades
    old_date = datetime.utcnow() - timedelta(days=100)
    for i in range(3):
        trade_logger.log_trade_exit(
            symbol=f'OLD{i}/USDT',
            exit_price=100.0,
            pnl_pct=1.0,
            pnl_usd=10.0,
            reason='TP1',
            timestamp=old_date,
            entry_timestamp=old_date - timedelta(hours=1),
            entry_price=99.0,
            size=0.1,
            stop_loss=95.0
        )
    
    # Archive logs older than 90 days
    archived_count = trade_logger.archive_old_logs(days=90, compress=True)
    
    print(f"   Archived {archived_count} files")
    print(f"   Archive directory: {trade_logger.data_dir / 'archive'}")
    
    # Summary
    print("\n9. Summary")
    print("-" * 70)
    
    print(f"\n   Files created in {trade_logger.data_dir}:")
    print(f"   - trades_open.csv: {len(trade_logger.get_open_trades())} trades")
    print(f"   - trades_closed.csv: {len(trade_logger.get_closed_trades())} trades")
    print(f"   - signals_log.csv: {len(trade_logger.get_signals())} signals")
    
    # Show file sizes
    import os
    for file in [trade_logger.trades_open_file, trade_logger.trades_closed_file, 
                 trade_logger.signals_log_file, trade_logger.daily_summary_file]:
        if file.exists():
            size = os.path.getsize(file)
            print(f"   - {file.name}: {size:,} bytes")
    
    print("\n" + "=" * 70)
    print("Example completed successfully!")
    print("=" * 70)


if __name__ == '__main__':
    main()

