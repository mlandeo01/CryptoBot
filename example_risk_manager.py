"""
Example Usage of Risk Manager Module
=====================================

Demonstrates how to use the RiskManager for position sizing and risk control.
"""

import logging
from datetime import datetime
from risk_manager import RiskManager


def main():
    """Main example function."""
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    logger = logging.getLogger("RiskManagerExample")
    
    print("=" * 70)
    print("Risk Manager Example Usage")
    print("=" * 70)
    
    # Initialize RiskManager
    print("\n1. Initializing RiskManager...")
    risk_manager = RiskManager(
        total_equity=10000.0,
        risk_per_trade=0.0075,  # 0.75% risk per trade
        daily_loss_cap=0.025,    # 2.5% daily loss cap
        max_portfolio_exposure=0.03,  # 3% max exposure
        data_file="risk_data_example.json"
    )
    
    print(f"   Initial Equity: ${risk_manager.total_equity:,.2f}")
    print(f"   Risk Per Trade: {risk_manager.risk_per_trade*100:.2f}%")
    print(f"   Daily Loss Cap: {risk_manager.daily_loss_cap*100:.2f}%")
    print(f"   Max Exposure: {risk_manager.max_portfolio_exposure*100:.2f}%")
    
    # Example 1: Calculate Position Size
    print("\n2. Example Position Size Calculation")
    print("-" * 70)
    
    entry_price = 50000.0
    stop_loss_price = 49000.0  # 2% stop loss
    atr_current = 500.0
    atr_ref = 600.0  # 60-day median ATR
    
    position_size, details = risk_manager.calculate_position_size(
        entry_price=entry_price,
        stop_loss_price=stop_loss_price,
        atr_current=atr_current,
        atr_ref=atr_ref
    )
    
    print(f"\n   Entry Price: ${entry_price:,.2f}")
    print(f"   Stop Loss: ${stop_loss_price:,.2f}")
    print(f"   Price Risk: ${entry_price - stop_loss_price:,.2f}")
    print(f"   ATR Current: ${atr_current:.2f}")
    print(f"   ATR Ref (60-day median): ${atr_ref:.2f}")
    print(f"\n   Calculation Details:")
    print(f"   - Risk Amount: ${details['risk_amount']:.2f}")
    print(f"   - Base Size: {details['base_size']:.6f}")
    print(f"   - Volatility Adjustment: {details['volatility_adjustment']:.4f}")
    print(f"   - Final Position Size: {position_size:.6f} BTC")
    print(f"   - Position Value: ${position_size * entry_price:,.2f}")
    
    # Example 2: Check Daily Loss Limit
    print("\n3. Daily Loss Limit Check")
    print("-" * 70)
    
    passed, reason = risk_manager.check_daily_loss_limit()
    print(f"   Result: {'PASS' if passed else 'BLOCK'}")
    print(f"   Reason: {reason}")
    
    # Example 3: Check Max Positions
    print("\n4. Max Positions Check")
    print("-" * 70)
    
    current_positions = {
        'BTC/USDT': {'size': 0.1, 'entry_price': 50000},
        'ETH/USDT': {'size': 1.0, 'entry_price': 3000}
    }
    
    passed, reason = risk_manager.check_max_positions(current_positions)
    print(f"   Current Positions: {len(current_positions)}")
    print(f"   Result: {'PASS' if passed else 'BLOCK'}")
    print(f"   Reason: {reason}")
    
    # Example 4: Check Portfolio Exposure
    print("\n5. Portfolio Exposure Check")
    print("-" * 70)
    
    new_position_size = 0.1
    new_position_price = 50000.0
    
    passed, reason = risk_manager.check_portfolio_exposure(
        current_positions=current_positions,
        new_position_size=new_position_size,
        new_position_price=new_position_price
    )
    
    print(f"   New Position Size: {new_position_size}")
    print(f"   New Position Price: ${new_position_price:,.2f}")
    print(f"   Result: {'PASS' if passed else 'BLOCK'}")
    print(f"   Reason: {reason}")
    
    # Example 5: Record Trade Results
    print("\n6. Recording Trade Results")
    print("-" * 70)
    
    # Record a winning trade
    print("\n   Recording WINNING trade:")
    result = risk_manager.record_trade_result(
        symbol='BTC/USDT',
        entry_price=50000.0,
        exit_price=51000.0,
        size=0.1,
        pnl=100.0,
        pnl_percentage=2.0
    )
    
    print(f"   Equity: ${result['trade_record']['equity_before']:,.2f} → ${result['trade_record']['equity_after']:,.2f}")
    print(f"   P&L: ${result['trade_record']['pnl']:.2f} ({result['trade_record']['pnl_percentage']:.2f}%)")
    print(f"   Consecutive Losses: {result['trade_record']['consecutive_losses']}")
    print(f"   Should Pause: {result['should_pause']}")
    
    # Record a losing trade
    print("\n   Recording LOSING trade:")
    result = risk_manager.record_trade_result(
        symbol='ETH/USDT',
        entry_price=3000.0,
        exit_price=2900.0,
        size=1.0,
        pnl=-100.0,
        pnl_percentage=-3.33
    )
    
    print(f"   Equity: ${result['trade_record']['equity_before']:,.2f} → ${result['trade_record']['equity_after']:,.2f}")
    print(f"   P&L: ${result['trade_record']['pnl']:.2f} ({result['trade_record']['pnl_percentage']:.2f}%)")
    print(f"   Consecutive Losses: {result['trade_record']['consecutive_losses']}")
    print(f"   Should Pause: {result['should_pause']}")
    
    # Record more losing trades to trigger pause
    print("\n   Recording additional losing trades...")
    for i in range(2):
        result = risk_manager.record_trade_result(
            symbol=f'COIN{i}/USDT',
            entry_price=100.0,
            exit_price=95.0,
            size=1.0,
            pnl=-5.0,
            pnl_percentage=-5.0
        )
        print(f"   Trade {i+1}: Consecutive Losses = {result['trade_record']['consecutive_losses']}")
    
    # Example 6: Should Pause Trading
    print("\n7. Trading Pause Check")
    print("-" * 70)
    
    should_pause, reason = risk_manager.should_pause_trading()
    print(f"   Should Pause: {'YES' if should_pause else 'NO'}")
    print(f"   Reason: {reason}")
    
    # Example 7: Risk Summary
    print("\n8. Risk Summary")
    print("-" * 70)
    
    summary = risk_manager.get_risk_summary()
    print(f"\n   Current Equity: ${summary['current_equity']:,.2f}")
    print(f"   Initial Equity: ${summary['initial_equity']:,.2f}")
    print(f"   Total Return: {summary['total_return_pct']:.2f}%")
    print(f"\n   Trading Statistics:")
    print(f"   - Total Trades: {summary['total_trades']}")
    print(f"   - Winning Trades: {summary['winning_trades']}")
    print(f"   - Losing Trades: {summary['losing_trades']}")
    print(f"   - Win Rate: {summary['win_rate_pct']:.2f}%")
    print(f"   - Total P&L: ${summary['total_pnl']:.2f}")
    print(f"\n   Risk Metrics:")
    print(f"   - Consecutive Losses: {summary['consecutive_losses']}")
    print(f"   - Sharpe Ratio: {summary['sharpe_ratio']:.2f if summary['sharpe_ratio'] else 'N/A'}")
    print(f"   - Daily Loss: ${summary['daily_loss']:.2f} ({summary['daily_loss_pct']:.2f}%)")
    
    # Example 8: Export Risk Metrics
    print("\n9. Exporting Risk Metrics")
    print("-" * 70)
    
    risk_manager.export_risk_metrics_to_csv("risk_metrics_example.csv")
    risk_manager.export_equity_history_to_csv("equity_history_example.csv")
    print("   ✓ Exported risk metrics to CSV")
    print("   ✓ Exported equity history to CSV")
    
    # Example 9: Complete Trading Workflow
    print("\n10. Complete Trading Workflow Example")
    print("-" * 70)
    
    def trading_workflow_example():
        """Example complete trading workflow with risk management."""
        logger.info("\n=== Trading Workflow with Risk Management ===")
        
        # 1. Check if trading should be paused
        should_pause, reason = risk_manager.should_pause_trading()
        if should_pause:
            logger.warning(f"Cannot trade: {reason}")
            return False
        
        # 2. Check daily loss limit
        daily_check_passed, daily_reason = risk_manager.check_daily_loss_limit()
        if not daily_check_passed:
            logger.warning(f"Cannot trade: {daily_reason}")
            return False
        
        # 3. Calculate position size for new trade
        entry_price = 50000.0
        stop_loss_price = 49000.0
        atr_current = 500.0
        atr_ref = 600.0
        
        position_size, details = risk_manager.calculate_position_size(
            entry_price=entry_price,
            stop_loss_price=stop_loss_price,
            atr_current=atr_current,
            atr_ref=atr_ref
        )
        
        logger.info(f"Calculated position size: {position_size:.6f}")
        
        # 4. Check portfolio exposure
        current_positions = {}
        exposure_check_passed, exposure_reason = risk_manager.check_portfolio_exposure(
            current_positions=current_positions,
            new_position_size=position_size,
            new_position_price=entry_price
        )
        
        if not exposure_check_passed:
            logger.warning(f"Cannot trade: {exposure_reason}")
            return False
        
        # 5. Check max positions
        positions_check_passed, positions_reason = risk_manager.check_max_positions(current_positions)
        if not positions_check_passed:
            logger.warning(f"Cannot trade: {positions_reason}")
            return False
        
        # 6. All checks passed - enter trade
        logger.info("All risk checks passed - Trade can be entered")
        logger.info(f"Entry Price: ${entry_price:.2f}, Size: {position_size:.6f}")
        
        # Simulate trade exit
        exit_price = 51000.0
        pnl = (exit_price - entry_price) * position_size
        pnl_pct = ((exit_price - entry_price) / entry_price) * 100
        
        # 7. Record trade result
        result = risk_manager.record_trade_result(
            symbol='BTC/USDT',
            entry_price=entry_price,
            exit_price=exit_price,
            size=position_size,
            pnl=pnl,
            pnl_percentage=pnl_pct
        )
        
        logger.info(f"Trade recorded: P&L=${pnl:.2f} ({pnl_pct:.2f}%)")
        
        if result['should_pause']:
            logger.warning("Trading paused due to 3 consecutive losses")
        
        return True
    
    # Run workflow
    trading_workflow_example()
    
    # Final summary
    print("\n11. Final Risk Summary")
    print("-" * 70)
    
    final_summary = risk_manager.get_risk_summary()
    print(f"\n   Equity: ${final_summary['current_equity']:,.2f} "
          f"({final_summary['total_return_pct']:+.2f}%)")
    print(f"   Total Trades: {final_summary['total_trades']}")
    print(f"   Win Rate: {final_summary['win_rate_pct']:.2f}%")
    print(f"   Consecutive Losses: {final_summary['consecutive_losses']}")
    
    print("\n" + "=" * 70)
    print("Example completed successfully!")
    print("=" * 70)


if __name__ == '__main__':
    main()

