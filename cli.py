#!/usr/bin/env python3
"""
CLI entry point for the Binance Futures Testnet Trading Bot.

Usage examples:
  # Market BUY
  python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

  # Limit SELL
  python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.1 --price 3200

  # Stop-Market BUY (bonus)
  python cli.py place --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.01 --stop-price 95000

  # Account info
  python cli.py account

  # Open orders
  python cli.py open-orders --symbol BTCUSDT
"""
from __future__ import annotations

import os
import sys
import argparse
from typing import Optional

from dotenv import load_dotenv
load_dotenv()

from bot.client import BinanceFuturesClient, BinanceAPIError, BinanceNetworkError
from bot.logging_config import setup_logging, get_logger
from bot.orders import OrderManager

# Initialise logging before anything else
setup_logging(log_dir="logs", log_level=os.getenv("LOG_LEVEL", "DEBUG"))
logger = get_logger("cli")

# ──────────────────────────────────────────────
# ANSI colour helpers (degrade gracefully on Windows)
# ──────────────────────────────────────────────
GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
CYAN   = "\033[96m"
BOLD   = "\033[1m"
RESET  = "\033[0m"


def _color(text: str, code: str) -> str:
    """Wrap text in an ANSI escape code if stdout is a terminal."""
    if sys.stdout.isatty():
        return f"{code}{text}{RESET}"
    return text


def _banner():
    """Print a compact application banner."""
    print(_color("╔══════════════════════════════════════════╗", CYAN))
    print(_color("║   Binance Futures Testnet Trading Bot    ║", CYAN))
    print(_color("║           USDT-M Futures · v1.0          ║", CYAN))
    print(_color("╚══════════════════════════════════════════╝", CYAN))
    print()


def _divider():
    print(_color("─" * 46, CYAN))


def _print_order_summary(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: Optional[str],
    stop_price: Optional[str],
):
    """Print the order request summary before submission."""
    _divider()
    print(_color(f"  ORDER REQUEST SUMMARY", BOLD))
    _divider()
    print(f"  Symbol     : {_color(symbol, YELLOW)}")
    print(f"  Side       : {_color(side, GREEN if side == 'BUY' else RED)}")
    print(f"  Type       : {order_type}")
    print(f"  Quantity   : {quantity}")
    if price:
        print(f"  Price      : {price}")
    if stop_price:
        print(f"  Stop Price : {stop_price}")
    _divider()
    print()


def _print_order_result(result):
    """Print the order response and success/failure message."""
    if result.success:
        print(_color("  ✓  ORDER PLACED SUCCESSFULLY", GREEN + BOLD))
    else:
        print(_color("  ✗  ORDER FAILED", RED + BOLD))

    _divider()
    for line in result.summary_lines():
        print(line)
    _divider()


# ──────────────────────────────────────────────
# Credential loading
# ──────────────────────────────────────────────

def _load_credentials() -> tuple[str, str]:
    """
    Load API key and secret from environment variables.

    Looks for:
        BINANCE_TESTNET_API_KEY
        BINANCE_TESTNET_API_SECRET

    Raises:
        SystemExit if credentials are missing.
    """
    api_key    = os.getenv("BINANCE_TESTNET_API_KEY", "").strip()
    api_secret = os.getenv("BINANCE_TESTNET_API_SECRET", "").strip()

    if not api_key or not api_secret:
        print(
            _color(
                "\n  ERROR: Missing credentials.\n"
                "  Set BINANCE_TESTNET_API_KEY and BINANCE_TESTNET_API_SECRET "
                "as environment variables.\n",
                RED,
            )
        )
        logger.error("API credentials not found in environment variables.")
        sys.exit(1)

    return api_key, api_secret


# ──────────────────────────────────────────────
# Sub-command handlers
# ──────────────────────────────────────────────

def cmd_place(args: argparse.Namespace):
    """Handle the 'place' sub-command."""
    api_key, api_secret = _load_credentials()

    _print_order_summary(
        symbol=args.symbol,
        side=args.side.upper(),
        order_type=args.type.upper(),
        quantity=args.quantity,
        price=args.price,
        stop_price=args.stop_price,
    )

    logger.info(
        "CLI: place order | symbol=%s side=%s type=%s qty=%s price=%s stop=%s",
        args.symbol,
        args.side,
        args.type,
        args.quantity,
        args.price,
        args.stop_price,
    )

    client  = BinanceFuturesClient(api_key=api_key, api_secret=api_secret)
    manager = OrderManager(client)

    result = manager.place_order(
        symbol=args.symbol,
        side=args.side,
        order_type=args.type,
        quantity=args.quantity,
        price=args.price,
        stop_price=args.stop_price,
        time_in_force=args.time_in_force or "GTC",
    )

    _print_order_result(result)
    logger.info("CLI: order result | success=%s orderId=%s", result.success, result.order_id)
    sys.exit(0 if result.success else 1)


