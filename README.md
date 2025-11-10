# ClaudeKite - Production-Ready Automated Trading System

![Version](https://img.shields.io/badge/version-1.0.0-blue.svg)
![Python](https://img.shields.io/badge/python-3.11+-green.svg)
![License](https://img.shields.io/badge/license-MIT-blue.svg)

**ClaudeKite** is an enterprise-grade automated trading system for Zerodha with a sophisticated multi-agent architecture designed for reliability, performance, and ease of use.

## 🌟 Features

### Core Functionality
- ✅ **Automated Basket Execution** - Execute multiple orders at precise scheduled times
- ✅ **Multi-Agent Architecture** - 4 specialized agents for different responsibilities
- ✅ **Advanced Risk Management** - Pre-trade validation, position limits, circuit breakers
- ✅ **Real-time Monitoring** - Multi-channel alerts and system health monitoring
- ✅ **Comprehensive Logging** - Full audit trail with data persistence

### Order Management
- **All Order Types**: MARKET, LIMIT, SL, SL-M, ICEBERG, GTT
- **Smart Order Routing**: Automatic retry with exponential backoff
- **Rate Limiting**: Token bucket algorithm for API compliance
- **Dry Run Mode**: Test strategies without placing actual orders

### Risk Controls
- **Pre-trade Validation**: Margin checks, position limits, market hours
- **Circuit Breaker**: Automatic trading halt on excessive losses
- **Position Sizing**: Dynamic allocation based on available capital
- **Daily Loss Limits**: Configurable thresholds with alerts

### Monitoring & Alerts
- **Multi-channel Notifications**: Telegram, Discord, Slack, Email, Pushover
- **Pre-execution Alerts**: Warning before basket execution with abort capability
- **System Health Monitoring**: CPU, memory, disk, network tracking
- **Heartbeat Monitoring**: Dead man's switch for system failures

### User Interfaces
- **Web Dashboard**: Modern UI with real-time updates via WebSocket
- **macOS Menu Bar App**: Quick access to system controls
- **CLI**: Powerful command-line interface for automation
- **REST API**: Full-featured API with OpenAPI documentation

## 🏗️ Architecture

### Multi-Agent System

ClaudeKite uses a sophisticated 4-agent architecture:

#### 1️⃣ **Trading Execution Agent**
- Order placement and execution
- Basket management and scheduling
- Order lifecycle tracking
- Smart order splitting for large quantities

#### 2️⃣ **Risk Management Agent**
- Pre-trade validation and checks
- Position sizing calculations
- Margin requirement verification
- Circuit breaker implementation
- Market hours validation

#### 3️⃣ **Monitoring & Alert Agent**
- Multi-channel notifications
- System health monitoring
- Heartbeat/dead man's switch
- Resource usage tracking
- Alert rate limiting

#### 4️⃣ **Data Management Agent**
- Order history persistence
- Analytics and reporting
- Automatic backups (local + cloud)
- Data export (CSV, Excel, PDF)
- Performance metrics

### Technology Stack

**Backend:**
- Python 3.11+ with type hints
- FastAPI for REST API
- AsyncIO for concurrent operations
- SQLAlchemy for database ORM
- APScheduler for scheduling

**Frontend:**
- WebSocket for real-time updates
- Rumps for macOS menu bar
- Typer for CLI
- Rich for terminal UI

**Services:**
- Redis for caching and queuing
- SQLite/PostgreSQL for persistence
- Prometheus for metrics

## 🚀 Quick Start

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/claudekite.git
cd claudekite

# Install with Poetry (recommended)
poetry install

# Or install with pip
pip install -e .
```

### Configuration

1. **Copy environment template:**
```bash
cp .env.example .env
```

2. **Edit `.env` with your credentials:**
```env
ZERODHA_API_KEY=your_api_key
ZERODHA_API_SECRET=your_api_secret
ZERODHA_ACCESS_TOKEN=your_access_token

# Optional: Telegram notifications
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id
```

3. **Or use the setup wizard:**
```bash
claudekite config --setup
```

### Running the System

**Option 1: CLI (Recommended)**
```bash
# Start the system
claudekite start

# Start in dry-run mode (no actual orders)
claudekite start --dry-run

# Check system status
claudekite status

# View logs
claudekite logs --follow
```

**Option 2: API Server**
```bash
# Start API server
claudekite-server

# Or with uvicorn directly
uvicorn claudekite.api.server:app --host 0.0.0.0 --port 8000
```

**Option 3: macOS Menu Bar**
```bash
claudekite-menubar
```

## 📋 Usage Examples

### Schedule a Basket

```bash
# Schedule a basket from JSON file
claudekite schedule config/baskets/morning_entry.json --time 09:15:00 --type daily
```

### Execute Basket Immediately

```bash
# Execute basket in dry-run mode
claudekite execute config/baskets/morning_entry.json --dry-run

# Execute for real
claudekite execute config/baskets/morning_entry.json
```

### Using the API

```python
import requests

# Create a basket
basket = {
    "basket_id": "my_basket_001",
    "basket_name": "My Strategy",
    "schedule_type": "daily",
    "execution_time": "09:15:00",
    "orders": [
        {
            "tradingsymbol": "RELIANCE",
            "exchange": "NSE",
            "transaction_type": "BUY",
            "quantity": 10,
            "order_type": "MARKET",
            "product": "MIS"
        }
    ]
}

response = requests.post("http://localhost:8000/baskets", json=basket)
print(response.json())
```

### WebSocket Real-time Updates

```javascript
const ws = new WebSocket('ws://localhost:8000/ws');

ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    console.log('Update:', data);
};
```

## 📊 Sample Baskets

The `config/baskets/` directory contains sample basket configurations:

- **`morning_entry.json`** - Market open entry strategy
- **`afternoon_exit.json`** - Position squaring before close
- **`limit_orders.json`** - Limit order placement
- **`stop_loss.json`** - Stop loss protection

## 🔒 Security Best Practices

1. **Never commit `.env` file** - Contains sensitive credentials
2. **Use macOS Keychain** - For secure credential storage
3. **Enable 2FA** - On your Zerodha account
4. **IP Whitelisting** - Configure in Zerodha API settings
5. **Dry Run First** - Always test with `DRY_RUN_MODE=true`

## 🧪 Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=claudekite --cov-report=html

# Run specific test
pytest tests/test_trading_execution.py
```

## 📈 Monitoring

### Health Check
```bash
curl http://localhost:8000/health
```

### System Status
```bash
curl http://localhost:8000/status
```

### Prometheus Metrics
```bash
# Metrics available at
http://localhost:9090/metrics
```

## 🐛 Troubleshooting

### Run System Diagnostics
```bash
claudekite doctor
```

### Common Issues

**Issue: "Orchestrator not initialized"**
- Solution: Make sure the system is started with `claudekite start`

**Issue: "Rate limit exceeded"**
- Solution: System has built-in rate limiting and retry logic

**Issue: "Circuit breaker open"**
- Solution: Daily loss limit exceeded. Check risk settings in `.env`

## 📚 Documentation

Detailed documentation is available in the `docs/` directory:

- [Architecture Guide](docs/architecture/system-design.md)
- [API Reference](docs/api/endpoints.md)
- [User Guide](docs/guides/getting-started.md)
- [Developer Guide](docs/guides/development.md)

## 🤝 Contributing

Contributions are welcome! Please read our [Contributing Guide](CONTRIBUTING.md) first.

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## ⚠️ Disclaimer

**This software is for educational and research purposes only. Trading involves substantial risk of loss. Use at your own risk. The authors and contributors are not responsible for any financial losses incurred through the use of this software.**

## 🙏 Acknowledgments

- Zerodha for their excellent KiteConnect API
- FastAPI for the amazing web framework
- All open-source contributors

## 📞 Support

- **Issues**: [GitHub Issues](https://github.com/yourusername/claudekite/issues)
- **Discussions**: [GitHub Discussions](https://github.com/yourusername/claudekite/discussions)
- **Email**: support@claudekite.com

---

**Made with ❤️ for algorithmic traders**
