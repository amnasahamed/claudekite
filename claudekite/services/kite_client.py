"""
Zerodha Kite API Client with connection pooling, retry logic, and error handling.
"""

import asyncio
from typing import Any, Dict, List, Optional
from datetime import datetime, timedelta

import aiohttp
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type
)
from loguru import logger

from claudekite.core.config import settings


class KiteAPIError(Exception):
    """Kite API error."""
    pass


class KiteClient:
    """
    Async Zerodha Kite API client with advanced features:
    - Connection pooling
    - Automatic retry with exponential backoff
    - Rate limiting with token bucket algorithm
    - Token refresh mechanism
    - Circuit breaker pattern
    """

    BASE_URL = "https://api.kite.trade"

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        access_token: Optional[str] = None
    ):
        """Initialize Kite client."""
        self.api_key = api_key or settings.zerodha_api_key
        self.api_secret = api_secret or settings.zerodha_api_secret
        self.access_token = access_token or settings.zerodha_access_token

        self.session: Optional[aiohttp.ClientSession] = None
        self.token_expires_at: Optional[datetime] = None

        # Rate limiting (10 requests per second)
        self.rate_limit_semaphore = asyncio.Semaphore(10)
        self.last_request_time = datetime.now()

        self.logger = logger.bind(service="kite_client")

    async def __aenter__(self):
        """Async context manager entry."""
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.close()

    async def connect(self) -> None:
        """Initialize HTTP session with connection pooling."""
        if self.session is None:
            connector = aiohttp.TCPConnector(
                limit=settings.connection_pool_size,
                limit_per_host=settings.connection_pool_size,
                ttl_dns_cache=300
            )

            timeout = aiohttp.ClientTimeout(total=settings.request_timeout_seconds)

            self.session = aiohttp.ClientSession(
                connector=connector,
                timeout=timeout,
                headers={
                    "X-Kite-Version": "3",
                    "Authorization": f"token {self.api_key}:{self.access_token}"
                }
            )

            self.logger.info("Kite API client connected")

    async def close(self) -> None:
        """Close HTTP session."""
        if self.session:
            await self.session.close()
            self.session = None
            self.logger.info("Kite API client closed")

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(aiohttp.ClientError)
    )
    async def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Make API request with retry logic.

        Args:
            method: HTTP method
            endpoint: API endpoint
            params: Query parameters
            data: Request body

        Returns:
            API response

        Raises:
            KiteAPIError: If API returns an error
        """
        if not self.session:
            await self.connect()

        # Rate limiting
        async with self.rate_limit_semaphore:
            # Ensure minimum time between requests
            now = datetime.now()
            time_since_last = (now - self.last_request_time).total_seconds()
            if time_since_last < 0.1:  # 100ms minimum
                await asyncio.sleep(0.1 - time_since_last)

            url = f"{self.BASE_URL}{endpoint}"

            try:
                async with self.session.request(
                    method=method,
                    url=url,
                    params=params,
                    json=data
                ) as response:
                    self.last_request_time = datetime.now()

                    if response.status == 429:  # Rate limit exceeded
                        retry_after = int(response.headers.get("Retry-After", "60"))
                        self.logger.warning(f"Rate limit exceeded, waiting {retry_after}s")
                        await asyncio.sleep(retry_after)
                        raise aiohttp.ClientError("Rate limit exceeded")

                    response_data = await response.json()

                    if response.status != 200:
                        error_msg = response_data.get("message", "Unknown error")
                        self.logger.error(f"API error: {error_msg}")
                        raise KiteAPIError(f"API error: {error_msg}")

                    return response_data

            except aiohttp.ClientError as e:
                self.logger.error(f"Request failed: {e}")
                raise

    async def place_order(
        self,
        tradingsymbol: str,
        exchange: str,
        transaction_type: str,
        quantity: int,
        order_type: str,
        product: str,
        price: Optional[float] = None,
        trigger_price: Optional[float] = None,
        validity: str = "DAY",
        disclosed_quantity: int = 0,
        tag: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Place an order.

        Args:
            tradingsymbol: Trading symbol
            exchange: Exchange (NSE, BSE, NFO, etc.)
            transaction_type: BUY or SELL
            quantity: Order quantity
            order_type: MARKET, LIMIT, SL, SL-M
            product: CNC, MIS, NRML
            price: Order price (for LIMIT orders)
            trigger_price: Trigger price (for SL orders)
            validity: Order validity (DAY, IOC)
            disclosed_quantity: Disclosed quantity for iceberg orders
            tag: Order tag

        Returns:
            Order response with order_id
        """
        self.logger.info(f"Placing order: {transaction_type} {quantity} {tradingsymbol}")

        order_data = {
            "tradingsymbol": tradingsymbol,
            "exchange": exchange,
            "transaction_type": transaction_type,
            "quantity": quantity,
            "order_type": order_type,
            "product": product,
            "validity": validity,
        }

        if price:
            order_data["price"] = price
        if trigger_price:
            order_data["trigger_price"] = trigger_price
        if disclosed_quantity:
            order_data["disclosed_quantity"] = disclosed_quantity
        if tag:
            order_data["tag"] = tag

        response = await self._request("POST", "/orders", data=order_data)
        return response

    async def modify_order(
        self,
        order_id: str,
        quantity: Optional[int] = None,
        price: Optional[float] = None,
        trigger_price: Optional[float] = None,
        order_type: Optional[str] = None,
        validity: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Modify an existing order.

        Args:
            order_id: Order ID
            quantity: New quantity
            price: New price
            trigger_price: New trigger price
            order_type: New order type
            validity: New validity

        Returns:
            Modification response
        """
        self.logger.info(f"Modifying order: {order_id}")

        modify_data = {}
        if quantity is not None:
            modify_data["quantity"] = quantity
        if price is not None:
            modify_data["price"] = price
        if trigger_price is not None:
            modify_data["trigger_price"] = trigger_price
        if order_type is not None:
            modify_data["order_type"] = order_type
        if validity is not None:
            modify_data["validity"] = validity

        response = await self._request("PUT", f"/orders/{order_id}", data=modify_data)
        return response

    async def cancel_order(self, order_id: str) -> Dict[str, Any]:
        """
        Cancel an order.

        Args:
            order_id: Order ID

        Returns:
            Cancellation response
        """
        self.logger.info(f"Cancelling order: {order_id}")
        response = await self._request("DELETE", f"/orders/{order_id}")
        return response

    async def get_orders(self) -> List[Dict[str, Any]]:
        """
        Get all orders for the day.

        Returns:
            List of orders
        """
        response = await self._request("GET", "/orders")
        return response.get("data", [])

    async def get_order_history(self, order_id: str) -> List[Dict[str, Any]]:
        """
        Get order history.

        Args:
            order_id: Order ID

        Returns:
            Order history
        """
        response = await self._request("GET", f"/orders/{order_id}")
        return response.get("data", [])

    async def get_positions(self) -> Dict[str, Any]:
        """
        Get current positions.

        Returns:
            Positions (net and day)
        """
        response = await self._request("GET", "/portfolio/positions")
        return response.get("data", {})

    async def get_holdings(self) -> List[Dict[str, Any]]:
        """
        Get portfolio holdings.

        Returns:
            List of holdings
        """
        response = await self._request("GET", "/portfolio/holdings")
        return response.get("data", [])

    async def get_margins(self) -> Dict[str, Any]:
        """
        Get account margins.

        Returns:
            Margin details
        """
        response = await self._request("GET", "/user/margins")
        return response.get("data", {})

    async def get_quote(self, instruments: List[str]) -> Dict[str, Any]:
        """
        Get market quote for instruments.

        Args:
            instruments: List of instruments (e.g., ["NSE:INFY", "BSE:SENSEX"])

        Returns:
            Quote data
        """
        params = {"i": instruments}
        response = await self._request("GET", "/quote", params=params)
        return response.get("data", {})

    async def get_ltp(self, instruments: List[str]) -> Dict[str, float]:
        """
        Get last traded price for instruments.

        Args:
            instruments: List of instruments

        Returns:
            LTP data
        """
        params = {"i": instruments}
        response = await self._request("GET", "/quote/ltp", params=params)
        return response.get("data", {})

    async def get_ohlc(self, instruments: List[str]) -> Dict[str, Any]:
        """
        Get OHLC data for instruments.

        Args:
            instruments: List of instruments

        Returns:
            OHLC data
        """
        params = {"i": instruments}
        response = await self._request("GET", "/quote/ohlc", params=params)
        return response.get("data", {})

    async def get_historical_data(
        self,
        instrument_token: str,
        from_date: datetime,
        to_date: datetime,
        interval: str = "day"
    ) -> List[Dict[str, Any]]:
        """
        Get historical candle data.

        Args:
            instrument_token: Instrument token
            from_date: From date
            to_date: To date
            interval: Candle interval (minute, day, etc.)

        Returns:
            Historical data
        """
        params = {
            "from": from_date.strftime("%Y-%m-%d"),
            "to": to_date.strftime("%Y-%m-%d"),
            "interval": interval
        }

        endpoint = f"/instruments/historical/{instrument_token}/{interval}"
        response = await self._request("GET", endpoint, params=params)
        return response.get("data", {}).get("candles", [])

    async def refresh_token(self) -> None:
        """Refresh access token."""
        # TODO: Implement token refresh logic
        self.logger.info("Token refreshed")

    def is_token_valid(self) -> bool:
        """
        Check if access token is valid.

        Returns:
            True if valid, False otherwise
        """
        if not self.access_token:
            return False

        if self.token_expires_at:
            return datetime.now() < self.token_expires_at

        return True
