"""
Unit tests for the validators module.
Run with: python -m pytest tests/ -v
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from decimal import Decimal

from bot.validators import (
    validate_symbol,
    validate_side,
    validate_order_type,
    validate_quantity,
    validate_price,
    validate_all,
)


# ─── validate_symbol ──────────────────────────────────────────────────────────

class TestValidateSymbol:
    def test_valid_symbol(self):
        assert validate_symbol("btcusdt") == "BTCUSDT"

    def test_valid_symbol_uppercase(self):
        assert validate_symbol("ETHUSDT") == "ETHUSDT"

    def test_strips_whitespace(self):
        assert validate_symbol("  BTCUSDT  ") == "BTCUSDT"

    def test_non_usdt_pair_raises(self):
        with pytest.raises(ValueError, match="USDT"):
            validate_symbol("BTCBUSD")

    def test_empty_string_raises(self):
        with pytest.raises(ValueError):
            validate_symbol("")

    def test_none_raises(self):
        with pytest.raises(ValueError):
            validate_symbol(None)


# ─── validate_side ───────────────────────────────────────────────────────────

class TestValidateSide:
    def test_buy_lowercase(self):
        assert validate_side("buy") == "BUY"

    def test_sell_uppercase(self):
        assert validate_side("SELL") == "SELL"

    def test_invalid_side_raises(self):
        with pytest.raises(ValueError, match="LONG"):
            validate_side("LONG")

    def test_empty_raises(self):
        with pytest.raises(ValueError):
            validate_side("")


# ─── validate_order_type ─────────────────────────────────────────────────────

class TestValidateOrderType:
    def test_market(self):
        assert validate_order_type("market") == "MARKET"

    def test_limit(self):
        assert validate_order_type("LIMIT") == "LIMIT"

    def test_stop_market(self):
        assert validate_order_type("STOP_MARKET") == "STOP_MARKET"

    def test_invalid_type_raises(self):
        with pytest.raises(ValueError, match="OCO"):
            validate_order_type("OCO")


# ─── validate_quantity ───────────────────────────────────────────────────────

class TestValidateQuantity:
    def test_valid_quantity(self):
        assert validate_quantity("0.01") == Decimal("0.01")

    def test_float_input(self):
        assert validate_quantity(1.5) == Decimal("1.5")

    def test_zero_raises(self):
        with pytest.raises(ValueError, match="positive"):
            validate_quantity("0")

    def test_negative_raises(self):
        with pytest.raises(ValueError, match="positive"):
            validate_quantity("-1")

    def test_below_minimum_raises(self):
        with pytest.raises(ValueError, match="minimum"):
            validate_quantity("0.0001")

    def test_non_numeric_raises(self):
        with pytest.raises(ValueError, match="valid number"):
            validate_quantity("abc")


# ─── validate_price ──────────────────────────────────────────────────────────

class TestValidatePrice:
    def test_market_no_price(self):
        assert validate_price(None, "MARKET") is None

    def test_market_with_price_returns_none(self):
        # Price is ignored for MARKET, no error raised
        assert validate_price("50000", "MARKET") is None

    def test_limit_requires_price(self):
        with pytest.raises(ValueError, match="required"):
            validate_price(None, "LIMIT")

    def test_limit_valid_price(self):
        assert validate_price("50000", "LIMIT") == Decimal("50000")

    def test_negative_price_raises(self):
        with pytest.raises(ValueError, match="positive"):
            validate_price("-100", "LIMIT")

    def test_non_numeric_price_raises(self):
        with pytest.raises(ValueError, match="valid number"):
            validate_price("abc", "LIMIT")


# ─── validate_all ────────────────────────────────────────────────────────────

class TestValidateAll:
    def test_valid_market_order(self):
        result = validate_all("BTCUSDT", "BUY", "MARKET", "0.01")
        assert result["symbol"] == "BTCUSDT"
        assert result["side"] == "BUY"
        assert result["order_type"] == "MARKET"
        assert result["quantity"] == Decimal("0.01")
        assert result["price"] is None

    def test_valid_limit_order(self):
        result = validate_all("ETHUSDT", "SELL", "LIMIT", "0.1", price="3200")
        assert result["price"] == Decimal("3200")

    def test_limit_missing_price_raises(self):
        with pytest.raises(ValueError, match="required"):
            validate_all("BTCUSDT", "BUY", "LIMIT", "0.01")
