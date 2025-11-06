# Crypto Trading Bot - Automated Trading System

A comprehensive Python-based cryptocurrency automated trading bot that uses technical analysis, risk management, and systematic entry/exit strategies to execute trades on Binance.

## Overview

This trading bot is designed for **paper trading** (simulated trading) to test strategies safely before risking real capital. It implements a complete trading system with:

- **Real-time market data** via WebSocket connections
- **Technical analysis** using multiple indicators
- **Market regime filtering** to identify favorable trading conditions
- **Entry signal detection** based on specific price patterns
- **Risk management** with position sizing and loss limits
- **Exit management** with take-profit and stop-loss levels
- **Performance monitoring** and alerting

## Main Script: `main.py`

The `main.py` file is the **orchestrator** that brings all components together. It:

1. **Initializes** all modules (WebSocket handler, indicators, filters, risk manager, etc.)
2. **Runs the main trading loop** every 60 seconds that:
   - Checks system health (WebSocket connection, API status, trading hours)
   - Updates market data and calculates technical indicators
   - Checks if trading should be paused (loss limits, performance issues)
   - Processes exits for open trades (take-profit, stop-loss, time-based exits)
   - Looks for new entry signals if positions are available
   - Manages pending orders (checks for fills, cancels timeouts)
   - Updates performance metrics and logs daily summaries
3. **Handles graceful shutdown** when stopped (saves state, closes connections)
4. **Auto-restarts** on crashes (up to 5 attempts with exponential backoff)

The main loop runs continuously, making trading decisions based on live market data and the configured trading strategy.

## Project Structure

```
crypto_trading_bot/
├── main.py                          # Main orchestrator script (this is what you run)
│
├── Core Modules (Trading Logic)
│   ├── websocket_handler.py         # Real-time price data from Binance WebSocket
│   ├── technical_indicators.py      # Calculates RSI, ADX, Bollinger Bands, ATR, etc.
│   ├── market_filters.py            # Filters market conditions (ADX, trend, volatility)
│   ├── entry_signals.py             # Detects when to enter trades (price patterns)
│   ├── exit_manager.py              # Manages trade exits (take-profit, stop-loss)
│   ├── risk_manager.py              # Calculates position sizes and enforces risk limits
│   ├── trade_logger.py              # Logs all trades to CSV files for analysis
│   └── performance_monitor.py       # Tracks performance metrics (Sharpe, profit factor)
│
├── Configuration Files
│   ├── config.json                  # Trading pairs, risk parameters, trading hours
│   ├── .env                         # API keys and secrets (DO NOT commit to Git)
│   └── .env.example                 # Template for .env file
│
├── Testing & Examples
│   ├── test_suite.py                # Comprehensive test suite (run before going live)
│   ├── test_*.py                    # Unit tests for each module
│   ├── example_*.py                 # Example usage scripts for each module
│   └── example_*.txt                # Example output files
│
├── Documentation
│   ├── README.md                    # This file
│   ├── DEPLOYMENT.md                # Pre-launch checklist and deployment guide
│   └── example_csv_outputs.md       # CSV file format documentation
│
├── Data Files (Created at Runtime)
│   ├── bot_state.json               # Saves current bot state (open trades, equity)
│   ├── STOP.txt                     # Kill switch (create this file to pause trading)
│   ├── trade_data/                  # Directory for trade logs
│   │   ├── trades_open.csv          # Currently open trades
│   │   ├── trades_closed.csv        # Closed trades with P&L
│   │   ├── signals_log.csv          # All entry signals (accepted and rejected)
│   │   └── daily_summary.csv        # Daily performance summaries
│   ├── logs/                        # Log files
│   │   └── crypto_bot.log           # Main bot log file
│   └── performance_log.csv          # Performance metrics over time
│
└── requirements.txt                 # Python package dependencies
```

## Module Descriptions

### Core Trading Modules

**`websocket_handler.py`**
- Connects to Binance WebSocket streams for real-time price data
- Subscribes to candlestick data (1m, 1h, 4h timeframes)
- Handles automatic reconnection on disconnect
- Stores price data in memory for indicator calculations

**`technical_indicators.py`**
- Calculates technical analysis indicators:
  - **ADX (Average Directional Index)**: Measures trend strength (0-100)
  - **RSI (Relative Strength Index)**: Measures overbought/oversold conditions (0-100)
  - **Bollinger Bands**: Shows price volatility and support/resistance levels
  - **ATR (Average True Range)**: Measures market volatility
  - **EMA (Exponential Moving Average)**: Shows trend direction
  - Pattern detection (hammer candles, bullish engulfing)

**`market_filters.py`**
- Filters market conditions to determine if it's safe to trade
- Examples: ADX < 25 (low volatility), price above 200 EMA (uptrend), volume sufficient
- Only trades when all filters pass (regime filtering)

