"""
Example Usage of Performance Monitor Module
============================================

Demonstrates performance tracking and alert functionality.
"""

import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from performance_monitor import PerformanceMonitor, AlertManager


def main():
    """Main example function."""
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    logger = logging.getLogger("PerformanceMonitorExample")
    
    print("=" * 70)
    print("Performance Monitor Example Usage")
    print("=" * 70)
    
    # Initialize PerformanceMonitor
    print("\n1. Initializing PerformanceMonitor...")
    monitor = PerformanceMonitor(performance_log_file="performance_log_example.csv")
    
    # Create sample trade data
    print("\n2. Creating Sample Trade Data")
    print("-" * 70)
    
    trades_df = pd.DataFrame({
        'timestamp': pd.date_range(start='2024-01-01', periods=30, freq='D'),
        'symbol': ['BTC/USDT'] * 30,
        'entry_price': 50000.0,
        'exit_price': [50000 + np.random.normal(0, 500) for _ in range(30)],
        'stop_loss': 49000.0,
        'size': 0.1,
        'pnl_usd': [np.random.normal(50, 150) for _ in range(30)],
        'pnl_pct': [np.random.normal(1, 3) for _ in range(30)]
    })
    
    # Create equity history
    initial_equity = 10000.0
    equity_history = pd.Series([initial_equity])
    
    for pnl in trades_df['pnl_usd']:
        equity_history = pd.concat([equity_history, pd.Series([equity_history.iloc[-1] + pnl])])
    
    print(f"   Created {len(trades_df)} trades")
    print(f"   Equity range: ${equity_history.min():,.2f} - ${equity_history.max():,.2f}")
    
    # Example 1: Calculate Sharpe Ratio
    print("\n3. Example 1: Calculate Sharpe Ratio")
    print("-" * 70)
    
    returns = equity_history.pct_change().dropna() * 100
    sharpe = monitor.calculate_sharpe_ratio(returns, window=14)
    
    print(f"   Returns series length: {len(returns)}")
    print(f"   Sharpe Ratio (14-day): {sharpe:.2f if sharpe else 'N/A'}")
    if sharpe:
        print(f"   Status: {'PASS' if sharpe >= 1.2 else 'FAIL'} (Target: ≥1.2)")
    
    # Example 2: Calculate Profit Factor
    print("\n4. Example 2: Calculate Profit Factor")
    print("-" * 70)
    
    profit_factor = monitor.calculate_profit_factor(trades_df)
    
    print(f"   Profit Factor: {profit_factor:.2f if profit_factor else 'N/A'}")
    if profit_factor:
        print(f"   Status: {'PASS' if profit_factor >= 1.5 else 'FAIL'} (Target: ≥1.5)")
    
    # Calculate components
    winning_trades = trades_df[trades_df['pnl_usd'] > 0]
    losing_trades = trades_df[trades_df['pnl_usd'] < 0]
    sum_wins = winning_trades['pnl_usd'].sum()
    sum_losses = abs(losing_trades['pnl_usd'].sum())
    
    print(f"   Sum of Wins: ${sum_wins:.2f}")
    print(f"   Sum of Losses: ${sum_losses:.2f}")
    print(f"   Profit Factor = {sum_wins:.2f} / {sum_losses:.2f} = {profit_factor:.2f}")
    
    # Example 3: Calculate Max Drawdown
    print("\n5. Example 3: Calculate Max Drawdown")
    print("-" * 70)
    
    dd_data = monitor.calculate_max_drawdown(equity_history)
    
    print(f"   Max Drawdown: {dd_data['max_drawdown_pct']:.2f}%")
    print(f"   Max Drawdown Value: ${dd_data['max_drawdown_value']:.2f}")
    print(f"   Status: {'PASS' if dd_data['max_drawdown_pct'] >= -20.0 else 'FAIL'} (Target: ≥-20%)")
    
    # Example 4: Check Pause Conditions
    print("\n6. Example 4: Check Pause Conditions")
    print("-" * 70)
    
    pause_result = monitor.check_pause_conditions(
        sharpe=sharpe,
        equity_curve=equity_history,
        last_30_trades=trades_df.tail(30)
    )
    
    print(f"   Should Pause: {'YES' if pause_result['pause'] else 'NO'}")
    print(f"   Reason: {pause_result['reason']}")
    
    # Example 5: Log Daily Metrics
    print("\n7. Example 5: Log Daily Metrics")
    print("-" * 70)
    
    current_equity = equity_history.iloc[-1]
    daily_pnl = trades_df.iloc[-1]['pnl_usd'] if len(trades_df) > 0 else 0.0
    
    monitor.log_daily_metrics(
        equity=current_equity,
        daily_pnl=daily_pnl,
        trades_df=trades_df,
        equity_history=equity_history
    )
    
    print(f"   Logged daily metrics:")
    print(f"   - Equity: ${current_equity:,.2f}")
    print(f"   - Daily P&L: ${daily_pnl:.2f}")
    print(f"   - Saved to: {monitor.performance_log_file}")
    
    # Example 6: Export Metrics Report
    print("\n8. Example 6: Export Metrics Report")
    print("-" * 70)
    
    report = monitor.export_metrics_report(
        trades_df=trades_df,
        equity_history=equity_history,
        report_file="performance_report_example.txt"
    )
    
    print(f"   Report generated:")
    print(f"   - Sharpe Ratio: {report['metrics']['sharpe_ratio']:.2f if report['metrics']['sharpe_ratio'] else 'N/A'}")
    print(f"   - Profit Factor: {report['metrics']['profit_factor']:.2f if report['metrics']['profit_factor'] else 'N/A'}")
    print(f"   - Max Drawdown: {report['metrics']['max_drawdown_pct']:.2f}%")
    print(f"   - Win Rate: {report['metrics']['win_rate_pct']:.2f}%")
    print(f"   - Report saved to: performance_report_example.txt")
    
    # Initialize AlertManager
    print("\n9. Initializing AlertManager...")
    print("-" * 70)
    
    # Note: Replace with your actual Discord webhook URL for testing
    discord_webhook_url = None  # Set to your webhook URL for testing
    
    # Email configuration (example - replace with your settings)
    email_config = {
        'smtp_server': 'smtp.gmail.com',
        'smtp_port': '587',
        'sender': 'your_email@gmail.com',
        'password': 'your_app_password',  # Use app-specific password
        'recipient': 'recipient@gmail.com'
    }
    
    alert_manager = AlertManager(
        discord_webhook_url=discord_webhook_url,
        email_config=email_config,
        alerts_log_file="alerts_log_example.csv"
    )
    
    print(f"   AlertManager initialized")
    print(f"   Discord webhook: {'Configured' if discord_webhook_url else 'Not configured'}")
    print(f"   Email: {'Configured' if email_config.get('sender') else 'Not configured'}")
    
    # Example 7: Send Discord Alert (Trade Fill)
    print("\n10. Example 7: Send Discord Alert (Trade Fill)")
    print("-" * 70)
    
    if discord_webhook_url:
        # Uncomment to test with real webhook
        # alert_manager.send_discord_webhook(
        #     message="Test trade fill alert",
        #     title="Trade Executed",
        #     color=0x00ff00
        # )
        print("   Discord webhook test skipped (no URL configured)")
    else:
        print("   Discord webhook URL not configured - skipping test")
        print("   To test: Set discord_webhook_url in code")
    
    # Example 8: Trigger Alert for Trade Fill
    print("\n11. Example 8: Trigger Alert for Trade Fill")
    print("-" * 70)
    
    alert_manager.trigger_alert_if_needed(
        event_type='trade_fill',
        data={
            'symbol': 'BTC/USDT',
            'side': 'buy',
            'price': 50000.0,
            'size': 0.1
        }
    )
    
    print("   Trade fill alert triggered")
    print("   (Check alerts_log_example.csv for log entry)")
    
    # Example 9: Trigger Alert for Loss Streak
    print("\n12. Example 9: Trigger Alert for Loss Streak")
    print("-" * 70)
    
    alert_manager.trigger_alert_if_needed(
        event_type='loss_streak',
        data={'consecutive_losses': 3}
    )
    
    print("   Loss streak alert triggered (3 consecutive losses)")
    
    # Example 10: Trigger Alert for API Error
    print("\n13. Example 10: Trigger Alert for API Error")
    print("-" * 70)
    
    alert_manager.trigger_alert_if_needed(
        event_type='api_error',
        data={
            'symbol': 'BTC/USDT',
            'error': 'Connection timeout'
        }
    )
    
    print("   API error alert triggered")
    
    # Example 11: Trigger Daily Summary Email
    print("\n14. Example 11: Trigger Daily Summary Email")
    print("-" * 70)
    
    # Calculate daily summary metrics
    daily_win_rate = (len(winning_trades) / len(trades_df) * 100) if len(trades_df) > 0 else 0.0
    
    alert_manager.trigger_alert_if_needed(
        event_type='daily_summary',
        data={
            'equity': current_equity,
            'daily_pnl': daily_pnl,
            'win_rate': daily_win_rate,
            'sharpe': sharpe
        }
    )
    
    print("   Daily summary email triggered")
    print("   (Email sent if configured, otherwise logged)")
    
    # Example 12: Complete Workflow
    print("\n15. Complete Performance Monitoring Workflow")
    print("-" * 70)
    
    def complete_workflow_example():
        """Example complete workflow."""
        logger.info("\n=== Complete Performance Monitoring Workflow ===")
        
        # 1. After trade closes, update metrics
        new_trade = {
            'symbol': 'ETH/USDT',
            'entry_price': 3000.0,
            'exit_price': 3100.0,
            'pnl_usd': 100.0,
            'pnl_pct': 3.33
        }
        
        # Add to trades DataFrame
        new_trade_df = pd.DataFrame([new_trade])
        updated_trades = pd.concat([trades_df, new_trade_df], ignore_index=True)
        
        # Update equity
        updated_equity = equity_history.iloc[-1] + new_trade['pnl_usd']
        updated_equity_history = pd.concat([equity_history, pd.Series([updated_equity])])
        
        # 2. Log daily metrics
        monitor.log_daily_metrics(
            equity=updated_equity,
            daily_pnl=new_trade['pnl_usd'],
            trades_df=updated_trades,
            equity_history=updated_equity_history
        )
        
        # 3. Check pause conditions
        updated_returns = updated_equity_history.pct_change().dropna() * 100
        updated_sharpe = monitor.calculate_sharpe_ratio(updated_returns, window=14)
        
        pause_check = monitor.check_pause_conditions(
            sharpe=updated_sharpe,
            equity_curve=updated_equity_history,
            last_30_trades=updated_trades.tail(30)
        )
        
        if pause_check['pause']:
            # 4. Trigger pause alert
            alert_manager.trigger_alert_if_needed(
                event_type='pause_triggered',
                data={'reason': pause_check['reason']}
            )
            logger.warning("Trading paused!")
        
        # 5. Send trade fill alert
        alert_manager.trigger_alert_if_needed(
            event_type='trade_fill',
            data={
                'symbol': new_trade['symbol'],
                'side': 'sell',
                'price': new_trade['exit_price'],
                'size': 0.1
            }
        )
        
        logger.info("Workflow completed")
    
    complete_workflow_example()
    
    # Summary
    print("\n16. Summary")
    print("-" * 70)
    
    print(f"\n   Performance Log: {monitor.performance_log_file}")
    print(f"   Alerts Log: {alert_manager.alerts_log_file}")
    print(f"   Report File: performance_report_example.txt")
    
    print("\n   Key Metrics:")
    print(f"   - Sharpe Ratio: {sharpe:.2f if sharpe else 'N/A'}")
    print(f"   - Profit Factor: {profit_factor:.2f if profit_factor else 'N/A'}")
    print(f"   - Max Drawdown: {dd_data['max_drawdown_pct']:.2f}%")
    print(f"   - Win Rate: {(len(winning_trades) / len(trades_df) * 100) if len(trades_df) > 0 else 0:.2f}%")
    
    print("\n   To set up Discord webhooks:")
    print("   1. Go to Discord Server Settings > Integrations > Webhooks")
    print("   2. Create new webhook")
    print("   3. Copy webhook URL")
    print("   4. Set discord_webhook_url in AlertManager")
    
    print("\n" + "=" * 70)
    print("Example completed successfully!")
    print("=" * 70)


if __name__ == '__main__':
    main()

