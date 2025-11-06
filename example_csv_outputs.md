# Example CSV Output Formats

This document shows example CSV outputs from the TradeLogger module.

## trades_open.csv

```csv
entry_timestamp_utc,symbol,entry_price,size,stop_loss,atr,tp1_price,tp2_price,entry_value_usd
2024-01-15T10:00:00.000000,BTC/USDT,50000.00,0.100000,49000.00,500.00,50500.00,51000.00,5000.00
2024-01-15T10:30:00.000000,ETH/USDT,3000.00,1.000000,2900.00,50.00,3050.00,3100.00,3000.00
```

**Column Descriptions:**
- `entry_timestamp_utc`: ISO format timestamp in UTC
- `symbol`: Trading pair symbol
- `entry_price`: Entry price in USD
- `size`: Position size in base currency
- `stop_loss`: Stop loss price
- `atr`: ATR value at entry
- `tp1_price`: Take profit 1 (entry + 1× ATR)
- `tp2_price`: Take profit 2 (entry + 2× ATR)
- `entry_value_usd`: Entry value in USD (price × size)

## trades_closed.csv

```csv
entry_timestamp_utc,exit_timestamp_utc,symbol,entry_price,exit_price,size,pnl_pct,pnl_usd,rr_ratio,exit_reason,entry_value_usd,exit_value_usd,duration_hours
2024-01-15T10:00:00.000000,2024-01-15T12:00:00.000000,BTC/USDT,50000.00,51000.00,0.100000,2.00,100.00,2.00,TP2 Hit - Remaining closed,5000.00,5100.00,2.00
2024-01-15T10:30:00.000000,2024-01-15T11:00:00.000000,ETH/USDT,3000.00,3050.00,0.500000,1.67,25.00,1.00,TP1 Hit - 50% closed,1500.00,1525.00,0.50
2024-01-15T10:30:00.000000,2024-01-15T11:30:00.000000,ETH/USDT,3000.00,3100.00,0.500000,3.33,50.00,2.00,TP2 Hit - Remaining closed,1500.00,1550.00,1.00
2024-01-15T11:00:00.000000,2024-01-15T11:15:00.000000,SOL/USDT,100.00,95.00,10.000000,-5.00,-50.00,0.00,Stop Loss Hit,1000.00,950.00,0.25
```

**Column Descriptions:**
- `entry_timestamp_utc`: Trade entry timestamp (ISO format, UTC)
- `exit_timestamp_utc`: Trade exit timestamp (ISO format, UTC)
- `symbol`: Trading pair symbol
- `entry_price`: Entry price in USD
- `exit_price`: Exit price in USD
- `size`: Position size closed
- `pnl_pct`: Profit/loss percentage
- `pnl_usd`: Profit/loss in USD
- `rr_ratio`: Risk:Reward ratio (reward / risk)
- `exit_reason`: Exit reason (TP1, TP2, SL, Breakeven, Time-based, Daily Close)
- `entry_value_usd`: Entry value in USD
- `exit_value_usd`: Exit value in USD
- `duration_hours`: Trade duration in hours

## signals_log.csv

```csv
timestamp_utc,symbol,signal_type,signal_accepted,passed_filters,failed_filters,reasons,entry_price,atr,calculated_size
2024-01-15T10:00:00.000000,BTC/USDT,entry_signal,True,"[""adx_filter"",""ema_trend_filter"",""volume_filter""]","[""bollinger_contraction_filter""]","{""adx_filter"":""ADX=18.5 < 25"",""signal"":""All checks passed""}",50000.00,500.00,0.100000
2024-01-15T10:15:00.000000,ETH/USDT,entry_signal,False,"[""adx_filter"",""ema_trend_filter""]","[""volume_filter"",""btc_volatility_filter""]","{""adx_filter"":""ADX=20.1 < 25"",""volume_filter"":""Volume too low""}",,,,
2024-01-15T10:30:00.000000,SOL/USDT,entry_signal,True,"[""adx_filter"",""ema_trend_filter"",""lower_low_filter"",""volume_filter""]","[]","{""signal"":""All checks passed""}",100.00,5.00,10.000000
```

