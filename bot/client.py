"""
Binance Futures Testnet REST API client.

Handles authentication (HMAC-SHA256 signatures), request execution,
rate-limit awareness, and structured error propagation.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests

from bot.logging_config import get_logger

logger = get_logger("client")

TESTNET_BASE_URL = "https://testnet.binancefuture.com"

# Timeout for all HTTP requests (seconds)
REQUEST_TIMEOUT = 10


class BinanceAPIError(Exception):
    """Raised when the Binance API returns an error response."""

    def __init__(self, code: int, message: str):
        self.code = code
        self.message = message
        super().__init__(f"Binance API error {code}: {message}")


class BinanceNetworkError(Exception):
    """Raised when a network-level failure occurs."""


class BinanceFuturesClient:
    """
    Thin wrapper around the Binance USDT-M Futures REST API.

    Responsibilities:
        - Inject API key header on every request.
        - Sign requests that require authentication.
        - Log all outgoing parameters and incoming responses.
        - Raise typed exceptions for API and network failures.
    """

    def __init__(self, api_key: str, api_secret: str, base_url: str = TESTNET_BASE_URL):
        if not api_key or not api_secret:
            raise ValueError("api_key and api_secret must not be empty.")

        self.api_key = api_key
        self._api_secret = api_secret.encode("utf-8")
        self.base_url = base_url.rstrip("/")
        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self.api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        logger.info("BinanceFuturesClient initialised (base_url=%s)", self.base_url)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _timestamp(self) -> int:
        """Timestamp synced to Binance server time to avoid clock drift errors."""
        try:
            data = self._request("GET", "/fapi/v1/time", signed=False)
            return data["serverTime"]
        except Exception:
            return int(time.time() * 1000)

    def _sign(self, params: Dict[str, Any]) -> str:
        """Generate HMAC-SHA256 signature over the query string."""
        query_string = urlencode(params)
        signature = hmac.new(
            self._api_secret,
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return signature

    def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = False,
    ) -> Dict[str, Any]:
        """
        Execute an HTTP request against the Binance API.

        Args:
            method:   HTTP verb ('GET', 'POST', 'DELETE').
            endpoint: API path, e.g. '/fapi/v1/order'.
            params:   Query/body parameters.
            signed:   Whether to add timestamp + signature.

        Returns:
            Parsed JSON response dict.

        Raises:
            BinanceAPIError:    API returned a JSON error payload.
            BinanceNetworkError: Network-level failure.
        """
        params = params or {}

        if signed:
            params["timestamp"] = self._timestamp()
            params["signature"] = self._sign(params)

        url = f"{self.base_url}{endpoint}"

        logger.debug(
            ">>> %s %s | params=%s",
            method.upper(),
            endpoint,
            {k: v for k, v in params.items() if k != "signature"},
        )

        try:
            if method.upper() in ("GET", "DELETE"):
                response = self._session.request(
                    method, url, params=params, timeout=REQUEST_TIMEOUT
                )
            else:  # POST / PUT
                response = self._session.request(
                    method, url, data=params, timeout=REQUEST_TIMEOUT
                )
        except requests.exceptions.ConnectionError as exc:
            logger.error("Network connection error: %s", exc)
            raise BinanceNetworkError(f"Connection error: {exc}") from exc
        except requests.exceptions.Timeout as exc:
            logger.error("Request timed out after %ds: %s", REQUEST_TIMEOUT, exc)
            raise BinanceNetworkError(f"Request timed out: {exc}") from exc
        except requests.exceptions.RequestException as exc:
            logger.error("Unexpected request error: %s", exc)
            raise BinanceNetworkError(f"Request failed: {exc}") from exc

        logger.debug(
            "<<< HTTP %s | %s",
            response.status_code,
            response.text[:500],
        )

        try:
            data = response.json()
        except ValueError:
            logger.error(
                "Non-JSON response (HTTP %s): %s",
                response.status_code,
                response.text[:300],
            )
            raise BinanceAPIError(-1, f"Non-JSON response: {response.text[:300]}")

        if isinstance(data, dict) and "code" in data and data["code"] != 200:
            error_code = data.get("code", -1)
            error_msg = data.get("msg", "Unknown error")
            logger.error("API error %s: %s", error_code, error_msg)
            raise BinanceAPIError(error_code, error_msg)

        return data

    # ------------------------------------------------------------------
    # Public API methods
    # ------------------------------------------------------------------

    def get_server_time(self) -> int:
        """Return Binance server time in milliseconds."""
        data = self._request("GET", "/fapi/v1/time")
        return data["serverTime"]

    def get_exchange_info(self) -> Dict[str, Any]:
        """Fetch exchange trading rules and symbol info."""
        return self._request("GET", "/fapi/v1/exchangeInfo")

    def get_account(self) -> Dict[str, Any]:
        """Fetch account information (requires authentication)."""
        logger.info("Fetching account info")
        return self._request("GET", "/fapi/v2/account", signed=True)

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: str,
        price: Optional[str] = None,
        stop_price: Optional[str] = None,
        time_in_force: str = "GTC",
        reduce_only: bool = False,
        new_client_order_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Place a new futures order.

        Args:
            symbol:               Trading pair, e.g. 'BTCUSDT'.
            side:                 'BUY' or 'SELL'.
            order_type:           'MARKET', 'LIMIT', or 'STOP_MARKET'.
            quantity:             Order quantity as string.
            price:                Limit price (required for LIMIT / STOP orders).
            stop_price:           Stop trigger price (STOP_MARKET).
            time_in_force:        'GTC', 'IOC', 'FOK' (default 'GTC').
            reduce_only:          Whether the order may only reduce a position.
            new_client_order_id:  Custom order ID (optional).

        Returns:
            Raw API response dict.
        """
        params: Dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
        }

        if order_type == "LIMIT":
            params["price"] = price
            params["timeInForce"] = time_in_force

        if order_type == "STOP_MARKET":
            params["stopPrice"] = stop_price

        if reduce_only:
            params["reduceOnly"] = "true"

        if new_client_order_id:
            params["newClientOrderId"] = new_client_order_id

        logger.info(
            "Placing %s %s order | symbol=%s qty=%s price=%s",
            side,
            order_type,
            symbol,
            quantity,
            price or "N/A",
        )

        result = self._request("POST", "/fapi/v1/order", params=params, signed=True)
        logger.info(
            "Order accepted | orderId=%s status=%s",
            result.get("orderId"),
            result.get("status"),
        )
        return result

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Cancel an open order by orderId."""
        params = {"symbol": symbol, "orderId": order_id}
        logger.info("Cancelling order %s on %s", order_id, symbol)
        return self._request("DELETE", "/fapi/v1/order", params=params, signed=True)

    def get_open_orders(self, symbol: Optional[str] = None) -> list:
        """Fetch all open orders, optionally filtered by symbol."""
        params = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/fapi/v1/openOrders", params=params, signed=True)
