# Trading Bot Deployment Guide

Complete pre-launch checklist and deployment procedures for the crypto trading bot.

---

## Table of Contents

1. [Pre-Deployment Validation](#pre-deployment-validation)
2. [Paper Trading Requirements](#paper-trading-requirements)
3. [Infrastructure Setup](#infrastructure-setup)
4. [Monitoring Setup](#monitoring-setup)
5. [Capital Allocation](#capital-allocation)
6. [Emergency Procedures](#emergency-procedures)
7. [What to Do If...](#what-to-do-if-scenarios)
8. [Post-Deployment Review](#post-deployment-review)

---

## Pre-Deployment Validation

Complete all checks before enabling live trading.

### Code Validation

- [ ] **All unit tests pass**
  - Run: `python test_suite.py`
  - All 8 tests must pass
  - Review `test_report.txt` for any warnings

- [ ] **Code review completed**
  - All modules reviewed for logic errors
  - Edge cases handled (zero volume, missing data, API errors)
  - Error handling verified

- [ ] **Dependencies installed**
  - Run: `pip install -r requirements.txt`
  - Verify all packages installed correctly
  - Check for version conflicts

### Configuration

- [ ] **Config file populated with real trading pairs**
  - Edit `config.json` with actual trading pairs
  - Verify all pairs are valid and tradeable
  - Test with 2-3 pairs initially, expand later

- [ ] **Risk parameters reviewed**
  - `equity`: Set to actual capital amount
  - `risk_per_trade`: 0.75% (verify this is acceptable)
  - `daily_loss_cap`: 2.5% (verify this is acceptable)
  - `max_open_positions`: 3 (adjust based on capital)

- [ ] **Trading hours configured**
  - Verify UTC timezone settings
  - Set appropriate start/end times
  - Consider market volatility during different hours

### Security

- [ ] **API keys tested (read-only mode)**
  - Create API keys with read-only permissions
  - Test connection to exchange
  - Verify keys work with WebSocket streams
  - **Never enable withdrawal permissions**

- [ ] **Withdrawals confirmed disabled on exchange**
  - Check exchange API key settings
  - Verify withdrawal is disabled/not enabled
  - Document this in your records

- [ ] **.env file secured (not in Git)**
  - Verify `.env` is in `.gitignore`
  - Check `.env` contains no sensitive data in Git history
  - Use environment variables for all secrets
  - Store `.env` backup in secure location (password manager)

- [ ] **File permissions checked**
  - Ensure config files are not world-readable
  - Set appropriate permissions: `chmod 600 .env`

### Testing

- [ ] **WebSocket connection tested**
  - Run bot for 1 hour in test mode
  - Verify data streams are received
  - Check reconnection logic works

- [ ] **End-to-end test completed**
  - Run full system test: `python test_suite.py::test_full_system_test`
  - Verify all modules integrate correctly
  - Check logs for any errors

---

## Paper Trading Requirements

**MANDATORY: Complete 90 days of paper trading before going live.**

### Duration Requirements

- [ ] **Run for 90 consecutive days**
  - Bot must run continuously for 90 days
  - No gaps longer than 24 hours
  - Document any downtime

- [ ] **Minimum 20 trades executed**
  - Track trade count in `trades_closed.csv`
  - Verify trades are logged correctly
  - Review entry/exit logic

### Stability Requirements

- [ ] **No crashes or disconnects > 5 minutes**
  - Monitor `logs/crypto_bot.log` for errors
  - Check WebSocket reconnection works
  - Verify auto-restart mechanism functions

- [ ] **System uptime > 99%**
  - Target: 99.5% uptime minimum
  - Document any downtime incidents
  - Review crash logs for patterns

### Performance Requirements

- [ ] **Win rate within 35-65% range**
  - Check `daily_summary.csv` for win rate
  - If outside range, review strategy
  - Consider adjusting entry criteria

- [ ] **Sharpe ratio > 0.8**
  - Review `performance_report.txt`
  - If below 0.8, review risk management
  - Consider adjusting position sizing

- [ ] **Profit factor > 1.2**
  - Review performance metrics
  - Ensure profitable strategy
  - Document any adjustments made

- [ ] **Max drawdown < 20%**
  - Monitor equity curve
  - Review drawdown periods
  - Ensure risk limits are working

### Documentation

- [ ] **Daily logs reviewed**
  - Review performance logs daily
  - Document any anomalies
  - Track improvements over time

- [ ] **Trade analysis completed**
  - Review all trades in `trades_closed.csv`
  - Analyze winning vs losing trades
  - Identify patterns

---

## Infrastructure Setup

### Server Requirements

- [ ] **Deploy on VPS with <50ms latency to exchange**
  - Test latency: `ping exchange-api-domain`
  - Recommended: VPS in same region as exchange
  - Consider: AWS, DigitalOcean, Linode, Vultr

- [ ] **Minimum server specs:**
  - CPU: 2 cores
  - RAM: 4GB
  - Storage: 20GB SSD
  - Network: 100Mbps+

- [ ] **Operating system configured**
  - Ubuntu 22.04 LTS or similar
  - All security updates installed
  - Firewall configured (UFW recommended)

### System Configuration

- [ ] **Set up NTP for clock sync**
  ```bash
  sudo apt-get install ntp
  sudo systemctl enable ntp
  sudo systemctl start ntp
  # Verify: timedatectl status
  ```

- [ ] **Configure auto-restart on crash**
  - Option 1: systemd service (recommended)
    ```bash
    # Create /etc/systemd/system/crypto-bot.service
    # See example below
    sudo systemctl enable crypto-bot
    sudo systemctl start crypto-bot
    ```
  - Option 2: supervisor
  - Option 3: PM2 (for Node.js wrapper)
  - Verify restart works: `sudo systemctl restart crypto-bot`

- [ ] **Set up backup VPS in different region**
  - Configure same setup on backup server
  - Test failover procedure
  - Document backup server credentials (securely)

- [ ] **File system permissions**
  - Create dedicated user: `sudo adduser tradingbot`
  - Set up proper home directory
  - Configure log rotation

### Network Configuration

- [ ] **Firewall rules configured**
  ```bash
  sudo ufw allow 22/tcp  # SSH
  sudo ufw enable
  sudo ufw status
  ```

- [ ] **VPN/Proxy (if needed)**
  - Configure if required by exchange
  - Test connection reliability
  - Document configuration

### Systemd Service Example

Create `/etc/systemd/system/crypto-bot.service`:

```ini
[Unit]
Description=Crypto Trading Bot
After=network.target

[Service]
Type=simple
User=tradingbot
WorkingDirectory=/home/tradingbot/crypto_trading_bot
Environment="PATH=/home/tradingbot/.local/bin:/usr/local/bin:/usr/bin:/bin"
ExecStart=/usr/bin/python3 /home/tradingbot/crypto_trading_bot/main.py
Restart=always
RestartSec=10
StandardOutput=append:/home/tradingbot/crypto_trading_bot/logs/bot_output.log
StandardError=append:/home/tradingbot/crypto_trading_bot/logs/bot_error.log

[Install]
WantedBy=multi-user.target
```

---

## Monitoring Setup

### Alert Configuration

- [ ] **Discord/email alerts configured**
  - Set `DISCORD_WEBHOOK_URL` in `.env`
  - Configure email settings in `.env`:
    ```
    SMTP_SERVER=smtp.gmail.com
    SMTP_PORT=587
    EMAIL_SENDER=your_email@gmail.com
    EMAIL_PASSWORD=your_app_password
    EMAIL_RECIPIENT=alerts@example.com
    ```
  - Test alert sending: Run bot and trigger test alert

- [ ] **Trade alerts configured**
  - Verify trade fill alerts work
  - Test loss streak alerts (3 consecutive losses)
  - Verify API error alerts

- [ ] **Error alerts configured**
  - Test error alert triggering
  - Verify error messages are clear
  - Check alert frequency limits

### Daily Reports

- [ ] **Daily performance email scheduled**
  - Verify email sends at UTC 00:00
  - Check email contains all metrics
  - Test email delivery

- [ ] **Performance report generation**
  - Verify `performance_report.txt` is generated
  - Check report contains all required metrics
  - Review report format

### Logging

- [ ] **Log rotation configured**
  - Set up log rotation for `logs/crypto_bot.log`
  - Configure max file size (10MB)
  - Keep 5 backup files

- [ ] **Log monitoring setup**
  - Consider using `tail -f logs/crypto_bot.log`
  - Or set up log aggregation service (optional)
  - Document log locations

### Kill Switch

- [ ] **Kill switch file location documented**
  - Location: `STOP.txt` in bot directory
  - How to activate: `touch STOP.txt`
  - How to resume: `rm STOP.txt`
  - Document this procedure
  - Test kill switch works

---

## Capital Allocation

### Initial Deployment

- [ ] **Start with 10% of intended capital**
  - Calculate 10% of total capital
  - Set `equity` in `config.json` to this amount
  - Document initial capital amount

- [ ] **Document scale-up plan**
  - Phase 1: 10% capital (Days 1-30)
  - Phase 2: 25% capital (Days 31-60)
  - Phase 3: 50% capital (Days 61-90)
  - Phase 4: 100% capital (Day 91+)
  - **Only scale up if performance meets targets**

- [ ] **Performance targets for scale-up:**
  - Win rate: 40-60%
  - Sharpe ratio: > 1.0
  - Profit factor: > 1.3
  - Max drawdown: < 15%
  - No crashes or critical errors

- [ ] **Set calendar reminder to review after 90 days**
  - Create reminder for 90 days after deployment
  - Schedule review meeting
  - Prepare review checklist

### Risk Management

- [ ] **Verify position sizing limits**
  - Check max position size (3% of equity)
  - Verify risk per trade (0.75%)
  - Review daily loss cap (2.5%)

- [ ] **Document capital allocation decision**
  - Record why 10% was chosen
  - Document risk tolerance
  - Set maximum capital limits

---

## Emergency Procedures

### Trading Controls

- [ ] **Document how to pause trading (create STOP.txt)**
  ```bash
  # On server:
  cd /home/tradingbot/crypto_trading_bot
  touch STOP.txt
  
  # Verify:
  ls -la STOP.txt
  
  # To resume:
  rm STOP.txt
  ```
  - Document this procedure
  - Test the kill switch
  - Set up monitoring for kill switch file

- [ ] **Document how to force-close all positions**
  - Method 1: Use exchange API directly
  - Method 2: Manually via exchange interface
  - Method 3: Emergency script (if created)
  - Document exchange-specific procedures
  - Test force-close procedure (with paper trading)

- [ ] **Emergency shutdown procedure**
  ```bash
  # Graceful shutdown:
  sudo systemctl stop crypto-bot
  
  # Force stop (if needed):
  sudo systemctl kill crypto-bot
  
  # Verify stopped:
  sudo systemctl status crypto-bot
  ```

### Contacts and Support

- [ ] **List exchange support contacts**
  - Exchange support email
  - Exchange support phone (if available)
  - Exchange status page URL
  - Exchange API documentation URL
  - Exchange maintenance schedule

- [ ] **Backup of all config files**
  - Backup `config.json`
  - Backup `.env` (securely, encrypted)
  - Backup `bot_state.json`
  - Store backups in secure location
  - Document backup procedure

- [ ] **Document server access**
  - SSH key location
  - Server IP address
  - Server credentials (in password manager)
  - Backup server access (if applicable)

### Recovery Procedures

- [ ] **Document bot restart procedure**
  ```bash
  sudo systemctl restart crypto-bot
  sudo systemctl status crypto-bot
  tail -f logs/crypto_bot.log
  ```

- [ ] **Document state recovery**
  - How to restore from `bot_state.json`
  - How to resume after crash
  - How to handle partial trades

---

## What to Do If... Scenarios

### Bot Stops Detecting Signals for 14+ Days

**Symptoms:**
- No new trades entered for 14+ days
- Signals log shows no accepted signals
- Market filters consistently failing

**Actions:**
1. **Check logs:**
   ```bash
   tail -100 logs/crypto_bot.log | grep -i "signal\|filter"
   ```

2. **Review market conditions:**
   - Check if market regime has changed
   - Review recent volatility
   - Check if all filters are too strict

3. **Review filter results:**
   - Check `signals_log.csv` for failed filters
   - Identify which filters are consistently failing
   - Consider adjusting filter thresholds

4. **Check WebSocket connection:**
   - Verify data is still being received
   - Check for connection issues
   - Review WebSocket health checks

5. **Review strategy:**
   - Consider if strategy needs adjustment
   - Review entry conditions
   - May need to relax some filters

6. **If issue persists:**
   - Pause trading (create `STOP.txt`)
   - Review strategy with team/advisor
   - Consider strategy modification

### Drawdown Exceeds 20%

**Symptoms:**
- Equity curve shows >20% decline from peak
- Performance metrics show large drawdown
- Daily P&L consistently negative

**Actions:**
1. **Immediate actions:**
   - Pause trading: `touch STOP.txt`
   - Review all open positions
   - Check if any positions need manual closure

2. **Analyze drawdown:**
   - Review `performance_report.txt`
   - Check `trades_closed.csv` for losing trades
   - Identify patterns in losses

3. **Check risk management:**
   - Verify risk limits are working
   - Check if position sizing is correct
   - Review daily loss cap enforcement

4. **Review strategy:**
   - Analyze if market regime changed
   - Review entry/exit logic
   - Check if filters are working

5. **Decision points:**
   - If drawdown > 25%: Consider full stop
   - If drawdown > 30%: Force close all positions
   - Review with risk management team

6. **Recovery plan:**
   - Document what went wrong
   - Adjust strategy if needed
   - Consider reducing capital allocation
   - Restart with smaller position sizes

### API Keys Compromised

**Symptoms:**
- Unexpected API errors
- Unauthorized access warnings from exchange
- Unusual activity in exchange account

**Actions:**
1. **Immediate actions (CRITICAL):**
   - **STOP THE BOT IMMEDIATELY:** `touch STOP.txt`
   - **Disable API keys on exchange dashboard**
   - **Force close all positions** (if possible)
   - **Change exchange account password**

2. **Investigate:**
   - Check exchange account activity logs
   - Review recent API calls
   - Check for unauthorized trades

3. **Secure accounts:**
   - Enable 2FA on exchange account
   - Change all passwords
   - Review account security settings

4. **Create new API keys:**
   - Generate new API keys with minimal permissions
   - Test new keys thoroughly
   - Update `.env` file with new keys

5. **Review security:**
   - Check if `.env` was committed to Git
   - Review server security
   - Check for unauthorized server access

6. **Prevent future incidents:**
   - Use read-only API keys
   - Enable IP whitelisting on exchange
   - Regularly rotate API keys
   - Monitor API key usage

### Exchange Maintenance Window

**Symptoms:**
- API connection errors
- WebSocket disconnections
- Exchange status page shows maintenance

**Actions:**
1. **Before maintenance:**
   - Check exchange maintenance schedule
   - Review open positions
   - Consider closing positions before maintenance

2. **During maintenance:**
   - Bot should handle disconnections gracefully
   - Monitor logs for errors
   - Verify reconnection logic works

3. **After maintenance:**
   - Verify bot reconnects automatically
   - Check all data streams are working
   - Review any missed trades or signals

4. **If issues persist:**
   - Manually restart bot: `sudo systemctl restart crypto-bot`
   - Check exchange API status
   - Contact exchange support if needed

### Bot Crashes or Stops Running

**Symptoms:**
- Bot process not running
- No logs being generated
- Alerts not received

**Actions:**
1. **Check bot status:**
   ```bash
   sudo systemctl status crypto-bot
   ```

2. **Check logs:**
   ```bash
   tail -100 logs/crypto_bot.log
   tail -100 logs/bot_error.log
   ```

3. **Restart bot:**
   ```bash
   sudo systemctl restart crypto-bot
   sudo systemctl status crypto-bot
   ```

4. **If auto-restart not working:**
   - Check systemd service configuration
   - Verify `Restart=always` is set
   - Review system logs: `journalctl -u crypto-bot`

5. **Review crash cause:**
   - Check error logs for root cause
   - Review recent changes
   - Check for system resource issues

6. **Recovery:**
   - Fix identified issue
   - Restore from `bot_state.json` if needed
   - Resume trading after verification

### WebSocket Connection Issues

**Symptoms:**
- No price data received
- WebSocket health check failing
- Connection errors in logs

**Actions:**
1. **Check connection:**
   - Verify internet connectivity
   - Test exchange API endpoint
   - Check firewall rules

2. **Review WebSocket handler:**
   - Check reconnection logic
   - Review connection attempts
   - Verify exponential backoff working

3. **Manual restart:**
   - Restart bot to force reconnection
   - Monitor connection establishment
   - Verify data streams resume

4. **If persistent:**
   - Check exchange status page
   - Review exchange API documentation
   - Contact exchange support

### Unexpected Large Loss

**Symptoms:**
- Single trade with large loss
- Position size larger than expected
- Risk management not triggered

**Actions:**
1. **Immediate actions:**
   - Pause trading: `touch STOP.txt`
   - Review the trade in `trades_closed.csv`
   - Check position sizing calculation

2. **Investigate:**
   - Review trade entry logic
   - Check stop loss execution
   - Verify risk management limits

3. **Review risk controls:**
   - Check if position sizing worked correctly
   - Verify daily loss cap was enforced
   - Review portfolio exposure limits

4. **Corrective actions:**
   - Fix identified issue
   - Adjust risk parameters if needed
   - Review and test before resuming

---

## Post-Deployment Review

### Daily Review (First 30 Days)

- [ ] Check daily performance email
- [ ] Review all trades executed
- [ ] Monitor for errors or warnings
- [ ] Verify alerts are working
- [ ] Check system uptime

### Weekly Review (First 90 Days)

- [ ] Review weekly performance metrics
- [ ] Analyze trade patterns
- [ ] Check for strategy drift
- [ ] Review risk management effectiveness
- [ ] Update documentation if needed

### Monthly Review

- [ ] Generate monthly performance report
- [ ] Compare to targets
- [ ] Review and adjust strategy if needed
- [ ] Document lessons learned
- [ ] Plan next month's objectives

### 90-Day Review

- [ ] Complete performance analysis
- [ ] Review all trades and outcomes
- [ ] Assess strategy effectiveness
- [ ] Decide on capital scaling
- [ ] Document findings and recommendations

---

## Checklist Summary

Before going live, verify:

- [ ] All pre-deployment validation complete
- [ ] 90 days paper trading completed with success
- [ ] Infrastructure properly configured
- [ ] Monitoring and alerts working
- [ ] Capital allocation plan documented
- [ ] Emergency procedures understood
- [ ] Team trained on all procedures
- [ ] Backup plans in place
- [ ] Security measures implemented
- [ ] Documentation complete

---

## Additional Resources

- **Exchange API Documentation**: [Insert exchange URL]
- **Server Documentation**: [Insert server provider docs]
- **Monitoring Tools**: [Insert monitoring tool URLs]
- **Support Contacts**: [Insert contact information]

---

## Version History

- **v1.0** - Initial deployment checklist (2024-01-15)

---

**Remember: Trading involves risk. Never risk more than you can afford to lose. Always test thoroughly before deploying with real capital.**

