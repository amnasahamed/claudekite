# ClaudeKite System Architecture

## Overview

ClaudeKite is a production-ready automated trading system built on a sophisticated multi-agent architecture. The system is designed for reliability, scalability, and ease of use while handling complex trading workflows.

## Multi-Agent Architecture

The system consists of 4 specialized agents that work together orchestrated by a central coordinator:

```
┌─────────────────────────────────────────────────────────────┐
│                    Agent Orchestrator                        │
│         (Coordinates all agents and workflows)               │
└───────────┬─────────────┬──────────────┬─────────────────────┘
            │             │              │
    ┌───────▼──────┐ ┌───▼────────┐ ┌──▼───────────┐
    │   Agent #1   │ │  Agent #2  │ │   Agent #3   │
    │   Trading    │ │    Risk    │ │  Monitoring  │
    │  Execution   │ │ Management │ │   & Alert    │
    └──────────────┘ └────────────┘ └──────────────┘
                            │
                      ┌─────▼────────┐
                      │   Agent #4   │
                      │     Data     │
                      │  Management  │
                      └──────────────┘
```

### Agent #1: Trading Execution Agent

**Purpose**: Handles all order placement and execution operations.

**Responsibilities**:
- Execute basket orders at scheduled times
- Manage order lifecycle (placement, tracking, cancellation)
- Handle order queue with rate limiting
- Implement smart order routing
- Support all order types (MARKET, LIMIT, SL, SL-M, ICEBERG, GTT)
- Retry logic with exponential backoff
- Real-time order status monitoring

**Key Features**:
- Async order processing for performance
- Token bucket algorithm for rate limiting
- Order splitting for large quantities
- Millisecond-accurate execution timing
- Graceful degradation on partial failures

### Agent #2: Risk Management Agent

**Purpose**: Ensures all trades comply with risk parameters and validates orders before execution.

**Responsibilities**:
- Pre-trade validation for all orders
- Position size calculations
- Margin requirement verification
- Daily loss limit monitoring
- Circuit breaker implementation
- Market hours validation
- Symbol-level risk checks
- Portfolio exposure limits

**Key Features**:
- Configurable risk thresholds
- Automatic circuit breaker on excessive loss
- Real-time P&L tracking
- Multi-level validation (order, position, portfolio)
- Concentration risk management

### Agent #3: Monitoring & Alert Agent

**Purpose**: Monitors system health and sends notifications through multiple channels.

**Responsibilities**:
- Multi-channel notifications (Telegram, Discord, Slack, Email, Pushover)
- System resource monitoring (CPU, memory, disk, network)
- Heartbeat monitoring with dead man's switch
- Pre-execution alerts with abort capability
- Alert rate limiting and batching
- Event logging and tracking
- Health check endpoints

**Key Features**:
- Configurable alert levels (INFO, WARNING, CRITICAL)
- Alert deduplication
- Automatic retry for failed notifications
- System metrics collection
- Dead man's switch for critical failures

### Agent #4: Data Management Agent

**Purpose**: Handles all data persistence, analytics, and backup operations.

**Responsibilities**:
- Order history persistence
- Trade analytics and reporting
- Database management
- Automatic backups (local + cloud)
- Data export (CSV, Excel, PDF)
- Performance metrics calculation
- Data retention and cleanup
- Cache management

**Key Features**:
- Async database operations
- Automatic backup to iCloud/Dropbox
- Configurable retention policies
- Real-time analytics
- Data encryption for sensitive information

## Core Services

### Scheduler Service

**Purpose**: Manages scheduled basket executions with millisecond accuracy.

**Features**:
- APScheduler integration
- Cron-like scheduling
- One-time and recurring schedules
- Pre-execution alerts
- Execution history tracking
- Timezone-aware scheduling (Asia/Kolkata)

### Kite API Client

**Purpose**: Handles all communication with Zerodha Kite API.

**Features**:
- Connection pooling
- Automatic retry with exponential backoff
- Rate limiting (10 req/s compliance)
- Token refresh mechanism
- Circuit breaker pattern
- Async HTTP client (aiohttp)

### Agent Orchestrator

**Purpose**: Central coordinator for all agents and workflows.

**Features**:
- Manages agent lifecycle
- Coordinates basket execution workflow
- Health monitoring
- Agent restart capability
- Status aggregation

## Data Flow

### Basket Execution Flow

```
1. Scheduler → Triggers basket execution at scheduled time
              ↓
2. Monitoring Agent → Sends pre-execution alert
              ↓
3. Risk Agent → Validates each order
              ↓
4. Trading Agent → Places approved orders
              ↓
5. Data Agent → Persists execution results
              ↓
6. Monitoring Agent → Sends completion notification
```

### Pre-Trade Validation Flow

```
Order Specification
      ↓
Risk Management Agent
      ├─→ Market Hours Check
      ├─→ Order Value Check
      ├─→ Position Size Check
      ├─→ Daily Loss Limit Check
      ├─→ Margin Requirement Check
      ├─→ Concentration Risk Check
      └─→ Symbol-Specific Checks
      ↓
Validation Result (Approved/Rejected)
```

## Technology Stack

### Backend Framework
- **Python 3.11+**: Modern async/await support
- **FastAPI**: High-performance REST API
- **Uvicorn**: ASGI server
- **SQLAlchemy**: ORM for database operations
- **Alembic**: Database migrations

