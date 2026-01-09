"""Shared HTTP client for making async requests with connection pooling."""

import logging
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

# Global shared client instance
_client: Optional[httpx.AsyncClient] = None

# Default timeout configuration
DEFAULT_TIMEOUT = httpx.Timeout(
    connect=5.0,    # Connection timeout
    read=15.0,      # Read timeout
    write=10.0,     # Write timeout
    pool=5.0,       # Pool timeout
)

# Connection pool limits
DEFAULT_LIMITS = httpx.Limits(
    max_keepalive_connections=20,
    max_connections=100,
    keepalive_expiry=30.0,
)


async def get_http_client() -> httpx.AsyncClient:
    """
    Get the shared HTTP client instance.
    
    Creates a new client if one doesn't exist. The client is configured
    with connection pooling for efficient reuse across requests.
    
    Returns:
        The shared AsyncClient instance
    """
    global _client
    
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            timeout=DEFAULT_TIMEOUT,
            limits=DEFAULT_LIMITS,
            follow_redirects=True,
        )
        logger.info("Created new shared HTTP client")
    
    return _client


async def close_http_client() -> None:
    """
    Close the shared HTTP client.
    
    Should be called during application shutdown to properly
    release connections.
    """
    global _client
    
    if _client is not None and not _client.is_closed:
        await _client.aclose()
        logger.info("Closed shared HTTP client")
    
    _client = None
