"""
Trade Logger Module
==================

Saves all paper trades to CSV files for analysis and backtesting.
Handles trade entries, exits, signals, and daily summaries.
"""

import json
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any
import gzip
import shutil


class TradeLogger:
    """
    Logs all trading activity to CSV files.
    
    Files:
    - trades_open.csv: Currently open trades
    - trades_closed.csv: Closed trades with P&L
    - signals_log.csv: All entry signals (accepted and rejected)
    - daily_summary.csv: Daily performance summaries
    """
    
    def __init__(
        self,
        data_dir: str = "trade_data",
        logger: Optional[logging.Logger] = None
    ):
        """
        Initialize TradeLogger.
        
        Args:
            data_dir: Directory to store CSV files
            logger: Optional logger instance
        """
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logger or logging.getLogger(__name__)
        
        # File paths
        self.trades_open_file = self.data_dir / "trades_open.csv"
        self.trades_closed_file = self.data_dir / "trades_closed.csv"
        self.signals_log_file = self.data_dir / "signals_log.csv"
        self.daily_summary_file = self.data_dir / "daily_summary.csv"
        
        # Initialize CSV files with headers
        self._initialize_files()
        
        self.logger.info(f"TradeLogger initialized - Data directory: {self.data_dir}")
    
    def _initialize_files(self):
        """Initialize CSV files with headers if they don't exist."""
        # Trades Open CSV
        if not self.trades_open_file.exists():
            df_open = pd.DataFrame(columns=[
                'entry_timestamp_utc',  # ISO format timestamp
                'symbol',              # Trading pair (e.g., BTC/USDT)
                'entry_price',         # Entry price
                'size',                # Position size
                'stop_loss',           # Stop loss price
                'atr',                 # ATR at entry
                'tp1_price',           # Take profit 1 price
                'tp2_price',           # Take profit 2 price
                'entry_value_usd'      # Entry value in USD
            ])
            df_open.to_csv(self.trades_open_file, index=False)
            self.logger.info(f"Initialized {self.trades_open_file}")
        
        # Trades Closed CSV
        if not self.trades_closed_file.exists():
            df_closed = pd.DataFrame(columns=[
                'entry_timestamp_utc',  # ISO format timestamp
                'exit_timestamp_utc',  # ISO format timestamp
                'symbol',              # Trading pair
                'entry_price',         # Entry price
                'exit_price',          # Exit price
                'size',                # Position size closed
                'pnl_pct',             # Profit/loss percentage
                'pnl_usd',             # Profit/loss in USD
                'rr_ratio',            # Risk:Reward ratio
                'exit_reason',         # Exit reason (TP1, TP2, SL, etc.)
                'entry_value_usd',     # Entry value in USD
                'exit_value_usd',      # Exit value in USD
                'duration_hours'       # Trade duration in hours
            ])
            df_closed.to_csv(self.trades_closed_file, index=False)
            self.logger.info(f"Initialized {self.trades_closed_file}")
        
        # Signals Log CSV
        if not self.signals_log_file.exists():
            df_signals = pd.DataFrame(columns=[
                'timestamp_utc',       # ISO format timestamp
                'symbol',              # Trading pair
                'signal_type',         # Entry signal type
                'signal_accepted',     # True if signal was accepted
                'passed_filters',      # List of passed filters (JSON string)
                'failed_filters',      # List of failed filters (JSON string)
                'reasons',             # Detailed reasons (JSON string)
                'entry_price',         # Entry price if accepted
                'atr',                 # ATR value
                'calculated_size'      # Calculated position size
            ])
            df_signals.to_csv(self.signals_log_file, index=False)
            self.logger.info(f"Initialized {self.signals_log_file}")
        
        # Daily Summary CSV
        if not self.daily_summary_file.exists():
            df_summary = pd.DataFrame(columns=[
                'date_utc',            # Date (YYYY-MM-DD)
                'total_trades',         # Total trades closed
                'winning_trades',       # Number of winning trades
                'losing_trades',       # Number of losing trades
                'win_rate_pct',        # Win rate percentage
                'total_pnl_usd',       # Total P&L in USD
                'total_pnl_pct',       # Total P&L percentage
                'avg_pnl_usd',         # Average P&L per trade
                'avg_rr_ratio',        # Average Risk:Reward ratio
                'largest_win_usd',     # Largest winning trade
                'largest_loss_usd',    # Largest losing trade
                'avg_trade_duration_hours',  # Average trade duration
                'sharpe_ratio',        # Sharpe ratio for the day
                'profit_factor'         # Profit factor for the day
            ])
            df_summary.to_csv(self.daily_summary_file, index=False)
            self.logger.info(f"Initialized {self.daily_summary_file}")
    
    def log_trade_entry(
        self,
        symbol: str,
        entry_price: float,
        size: float,
        stop_loss: float,
        atr: float,
        timestamp: Optional[datetime] = None,
        tp1_price: Optional[float] = None,
        tp2_price: Optional[float] = None
    ) -> bool:
        """
        Log trade entry to trades_open.csv.
        
        Args:
            symbol: Trading pair symbol
            entry_price: Entry price
            size: Position size
            stop_loss: Stop loss price
            atr: ATR value at entry
            timestamp: Entry timestamp (defaults to now UTC)
            tp1_price: Take profit 1 price (optional)
            tp2_price: Take profit 2 price (optional)
        
        Returns:
            True if logged successfully
        """
        try:
            if timestamp is None:
                timestamp = datetime.utcnow()
            
            entry_value_usd = entry_price * size
            
            # Calculate TP prices if not provided
            if tp1_price is None:
                tp1_price = entry_price + atr
            if tp2_price is None:
                tp2_price = entry_price + (2 * atr)
            
            trade_entry = {
                'entry_timestamp_utc': timestamp.isoformat(),
                'symbol': symbol,
                'entry_price': entry_price,
                'size': size,
                'stop_loss': stop_loss,
                'atr': atr,
                'tp1_price': tp1_price,
                'tp2_price': tp2_price,
                'entry_value_usd': entry_value_usd
            }
            
            # Append to CSV
            df = pd.DataFrame([trade_entry])
            df.to_csv(
                self.trades_open_file,
                mode='a',
                header=False,
                index=False
            )
            
            self.logger.info(
                f"Trade entry logged: {symbol} @ ${entry_price:.2f}, "
                f"Size={size:.6f}, Value=${entry_value_usd:.2f}"
            )
            
            return True
        
        except Exception as e:
            self.logger.error(f"Error logging trade entry: {e}", exc_info=True)
            return False
    
    def log_trade_exit(
        self,
        symbol: str,
        exit_price: float,
        pnl_pct: float,
        pnl_usd: float,
        reason: str,
        timestamp: Optional[datetime] = None,
        entry_timestamp: Optional[datetime] = None,
        entry_price: Optional[float] = None,
        size: Optional[float] = None,
        stop_loss: Optional[float] = None
    ) -> bool:
        """
        Log trade exit to trades_closed.csv.
        
        Moves trade from trades_open.csv to trades_closed.csv.
        Calculates R:R ratio and duration.
        
        Args:
            symbol: Trading pair symbol
            exit_price: Exit price
            pnl_pct: Profit/loss percentage
            pnl_usd: Profit/loss in USD
            reason: Exit reason
            timestamp: Exit timestamp (defaults to now UTC)
            entry_timestamp: Entry timestamp (if not provided, will try to find in open trades)
            entry_price: Entry price (if not provided, will try to find in open trades)
            size: Position size (if not provided, will try to find in open trades)
            stop_loss: Stop loss price (if not provided, will try to find in open trades)
        
        Returns:
            True if logged successfully
        """
        try:
            if timestamp is None:
                timestamp = datetime.utcnow()
            
            # Try to find trade in open trades if info not provided
            if entry_timestamp is None or entry_price is None or size is None:
                open_trades = pd.read_csv(self.trades_open_file)
                symbol_trades = open_trades[open_trades['symbol'] == symbol]
                
                if len(symbol_trades) > 0:
                    # Use most recent open trade for this symbol
                    trade = symbol_trades.iloc[-1]
                    
                    if entry_timestamp is None:
                        entry_timestamp = datetime.fromisoformat(trade['entry_timestamp_utc'])
                    if entry_price is None:
                        entry_price = trade['entry_price']
                    if size is None:
                        size = trade['size']
                    if stop_loss is None:
                        stop_loss = trade.get('stop_loss', entry_price * 0.98)
                    
                    # Remove from open trades
                    open_trades = open_trades[open_trades.index != trade.name]
                    open_trades.to_csv(self.trades_open_file, index=False)
                else:
                    # Use defaults if not found
                    if entry_timestamp is None:
                        entry_timestamp = timestamp - timedelta(hours=1)  # Default 1 hour ago
                    if entry_price is None:
                        entry_price = exit_price  # Fallback
                    if size is None:
                        size = 0.0
                    if stop_loss is None:
                        stop_loss = entry_price * 0.98
            else:
                # Remove from open trades if we have entry info
                if entry_timestamp is not None:
                    open_trades = pd.read_csv(self.trades_open_file)
                    entry_time_str = entry_timestamp.isoformat()
                    open_trades = open_trades[open_trades['entry_timestamp_utc'] != entry_time_str]
                    open_trades.to_csv(self.trades_open_file, index=False)
            
            # Calculate metrics
            entry_value_usd = entry_price * size
            exit_value_usd = exit_price * size
            
            # Calculate Risk:Reward ratio
            risk = abs(entry_price - stop_loss)
            reward = abs(exit_price - entry_price)
            rr_ratio = (reward / risk) if risk > 0 else 0.0
            
            # Calculate duration
            duration = timestamp - entry_timestamp
            duration_hours = duration.total_seconds() / 3600
            
            trade_exit = {
                'entry_timestamp_utc': entry_timestamp.isoformat(),
                'exit_timestamp_utc': timestamp.isoformat(),
                'symbol': symbol,
                'entry_price': entry_price,
                'exit_price': exit_price,
                'size': size,
                'pnl_pct': pnl_pct,
                'pnl_usd': pnl_usd,
                'rr_ratio': rr_ratio,
                'exit_reason': reason,
                'entry_value_usd': entry_value_usd,
                'exit_value_usd': exit_value_usd,
                'duration_hours': duration_hours
            }
            
            # Append to closed trades CSV
            df = pd.DataFrame([trade_exit])
            df.to_csv(
                self.trades_closed_file,
                mode='a',
                header=False,
                index=False
            )
            
            self.logger.info(
                f"Trade exit logged: {symbol} @ ${exit_price:.2f}, "
                f"P&L=${pnl_usd:.2f} ({pnl_pct:.2f}%), R:R={rr_ratio:.2f}, "
                f"Duration={duration_hours:.2f}h, Reason: {reason}"
            )
            
            return True
        
        except Exception as e:
            self.logger.error(f"Error logging trade exit: {e}", exc_info=True)
            return False
    
    def log_signal(
        self,
        symbol: str,
        signal_type: str,
        passed_filters: List[str],
        reasons: Dict[str, Any],
        timestamp: Optional[datetime] = None,
        signal_accepted: bool = False,
        entry_price: Optional[float] = None,
        atr: Optional[float] = None,
        calculated_size: Optional[float] = None
    ) -> bool:
        """
        Log entry signal to signals_log.csv.
        
        Logs all signals, even rejected ones, for analysis.
        
        Args:
            symbol: Trading pair symbol
            signal_type: Type of signal (e.g., 'entry_signal', 'filter_check')
            passed_filters: List of filter names that passed
            reasons: Dictionary with detailed reasons
            timestamp: Signal timestamp (defaults to now UTC)
            signal_accepted: Whether signal was accepted and trade entered
            entry_price: Entry price if accepted
            atr: ATR value
            calculated_size: Calculated position size if accepted
        
        Returns:
            True if logged successfully
        """
        try:
            if timestamp is None:
                timestamp = datetime.utcnow()
            
            # Determine failed filters
            all_filters = [
                'adx_filter', 'ema_trend_filter', 'lower_low_filter',
                'bollinger_contraction_filter', 'btc_dominance_filter',
                'volume_filter', 'btc_volatility_filter'
            ]
            failed_filters = [f for f in all_filters if f not in passed_filters]
            
            signal_entry = {
                'timestamp_utc': timestamp.isoformat(),
                'symbol': symbol,
                'signal_type': signal_type,
                'signal_accepted': signal_accepted,
                'passed_filters': json.dumps(passed_filters) if passed_filters else '[]',
                'failed_filters': json.dumps(failed_filters) if failed_filters else '[]',
                'reasons': json.dumps(reasons) if reasons else '{}',
                'entry_price': entry_price if entry_price else None,
                'atr': atr if atr else None,
                'calculated_size': calculated_size if calculated_size else None
            }
            
            # Append to CSV
            df = pd.DataFrame([signal_entry])
            df.to_csv(
                self.signals_log_file,
                mode='a',
                header=False,
                index=False
            )
            
            status = "ACCEPTED" if signal_accepted else "REJECTED"
            self.logger.info(
                f"Signal logged: {symbol} - {signal_type} - {status} - "
                f"Passed: {len(passed_filters)}, Failed: {len(failed_filters)}"
            )
            
            return True
        
        except Exception as e:
            self.logger.error(f"Error logging signal: {e}", exc_info=True)
            return False
    
    def generate_daily_summary(
        self,
        date: Optional[datetime] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Generate daily summary from trades_closed.csv.
        
        Args:
            date: Date to generate summary for (defaults to today UTC)
        
        Returns:
            Dictionary with summary metrics
        """
        try:
            if date is None:
                date = datetime.utcnow()
            
            date_str = date.strftime('%Y-%m-%d')
            
            # Read closed trades
            if not self.trades_closed_file.exists():
                self.logger.warning("No closed trades file found")
                return None
            
            trades_df = pd.read_csv(self.trades_closed_file)
            
            if len(trades_df) == 0:
                self.logger.warning("No closed trades found")
                return None
            
            # Convert timestamp to datetime
            trades_df['exit_timestamp_utc'] = pd.to_datetime(trades_df['exit_timestamp_utc'])
            trades_df['exit_date'] = trades_df['exit_timestamp_utc'].dt.date
            
            # Filter by date
            target_date = date.date()
            daily_trades = trades_df[trades_df['exit_date'] == target_date]
            
            if len(daily_trades) == 0:
                self.logger.info(f"No trades closed on {date_str}")
                return None
            
            # Calculate metrics
            total_trades = len(daily_trades)
            winning_trades = len(daily_trades[daily_trades['pnl_usd'] > 0])
            losing_trades = len(daily_trades[daily_trades['pnl_usd'] < 0])
            win_rate_pct = (winning_trades / total_trades * 100) if total_trades > 0 else 0.0
            
            total_pnl_usd = daily_trades['pnl_usd'].sum()
            total_pnl_pct = daily_trades['pnl_pct'].mean() if len(daily_trades) > 0 else 0.0
            avg_pnl_usd = daily_trades['pnl_usd'].mean()
            
            avg_rr_ratio = daily_trades['rr_ratio'].mean() if len(daily_trades) > 0 else 0.0
            
            largest_win_usd = daily_trades['pnl_usd'].max() if len(daily_trades) > 0 else 0.0
            largest_loss_usd = daily_trades['pnl_usd'].min() if len(daily_trades) > 0 else 0.0
            
            avg_duration_hours = daily_trades['duration_hours'].mean() if len(daily_trades) > 0 else 0.0
            
            # Calculate Sharpe ratio (simplified - using daily returns)
            if len(daily_trades) > 1:
                returns = daily_trades['pnl_pct'].values
                sharpe_ratio = (returns.mean() / returns.std()) if returns.std() > 0 else 0.0
            else:
                sharpe_ratio = None
            
            # Calculate profit factor
            wins = daily_trades[daily_trades['pnl_usd'] > 0]['pnl_usd'].sum()
            losses = abs(daily_trades[daily_trades['pnl_usd'] < 0]['pnl_usd'].sum())
            profit_factor = (wins / losses) if losses > 0 else (float('inf') if wins > 0 else None)
            
            summary = {
                'date_utc': date_str,
                'total_trades': total_trades,
                'winning_trades': winning_trades,
                'losing_trades': losing_trades,
                'win_rate_pct': win_rate_pct,
                'total_pnl_usd': total_pnl_usd,
                'total_pnl_pct': total_pnl_pct,
                'avg_pnl_usd': avg_pnl_usd,
                'avg_rr_ratio': avg_rr_ratio,
                'largest_win_usd': largest_win_usd,
                'largest_loss_usd': largest_loss_usd,
                'avg_trade_duration_hours': avg_duration_hours,
                'sharpe_ratio': sharpe_ratio if sharpe_ratio else None,
                'profit_factor': profit_factor if profit_factor else None
            }
            
            # Check if summary already exists for this date
            if self.daily_summary_file.exists():
                summary_df = pd.read_csv(self.daily_summary_file)
                if date_str in summary_df['date_utc'].values:
                    # Update existing summary
                    summary_df.loc[summary_df['date_utc'] == date_str] = pd.Series(summary)
                else:
                    # Append new summary
                    summary_df = pd.concat([summary_df, pd.DataFrame([summary])], ignore_index=True)
            else:
                summary_df = pd.DataFrame([summary])
            
            summary_df.to_csv(self.daily_summary_file, index=False)
            
            self.logger.info(
                f"Daily summary generated for {date_str}: "
                f"{total_trades} trades, P&L=${total_pnl_usd:.2f}, "
                f"Win Rate={win_rate_pct:.2f}%, Avg R:R={avg_rr_ratio:.2f}"
            )
            
            return summary
        
        except Exception as e:
            self.logger.error(f"Error generating daily summary: {e}", exc_info=True)
            return None
    
    def export_backtest_format(
        self,
        output_file: Optional[str] = None
    ) -> str:
        """
        Convert trades_closed.csv to backtest analysis format.
        
        Args:
            output_file: Output file path (defaults to trades_backtest.csv)
        
        Returns:
            Path to exported file
        """
        try:
            if output_file is None:
                output_file = self.data_dir / "trades_backtest.csv"
            else:
                output_file = Path(output_file)
            
            # Read closed trades
            if not self.trades_closed_file.exists():
                self.logger.warning("No closed trades file found")
                return ""
            
            trades_df = pd.read_csv(self.trades_closed_file)
            
            if len(trades_df) == 0:
                self.logger.warning("No trades to export")
                return ""
            
            # Convert to backtest format
            backtest_df = pd.DataFrame({
                'entry_time': pd.to_datetime(trades_df['entry_timestamp_utc']),
                'exit_time': pd.to_datetime(trades_df['exit_timestamp_utc']),
                'symbol': trades_df['symbol'],
                'side': 'long',  # All trades are long for this strategy
                'entry_price': trades_df['entry_price'],
                'exit_price': trades_df['exit_price'],
                'size': trades_df['size'],
                'pnl': trades_df['pnl_usd'],
                'pnl_pct': trades_df['pnl_pct'],
                'rr_ratio': trades_df['rr_ratio'],
                'exit_reason': trades_df['exit_reason'],
                'duration_hours': trades_df['duration_hours']
            })
            
            # Save to CSV
            backtest_df.to_csv(output_file, index=False)
            
            self.logger.info(f"Exported {len(backtest_df)} trades to {output_file}")
            
            return str(output_file)
        
        except Exception as e:
            self.logger.error(f"Error exporting backtest format: {e}", exc_info=True)
            return ""
    
    def archive_old_logs(self, days: int = 90, compress: bool = True) -> int:
        """
        Archive log files older than specified days.
        
        Args:
            days: Number of days to keep (default: 90)
            compress: Whether to compress archived files
        
        Returns:
            Number of files archived
        """
        try:
            archive_dir = self.data_dir / "archive"
            archive_dir.mkdir(exist_ok=True)
            
            cutoff_date = datetime.utcnow() - timedelta(days=days)
            archived_count = 0
            
            # Files to check
            files_to_check = [
                self.trades_closed_file,
                self.signals_log_file,
                self.daily_summary_file
            ]
            
            for file_path in files_to_check:
                if not file_path.exists():
                    continue
                
                # Read file and filter by date
                df = pd.read_csv(file_path)
                
                # Determine date column
                date_column = None
                for col in ['exit_timestamp_utc', 'timestamp_utc', 'date_utc']:
                    if col in df.columns:
                        date_column = col
                        break
                
                if date_column is None:
                    continue
                
                # Convert to datetime
                df[date_column] = pd.to_datetime(df[date_column])
                
                # Filter old records
                old_records = df[df[date_column] < cutoff_date]
                new_records = df[df[date_column] >= cutoff_date]
                
                if len(old_records) == 0:
                    continue
                
                # Save old records to archive
                archive_file = archive_dir / f"{file_path.stem}_archive_{cutoff_date.strftime('%Y%m%d')}.csv"
                old_records.to_csv(archive_file, index=False)
                
                # Compress if requested
                if compress:
                    compressed_file = archive_dir / f"{archive_file.name}.gz"
                    with open(archive_file, 'rb') as f_in:
                        with gzip.open(compressed_file, 'wb') as f_out:
                            shutil.copyfileobj(f_in, f_out)
                    archive_file.unlink()  # Remove uncompressed file
                    archive_file = compressed_file
                
                # Update original file with new records only
                new_records.to_csv(file_path, index=False)
                
                archived_count += 1
                
                self.logger.info(
                    f"Archived {len(old_records)} records from {file_path.name} "
                    f"(older than {days} days) to {archive_file.name}"
                )
            
            return archived_count
        
        except Exception as e:
            self.logger.error(f"Error archiving old logs: {e}", exc_info=True)
            return 0
    
    def get_open_trades(self) -> pd.DataFrame:
        """Get all currently open trades."""
        try:
            if self.trades_open_file.exists():
                return pd.read_csv(self.trades_open_file)
            return pd.DataFrame()
        except Exception as e:
            self.logger.error(f"Error reading open trades: {e}")
            return pd.DataFrame()
    
    def get_closed_trades(self, limit: Optional[int] = None) -> pd.DataFrame:
        """Get closed trades (optionally limited to last N)."""
        try:
            if self.trades_closed_file.exists():
                df = pd.read_csv(self.trades_closed_file)
                if limit:
                    return df.tail(limit)
                return df
            return pd.DataFrame()
        except Exception as e:
            self.logger.error(f"Error reading closed trades: {e}")
            return pd.DataFrame()
    
    def get_signals(self, limit: Optional[int] = None) -> pd.DataFrame:
        """Get signals (optionally limited to last N)."""
        try:
            if self.signals_log_file.exists():
                df = pd.read_csv(self.signals_log_file)
                if limit:
                    return df.tail(limit)
                return df
            return pd.DataFrame()
        except Exception as e:
            self.logger.error(f"Error reading signals: {e}")
            return pd.DataFrame()