def cmd_account(args: argparse.Namespace):
    """Handle the 'account' sub-command."""
    api_key, api_secret = _load_credentials()
    client = BinanceFuturesClient(api_key=api_key, api_secret=api_secret)

    print(_color("  Fetching account information…", CYAN))
    try:
        data = client.get_account()
    except (BinanceAPIError, BinanceNetworkError) as exc:
        print(_color(f"  ✗  {exc}", RED))
        logger.error("account command failed: %s", exc)
        sys.exit(1)

    total_wallet  = data.get("totalWalletBalance",  "N/A")
    avail_balance = data.get("availableBalance",    "N/A")
    unrealized_pnl = data.get("totalUnrealizedProfit", "N/A")

    _divider()
    print(_color("  ACCOUNT SUMMARY", BOLD))
    _divider()
    print(f"  Total Wallet Balance : {total_wallet} USDT")
    print(f"  Available Balance    : {avail_balance} USDT")
    print(f"  Unrealized PnL       : {unrealized_pnl} USDT")
    print(f"  Can Trade            : {data.get('canTrade')}")
    _divider()


def cmd_open_orders(args: argparse.Namespace):
    """Handle the 'open-orders' sub-command."""
    api_key, api_secret = _load_credentials()
    client = BinanceFuturesClient(api_key=api_key, api_secret=api_secret)

    symbol = args.symbol.strip().upper() if args.symbol else None
    label  = f" for {symbol}" if symbol else ""
    print(_color(f"  Fetching open orders{label}…", CYAN))

    try:
        orders = client.get_open_orders(symbol=symbol)
    except (BinanceAPIError, BinanceNetworkError) as exc:
        print(_color(f"  ✗  {exc}", RED))
        sys.exit(1)

    if not orders:
        print(_color("  No open orders found.", YELLOW))
        return

    _divider()
    print(_color(f"  OPEN ORDERS ({len(orders)} found)", BOLD))
    _divider()
    for o in orders:
        print(
            f"  [{o.get('orderId')}] {o.get('symbol')} "
            f"{o.get('side')} {o.get('type')} "
            f"qty={o.get('origQty')} price={o.get('price')} "
            f"status={o.get('status')}"
        )
    _divider()


# ──────────────────────────────────────────────
# Argument parser
# ──────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet Trading Bot (USDT-M)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Market buy 0.01 BTC
  python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

  # Limit sell 0.1 ETH at $3200
  python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.1 --price 3200

  # Stop-market buy 0.01 BTC when price hits $95,000
  python cli.py place --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.01 --stop-price 95000

  # Show account balances
  python cli.py account

  # List open orders for BTCUSDT
  python cli.py open-orders --symbol BTCUSDT
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # ---- place ----
    place_p = subparsers.add_parser("place", help="Place a new futures order")
    place_p.add_argument(
        "--symbol", required=True,
        help="Trading pair, e.g. BTCUSDT",
    )
    place_p.add_argument(
        "--side", required=True, choices=["BUY", "SELL", "buy", "sell"],
        help="Order side: BUY or SELL",
    )
    place_p.add_argument(
        "--type", required=True,
        choices=["MARKET", "LIMIT", "STOP_MARKET", "market", "limit", "stop_market"],
        dest="type",
        help="Order type: MARKET | LIMIT | STOP_MARKET",
    )
    place_p.add_argument(
        "--quantity", required=True,
        help="Order quantity (e.g. 0.01)",
    )
    place_p.add_argument(
        "--price", default=None,
        help="Limit price — required for LIMIT orders",
    )
    place_p.add_argument(
        "--stop-price", default=None, dest="stop_price",
        help="Stop trigger price — required for STOP_MARKET orders",
    )
    place_p.add_argument(
        "--tif", default="GTC", dest="time_in_force",
        choices=["GTC", "IOC", "FOK"],
        help="Time-in-force for LIMIT orders (default: GTC)",
    )
    place_p.set_defaults(func=cmd_place)

    # ---- account ----
    acct_p = subparsers.add_parser("account", help="Show account balances")
    acct_p.set_defaults(func=cmd_account)

    # ---- open-orders ----
    oo_p = subparsers.add_parser("open-orders", help="List open orders")
    oo_p.add_argument("--symbol", default=None, help="Filter by symbol (optional)")
    oo_p.set_defaults(func=cmd_open_orders)

    return parser


# ──────────────────────────────────────────────
# Entry point
# ──────────────────────────────────────────────

def main():
    _banner()
    parser = build_parser()
    args   = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    args.func(args)


if __name__ == "__main__":
    main()