**`entry_signals.py`**
- Detects specific price patterns that indicate a good entry point
- Requirements: price near recent low, RSI oversold, reversal candle pattern, volume spike
- All conditions must pass for a signal to be generated

**`exit_manager.py`**
- Manages when to exit trades:
  - **Take Profit 1**: Close 50% at entry + 1× ATR, move stop to breakeven
  - **Take Profit 2**: Close remaining 50% at entry + 2× ATR
  - **Stop Loss**: Close all if price hits stop loss
  - **Time-based**: Close if trade open too long without profit

**`risk_manager.py`**
- Calculates how much to buy/sell (position sizing)
- Formula: (Capital × Risk %) / (Entry Price - Stop Loss Price)
- Enforces limits:
  - Maximum 0.75% risk per trade
  - Maximum 2.5% daily loss limit
  - Pauses trading after 3 consecutive losses
  - Maximum 3% portfolio exposure

**`trade_logger.py`**
- Logs all trading activity to CSV files
- Tracks open trades, closed trades, signals, and daily summaries
- Exports to backtest format for analysis

**`performance_monitor.py`**
- Tracks performance metrics:
  - **Sharpe Ratio**: Risk-adjusted returns (higher is better)
  - **Profit Factor**: Sum of wins / Sum of losses (should be > 1.0)
  - **Max Drawdown**: Largest peak-to-trough decline
  - **Win Rate**: Percentage of profitable trades
- Sends alerts via Discord and email

## How It Works (Trading Flow)

