"""
Performance Monitor Module
==========================

Tracks strategy performance metrics and sends alerts via Discord and email.
"""

import logging
import pandas as pd
import numpy as np
import requests
import smtplib
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import json


class PerformanceMonitor:
    """
    Monitors and tracks trading strategy performance metrics.
    
    Calculates:
    - Sharpe ratio
    - Profit factor
    - Max drawdown
    - Win rate
    - Risk:Reward ratio
    - Daily metrics
    """
    
    def __init__(
        self,
        performance_log_file: str = "performance_log.csv",
        logger: Optional[logging.Logger] = None
    ):
        """
        Initialize PerformanceMonitor.
        
        Args:
            performance_log_file: Path to CSV file for performance logs
            logger: Optional logger instance
        """
        self.performance_log_file = performance_log_file
        self.logger = logger or logging.getLogger(__name__)
        
        # Performance targets
        self.targets = {
            'sharpe_ratio': 1.2,
            'profit_factor': 1.5,
            'max_drawdown_pct': -20.0,
            'monthly_return_pct': 5.0,
            'win_rate_pct': 50.0
        }
        
        # Initialize log file
        self._initialize_performance_log()
        
        self.logger.info("PerformanceMonitor initialized")
    
    def _initialize_performance_log(self):
        """Initialize performance log CSV file with headers."""
        if not Path(self.performance_log_file).exists():
            df = pd.DataFrame(columns=[
                'timestamp', 'equity', 'daily_pnl', 'daily_pnl_pct',
                'win_rate', 'avg_rr', 'sharpe_ratio', 'max_drawdown_pct',
                'profit_factor', 'total_trades', 'winning_trades', 'losing_trades'
            ])
            Path(self.performance_log_file).parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(self.performance_log_file, index=False)
            self.logger.info(f"Initialized performance log: {self.performance_log_file}")
    
    def calculate_sharpe_ratio(
        self,
        returns_series: pd.Series,
        window: int = 14,
        risk_free_rate: float = 0.0
    ) -> Optional[float]:
        """
        Calculate rolling Sharpe ratio.
        
        Formula: Sharpe = (Mean Return - Risk Free Rate) / Std Dev
        
        Args:
            returns_series: Series of percentage returns
            window: Rolling window size (default: 14 days)
            risk_free_rate: Risk-free rate (default: 0.0 for crypto)
        
        Returns:
            Current Sharpe ratio or None if insufficient data
        """
        try:
            if len(returns_series) < window:
                return None
            
            # Calculate rolling mean and std
            rolling_mean = returns_series.rolling(window=window).mean()
            rolling_std = returns_series.rolling(window=window).std()
            
            # Get most recent values
            mean_return = rolling_mean.iloc[-1]
            std_return = rolling_std.iloc[-1]
            
            if std_return == 0 or pd.isna(std_return):
                return None
            
            # Calculate Sharpe ratio
            sharpe = (mean_return - risk_free_rate) / std_return
            
            return float(sharpe)
        
        except Exception as e:
            self.logger.error(f"Error calculating Sharpe ratio: {e}")
            return None
    
    def calculate_profit_factor(self, trades_df: pd.DataFrame) -> Optional[float]:
        """
        Calculate profit factor.
        
        Formula: Profit Factor = Sum of Winning Trades / Sum of Losing Trades
        
        Args:
            trades_df: DataFrame with trade data (must have 'pnl' or 'pnl_usd' column)
        
        Returns:
            Profit factor or None if insufficient data
        """
        try:
            if trades_df is None or len(trades_df) == 0:
                return None
            
            # Determine P&L column
            pnl_col = None
            for col in ['pnl_usd', 'pnl', 'profit_loss']:
                if col in trades_df.columns:
                    pnl_col = col
                    break
            
            if pnl_col is None:
                self.logger.warning("No P&L column found in trades_df")
                return None
            
            # Calculate sums
            winning_trades = trades_df[trades_df[pnl_col] > 0][pnl_col]
            losing_trades = trades_df[trades_df[pnl_col] < 0][pnl_col]
            
            sum_wins = winning_trades.sum() if len(winning_trades) > 0 else 0.0
            sum_losses = abs(losing_trades.sum()) if len(losing_trades) > 0 else 0.0
            
            if sum_losses == 0:
                # If no losses, return high profit factor or None
                return float('inf') if sum_wins > 0 else None
            
            profit_factor = sum_wins / sum_losses
            
            return float(profit_factor)
        
        except Exception as e:
            self.logger.error(f"Error calculating profit factor: {e}")
            return None
    
    def calculate_max_drawdown(self, equity_curve: pd.Series) -> Dict[str, float]:
        """
        Calculate maximum drawdown from peak.
        
        Args:
            equity_curve: Series of equity values over time
        
        Returns:
            Dictionary with 'max_drawdown_pct' and 'max_drawdown_value'
        """
        try:
            if equity_curve is None or len(equity_curve) == 0:
                return {'max_drawdown_pct': 0.0, 'max_drawdown_value': 0.0}
            
            # Calculate running maximum (peak)
            running_max = equity_curve.expanding().max()
            
            # Calculate drawdown
            drawdown = equity_curve - running_max
            drawdown_pct = (drawdown / running_max) * 100
            
            # Find maximum drawdown
            max_dd_value = drawdown.min()
            max_dd_pct = drawdown_pct.min()
            
            return {
                'max_drawdown_pct': float(max_dd_pct),
                'max_drawdown_value': float(max_dd_value)
            }
        
        except Exception as e:
            self.logger.error(f"Error calculating max drawdown: {e}")
            return {'max_drawdown_pct': 0.0, 'max_drawdown_value': 0.0}
    
    def check_pause_conditions(
        self,
        sharpe: Optional[float],
        equity_curve: pd.Series,
        last_30_trades: Optional[pd.DataFrame] = None
    ) -> Dict[str, Any]:
        """
        Check if trading should be paused based on performance.
        
        Pause conditions:
        1. Sharpe ratio < 0.8
        2. Last 30 trades equity < 20-EMA of equity curve
        
        Args:
            sharpe: Current Sharpe ratio
            equity_curve: Series of equity values
            last_30_trades: DataFrame with last 30 trades (optional)
        
        Returns:
            Dictionary with 'pause' (bool) and 'reason' (str)
        """
        pause = False
        reasons = []
        
        try:
            # Condition 1: Sharpe ratio < 0.8
            if sharpe is not None and sharpe < 0.8:
                pause = True
                reasons.append(f"Sharpe ratio too low ({sharpe:.2f} < 0.8)")
            
            # Condition 2: Last 30 trades equity < 20-EMA of equity curve
            if equity_curve is not None and len(equity_curve) >= 20:
                # Calculate 20-period EMA
                ema_20 = equity_curve.ewm(span=20, adjust=False).mean()
                
                # Get current equity from last 30 trades if available
                if last_30_trades is not None and len(last_30_trades) > 0:
                    # Calculate equity from trades
                    # Assuming trades have equity_after column
                    if 'equity_after' in last_30_trades.columns:
                        current_equity = last_30_trades['equity_after'].iloc[-1]
                    elif 'equity' in last_30_trades.columns:
                        current_equity = last_30_trades['equity'].iloc[-1]
                    else:
                        # Fallback: use last equity curve value
                        current_equity = equity_curve.iloc[-1]
                else:
                    current_equity = equity_curve.iloc[-1]
                
                current_ema = ema_20.iloc[-1]
                
                if current_equity < current_ema:
                    pause = True
                    reasons.append(
                        f"Equity below 20-EMA (${current_equity:.2f} < ${current_ema:.2f})"
                    )
        
        except Exception as e:
            self.logger.error(f"Error checking pause conditions: {e}")
            reasons.append(f"Error: {e}")
        
        return {
            'pause': pause,
            'reason': ' | '.join(reasons) if reasons else 'No pause conditions met'
        }
    
    def log_daily_metrics(
        self,
        equity: float,
        daily_pnl: float,
        trades_df: Optional[pd.DataFrame] = None,
        equity_history: Optional[pd.Series] = None,
        timestamp: Optional[datetime] = None
    ):
        """
        Calculate and log daily performance metrics.
        
        Args:
            equity: Current equity
            daily_pnl: Daily P&L amount
            trades_df: DataFrame with all trades
            equity_history: Series of equity values over time
            timestamp: Timestamp for log entry (defaults to now)
        """
        if timestamp is None:
            timestamp = datetime.now()
        
        try:
            # Calculate metrics
            daily_pnl_pct = (daily_pnl / equity * 100) if equity > 0 else 0.0
            
            # Win rate
            win_rate = 0.0
            total_trades = 0
            winning_trades = 0
            losing_trades = 0
            
            if trades_df is not None and len(trades_df) > 0:
                # Determine P&L column
                pnl_col = None
                for col in ['pnl_usd', 'pnl', 'profit_loss']:
                    if col in trades_df.columns:
                        pnl_col = col
                        break
                
                if pnl_col:
                    total_trades = len(trades_df)
                    winning_trades = len(trades_df[trades_df[pnl_col] > 0])
                    losing_trades = len(trades_df[trades_df[pnl_col] < 0])
                    win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0.0
            
            # Average Risk:Reward ratio
            avg_rr = 0.0
            if trades_df is not None and len(trades_df) > 0:
                # Calculate R:R for each trade (if entry/exit prices available)
                if 'entry_price' in trades_df.columns and 'exit_price' in trades_df.columns:
                    risk = abs(trades_df['entry_price'] - trades_df.get('stop_loss', trades_df['entry_price'] * 0.98))
                    reward = abs(trades_df['exit_price'] - trades_df['entry_price'])
                    rr_ratios = reward / risk
                    avg_rr = rr_ratios.mean() if len(rr_ratios) > 0 else 0.0
            
            # Sharpe ratio
            sharpe = None
            if equity_history is not None and len(equity_history) > 0:
                # Calculate returns
                returns = equity_history.pct_change().dropna() * 100  # Convert to percentage
                if len(returns) >= 14:
                    sharpe = self.calculate_sharpe_ratio(returns, window=14)
            
            # Max drawdown
            max_dd_pct = 0.0
            if equity_history is not None and len(equity_history) > 0:
                dd_data = self.calculate_max_drawdown(equity_history)
                max_dd_pct = dd_data['max_drawdown_pct']
            
            # Profit factor
            profit_factor = None
            if trades_df is not None and len(trades_df) > 0:
                profit_factor = self.calculate_profit_factor(trades_df)
            
            # Create log entry
            log_entry = {
                'timestamp': timestamp.isoformat(),
                'equity': equity,
                'daily_pnl': daily_pnl,
                'daily_pnl_pct': daily_pnl_pct,
                'win_rate': win_rate,
                'avg_rr': avg_rr,
                'sharpe_ratio': sharpe if sharpe is not None else None,
                'max_drawdown_pct': max_dd_pct,
                'profit_factor': profit_factor if profit_factor is not None else None,
                'total_trades': total_trades,
                'winning_trades': winning_trades,
                'losing_trades': losing_trades
            }
            
            # Append to CSV
            df = pd.DataFrame([log_entry])
            df.to_csv(
                self.performance_log_file,
                mode='a',
                header=not Path(self.performance_log_file).exists(),
                index=False
            )
            
            self.logger.info(
                f"Daily metrics logged: Equity=${equity:,.2f}, "
                f"Daily P&L=${daily_pnl:.2f}, Win Rate={win_rate:.2f}%, "
                f"Sharpe={sharpe:.2f if sharpe else 'N/A'}, "
                f"Max DD={max_dd_pct:.2f}%"
            )
        
        except Exception as e:
            self.logger.error(f"Error logging daily metrics: {e}", exc_info=True)
    
    def export_metrics_report(
        self,
        trades_df: Optional[pd.DataFrame] = None,
        equity_history: Optional[pd.Series] = None,
        report_file: str = "performance_report.txt"
    ) -> Dict[str, Any]:
        """
        Generate performance metrics report.
        
        Args:
            trades_df: DataFrame with all trades
            equity_history: Series of equity values over time
            report_file: Path to save report file
        
        Returns:
            Dictionary with all metrics and comparisons to targets
        """
        report = {
            'timestamp': datetime.now().isoformat(),
            'metrics': {},
            'targets': self.targets.copy(),
            'status': {}
        }
        
        try:
            # Calculate Sharpe ratio
            sharpe = None
            if equity_history is not None and len(equity_history) > 0:
                returns = equity_history.pct_change().dropna() * 100
                if len(returns) >= 14:
                    sharpe = self.calculate_sharpe_ratio(returns, window=14)
            
            report['metrics']['sharpe_ratio'] = sharpe
            report['status']['sharpe_ratio'] = (
                'PASS' if sharpe and sharpe >= self.targets['sharpe_ratio'] else 'FAIL'
            )
            
            # Calculate Profit Factor
            profit_factor = None
            if trades_df is not None and len(trades_df) > 0:
                profit_factor = self.calculate_profit_factor(trades_df)
            
            report['metrics']['profit_factor'] = profit_factor
            report['status']['profit_factor'] = (
                'PASS' if profit_factor and profit_factor >= self.targets['profit_factor'] else 'FAIL'
            )
            
            # Calculate Max Drawdown
            max_dd_pct = 0.0
            if equity_history is not None and len(equity_history) > 0:
                dd_data = self.calculate_max_drawdown(equity_history)
                max_dd_pct = dd_data['max_drawdown_pct']
            
            report['metrics']['max_drawdown_pct'] = max_dd_pct
            report['status']['max_drawdown'] = (
                'PASS' if max_dd_pct >= self.targets['max_drawdown_pct'] else 'FAIL'
            )
            
            # Calculate Monthly Return
            monthly_return = 0.0
            if equity_history is not None and len(equity_history) >= 30:
                # Get first and last 30 days
                initial_equity = equity_history.iloc[0]
                final_equity = equity_history.iloc[-1]
                monthly_return = ((final_equity - initial_equity) / initial_equity) * 100
            
            report['metrics']['monthly_return_pct'] = monthly_return
            report['status']['monthly_return'] = (
                'PASS' if monthly_return >= self.targets['monthly_return_pct'] else 'FAIL'
            )
            
            # Calculate Win Rate
            win_rate = 0.0
            if trades_df is not None and len(trades_df) > 0:
                pnl_col = None
                for col in ['pnl_usd', 'pnl', 'profit_loss']:
                    if col in trades_df.columns:
                        pnl_col = col
                        break
                
                if pnl_col:
                    total = len(trades_df)
                    wins = len(trades_df[trades_df[pnl_col] > 0])
                    win_rate = (wins / total * 100) if total > 0 else 0.0
            
            report['metrics']['win_rate_pct'] = win_rate
            report['status']['win_rate'] = (
                'PASS' if win_rate >= self.targets['win_rate_pct'] else 'FAIL'
            )
            
            # Generate report text
            report_text = self._generate_report_text(report)
            
            # Save to file
            Path(report_file).parent.mkdir(parents=True, exist_ok=True)
            with open(report_file, 'w') as f:
                f.write(report_text)
            
            self.logger.info(f"Performance report exported to {report_file}")
            
            return report
        
        except Exception as e:
            self.logger.error(f"Error generating metrics report: {e}", exc_info=True)
            return report
    
    def _generate_report_text(self, report: Dict[str, Any]) -> str:
        """Generate formatted report text."""
        lines = []
        lines.append("=" * 70)
        lines.append("Performance Metrics Report")
        lines.append("=" * 70)
        lines.append(f"Generated: {report['timestamp']}")
        lines.append("")
        
        lines.append("Performance Metrics:")
        lines.append("-" * 70)
        
        metrics = report['metrics']
        targets = report['targets']
        status = report['status']
        
        # Sharpe Ratio
        sharpe = metrics.get('sharpe_ratio', 'N/A')
        sharpe_target = targets['sharpe_ratio']
        sharpe_status = status.get('sharpe_ratio', 'N/A')
        lines.append(f"Sharpe Ratio: {sharpe:.2f if sharpe != 'N/A' else 'N/A'} "
                    f"(Target: ≥{sharpe_target:.2f}) [{sharpe_status}]")
        
        # Profit Factor
        pf = metrics.get('profit_factor', 'N/A')
        pf_target = targets['profit_factor']
        pf_status = status.get('profit_factor', 'N/A')
        lines.append(f"Profit Factor: {pf:.2f if pf != 'N/A' else 'N/A'} "
                    f"(Target: ≥{pf_target:.2f}) [{pf_status}]")
        
        # Max Drawdown
        dd = metrics.get('max_drawdown_pct', 0.0)
        dd_target = targets['max_drawdown_pct']
        dd_status = status.get('max_drawdown', 'N/A')
        lines.append(f"Max Drawdown: {dd:.2f}% (Target: ≥{dd_target:.2f}%) [{dd_status}]")
        
        # Monthly Return
        monthly = metrics.get('monthly_return_pct', 0.0)
        monthly_target = targets['monthly_return_pct']
        monthly_status = status.get('monthly_return', 'N/A')
        lines.append(f"Monthly Return: {monthly:.2f}% (Target: ≥{monthly_target:.2f}%) [{monthly_status}]")
        
        # Win Rate
        wr = metrics.get('win_rate_pct', 0.0)
        wr_target = targets['win_rate_pct']
        wr_status = status.get('win_rate', 'N/A')
        lines.append(f"Win Rate: {wr:.2f}% (Target: ≥{wr_target:.2f}%) [{wr_status}]")
        
        lines.append("")
        lines.append("=" * 70)
        
        return "\n".join(lines)


