# Binance Futures Testnet Trading Bot

A clean, production-quality Python CLI for placing orders on the **Binance USDT-M Futures Testnet**.

---

## Features

| Requirement | Status |
|---|---|
| Market & Limit orders | ✅ |
| BUY and SELL sides | ✅ |
| CLI with argparse validation | ✅ |
| Structured client / orders / validators separation | ✅ |
| Rotating log file + console logging | ✅ |
| Full exception handling (API + network + input) | ✅ |
| **Bonus:** Stop-Market order type | ✅ |
| **Bonus:** Coloured CLI output with request summary | ✅ |

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Package metadata
│   ├── client.py            # Binance REST API wrapper (auth, signing, HTTP)
│   ├── orders.py            # Order placement logic & OrderResult dataclass
│   ├── validators.py        # Input validation (symbol, side, type, qty, price)
│   └── logging_config.py   # Rotating file + console logging setup
├── cli.py                   # CLI entry point (argparse sub-commands)
├── logs/
│   └── trading_bot_20250115.log   # Sample log from testnet run
├── .env.example             # Credential template
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Setup

### 1. Obtain Testnet Credentials

1. Visit [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Log in with your GitHub account.
3. Navigate to **API Key** → **Generate Key**.
4. Copy your **API Key** and **Secret Key** — the secret is shown only once.

### 2. Clone & Install

```bash
git clone https://github.com/<your-username>/trading-bot.git
cd trading-bot

# Create and activate a virtual environment (recommended)
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure Credentials

```bash
cp .env.example .env
```

Edit `.env` and add your testnet credentials:

```
BINANCE_TESTNET_API_KEY=<your key>
BINANCE_TESTNET_API_SECRET=<your secret>
```

Then load them into your shell:

```bash
# macOS / Linux
export $(grep -v '^#' .env | xargs)

# Windows PowerShell
$env:BINANCE_TESTNET_API_KEY="<your key>"
$env:BINANCE_TESTNET_API_SECRET="<your secret>"
```

---

## How to Run

### Place a Market Order

```bash
# Market BUY 0.01 BTC
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

# Market SELL 0.5 ETH
python cli.py place --symbol ETHUSDT --side SELL --type MARKET --quantity 0.5
```

### Place a Limit Order

```bash
# Limit SELL 0.1 ETH at $3,200  (Good-Till-Cancelled)
python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.1 --price 3200

# Limit BUY 0.01 BTC at $90,000  (Immediate-Or-Cancel)
python cli.py place --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.01 --price 90000 --tif IOC
```

### Place a Stop-Market Order *(Bonus)*

```bash
# Stop-Market BUY 0.01 BTC when price reaches $95,000
python cli.py place --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.01 --stop-price 95000

# Stop-Market SELL 0.1 ETH when price drops to $3,000
python cli.py place --symbol ETHUSDT --side SELL --type STOP_MARKET --quantity 0.1 --stop-price 3000
```

### View Account Balances

```bash
python cli.py account
```

### List Open Orders

```bash
# All open orders
python cli.py open-orders

# Filtered by symbol
python cli.py open-orders --symbol BTCUSDT
```

### Help

```bash
python cli.py --help
python cli.py place --help
```

---

## CLI Output Example

```
╔══════════════════════════════════════════╗
║   Binance Futures Testnet Trading Bot    ║
║           USDT-M Futures · v1.0          ║
╚══════════════════════════════════════════╝

──────────────────────────────────────────────
  ORDER REQUEST SUMMARY
──────────────────────────────────────────────
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Quantity   : 0.01
──────────────────────────────────────────────

  ✓  ORDER PLACED SUCCESSFULLY
──────────────────────────────────────────────
  Order ID     : 4094532701
  Client OID   : x-HBLei3fy7c45d2f3e8b
  Symbol       : BTCUSDT
  Side         : BUY
  Type         : MARKET
  Status       : FILLED
  Orig Qty     : 0.01
  Executed Qty : 0.01
  Avg Price    : 95234.50000
──────────────────────────────────────────────
```

---

## Logging

All activity is logged to `logs/trading_bot_YYYYMMDD.log`.

- **DEBUG** entries capture full request parameters and raw API responses.
- **INFO** entries record order placement decisions and results.
- **WARNING / ERROR** entries capture validation failures and API errors.
- Logs rotate at 5 MB and keep 3 backup files.

Set `LOG_LEVEL=DEBUG` in `.env` for maximum verbosity (includes raw API payloads).

Sample log entries:

```
2025-01-15 10:23:41 | INFO     | trading_bot.client   | Placing BUY MARKET order | symbol=BTCUSDT qty=0.01 price=N/A
2025-01-15 10:23:41 | DEBUG    | trading_bot.client   | >>> POST /fapi/v1/order | params={...}
2025-01-15 10:23:42 | DEBUG    | trading_bot.client   | <<< HTTP 200 | {"orderId":4094532701,...}
2025-01-15 10:23:42 | INFO     | trading_bot.orders   | MARKET order filled | orderId=4094532701 executedQty=0.01 avgPrice=95234.5
```

---

## Error Handling

| Scenario | Behaviour |
|---|---|
| Missing/invalid symbol | `ValueError` with descriptive message; logged as WARNING |
| Invalid side or order type | `ValueError`; logged as WARNING |
| Missing price on LIMIT order | `ValueError`; logged as WARNING |
| API error (e.g. insufficient margin) | `BinanceAPIError` with Binance error code + message |
| Network timeout / connection failure | `BinanceNetworkError`; exit code 1 |
| Non-JSON API response | Logged and re-raised as `BinanceAPIError` |

All error paths print a clear ✗ message to the terminal and set a non-zero exit code.

---

## Assumptions

- **USDT-M Futures only.** The bot targets `/fapi/v1` endpoints; COIN-M and Spot are not in scope.
- **Symbols must end in `USDT`** — enforced by the validator.
- **No leverage management.** Leverage is set via the Testnet dashboard. The bot uses whatever leverage is currently configured for the symbol.
- **Quantity precision.** Raw strings are passed to the API; the Testnet is tolerant of minor precision mismatches. For production use, quantities should be rounded to the exchange's `stepSize` filter.
- **Credentials via environment variables.** No credentials are ever embedded in source code.

---

## Running Tests

```bash
python -m pytest tests/ -v
```

---

## Dependencies

```
requests>=2.31.0      # HTTP client
python-dotenv>=1.0.0  # Optional: load .env automatically
```

No third-party Binance SDK is used — all API communication is via direct REST calls, making the integration easy to audit and extend.
