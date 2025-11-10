# Zerodha Circuit Trading Automation

A comprehensive single-file Python application with GUI for automated upper circuit trading on Zerodha Kite.

## Features

### Three Intelligent Agents

1. **Agent 1: Stock Screener**
   - Screens stocks that hit 5%+ upper circuit previous day
   - Checks buy order queue depth
   - Validates basic fundamentals
   - Runs automatically at configured time (default: 6:00 PM after market close)

2. **Agent 2: Order Placer**
   - Places basket orders at exactly 9:00 AM market open
   - Calculates optimal quantity based on your budget
   - Executes all orders in parallel for speed
   - Auto-runs when scheduler is enabled

3. **Agent 3: SL Manager**
   - Gets your open positions
   - Creates stop-loss orders at lower circuit price
   - Places SL orders at 9:15 AM (after market stabilizes)
   - Protects your capital automatically

### GUI Features

- **Login Tab**: Easy Kite Connect authentication
- **Stock Screener Tab**: View and select screened stocks
- **Entry Basket Tab**: Manage your entry orders
- **Positions & SL Tab**: Monitor positions and SL orders
- **Settings Tab**: Configure trading parameters
- **Logs Tab**: Real-time logging for debugging

## Prerequisites

1. **Zerodha Account** with active trading
2. **Kite Connect API Access**:
   - Go to https://developers.kite.trade/
   - Create an app to get API Key and Secret
   - Cost: ₹2000/month for API access

3. **Python 3.7+** installed on your system

## Installation

### Step 1: Install Dependencies

```bash
pip install kiteconnect
```

The application uses only standard libraries plus `kiteconnect`. Everything else is built-in!

### Step 2: Run the Application

```bash
python zerodha_circuit_trader.py
```

## Setup Guide

### 1. Get API Credentials

1. Visit https://developers.kite.trade/
2. Create a new app
3. Note down your:
   - API Key
   - API Secret

### 2. Authenticate with Kite

1. Open the application
2. Go to **Login** tab
3. Enter your API Key and API Secret
4. Click **"Save API Credentials"**
5. Click **"Generate Login URL"** - browser will open
6. Login with your Zerodha credentials
7. After login, you'll be redirected to a URL like:
   ```
   http://127.0.0.1/?request_token=XXXXX&action=login&status=success
   ```
8. Copy the `request_token` value (XXXXX part)
9. Paste it in the "Request Token" field
10. Click **"Generate Access Token"**
11. Click **"Connect to Kite"**

**Note**: Access token expires daily at 7:30 AM. You'll need to repeat steps 5-11 each day.

### 3. Configure Settings

Go to **Settings** tab:

- **Trade Amount per Stock**: How much to invest per stock (default: ₹10,000)
- **Max Positions**: Maximum number of positions to hold
- **Entry Time**: When to place entry orders (default: 09:00)
- **SL Time**: When to place SL orders (default: 09:15)
- **Screen Time**: When to screen stocks (default: 18:00)

Click **"Save Settings"** to save.

## Usage Workflow

### Manual Mode (Recommended for Testing)

#### Daily Workflow:

**Evening (After Market Close - 3:30 PM+):**

1. Connect to Kite (if not already connected)
2. Go to **Stock Screener** tab
3. Click **"Screen Stocks Now"**
4. Wait for screening to complete (may take a few minutes)
5. Review the screened stocks
6. Select stocks you want to trade (Ctrl+Click for multiple)
7. Click **"Add Selected to Basket"**
8. Go to **Entry Basket** tab to review

**Next Day Morning (Before 9:00 AM):**

1. Ensure you're connected to Kite
2. Go to **Entry Basket** tab
3. Review your basket
4. At **exactly 9:00 AM** (market open), click **"Place Orders Now"**

**At 9:15 AM (After Entry Orders Fill):**

1. Go to **Positions & SL** tab
2. Click **"Refresh Positions"** to see your filled positions
3. Click **"Create SL Basket"** - creates SL orders at lower circuit
4. Review the SL orders
5. Click **"Place SL Orders"**

### Automated Mode (For Experienced Users)

1. Complete all setup steps
2. Go to **Settings** tab
3. Check **"Enable Auto-Trading"**
4. The scheduler will:
   - Screen stocks at 6:00 PM daily
   - Place entry orders at 9:00 AM
   - Place SL orders at 9:15 AM

**⚠️ WARNING**: Automated mode executes real trades without confirmation!

## How It Works

### Stock Screening Logic

The screener looks for stocks that:
1. Closed at upper circuit (5%+ gain) previous day
2. Close price = High price (confirming upper circuit)
3. Have significant buy order queue
4. Pass basic filters (configurable in code)

### Entry Strategy

- Places MARKET orders at 9:00 AM sharp
- Quantity calculated as: `Trade Amount / Current Price`
- Orders placed in MIS (Intraday) mode
- All orders executed in parallel for speed

### Stop-Loss Strategy

- SL trigger set at **lower circuit price** (-5% typically)
- SL order price set slightly below trigger (0.99x)
- Ensures automatic exit if stock hits lower circuit
- Placed at 9:15 AM to avoid opening volatility

