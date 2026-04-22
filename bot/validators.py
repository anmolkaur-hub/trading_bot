"""
Input validation for trading bot order parameters.
All validators raise ValueError with descriptive messages on failure.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

from bot.logging_config import get_logger

logger = get_logger("validators")

# Supported order types and sides
VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}

# Sensible floor to guard against dust orders
MIN_QUANTITY = Decimal("0.001")


def validate_symbol(symbol: str) -> str:
    """
    Validate and normalise a trading symbol.

    Rules:
        - Must be a non-empty string.
        - Converted to uppercase.
        - Must end with 'USDT' (USDT-M futures).

    Returns:
        Normalised symbol string.

    Raises:
        ValueError: If the symbol is invalid.
    """
    if not symbol or not isinstance(symbol, str):
        raise ValueError("Symbol must be a non-empty string.")

    symbol = symbol.strip().upper()

    if not symbol.endswith("USDT"):
        raise ValueError(
            f"Symbol '{symbol}' does not appear to be a USDT-M futures pair. "
            "Expected format: <BASE>USDT (e.g. BTCUSDT)."
        )

    logger.debug("Symbol validated: %s", symbol)
    return symbol


def validate_side(side: str) -> str:
    """
    Validate order side.

    Returns:
        Uppercased side string ('BUY' or 'SELL').

    Raises:
        ValueError: If the side is not 'BUY' or 'SELL'.
    """
    if not side or not isinstance(side, str):
        raise ValueError("Side must be a non-empty string.")

    side = side.strip().upper()

    if side not in VALID_SIDES:
        raise ValueError(
            f"Invalid side '{side}'. Must be one of: {', '.join(sorted(VALID_SIDES))}."
        )

    logger.debug("Side validated: %s", side)
    return side


def validate_order_type(order_type: str) -> str:
    """
    Validate order type.

    Returns:
        Uppercased order type string.

    Raises:
        ValueError: If the order type is not supported.
    """
    if not order_type or not isinstance(order_type, str):
        raise ValueError("Order type must be a non-empty string.")

    order_type = order_type.strip().upper()

    if order_type not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Invalid order type '{order_type}'. "
            f"Must be one of: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )

    logger.debug("Order type validated: %s", order_type)
    return order_type


def validate_quantity(quantity: str | float | Decimal) -> Decimal:
    """
    Validate and parse order quantity.

    Args:
        quantity: Raw quantity value (string, float, or Decimal).

    Returns:
        Validated Decimal quantity.

    Raises:
        ValueError: If quantity is not a valid positive number above MIN_QUANTITY.
    """
    try:
        qty = Decimal(str(quantity))
    except InvalidOperation:
        raise ValueError(f"Quantity '{quantity}' is not a valid number.")

    if qty <= 0:
        raise ValueError(f"Quantity must be positive, got {qty}.")

    if qty < MIN_QUANTITY:
        raise ValueError(
            f"Quantity {qty} is below the minimum allowed ({MIN_QUANTITY})."
        )

    logger.debug("Quantity validated: %s", qty)
    return qty


def validate_price(price: Optional[str | float | Decimal], order_type: str) -> Optional[Decimal]:
    """
    Validate and parse limit price.

    Args:
        price: Raw price value (may be None for MARKET orders).
        order_type: The order type (used to enforce price requirement for LIMIT).

    Returns:
        Validated Decimal price, or None for MARKET orders.

    Raises:
        ValueError: If price is required but missing / invalid.
    """
    order_type = order_type.strip().upper()

    if order_type == "MARKET":
        if price is not None:
            logger.warning(
                "Price provided for MARKET order — it will be ignored."
            )
        return None

    # LIMIT and STOP_MARKET require a price
    if price is None:
        raise ValueError(
            f"Price is required for {order_type} orders but was not provided."
        )

    try:
        p = Decimal(str(price))
    except InvalidOperation:
        raise ValueError(f"Price '{price}' is not a valid number.")

    if p <= 0:
        raise ValueError(f"Price must be positive, got {p}.")

    logger.debug("Price validated: %s", p)
    return p


def validate_all(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | float | Decimal,
    price: Optional[str | float | Decimal] = None,
) -> dict:
    """
    Run all validators and return a clean parameter dict.

    Returns:
        dict with keys: symbol, side, order_type, quantity, price.

    Raises:
        ValueError: On the first validation failure encountered.
    """
    return {
        "symbol": validate_symbol(symbol),
        "side": validate_side(side),
        "order_type": validate_order_type(order_type),
        "quantity": validate_quantity(quantity),
        "price": validate_price(price, order_type),
    }