**Column Descriptions:**
- `timestamp_utc`: Signal timestamp (ISO format, UTC)
- `symbol`: Trading pair symbol
- `signal_type`: Type of signal (e.g., 'entry_signal')
- `signal_accepted`: True if signal was accepted and trade entered
- `passed_filters`: JSON array of filter names that passed
- `failed_filters`: JSON array of filter names that failed
- `reasons`: JSON object with detailed reasons
- `entry_price`: Entry price if signal accepted
- `atr`: ATR value if available
- `calculated_size`: Calculated position size if signal accepted

## daily_summary.csv

```csv
date_utc,total_trades,winning_trades,losing_trades,win_rate_pct,total_pnl_usd,total_pnl_pct,avg_pnl_usd,avg_rr_ratio,largest_win_usd,largest_loss_usd,avg_trade_duration_hours,sharpe_ratio,profit_factor
2024-01-15,5,4,1,80.00,175.00,1.75,35.00,1.75,100.00,-50.00,1.20,1.45,3.50
2024-01-16,3,2,1,66.67,50.00,0.50,16.67,1.50,75.00,-25.00,0.80,1.20,2.00
```

**Column Descriptions:**
- `date_utc`: Date in YYYY-MM-DD format (UTC)
- `total_trades`: Total trades closed on this date
- `winning_trades`: Number of winning trades
- `losing_trades`: Number of losing trades
- `win_rate_pct`: Win rate percentage
- `total_pnl_usd`: Total profit/loss in USD
- `total_pnl_pct`: Average P&L percentage
- `avg_pnl_usd`: Average P&L per trade
- `avg_rr_ratio`: Average Risk:Reward ratio
- `largest_win_usd`: Largest winning trade in USD
- `largest_loss_usd`: Largest losing trade in USD
- `avg_trade_duration_hours`: Average trade duration in hours
- `sharpe_ratio`: Sharpe ratio for the day (if calculable)
- `profit_factor`: Profit factor for the day (wins / losses)

## trades_backtest.csv (Backtest Format)

```csv
entry_time,exit_time,symbol,side,entry_price,exit_price,size,pnl,pnl_pct,rr_ratio,exit_reason,duration_hours
2024-01-15 10:00:00,2024-01-15 12:00:00,BTC/USDT,long,50000.00,51000.00,0.100000,100.00,2.00,2.00,TP2 Hit - Remaining closed,2.00
2024-01-15 10:30:00,2024-01-15 11:00:00,ETH/USDT,long,3000.00,3050.00,0.500000,25.00,1.67,1.00,TP1 Hit - 50% closed,0.50
2024-01-15 10:30:00,2024-01-15 11:30:00,ETH/USDT,long,3000.00,3100.00,0.500000,50.00,3.33,2.00,TP2 Hit - Remaining closed,1.00
```

**Column Descriptions:**
- `entry_time`: Entry timestamp (datetime format)
- `exit_time`: Exit timestamp (datetime format)
- `symbol`: Trading pair symbol
- `side`: Trade side (always 'long' for this strategy)
- `entry_price`: Entry price
- `exit_price`: Exit price
- `size`: Position size
- `pnl`: Profit/loss in USD
- `pnl_pct`: Profit/loss percentage
- `rr_ratio`: Risk:Reward ratio
- `exit_reason`: Exit reason
- `duration_hours`: Trade duration

## Archive Files

Archived files are stored in `trade_data/archive/` directory:
- Compressed format: `trades_closed_archive_20240115.csv.gz`
- Contains trades older than 90 days (configurable)
- Original files are updated to remove archived records

## Notes

- All timestamps are in UTC
- All CSV files use append-only mode (never overwrite history)
- JSON columns (reasons, filters) are stored as JSON strings
- Files are automatically initialized with headers if they don't exist
- Archive function compresses old files to save space