class AlertManager:
    """
    Manages alerts via Discord webhooks and email.
    
    Handles:
    - Discord webhook notifications
    - Email alerts
    - Alert logging
    """
    
    def __init__(
        self,
        discord_webhook_url: Optional[str] = None,
        email_config: Optional[Dict[str, str]] = None,
        alerts_log_file: str = "alerts_log.csv",
        logger: Optional[logging.Logger] = None
    ):
        """
        Initialize AlertManager.
        
        Args:
            discord_webhook_url: Discord webhook URL
            email_config: Dict with email settings (smtp_server, smtp_port, sender, password, recipient)
            alerts_log_file: Path to CSV file for alert logs
            logger: Optional logger instance
        """
        self.discord_webhook_url = discord_webhook_url
        self.email_config = email_config or {}
        self.alerts_log_file = alerts_log_file
        self.logger = logger or logging.getLogger(__name__)
        
        # Initialize alerts log
        self._initialize_alerts_log()
        
        self.logger.info("AlertManager initialized")
    
    def _initialize_alerts_log(self):
        """Initialize alerts log CSV file."""
        if not Path(self.alerts_log_file).exists():
            df = pd.DataFrame(columns=[
                'timestamp', 'alert_type', 'message', 'sent_to', 'status'
            ])
            Path(self.alerts_log_file).parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(self.alerts_log_file, index=False)
    
    def send_discord_webhook(
        self,
        message: str,
        webhook_url: Optional[str] = None,
        title: Optional[str] = None,
        color: int = 0x00ff00  # Green by default
    ) -> bool:
        """
        Send message to Discord via webhook.
        
        Args:
            message: Message content
            webhook_url: Discord webhook URL (optional, uses instance default if not provided)
            title: Optional title for embed
            color: Embed color (hex)
        
        Returns:
            True if sent successfully, False otherwise
        """
        url = webhook_url or self.discord_webhook_url
        
        if not url:
            self.logger.warning("No Discord webhook URL configured")
            return False
        
        try:
            # Create embed
            embed = {
                "title": title or "Trading Bot Alert",
                "description": message,
                "color": color,
                "timestamp": datetime.now().isoformat()
            }
            
            payload = {
                "embeds": [embed]
            }
            
            response = requests.post(url, json=payload, timeout=10)
            
            if response.status_code == 204:
                self.logger.info(f"Discord webhook sent: {message[:50]}...")
                self.log_alert('discord', message, 'discord', 'success')
                return True
            else:
                self.logger.error(f"Discord webhook failed: {response.status_code} - {response.text}")
                self.log_alert('discord', message, 'discord', f'failed_{response.status_code}')
                return False
        
        except Exception as e:
            self.logger.error(f"Error sending Discord webhook: {e}")
            self.log_alert('discord', message, 'discord', f'error_{str(e)}')
            return False
    
    def send_email_alert(
        self,
        subject: str,
        body: str,
        email_config: Optional[Dict[str, str]] = None
    ) -> bool:
        """
        Send email alert via SMTP.
        
        Args:
            subject: Email subject
            body: Email body
            email_config: Optional email config (uses instance default if not provided)
        
        Returns:
            True if sent successfully, False otherwise
        """
        config = email_config or self.email_config
        
        required_keys = ['smtp_server', 'smtp_port', 'sender', 'password', 'recipient']
        if not all(key in config for key in required_keys):
            self.logger.warning("Email configuration incomplete")
            return False
        
        try:
            # Create message
            msg = MIMEMultipart()
            msg['From'] = config['sender']
            msg['To'] = config['recipient']
            msg['Subject'] = subject
            
            msg.attach(MIMEText(body, 'plain'))
            
            # Connect and send
            server = smtplib.SMTP(config['smtp_server'], int(config['smtp_port']))
            server.starttls()
            server.login(config['sender'], config['password'])
            server.send_message(msg)
            server.quit()
            
            self.logger.info(f"Email alert sent: {subject}")
            self.log_alert('email', f"{subject}: {body[:50]}...", config['recipient'], 'success')
            return True
        
        except Exception as e:
            self.logger.error(f"Error sending email alert: {e}")
            self.log_alert('email', f"{subject}: {body[:50]}...", config.get('recipient', 'unknown'), f'error_{str(e)}')
            return False
    
    def log_alert(
        self,
        alert_type: str,
        message: str,
        sent_to: str = "N/A",
        status: str = "sent"
    ):
        """
        Log alert to CSV file.
        
        Args:
            alert_type: Type of alert (discord, email, etc.)
            message: Alert message
            sent_to: Where alert was sent
            status: Status (success, failed, error, etc.)
        """
        try:
            log_entry = {
                'timestamp': datetime.now().isoformat(),
                'alert_type': alert_type,
                'message': message[:500],  # Truncate long messages
                'sent_to': sent_to,
                'status': status
            }
            
            df = pd.DataFrame([log_entry])
            df.to_csv(
                self.alerts_log_file,
                mode='a',
                header=not Path(self.alerts_log_file).exists(),
                index=False
            )
        
        except Exception as e:
            self.logger.error(f"Error logging alert: {e}")
    
    def trigger_alert_if_needed(
        self,
        event_type: str,
        data: Dict[str, Any]
    ) -> bool:
        """
        Trigger appropriate alert based on event type.
        
        Event types:
        - trade_fill: Trade executed
        - loss_streak: Consecutive losses
        - api_error: API error occurred
        - pause_triggered: Trading paused
        
        Args:
            event_type: Type of event
            data: Event data dictionary
        
        Returns:
            True if alert sent, False otherwise
        """
        sent = False
        
        try:
            if event_type == 'trade_fill':
                # Discord alert for trade fills
                symbol = data.get('symbol', 'UNKNOWN')
                side = data.get('side', 'UNKNOWN')
                price = data.get('price', 0)
                size = data.get('size', 0)
                
                message = (
                    f"**Trade Executed**\n"
                    f"Symbol: {symbol}\n"
                    f"Side: {side}\n"
                    f"Price: ${price:,.2f}\n"
                    f"Size: {size:.6f}"
                )
                
                sent = self.send_discord_webhook(
                    message=message,
                    title="Trade Fill",
                    color=0x00ff00  # Green
                )
            
            elif event_type == 'loss_streak':
                # Discord alert for loss streaks
                consecutive_losses = data.get('consecutive_losses', 0)
                
                if consecutive_losses >= 3:
                    message = (
                        f"**⚠️ Loss Streak Alert**\n"
                        f"Consecutive losses: {consecutive_losses}\n"
                        f"Trading paused until next win."
                    )
                    
                    sent = self.send_discord_webhook(
                        message=message,
                        title="Loss Streak",
                        color=0xff0000  # Red
                    )
            
            elif event_type == 'api_error':
                # Discord alert for API errors
                error_msg = data.get('error', 'Unknown error')
                symbol = data.get('symbol', 'UNKNOWN')
                
                message = (
                    f"**🚨 API Error**\n"
                    f"Symbol: {symbol}\n"
                    f"Error: {error_msg}"
                )
                
                sent = self.send_discord_webhook(
                    message=message,
                    title="API Error",
                    color=0xff0000  # Red
                )
            
            elif event_type == 'pause_triggered':
                # Email alert for trading pause
                reason = data.get('reason', 'Unknown reason')
                
                subject = "Trading Paused - Action Required"
                body = (
                    f"Trading has been paused.\n\n"
                    f"Reason: {reason}\n"
                    f"Time: {datetime.now().isoformat()}\n\n"
                    f"Please review and take appropriate action."
                )
                
                sent = self.send_email_alert(subject=subject, body=body)
            
            elif event_type == 'daily_summary':
                # Email daily summary at UTC 00:00
                equity = data.get('equity', 0)
                daily_pnl = data.get('daily_pnl', 0)
                win_rate = data.get('win_rate', 0)
                sharpe = data.get('sharpe', None)
                
                subject = "Daily Trading Summary"
                body = (
                    f"Daily Trading Summary - {datetime.now().strftime('%Y-%m-%d')}\n\n"
                    f"Equity: ${equity:,.2f}\n"
                    f"Daily P&L: ${daily_pnl:,.2f}\n"
                    f"Win Rate: {win_rate:.2f}%\n"
                    f"Sharpe Ratio: {sharpe:.2f if sharpe else 'N/A'}\n\n"
                    f"Check performance_log.csv for detailed metrics."
                )
                
                sent = self.send_email_alert(subject=subject, body=body)
        
        except Exception as e:
            self.logger.error(f"Error triggering alert: {e}")
        
        return sent