1. **Data Collection**: WebSocket receives live price data every second
2. **Indicator Calculation**: Bot calculates technical indicators (RSI, ADX, etc.) on each candle
3. **Market Filtering**: Checks if market conditions are favorable (low volatility, uptrend, etc.)
4. **Signal Detection**: If filters pass, checks for entry signals (oversold price, reversal pattern)
5. **Risk Calculation**: If signal found, calculates position size based on risk parameters
6. **Order Placement**: Places limit order to enter the trade
7. **Trade Management**: Monitors open trades for exit conditions (take-profit, stop-loss)
8. **Performance Tracking**: Logs all trades and calculates performance metrics

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure the Bot

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```

2. Edit `.env` and add your Binance API credentials:
   ```
   BINANCE_API_KEY=your_api_key_here
   BINANCE_API_SECRET=your_api_secret_here
   
   # Optional: Discord and Email alerts
   DISCORD_WEBHOOK_URL=your_discord_webhook_url
   EMAIL_SENDER=your_email@gmail.com
   EMAIL_PASSWORD=your_app_password
   EMAIL_RECIPIENT=alerts@example.com
   ```

   **Important**: Use testnet API keys for paper trading: https://testnet.binance.vision/

3. Edit `config.json` to customize:
   - **Trading pairs**: Which cryptocurrencies to trade (default: BTC/USDT, ETH/USDT, etc.)
   - **Risk parameters**: 
     - `equity`: Starting capital (e.g., 10000 = $10,000)
     - `risk_per_trade`: Risk per trade (0.0075 = 0.75% of capital)
     - `daily_loss_cap`: Maximum daily loss (0.025 = 2.5% of capital)
   - **Trading hours**: When bot should trade (default: 08:00-22:00 UTC)

### 3. Run Tests (Recommended)

Before running the bot, validate the system:

```bash
python test_suite.py
```

All tests should pass before going live.

### 4. Run the Bot

```bash
python main.py
```

The bot will:
- Connect to Binance WebSocket
- Start the main trading loop
- Log all activity to console and `logs/crypto_bot.log`
- Save state to `bot_state.json` after each trade

### 5. Monitor the Bot

- **Console**: Watch real-time output
- **Logs**: Check `logs/crypto_bot.log` for detailed logs
- **Trade Logs**: Review `trade_data/trades_closed.csv` for completed trades
- **Performance**: Check `performance_report.txt` for metrics

### 6. Pause Trading (Kill Switch)

To pause trading without stopping the bot:

```bash
touch STOP.txt    # Creates kill switch file
```

To resume:

```bash
rm STOP.txt       # Removes kill switch file
```

## Configuration

### config.json

```json
{
  "exchange": {
    "name": "binance",
    "testnet": true,
    "sandbox_mode": true
  },
  "trading_pairs": [
    "BTC/USDT",
    "ETH/USDT"
  ],
  "risk_parameters": {
    "equity": 10000.0,           // Starting capital in USD
    "risk_per_trade": 0.0075,    // Risk 0.75% per trade
    "daily_loss_cap": 0.025,     // Stop after 2.5% daily loss
    "max_open_positions": 3,     // Maximum concurrent trades
    "max_position_size_percent": 0.1  // Max 10% per position
  },
  "trading_hours": {
    "enabled": true,
    "start_time": "08:00",       // UTC time
    "end_time": "22:00"          // UTC time
  }
}
```

### .env

Contains sensitive credentials (never commit to Git):

- `BINANCE_API_KEY`: Your Binance API key
- `BINANCE_API_SECRET`: Your Binance API secret
- `DISCORD_WEBHOOK_URL`: Discord webhook for alerts (optional)
- `EMAIL_*`: Email configuration for alerts (optional)

## Trading Strategy Overview

The bot implements a **mean reversion strategy** with the following logic:

1. **Wait for oversold conditions**: Price drops significantly (RSI < 30 or touches lower Bollinger Band)
2. **Look for reversal patterns**: Hammer candle or bullish engulfing pattern
3. **Verify volume**: Recent volume spike confirms interest
4. **Enter trade**: Buy at current price with stop loss 2% below entry
5. **Take profit**: 
   - Close 50% at entry + 1× ATR (move stop to breakeven)
   - Close remaining 50% at entry + 2× ATR
6. **Risk management**: Never risk more than 0.75% per trade, stop after 2.5% daily loss

## Key Financial Concepts Explained

- **Position Sizing**: How much to buy/sell. Calculated based on how much you're willing to lose if the trade fails.
- **Stop Loss**: A price level where you'll exit the trade if it goes against you (to limit losses).
- **Take Profit**: A price level where you'll exit the trade to lock in profits.
- **ATR (Average True Range)**: Measures how much the price moves on average. Used to set stop loss and take profit distances.
- **RSI (Relative Strength Index)**: A number from 0-100. Below 30 = oversold (price may bounce up), above 70 = overbought (price may drop).
- **Sharpe Ratio**: Measures returns adjusted for risk. Higher = better (good strategies have > 1.0).
- **Drawdown**: The largest decline from peak to trough. If you start with $10,000 and drop to $8,000, that's a 20% drawdown.
- **Equity**: Your total capital (starting money + profits - losses).

## Safety Features

- ✅ **Paper trading mode**: No real money used (testnet)
- ✅ **Risk limits**: Maximum risk per trade and daily loss caps
- ✅ **Kill switch**: Create `STOP.txt` to pause trading instantly
- ✅ **Auto-restart**: Bot automatically restarts on crashes
- ✅ **State persistence**: Saves state after each trade (can resume after crash)
- ✅ **Trading hours**: Only trades during specified hours
- ✅ **Comprehensive logging**: All decisions and trades are logged

## Logging

Logs are written to:

- **Console**: Real-time output with timestamps
- **File**: `logs/crypto_bot.log` with rotation (max 10MB per file, 5 backups)
- **Trade Logs**: CSV files in `trade_data/` directory
- **Performance**: `performance_log.csv` and `performance_report.txt`

## Testing

Run the comprehensive test suite:

```bash
python test_suite.py
```

This validates:
- Data pipeline and indicators
- Entry signal detection
- Position sizing calculations
- Exit logic
- Risk limits
- Order execution
- Performance calculations
- Full system integration

## Deployment

Before going live, complete the checklist in `DEPLOYMENT.md`:

- ✅ Run all tests
- ✅ Complete 90 days of paper trading
- ✅ Review performance metrics
- ✅ Set up monitoring and alerts
- ✅ Configure infrastructure
- ✅ Plan capital allocation

See `DEPLOYMENT.md` for the complete pre-launch checklist.

## Troubleshooting

### Bot stops detecting signals

- Check logs for filter failures
- Review market conditions (may be too volatile/quiet)
- Verify WebSocket connection is healthy

### High drawdown

- Check if risk limits are working
- Review losing trades in `trades_closed.csv`
- Consider adjusting strategy parameters

### WebSocket disconnections

- Bot automatically reconnects (check logs)
- Verify internet connection
- Check Binance API status

### API errors

- Verify API keys are correct
- Check API key permissions (read-only)
- Review exchange API status page

## Important Notes

⚠️ **This bot is for paper trading only** - no real money is used (testnet mode)

⚠️ **Always test thoroughly** before using real funds

⚠️ **Trading involves risk** - never risk more than you can afford to lose

⚠️ **Monitor regularly** - check logs and performance daily

⚠️ **Start small** - begin with minimal capital and scale up gradually

## Support & Resources

- **Binance Testnet**: https://testnet.binance.vision/
- **Binance API Docs**: https://binance-docs.github.io/apidocs/
- **Deployment Guide**: See `DEPLOYMENT.md`
- **Test Suite**: See `test_suite.py`

## License

This project is for educational purposes. Use at your own risk.

---

**Remember**: This is a sophisticated trading system. Always test in paper trading mode first, understand the strategy, and never risk more than you can afford to lose. Trading cryptocurrencies involves significant risk and may not be suitable for all investors.
