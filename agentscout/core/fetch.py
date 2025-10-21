"""HTTP request utilities with robots.txt compliance."""

import logging
import random
import time
from typing import Any, Dict, Optional, Tuple, Union
from urllib.parse import urlparse

import httpx
import requests
from requests.exceptions import RequestException
from urllib.robotparser import RobotFileParser

logger = logging.getLogger(__name__)

# List of common user agents for rotation
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/96.0.4664.110 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/96.0.4664.110 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:94.0) Gecko/20100101 Firefox/94.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.1 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/96.0.4664.45 Safari/537.36",
]

# Cache for robots.txt parsers
ROBOTS_CACHE: Dict[str, Tuple[RobotFileParser, float]] = {}
ROBOTS_CACHE_TTL = 3600  # 1 hour


def get_random_user_agent() -> str:
    """
    Get a random user agent from the list.
    
    Returns:
        A random user agent string
    """
    return random.choice(USER_AGENTS)


def get_robots_parser(url: str) -> Optional[RobotFileParser]:
    """
    Get a RobotFileParser for the given URL's domain.
    
    Args:
        url: URL to check
        
    Returns:
        RobotFileParser instance or None if robots.txt couldn't be fetched
    """
    parsed_url = urlparse(url)
    base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"
    robots_url = f"{base_url}/robots.txt"
    
    # Check if we have a cached parser that's still valid
    current_time = time.time()
    if base_url in ROBOTS_CACHE:
        parser, timestamp = ROBOTS_CACHE[base_url]
        if current_time - timestamp < ROBOTS_CACHE_TTL:
            return parser
    
    # Create a new parser
    parser = RobotFileParser()
    parser.set_url(robots_url)
    
    try:
        # Fetch robots.txt
        response = requests.get(robots_url, timeout=10)
        if response.status_code == 200:
            parser.parse(response.text.splitlines())
            ROBOTS_CACHE[base_url] = (parser, current_time)
            return parser
        else:
            logger.warning(f"Failed to fetch robots.txt from {robots_url}: {response.status_code}")
            # If robots.txt doesn't exist, assume everything is allowed
            parser.allow_all = True
            ROBOTS_CACHE[base_url] = (parser, current_time)
            return parser
    except RequestException as e:
        logger.warning(f"Error fetching robots.txt from {robots_url}: {e}")
        # If we can't fetch robots.txt, assume everything is allowed
        parser.allow_all = True
        ROBOTS_CACHE[base_url] = (parser, current_time)
        return parser


def can_fetch(url: str, user_agent: str = "AgencyScout") -> bool:
    """
    Check if the URL can be fetched according to robots.txt.
    
    Args:
        url: URL to check
        user_agent: User agent to check against
        
    Returns:
        True if the URL can be fetched, False otherwise
    """
    parser = get_robots_parser(url)
    if parser:
        return parser.can_fetch(user_agent, url)
    return True  # If we can't check robots.txt, assume it's allowed


def fetch_with_requests(
    url: str,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    params: Optional[Dict[str, Any]] = None,
    data: Optional[Dict[str, Any]] = None,
    json_data: Optional[Dict[str, Any]] = None,
    timeout: int = 30,
    verify: bool = True,
    allow_redirects: bool = True,
    check_robots: bool = True,
) -> Tuple[Optional[str], Dict[str, Any]]:
    """
    Fetch a URL using requests with robots.txt compliance.
    
    Args:
        url: URL to fetch
        method: HTTP method
        headers: HTTP headers
        params: URL parameters
        data: Form data
        json_data: JSON data
        timeout: Request timeout in seconds
        verify: Verify SSL certificates
        allow_redirects: Follow redirects
        check_robots: Check robots.txt before fetching
        
    Returns:
        Tuple of (content, metadata)
    """
    if check_robots and not can_fetch(url):
        logger.warning(f"URL {url} is disallowed by robots.txt")
        return None, {"error": "Disallowed by robots.txt", "status_code": 403}
    
    if headers is None:
        headers = {}
    
    # Add a random user agent if not provided
    if "User-Agent" not in headers:
        headers["User-Agent"] = get_random_user_agent()
    
    try:
        response = requests.request(
            method=method,
            url=url,
            headers=headers,
            params=params,
            data=data,
            json=json_data,
            timeout=timeout,
            verify=verify,
            allow_redirects=allow_redirects,
        )
        
        metadata = {
            "status_code": response.status_code,
            "url": response.url,
            "headers": dict(response.headers),
            "elapsed": response.elapsed.total_seconds(),
        }
        
        if response.status_code >= 400:
            logger.warning(f"HTTP error {response.status_code} for URL {url}")
            return None, metadata
        
        return response.text, metadata
    
    except RequestException as e:
        logger.error(f"Error fetching URL {url}: {e}")
        return None, {"error": str(e)}


async def fetch_with_httpx(
    url: str,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    params: Optional[Dict[str, Any]] = None,
    data: Optional[Dict[str, Any]] = None,
    json_data: Optional[Dict[str, Any]] = None,
    timeout: int = 30,
    verify: bool = True,
    follow_redirects: bool = True,
    check_robots: bool = True,
) -> Tuple[Optional[str], Dict[str, Any]]:
    """
    Fetch a URL using httpx with robots.txt compliance.
    
    Args:
        url: URL to fetch
        method: HTTP method
        headers: HTTP headers
        params: URL parameters
        data: Form data
        json_data: JSON data
        timeout: Request timeout in seconds
        verify: Verify SSL certificates
        follow_redirects: Follow redirects
        check_robots: Check robots.txt before fetching
        
    Returns:
        Tuple of (content, metadata)
    """
    if check_robots and not can_fetch(url):
        logger.warning(f"URL {url} is disallowed by robots.txt")
        return None, {"error": "Disallowed by robots.txt", "status_code": 403}
    
    if headers is None:
        headers = {}
    
    # Add a random user agent if not provided
    if "User-Agent" not in headers:
        headers["User-Agent"] = get_random_user_agent()
    
    try:
        async with httpx.AsyncClient(
            timeout=timeout,
            verify=verify,
            follow_redirects=follow_redirects,
        ) as client:
            response = await client.request(
                method=method,
                url=url,
                headers=headers,
                params=params,
                data=data,
                json=json_data,
            )
            
            metadata = {
                "status_code": response.status_code,
                "url": str(response.url),
                "headers": dict(response.headers),
            }
            
            if response.status_code >= 400:
                logger.warning(f"HTTP error {response.status_code} for URL {url}")
                return None, metadata
            
            return response.text, metadata
    
    except httpx.HTTPError as e:
        logger.error(f"Error fetching URL {url}: {e}")
        return None, {"error": str(e)}