### Async Operations
- **asyncio**: Concurrent operations
- **aiohttp**: Async HTTP client
- **aiocache**: Async caching

### Scheduling
- **APScheduler**: Advanced scheduling
- **Cron**: Time-based job scheduling

### Data & Caching
- **Redis**: Caching and queuing
- **SQLite/PostgreSQL**: Persistent storage
- **Pandas**: Data analysis

### Notifications
- **python-telegram-bot**: Telegram integration
- **discord.py**: Discord integration
- **slack-sdk**: Slack integration
- **yagmail**: Email notifications

### Monitoring
- **psutil**: System metrics
- **prometheus-client**: Metrics export
- **loguru**: Advanced logging

### UI
- **Rumps**: macOS menu bar (macOS only)
- **Typer**: CLI framework
- **Rich**: Terminal UI

### Code Quality
- **Black**: Code formatting
- **Ruff**: Fast linting
- **MyPy**: Type checking
- **Pytest**: Testing framework

## Database Schema

### Orders Table
```sql
- id (PK)
- order_id (unique)
- basket_id
- tradingsymbol
- transaction_type
- order_type
- quantity
- price
- status
- timestamps (created, placed, executed)
- metadata (JSON)
```

### Baskets Table
```sql
- id (PK)
- basket_id (unique)
- basket_name
- schedule_type
- execution_time
- enabled
- orders (JSON)
- execution_count
- timestamps
```

### Executions Table
```sql
- id (PK)
- execution_id (unique)
- basket_id
- total_orders
- successful_orders
- failed_orders
- total_value
- status
- timestamps
```

## API Endpoints

### Health & Status
- `GET /` - Root endpoint
- `GET /health` - Health check
- `GET /status` - System status

### Basket Management
- `POST /baskets` - Create basket
- `GET /baskets` - List baskets
- `GET /baskets/{id}` - Get basket
- `DELETE /baskets/{id}` - Delete basket
- `POST /baskets/{id}/enable` - Enable basket
- `POST /baskets/{id}/disable` - Disable basket

### Execution
- `POST /execute` - Execute basket immediately

### Agents
- `GET /agents` - Get agent status
- `POST /agents/{name}/restart` - Restart agent

### WebSocket
- `WS /ws` - Real-time updates

## Configuration Management

Configuration is managed through:
1. **Environment Variables** - Via `.env` file
2. **Pydantic Settings** - Type-safe configuration
3. **JSON Files** - Basket configurations
4. **CLI Arguments** - Runtime overrides

## Security

### Credential Management
- Environment-based configuration
- macOS Keychain integration (planned)
- No credentials in code or Git

### API Security
- Secret key for API authentication
- IP whitelisting (Zerodha API)
- Rate limiting
- Input validation with Pydantic

### Data Security
- Encrypted backups
- Audit logging
- Secure credential storage

## Performance Optimization

### Async Operations
- All I/O operations are async
- Connection pooling (10 connections)
- Non-blocking API calls

### Caching
- Redis for frequently accessed data
- 5-minute TTL by default
- Cache invalidation on updates

### Rate Limiting
- Token bucket algorithm
- 10 requests per second limit
- Queue-based order management

## Error Handling

### Retry Logic
- Exponential backoff (2s, 4s, 8s)
- Maximum 3 retry attempts
- Graceful degradation

### Circuit Breaker
- Automatic trading halt on excessive loss
- Configurable thresholds
- Manual override capability

### Logging
- Structured logging with loguru
- Log rotation (500MB)
- 30-day retention
- Separate error log

## Deployment

### Local Development
```bash
poetry install
claudekite start --dry-run
```

### Docker
```bash
docker-compose up -d
```

### Production
```bash
# With systemd service
systemctl start claudekite

# Or with PM2
pm2 start claudekite
```

## Monitoring & Observability

### Metrics
- Prometheus metrics at `:9090/metrics`
- System resource metrics
- Agent statistics
- Order execution metrics

### Logging
- Centralized logging with loguru
- JSON-formatted logs
- Log aggregation ready

### Alerting
- Multi-channel notifications
- Configurable alert levels
- Alert history tracking

## Scalability

The system is designed to scale:
- **Horizontal**: Multiple instances with shared Redis/PostgreSQL
- **Vertical**: Async operations for better resource utilization
- **Data**: Partitioned database for large datasets

## Future Enhancements

1. **Machine Learning Integration**
   - AI-powered trade suggestions
   - Pattern recognition
   - Risk prediction

2. **Advanced Analytics**
   - Backtesting engine
   - Performance attribution
   - Strategy optimization

3. **Multi-Account Support**
   - Family/client accounts
   - Portfolio aggregation
   - Consolidated reporting

4. **Mobile App**
   - iOS/Android companion app
   - Push notifications
   - Remote control

5. **Advanced Order Types**
   - TWAP (Time-Weighted Average Price)
   - VWAP (Volume-Weighted Average Price)
   - POV (Percentage of Volume)
   - Iceberg orders

## Conclusion

ClaudeKite's multi-agent architecture provides a robust, scalable, and maintainable foundation for automated trading. Each agent has clear responsibilities, and the orchestrator ensures smooth coordination between them.

The system is built with production-grade quality, focusing on:
- **Reliability**: 99.9% uptime target
- **Performance**: Sub-100ms response times
- **Security**: Multiple layers of protection
- **Observability**: Comprehensive monitoring and logging
- **Maintainability**: Clean architecture and documentation
