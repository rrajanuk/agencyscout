"""Browser utilities for Playwright-based web scraping."""

import asyncio
import logging
import os
import random
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from playwright.async_api import (
    Browser,
    BrowserContext,
    Page,
    Playwright,
    Response,
    async_playwright,
)

logger = logging.getLogger(__name__)

# List of common user agents for rotation
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/96.0.4664.110 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/96.0.4664.110 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:94.0) Gecko/20100101 Firefox/94.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.1 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/96.0.4664.45 Safari/537.36",
]


class PlaywrightBrowser:
    """A wrapper for Playwright browser operations with built-in rate limiting and error handling."""
    
    def __init__(
        self,
        headless: bool = True,
        slow_mo: int = 50,
        timeout: int = 30000,
        user_data_dir: Optional[Path] = None,
        default_navigation_timeout: int = 30000,
    ):
        """
        Initialize the PlaywrightBrowser.
        
        Args:
            headless: Whether to run the browser in headless mode
            slow_mo: Slow down operations by this amount of milliseconds
            timeout: Default timeout for operations
            user_data_dir: Path to user data directory for persistent context
            default_navigation_timeout: Default timeout for navigation
        """
        self.headless = headless
        self.slow_mo = slow_mo
        self.timeout = timeout
        self.user_data_dir = user_data_dir
        self.default_navigation_timeout = default_navigation_timeout
        
        self.playwright: Optional[Playwright] = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        
        # Rate limiting
        self.last_request_time = 0
        self.min_request_interval = 2  # seconds
    
    async def __aenter__(self) -> "PlaywrightBrowser":
        """Initialize the browser when entering the context manager."""
        await self.start()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Close the browser when exiting the context manager."""
        await self.stop()
    
    async def start(self) -> None:
        """Start the Playwright browser."""
        # Set up custom browsers path in the current user's home directory
        user_home = os.path.expanduser("~")
        custom_browsers_path = os.path.join(user_home, ".playwright-browsers")
        
        # Create the directory if it doesn't exist
        os.makedirs(custom_browsers_path, exist_ok=True)
        
        # Set the environment variable for Playwright
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = custom_browsers_path
        
        logger.info(f"Using custom Playwright browsers path: {custom_browsers_path}")
        
        # Check if Chromium is installed
        chromium_path = os.path.join(custom_browsers_path, "chromium-1181", "chrome-win", "chrome.exe")
        if not os.path.exists(chromium_path):
            logger.info("Chromium not found. Installing browsers...")
            try:
                # Install browsers to the custom path
                result = subprocess.run(
                    [sys.executable, "-m", "playwright", "install", "chromium"],
                    capture_output=True,
                    text=True,
                    check=True,
                    env={**os.environ, "PLAYWRIGHT_BROWSERS_PATH": custom_browsers_path}
                )
                logger.info(f"Playwright browser installation completed: {result.stdout}")
            except subprocess.CalledProcessError as e:
                logger.error(f"Failed to install Playwright browsers: {e.stderr}")
                raise RuntimeError(f"Failed to install Playwright browsers: {e.stderr}") from e
            except Exception as e:
                logger.error(f"Unexpected error installing browsers: {str(e)}")
                raise
        
        # Start Playwright
        self.playwright = await async_playwright().start()
        
        # Launch browser with the custom path already set in environment
        self.browser = await self.playwright.chromium.launch(
            headless=self.headless,
            slow_mo=self.slow_mo,
        )
        
        context_params: Dict[str, Any] = {
            "user_agent": random.choice(USER_AGENTS),
        }
        
        if self.user_data_dir:
            context_params["user_data_dir"] = str(self.user_data_dir)
        
        self.context = await self.browser.new_context(**context_params)
        self.context.set_default_navigation_timeout(self.default_navigation_timeout)
        self.context.set_default_timeout(self.timeout)
        
        self.page = await self.context.new_page()
        logger.info("Browser started")
    
    async def stop(self) -> None:
        """Close the browser."""
        if self.page:
            await self.page.close()
            self.page = None
        
        if self.context:
            await self.context.close()
            self.context = None
        
        if self.browser:
            await self.browser.close()
            self.browser = None
        
        if self.playwright:
            await self.playwright.stop()
            self.playwright = None
        
        logger.info("Browser closed")
    
    async def _respect_rate_limit(self) -> None:
        """Ensure we respect the minimum interval between requests."""
        import time
        
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time
        
        if time_since_last_request < self.min_request_interval:
            delay = self.min_request_interval - time_since_last_request
            logger.debug(f"Rate limiting: waiting {delay:.2f} seconds")
            await asyncio.sleep(delay)
        
        self.last_request_time = time.time()
    
    async def navigate(self, url: str, wait_until: str = "networkidle") -> Optional[Response]:
        """
        Navigate to a URL and wait for the page to load.
        
        Args:
            url: The URL to navigate to
            wait_until: When to consider navigation complete
            
        Returns:
            The response object or None if navigation failed
        """
        if not self.page:
            await self.start()
            if not self.page:
                logger.error("Failed to start browser")
                return None
        
        await self._respect_rate_limit()
        
        try:
            logger.info(f"Navigating to {url}")
            response = await self.page.goto(url, wait_until=wait_until)
            return response
        except Exception as e:
            logger.error(f"Error navigating to {url}: {e}")
            return None
    
    async def get_page_content(self) -> str:
        """
        Get the HTML content of the current page.
        
        Returns:
            The HTML content of the page
        """
        if not self.page:
            logger.error("Browser not initialized")
            return ""
        
        try:
            content = await self.page.content()
            return content
        except Exception as e:
            logger.error(f"Error getting page content: {e}")
            return ""
    
    async def screenshot(self, path: Path) -> bool:
        """
        Take a screenshot of the current page.
        
        Args:
            path: Path to save the screenshot
            
        Returns:
            True if successful, False otherwise
        """
        if not self.page:
            logger.error("Browser not initialized")
            return False
        
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            await self.page.screenshot(path=str(path))
            logger.info(f"Screenshot saved to {path}")
            return True
        except Exception as e:
            logger.error(f"Error taking screenshot: {e}")
            return False
    
    async def click(self, selector: str, timeout: Optional[int] = None) -> bool:
        """
        Click on an element.
        
        Args:
            selector: CSS selector for the element
            timeout: Timeout in milliseconds
            
        Returns:
            True if successful, False otherwise
        """
        if not self.page:
            logger.error("Browser not initialized")
            return False
        
        try:
            await self.page.click(selector, timeout=timeout)
            return True
        except Exception as e:
            logger.error(f"Error clicking on {selector}: {e}")
            return False
    
    async def wait_for_selector(self, selector: str, timeout: Optional[int] = None) -> bool:
        """
        Wait for an element to be visible.
        
        Args:
            selector: CSS selector for the element
            timeout: Timeout in milliseconds
            
        Returns:
            True if the element is visible, False otherwise
        """
        if not self.page:
            logger.error("Browser not initialized")
            return False
        
        try:
            await self.page.wait_for_selector(selector, timeout=timeout)
            return True
        except Exception as e:
            logger.error(f"Error waiting for selector {selector}: {e}")
            return False
    
    async def evaluate(self, expression: str) -> Any:
        """
        Evaluate JavaScript in the page context.
        
        Args:
            expression: JavaScript expression to evaluate
            
        Returns:
            Result of the evaluation
        """
        if not self.page:
            logger.error("Browser not initialized")
            return None
        
        try:
            return await self.page.evaluate(expression)
        except Exception as e:
            logger.error(f"Error evaluating expression: {e}")
            return None
    
    def set_rate_limit(self, min_interval: float) -> None:
        """
        Set the minimum interval between requests.

        Args:
            min_interval: Minimum interval in seconds
        """
        self.min_request_interval = min_interval
        logger.info(f"Rate limit set to {min_interval} seconds")

    def get_current_url(self) -> Optional[str]:
        """
        Get the URL of the current page.

        Returns:
            The current URL or None if browser is not initialized
        """
        if not self.page:
            logger.error("Browser not initialized")
            return None

        try:
            return self.page.url
        except Exception as e:
            logger.error(f"Error getting current URL: {e}")
            return None


async def get_page_with_playwright(
    url: str,
    headless: bool = True,
    slow_mo: int = 50,
    timeout: int = 30000,
) -> Tuple[str, Optional[Dict[str, Any]]]:
    """
    Fetch a page using Playwright and return its content.
    
    Args:
        url: URL to fetch
        headless: Whether to run the browser in headless mode
        slow_mo: Slow down operations by this amount of milliseconds
        timeout: Default timeout for operations
        
    Returns:
        Tuple of (page content, metadata)
    """
    async with PlaywrightBrowser(
        headless=headless,
        slow_mo=slow_mo,
        timeout=timeout,
    ) as browser:
        response = await browser.navigate(url)
        content = await browser.get_page_content()
        
        metadata = None
        if response:
            metadata = {
                "status": response.status,
                "url": response.url,
                "headers": dict(response.headers),
            }
        
        return content, metadata