## Important Notes

### Risk Warnings

⚠️ **CRITICAL WARNINGS**:

1. **Real Money**: This executes real trades with real money
2. **Market Risk**: Upper circuit strategy is high-risk
3. **Slippage**: Market orders may fill at different prices
4. **API Limits**: Zerodha has rate limits (3 req/sec)
5. **No Guarantee**: Past upper circuits don't predict future performance

### Best Practices

1. **Start Small**: Test with small amounts first
2. **Paper Trade**: Test in demo/paper mode if available
3. **Monitor Daily**: Don't rely 100% on automation
4. **Check Logs**: Review logs daily for errors
5. **Backup Plan**: Have manual backup if automation fails

### Limitations

1. **Access Token**: Expires daily, needs manual refresh
2. **Market Hours**: Only works during market hours (9:00 AM - 3:30 PM)
3. **Holidays**: No trading on market holidays
4. **Circuit Filters**: May miss stocks in different circuit categories
5. **Fundamental Data**: Limited fundamental data from Kite API

## Troubleshooting

### "Connection Failed" Error

- Check your internet connection
- Verify API Key and Secret are correct
- Ensure access token is not expired
- Try generating new access token

### "No Stocks Found" in Screener

- May be no stocks hit upper circuit yesterday
- Check date settings (weekends/holidays)
- Try lowering screening criteria in code
- Verify market data is accessible

### Orders Not Placing

- Ensure you're connected to Kite
- Check if within market hours (9:00 AM - 3:30 PM)
- Verify sufficient balance in account
- Check logs for specific error messages

### Scheduler Not Working

- Ensure "Enable Auto-Trading" is checked
- Verify times are in 24-hour format (HH:MM)
- Check system time is correct
- Application must be running continuously

## Configuration Files

The app creates two files in your home directory:

1. **~/.zerodha_circuit_trader_config.json**: Stores settings and tokens
2. **~/.zerodha_circuit_trader.log**: Application logs

## Customization

### Modify Screening Criteria

Edit the `screen_stocks()` method in `StockScreener` class:

```python
# Change upper circuit threshold
is_upper_circuit = (close_price == high_price) and (pct_change >= 4.5)  # 4.5% instead of 5%

# Add volume filter
if day_data['volume'] < 100000:  # Skip low volume stocks
    continue
```

### Change Circuit Limits

Edit the `get_circuit_limits()` method:

```python
# Use different circuit limits
lower_circuit = ltp * 0.90  # 10% circuit instead of 5%
```

### Modify Order Types

Edit the `place_basket_orders()` method:

```python
# Use LIMIT orders instead of MARKET
order_type=self.kite.ORDER_TYPE_LIMIT,
price=ltp  # Specify limit price
```

## Security

- API credentials stored locally in config file
- Access token encrypted by Kite Connect
- No data sent to external servers
- All operations local to your machine

**Recommendations**:
- Keep config file secure (contains access token)
- Don't share your API credentials
- Use file permissions to protect config:
  ```bash
  chmod 600 ~/.zerodha_circuit_trader_config.json
  ```

## Support

For issues:
1. Check the **Logs** tab in application
2. Review log file: `~/.zerodha_circuit_trader.log`
3. Verify Kite Connect API status: https://status.kite.trade/
4. Check Zerodha developer docs: https://kite.trade/docs/connect/v3/

## Disclaimer

This software is provided "as is" without warranty of any kind. Trading involves substantial risk of loss. The author is not responsible for any financial losses incurred through use of this software. Use at your own risk.

**Key Points**:
- Not financial advice
- For educational purposes
- Test thoroughly before live trading
- Understand the risks
- Only trade with money you can afford to lose

## License

Free to use for personal trading. Not for commercial redistribution.

---

## Quick Start Checklist

- [ ] Install Python 3.7+
- [ ] Install kiteconnect: `pip install kiteconnect`
- [ ] Get API Key & Secret from https://developers.kite.trade/
- [ ] Run application: `python zerodha_circuit_trader.py`
- [ ] Enter API credentials in Login tab
- [ ] Generate and save access token
- [ ] Connect to Kite
- [ ] Configure settings (trade amount, times, etc.)
- [ ] Test with small amounts first!

## Example Daily Workflow

**Day 0 (Evening - 6:00 PM):**
```
1. Open app → Connect to Kite
2. Stock Screener → Screen Stocks Now
3. Select 3-5 good stocks
4. Add to basket
5. Close app (or leave running for auto-trade)
```

**Day 1 (Morning - 8:55 AM):**
```
1. Open app → Connect to Kite
2. Entry Basket → Review basket
3. At 9:00 AM → Place Orders Now
4. Wait for fills...
```

**Day 1 (Morning - 9:15 AM):**
```
1. Positions & SL → Refresh Positions
2. Create SL Basket
3. Review SL orders
4. Place SL Orders
5. Monitor throughout the day
```

**Day 1 (Evening):**
```
1. Review P&L
2. Plan for tomorrow
3. Screen new stocks for tomorrow
```

Happy Trading! 🚀📈

**Remember**: The market can be irrational longer than you can stay solvent. Trade responsibly!
