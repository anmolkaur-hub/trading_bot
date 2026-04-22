"""
Order placement logic layer.

Sits between the CLI and the raw API client.  Responsible for:
  - Converting validated parameters into API calls.
  - Formatting and returning structured result objects.
  - Providing human-readable summaries for display.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, Optional

from bot.client import BinanceFuturesClient, BinanceAPIError, BinanceNetworkError
from bot.logging_config import get_logger
from bot.validators import validate_all

logger = get_logger("orders")


@dataclass
class OrderResult:
    """Structured representation of a placed order response."""

    success: bool
    order_id: Optional[int] = None
    client_order_id: Optional[str] = None
    symbol: Optional[str] = None
    side: Optional[str] = None
    order_type: Optional[str] = None
    orig_qty: Optional[str] = None
    executed_qty: Optional[str] = None
    avg_price: Optional[str] = None
    price: Optional[str] = None
    status: Optional[str] = None
    time_in_force: Optional[str] = None
    raw: Dict[str, Any] = field(default_factory=dict)
    error_message: Optional[str] = None

    @classmethod
    def from_api_response(cls, data: Dict[str, Any]) -> "OrderResult":
        """Build an OrderResult from the raw Binance API response dict."""
        return cls(
            success=True,
            order_id=data.get("orderId"),
            client_order_id=data.get("clientOrderId"),
            symbol=data.get("symbol"),
            side=data.get("side"),
            order_type=data.get("type"),
            orig_qty=data.get("origQty"),
            executed_qty=data.get("executedQty"),
            avg_price=data.get("avgPrice"),
            price=data.get("price"),
            status=data.get("status"),
            time_in_force=data.get("timeInForce"),
            raw=data,
        )

    @classmethod
    def from_error(cls, message: str) -> "OrderResult":
        """Build a failed OrderResult with an error message."""
        return cls(success=False, error_message=message)

    def summary_lines(self) -> list[str]:
        """Return a list of human-readable summary lines for CLI output."""
        if not self.success:
            return [f"  ✗  Error: {self.error_message}"]

        lines = [
            f"  Order ID     : {self.order_id}",
            f"  Client OID   : {self.client_order_id}",
            f"  Symbol       : {self.symbol}",
            f"  Side         : {self.side}",
            f"  Type         : {self.order_type}",
            f"  Status       : {self.status}",
            f"  Orig Qty     : {self.orig_qty}",
            f"  Executed Qty : {self.executed_qty}",
        ]

        if self.avg_price and self.avg_price != "0":
            lines.append(f"  Avg Price    : {self.avg_price}")

        if self.price and self.price != "0":
            lines.append(f"  Limit Price  : {self.price}")

        if self.time_in_force:
            lines.append(f"  Time In Force: {self.time_in_force}")

        return lines


class OrderManager:
    """
    High-level order management.

    Accepts validated parameters, delegates to the API client,
    and returns OrderResult objects.
    """

    def __init__(self, client: BinanceFuturesClient):
        self.client = client

    # ------------------------------------------------------------------
    # Core placement methods
    # ------------------------------------------------------------------

    def place_market_order(
        self, symbol: str, side: str, quantity: Decimal
    ) -> OrderResult:
        """Place a market order."""
        logger.info(
            "Placing MARKET order | %s %s qty=%s",
            side,
            symbol,
            quantity,
        )
        try:
            response = self.client.place_order(
                symbol=symbol,
                side=side,
                order_type="MARKET",
                quantity=str(quantity),
            )
            result = OrderResult.from_api_response(response)
            logger.info(
                "MARKET order filled | orderId=%s executedQty=%s avgPrice=%s",
                result.order_id,
                result.executed_qty,
                result.avg_price,
            )
            return result
        except BinanceAPIError as exc:
            logger.error("MARKET order failed (API): %s", exc)
            return OrderResult.from_error(str(exc))
        except BinanceNetworkError as exc:
            logger.error("MARKET order failed (network): %s", exc)
            return OrderResult.from_error(str(exc))

    def place_limit_order(
        self,
        symbol: str,
        side: str,
        quantity: Decimal,
        price: Decimal,
        time_in_force: str = "GTC",
    ) -> OrderResult:
        """Place a limit order."""
        logger.info(
            "Placing LIMIT order | %s %s qty=%s @ %s",
            side,
            symbol,
            quantity,
            price,
        )
        try:
            response = self.client.place_order(
                symbol=symbol,
                side=side,
                order_type="LIMIT",
                quantity=str(quantity),
                price=str(price),
                time_in_force=time_in_force,
            )
            result = OrderResult.from_api_response(response)
            logger.info(
                "LIMIT order accepted | orderId=%s status=%s",
                result.order_id,
                result.status,
            )
            return result
        except BinanceAPIError as exc:
            logger.error("LIMIT order failed (API): %s", exc)
            return OrderResult.from_error(str(exc))
        except BinanceNetworkError as exc:
            logger.error("LIMIT order failed (network): %s", exc)
            return OrderResult.from_error(str(exc))

    def place_stop_market_order(
        self,
        symbol: str,
        side: str,
        quantity: Decimal,
        stop_price: Decimal,
    ) -> OrderResult:
        """Place a stop-market order (bonus order type)."""
        logger.info(
            "Placing STOP_MARKET order | %s %s qty=%s stopPrice=%s",
            side,
            symbol,
            quantity,
            stop_price,
        )
        try:
            response = self.client.place_order(
                symbol=symbol,
                side=side,
                order_type="STOP_MARKET",
                quantity=str(quantity),
                stop_price=str(stop_price),
            )
            result = OrderResult.from_api_response(response)
            logger.info(
                "STOP_MARKET order accepted | orderId=%s status=%s",
                result.order_id,
                result.status,
            )
            return result
        except BinanceAPIError as exc:
            logger.error("STOP_MARKET order failed (API): %s", exc)
            return OrderResult.from_error(str(exc))
        except BinanceNetworkError as exc:
            logger.error("STOP_MARKET order failed (network): %s", exc)
            return OrderResult.from_error(str(exc))

    # ------------------------------------------------------------------
    # Unified entry point (used by CLI)
    # ------------------------------------------------------------------

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: str,
        price: Optional[str] = None,
        stop_price: Optional[str] = None,
        time_in_force: str = "GTC",
    ) -> OrderResult:
        """
        Validate inputs and dispatch to the appropriate order method.

        Args:
            symbol:       Trading pair (e.g. 'BTCUSDT').
            side:         'BUY' or 'SELL'.
            order_type:   'MARKET', 'LIMIT', or 'STOP_MARKET'.
            quantity:     Order size.
            price:        Limit price (LIMIT orders).
            stop_price:   Stop trigger price (STOP_MARKET).
            time_in_force: 'GTC' | 'IOC' | 'FOK'.

        Returns:
            OrderResult object.
        """
        # Use stop_price as price for STOP_MARKET during validation
        validation_price = price if order_type.upper() != "STOP_MARKET" else stop_price

        try:
            params = validate_all(
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
                price=validation_price,
            )
        except ValueError as exc:
            logger.warning("Validation failed: %s", exc)
            return OrderResult.from_error(f"Validation error: {exc}")

        ot = params["order_type"]

        if ot == "MARKET":
            return self.place_market_order(
                symbol=params["symbol"],
                side=params["side"],
                quantity=params["quantity"],
            )

        if ot == "LIMIT":
            return self.place_limit_order(
                symbol=params["symbol"],
                side=params["side"],
                quantity=params["quantity"],
                price=params["price"],
                time_in_force=time_in_force,
            )

        if ot == "STOP_MARKET":
            return self.place_stop_market_order(
                symbol=params["symbol"],
                side=params["side"],
                quantity=params["quantity"],
                stop_price=params["price"],  # validated into 'price' field
            )

        # Should never reach here due to validation
        return OrderResult.from_error(f"Unsupported order type: {ot}")
