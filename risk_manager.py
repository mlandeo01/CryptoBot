"""
Risk Manager Module
===================

Calculates position sizes and enforces risk limits to protect trading capital.
Tracks equity, daily loss limits, position exposure, and consecutive losses.
"""

import json
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from collections import defaultdict


class RiskManager:
    """
    Manages risk parameters, position sizing, and trading limits.
    
    Attributes:
        total_equity: Total trading capital
        risk_per_trade: Risk per trade as decimal (0.0075 = 0.75%)
        daily_loss_cap: Daily loss limit as decimal (0.025 = 2.5%)
        max_portfolio_exposure: Maximum portfolio exposure as decimal (0.03 = 3%)
        consecutive_losses: Number of consecutive losses
        trades_history: List of all closed trades
        daily_trades: List of trades closed today
        equity_history: History of equity changes
    """
    
    def __init__(
        self,
        total_equity: float = 10000.0,
        risk_per_trade: float = 0.0075,
        daily_loss_cap: float = 0.025,
        max_portfolio_exposure: float = 0.03,
        data_file: str = "risk_data.json",
        logger: Optional[logging.Logger] = None
    ):
        """
        Initialize RiskManager.
        
        Args:
            total_equity: Initial trading capital
            risk_per_trade: Risk per trade (default: 0.0075 = 0.75%)
            daily_loss_cap: Daily loss limit (default: 0.025 = 2.5%)
            max_portfolio_exposure: Max portfolio exposure (default: 0.03 = 3%)
            data_file: Path to JSON file for persistence
            logger: Optional logger instance
        """
        self.total_equity = total_equity
        self.initial_equity = total_equity
        self.risk_per_trade = risk_per_trade
        self.daily_loss_cap = daily_loss_cap
        self.max_portfolio_exposure = max_portfolio_exposure
        self.data_file = data_file
        self.logger = logger or logging.getLogger(__name__)
        
        # Risk tracking
        self.consecutive_losses = 0
        self.trades_history: List[Dict[str, Any]] = []
        self.daily_trades: List[Dict[str, Any]] = []
        self.equity_history: List[Dict[str, Any]] = []
        self.last_trade_date = None
        
        # Load existing data if file exists
        self.load_data()
        
        # Initialize equity history
        self._add_equity_snapshot()
        
        self.logger.info(
            f"RiskManager initialized: Equity=${self.total_equity:,.2f}, "
            f"Risk/Trade={self.risk_per_trade*100:.2f}%, "
            f"Daily Cap={self.daily_loss_cap*100:.2f}%, "
            f"Max Exposure={self.max_portfolio_exposure*100:.2f}%"
        )
    
    def _add_equity_snapshot(self):
        """Add current equity to history."""
        self.equity_history.append({
            'timestamp': datetime.now().isoformat(),
            'equity': self.total_equity,
            'equity_change': 0.0,
            'equity_change_pct': 0.0
        })
    
    def load_data(self):
        """Load risk data from JSON file."""
        if Path(self.data_file).exists():
            try:
                with open(self.data_file, 'r') as f:
                    data = json.load(f)
                
                self.total_equity = data.get('total_equity', self.total_equity)
                self.consecutive_losses = data.get('consecutive_losses', 0)
                self.trades_history = data.get('trades_history', [])
                self.daily_trades = data.get('daily_trades', [])
                self.equity_history = data.get('equity_history', [])
                self.last_trade_date = data.get('last_trade_date')
                
                # Convert last_trade_date to datetime if it's a string
                if self.last_trade_date and isinstance(self.last_trade_date, str):
                    try:
                        self.last_trade_date = datetime.fromisoformat(self.last_trade_date)
                    except:
                        self.last_trade_date = None
                
                self.logger.info(f"Loaded risk data from {self.data_file}")
            
            except Exception as e:
                self.logger.error(f"Error loading risk data: {e}")
    
    def save_data(self):
        """Save risk data to JSON file."""
        try:
            data = {
                'total_equity': self.total_equity,
                'initial_equity': self.initial_equity,
                'consecutive_losses': self.consecutive_losses,
                'trades_history': self.trades_history,
                'daily_trades': self.daily_trades,
                'equity_history': self.equity_history,
                'last_trade_date': self.last_trade_date.isoformat() if self.last_trade_date else None,
                'last_updated': datetime.now().isoformat()
            }
            
            # Create directory if it doesn't exist
            Path(self.data_file).parent.mkdir(parents=True, exist_ok=True)
            
            with open(self.data_file, 'w') as f:
                json.dump(data, f, indent=2)
            
            self.logger.debug(f"Saved risk data to {self.data_file}")
        
        except Exception as e:
            self.logger.error(f"Error saving risk data: {e}")
    
    def calculate_position_size(
        self,
        entry_price: float,
        stop_loss_price: float,
        atr_current: Optional[float] = None,
        atr_ref: Optional[float] = None,
        logger: Optional[logging.Logger] = None
    ) -> Tuple[float, Dict[str, Any]]:
        """
        Calculate position size based on risk parameters.
        
        Formula:
        position_size = (equity × risk_per_trade) / (entry_price - stop_loss_price)
        
        With volatility weighting:
        size_adjusted = size × (atr_ref / atr_current)
        
        Args:
            entry_price: Entry price
            stop_loss_price: Stop loss price
            atr_current: Current ATR value (optional)
            atr_ref: Reference ATR (60-day median, optional)
            logger: Optional logger instance
        
        Returns:
            Tuple of (position_size, calculation_details)
        """
        if logger is None:
            logger = self.logger
        
        try:
            # Calculate risk amount
            risk_amount = self.total_equity * self.risk_per_trade
            
            # Calculate price risk per unit
            price_risk = abs(entry_price - stop_loss_price)
            
            if price_risk <= 0:
                logger.warning(
                    f"Position Size Calculation: Invalid stop loss (entry=${entry_price:.2f}, "
                    f"stop=${stop_loss_price:.2f})"
                )
                return 0.0, {'error': 'Invalid stop loss'}
            
            # Base position size
            base_size = risk_amount / price_risk
            
            # Apply volatility weighting if ATR values provided
            volatility_adjustment = 1.0
            if atr_current is not None and atr_ref is not None and atr_current > 0:
                volatility_adjustment = atr_ref / atr_current
                adjusted_size = base_size * volatility_adjustment
            else:
                adjusted_size = base_size
            
            # Ensure position size is positive
            position_size = max(0.0, adjusted_size)
            
            calculation_details = {
                'equity': self.total_equity,
                'risk_per_trade': self.risk_per_trade,
                'risk_amount': risk_amount,
                'entry_price': entry_price,
                'stop_loss_price': stop_loss_price,
                'price_risk': price_risk,
                'base_size': base_size,
                'atr_current': atr_current,
                'atr_ref': atr_ref,
                'volatility_adjustment': volatility_adjustment,
                'adjusted_size': position_size
            }
            
            logger.info(
                f"Position Size Calculation: ${risk_amount:.2f} risk / ${price_risk:.2f} price risk = "
                f"{base_size:.6f} base size"
            )
            
            if atr_current and atr_ref:
                logger.info(
                    f"Volatility Adjustment: {atr_ref:.2f} / {atr_current:.2f} = {volatility_adjustment:.4f} "
                    f"→ Final size: {position_size:.6f}"
                )
            else:
                logger.info(f"Final size (no volatility adjustment): {position_size:.6f}")
            
            return position_size, calculation_details
        
        except Exception as e:
            logger.error(f"Error calculating position size: {e}", exc_info=True)
            return 0.0, {'error': str(e)}
    
    def check_daily_loss_limit(self, logger: Optional[logging.Logger] = None) -> Tuple[bool, str]:
        """
        Check if daily loss limit has been reached.
        
        Returns:
            Tuple of (passed: bool, reason: str)
        """
        if logger is None:
            logger = self.logger
        
        try:
            # Calculate today's total loss
            today = datetime.now().date()
            
            # Filter trades from today
            today_loss = 0.0
            for trade in self.daily_trades:
                if trade.get('pnl', 0) < 0:
                    today_loss += abs(trade['pnl'])
            
            # Calculate loss as percentage of equity
            loss_pct = (today_loss / self.total_equity) if self.total_equity > 0 else 0.0
            
            # Check against daily loss cap
            max_daily_loss = self.total_equity * self.daily_loss_cap
            passed = today_loss < max_daily_loss
            
            reason = (
                f"Today's loss: ${today_loss:.2f} ({loss_pct*100:.2f}%), "
                f"Daily cap: ${max_daily_loss:.2f} ({self.daily_loss_cap*100:.2f}%)"
            )
            
            if passed:
                logger.info(f"Daily Loss Check: PASSED - {reason}")
            else:
                logger.warning(f"Daily Loss Check: BLOCKED - {reason} (limit exceeded)")
            
            return passed, reason
        
        except Exception as e:
            logger.error(f"Error checking daily loss limit: {e}")
            return False, f"Error: {e}"
    
    def check_max_positions(
        self,
        current_positions: Dict[str, Any],
        correlation_matrix: Optional[pd.DataFrame] = None,
        logger: Optional[logging.Logger] = None
    ) -> Tuple[bool, str]:
        """
        Check if maximum positions limit is reached.
        
        Rules:
        - Max 2 positions if correlations >= 0.6
        - Max 3 positions if correlations < 0.6
        
        Args:
            current_positions: Dictionary of current positions (symbol -> position_data)
            correlation_matrix: Optional correlation matrix DataFrame
            logger: Optional logger instance
        
        Returns:
            Tuple of (passed: bool, reason: str)
        """
        if logger is None:
            logger = self.logger
        
        try:
            num_positions = len(current_positions)
            
            # Determine max positions based on correlations
            if correlation_matrix is not None and not correlation_matrix.empty:
                # Calculate average correlation
                # Exclude diagonal (self-correlation = 1.0)
                mask = np.triu(np.ones_like(correlation_matrix.values), k=1)
                correlations = correlation_matrix.values[mask == 1]
                
                if len(correlations) > 0:
                    avg_correlation = np.mean(correlations)
                    max_positions = 2 if avg_correlation >= 0.6 else 3
                    corr_reason = f"Avg correlation: {avg_correlation:.3f}, "
                else:
                    max_positions = 2  # Default to conservative
                    corr_reason = "No correlation data, "
            else:
                max_positions = 2  # Default to conservative
                corr_reason = "No correlation matrix, "
            
            passed = num_positions < max_positions
            reason = f"{corr_reason}Current positions: {num_positions}/{max_positions}"
            
            if passed:
                logger.info(f"Max Positions Check: PASSED - {reason}")
            else:
                logger.warning(f"Max Positions Check: BLOCKED - {reason} (limit reached)")
            
            return passed, reason
        
        except Exception as e:
            logger.error(f"Error checking max positions: {e}")
            return False, f"Error: {e}"
    
    def check_portfolio_exposure(
        self,
        current_positions: Dict[str, Any],
        new_position_size: float,
        new_position_price: float,
        logger: Optional[logging.Logger] = None
    ) -> Tuple[bool, str]:
        """
        Check if adding new position would exceed portfolio exposure limit.
        
        Args:
            current_positions: Dictionary of current positions
            new_position_size: Size of new position
            new_position_price: Price of new position
            logger: Optional logger instance
        
        Returns:
            Tuple of (passed: bool, reason: str)
        """
        if logger is None:
            logger = self.logger
        
        try:
            # Calculate current exposure
            current_exposure = 0.0
            for symbol, position in current_positions.items():
                position_value = position.get('size', 0) * position.get('entry_price', 0)
                current_exposure += position_value
            
            # Calculate new position exposure
            new_exposure = new_position_size * new_position_price
            
            # Total exposure after adding new position
            total_exposure = current_exposure + new_exposure
            
            # Calculate exposure as percentage of equity
            exposure_pct = (total_exposure / self.total_equity) if self.total_equity > 0 else 0.0
            
            # Check against limit
            max_exposure = self.total_equity * self.max_portfolio_exposure
            passed = total_exposure <= max_exposure
            
            reason = (
                f"Current exposure: ${current_exposure:.2f}, "
                f"New exposure: ${new_exposure:.2f}, "
                f"Total: ${total_exposure:.2f} ({exposure_pct*100:.2f}%), "
                f"Limit: ${max_exposure:.2f} ({self.max_portfolio_exposure*100:.2f}%)"
            )
            
            if passed:
                logger.info(f"Portfolio Exposure Check: PASSED - {reason}")
            else:
                logger.warning(f"Portfolio Exposure Check: BLOCKED - {reason} (limit exceeded)")
            
            return passed, reason
        
        except Exception as e:
            logger.error(f"Error checking portfolio exposure: {e}")
            return False, f"Error: {e}"
    
    def record_trade_result(
        self,
        symbol: str,
        entry_price: float,
        exit_price: float,
        size: float,
        pnl: float,
        pnl_percentage: float,
        logger: Optional[logging.Logger] = None
    ) -> Dict[str, Any]:
        """
        Record trade result and update equity.
        
        Args:
            symbol: Trading pair symbol
            entry_price: Entry price
            exit_price: Exit price
            size: Position size
            pnl: Profit/loss amount
            pnl_percentage: Profit/loss percentage
            logger: Optional logger instance
        
        Returns:
            Dictionary with trade record and pause flag
        """
        if logger is None:
            logger = self.logger
        
        try:
            # Update equity
            old_equity = self.total_equity
            self.total_equity = max(0.0, self.total_equity + pnl)
            equity_change = self.total_equity - old_equity
            equity_change_pct = (equity_change / old_equity * 100) if old_equity > 0 else 0.0
            
            # Update consecutive losses
            is_loss = pnl < 0
            if is_loss:
                self.consecutive_losses += 1
            else:
                self.consecutive_losses = 0  # Reset on win
            
            # Create trade record
            trade_record = {
                'symbol': symbol,
                'entry_price': entry_price,
                'exit_price': exit_price,
                'size': size,
                'pnl': pnl,
                'pnl_percentage': pnl_percentage,
                'timestamp': datetime.now().isoformat(),
                'equity_before': old_equity,
                'equity_after': self.total_equity,
                'consecutive_losses': self.consecutive_losses
            }
            
            # Add to history
            self.trades_history.append(trade_record)
            self.daily_trades.append(trade_record)
            
            # Update last trade date
            self.last_trade_date = datetime.now()
            
            # Add equity snapshot
            self.equity_history.append({
                'timestamp': datetime.now().isoformat(),
                'equity': self.total_equity,
                'equity_change': equity_change,
                'equity_change_pct': equity_change_pct,
                'trade_symbol': symbol
            })
            
            # Check if should pause (3 consecutive losses)
            should_pause = self.consecutive_losses >= 3
            
            logger.info(
                f"Trade Result Recorded: {symbol} - "
                f"Entry=${entry_price:.2f}, Exit=${exit_price:.2f}, "
                f"P&L=${pnl:.2f} ({pnl_percentage:.2f}%), "
                f"Equity: ${old_equity:.2f} → ${self.total_equity:.2f}, "
                f"Consecutive Losses: {self.consecutive_losses}"
            )
            
            if should_pause:
                logger.warning(f"PAUSE TRADING: 3 consecutive losses reached")
            
            # Save data
            self.save_data()
            
            return {
                'trade_record': trade_record,
                'should_pause': should_pause,
                'equity_change': equity_change,
                'equity_change_pct': equity_change_pct
            }
        
        except Exception as e:
            logger.error(f"Error recording trade result: {e}", exc_info=True)
            return {'error': str(e)}
    
    def calculate_sharpe_ratio(self, period: int = 30) -> Optional[float]:
        """
        Calculate Sharpe ratio over recent period.
        
        Args:
            period: Number of trades to look back (default: 30)
        
        Returns:
            Sharpe ratio or None if insufficient data
        """
        try:
            if len(self.trades_history) < period:
                return None
            
            # Get recent trades
            recent_trades = self.trades_history[-period:]
            returns = [t.get('pnl_percentage', 0) / 100.0 for t in recent_trades]
            
            if len(returns) == 0:
                return None
            
            # Calculate mean and std
            mean_return = np.mean(returns)
            std_return = np.std(returns)
            
            if std_return == 0:
                return None
            
            # Sharpe ratio (assuming risk-free rate = 0)
            sharpe = mean_return / std_return
            
            return float(sharpe)
        
        except Exception as e:
            self.logger.error(f"Error calculating Sharpe ratio: {e}")
            return None
    
    def should_pause_trading(self, logger: Optional[logging.Logger] = None) -> Tuple[bool, str]:
        """
        Check if trading should be paused.
        
        Pause conditions:
        1. 3 consecutive losses
        2. Daily loss cap reached
        3. Sharpe ratio < 0.8 (if enough data)
        
        Args:
            logger: Optional logger instance
        
        Returns:
            Tuple of (should_pause: bool, reason: str)
        """
        if logger is None:
            logger = self.logger
        
        reasons = []
        should_pause = False
        
        # Check consecutive losses
        if self.consecutive_losses >= 3:
            reasons.append(f"3 consecutive losses ({self.consecutive_losses})")
            should_pause = True
        
        # Check daily loss limit
        daily_check_passed, daily_reason = self.check_daily_loss_limit(logger)
        if not daily_check_passed:
            reasons.append(f"Daily loss cap reached ({daily_reason})")
            should_pause = True
        
        # Check Sharpe ratio
        sharpe = self.calculate_sharpe_ratio(period=30)
        if sharpe is not None and sharpe < 0.8:
            reasons.append(f"Sharpe ratio too low ({sharpe:.2f} < 0.8)")
            should_pause = True
        
        reason = " | ".join(reasons) if reasons else "No pause conditions met"
        
        if should_pause:
            logger.warning(f"Trading Pause Check: PAUSE - {reason}")
        else:
            logger.info(f"Trading Pause Check: CONTINUE - {reason}")
        
        return should_pause, reason
    
    def reset_daily_counters(self):
        """Reset daily counters (called at UTC 00:00)."""
        self.daily_trades = []
        self.logger.info("Daily counters reset (UTC 00:00)")
        self.save_data()
    
    def export_risk_metrics_to_csv(self, filepath: str):
        """
        Export risk metrics to CSV file.
        
        Args:
            filepath: Path to save CSV file
        """
        try:
            # Create DataFrame with risk metrics
            data = []
            
            for trade in self.trades_history:
                data.append({
                    'timestamp': trade.get('timestamp', ''),
                    'symbol': trade.get('symbol', ''),
                    'entry_price': trade.get('entry_price', 0),
                    'exit_price': trade.get('exit_price', 0),
                    'size': trade.get('size', 0),
                    'pnl': trade.get('pnl', 0),
                    'pnl_percentage': trade.get('pnl_percentage', 0),
                    'equity_before': trade.get('equity_before', 0),
                    'equity_after': trade.get('equity_after', 0),
                    'consecutive_losses': trade.get('consecutive_losses', 0)
                })
            
            if len(data) == 0:
                self.logger.warning("No trade data to export")
                return
            
            df = pd.DataFrame(data)
            
            # Create directory if it doesn't exist
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)
            
            df.to_csv(filepath, index=False)
            self.logger.info(f"Exported {len(df)} trade records to {filepath}")
        
        except Exception as e:
            self.logger.error(f"Error exporting risk metrics: {e}")
    
    def export_equity_history_to_csv(self, filepath: str):
        """
        Export equity history to CSV file.
        
        Args:
            filepath: Path to save CSV file
        """
        try:
            if len(self.equity_history) == 0:
                self.logger.warning("No equity history to export")
                return
            
            df = pd.DataFrame(self.equity_history)
            
            # Create directory if it doesn't exist
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)
            
            df.to_csv(filepath, index=False)
            self.logger.info(f"Exported {len(df)} equity records to {filepath}")
        
        except Exception as e:
            self.logger.error(f"Error exporting equity history: {e}")
    
    def get_risk_summary(self) -> Dict[str, Any]:
        """
        Get current risk summary.
        
        Returns:
            Dictionary with risk metrics
        """
        sharpe = self.calculate_sharpe_ratio()
        
        total_trades = len(self.trades_history)
        winning_trades = sum(1 for t in self.trades_history if t.get('pnl', 0) > 0)
        losing_trades = sum(1 for t in self.trades_history if t.get('pnl', 0) < 0)
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0.0
        
        total_pnl = sum(t.get('pnl', 0) for t in self.trades_history)
        total_return = ((self.total_equity - self.initial_equity) / self.initial_equity * 100) if self.initial_equity > 0 else 0.0
        
        return {
            'current_equity': self.total_equity,
            'initial_equity': self.initial_equity,
            'total_return_pct': total_return,
            'total_trades': total_trades,
            'winning_trades': winning_trades,
            'losing_trades': losing_trades,
            'win_rate_pct': win_rate,
            'total_pnl': total_pnl,
            'consecutive_losses': self.consecutive_losses,
            'sharpe_ratio': sharpe,
            'daily_loss': sum(t.get('pnl', 0) for t in self.daily_trades if t.get('pnl', 0) < 0),
            'daily_loss_pct': (sum(t.get('pnl', 0) for t in self.daily_trades if t.get('pnl', 0) < 0) / self.total_equity * 100) if self.total_equity > 0 else 0.0
        }

