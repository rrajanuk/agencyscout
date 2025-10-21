"""Tests for browser functionality."""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from agentscout.core.browser import PlaywrightBrowser


@pytest.fixture
def mock_page():
    """Create a mock Playwright page."""
    page = MagicMock()
    page.goto = AsyncMock()
    page.content = AsyncMock(return_value="<html><body>Test content</body></html>")
    page.wait_for_load_state = AsyncMock()
    page.wait_for_selector = AsyncMock()
    page.query_selector_all = AsyncMock(return_value=[])
    return page


@pytest.fixture
def mock_context():
    """Create a mock Playwright browser context."""
    context = MagicMock()
    context.new_page = AsyncMock()
    return context


@pytest.fixture
def mock_browser():
    """Create a mock Playwright browser."""
    browser = MagicMock()
    browser.new_context = AsyncMock()
    return browser


@pytest.fixture
def mock_playwright():
    """Create a mock Playwright instance."""
    playwright = MagicMock()
    playwright.chromium = MagicMock()
    playwright.chromium.launch = AsyncMock()
    return playwright


@pytest.mark.asyncio
async def test_browser_initialization():
    """Test browser initialization."""
    with patch("playwright.async_api.async_playwright", return_value=AsyncMock()) as mock_playwright_fn:
        # Setup mocks
        mock_pw = mock_playwright_fn.return_value
        mock_pw.__aenter__ = AsyncMock(return_value=mock_pw)
        mock_pw.__aexit__ = AsyncMock(return_value=None)
        mock_pw.chromium.launch = AsyncMock()
        
        # Create browser
        browser = PlaywrightBrowser(headless=True, rate_limit=1.0)
        
        # Initialize browser
        await browser.initialize()
        
        # Check that playwright was launched
        mock_pw.chromium.launch.assert_called_once()
        
        # Clean up
        await browser.close()


@pytest.mark.asyncio
async def test_navigate_to_url(mock_playwright, mock_browser, mock_context, mock_page):
    """Test navigating to a URL."""
    with patch("playwright.async_api.async_playwright", return_value=mock_playwright) as mock_playwright_fn:
        # Setup mocks
        mock_playwright.__aenter__ = AsyncMock(return_value=mock_playwright)
        mock_playwright.__aexit__ = AsyncMock(return_value=None)
        mock_playwright.chromium.launch = AsyncMock(return_value=mock_browser)
        mock_browser.new_context = AsyncMock(return_value=mock_context)
        mock_context.new_page = AsyncMock(return_value=mock_page)
        
        # Create browser
        browser = PlaywrightBrowser(headless=True, rate_limit=0.1)
        await browser.initialize()
        
        # Navigate to URL
        await browser.navigate_to("https://example.com")
        
        # Check that page.goto was called
        mock_page.goto.assert_called_once_with("https://example.com", wait_until="networkidle")
        
        # Clean up
        await browser.close()


@pytest.mark.asyncio
async def test_get_page_content(mock_playwright, mock_browser, mock_context, mock_page):
    """Test getting page content."""
    with patch("playwright.async_api.async_playwright", return_value=mock_playwright) as mock_playwright_fn:
        # Setup mocks
        mock_playwright.__aenter__ = AsyncMock(return_value=mock_playwright)
        mock_playwright.__aexit__ = AsyncMock(return_value=None)
        mock_playwright.chromium.launch = AsyncMock(return_value=mock_browser)
        mock_browser.new_context = AsyncMock(return_value=mock_context)
        mock_context.new_page = AsyncMock(return_value=mock_page)
        mock_page.content = AsyncMock(return_value="<html><body>Test content</body></html>")
        
        # Create browser
        browser = PlaywrightBrowser(headless=True, rate_limit=0.1)
        await browser.initialize()
        
        # Get page content
        content = await browser.get_page_content("https://example.com")
        
        # Check content
        assert content == "<html><body>Test content</body></html>"
        
        # Clean up
        await browser.close()


@pytest.mark.asyncio
async def test_rate_limiting(mock_playwright, mock_browser, mock_context, mock_page):
    """Test rate limiting."""
    with patch("playwright.async_api.async_playwright", return_value=mock_playwright) as mock_playwright_fn:
        # Setup mocks
        mock_playwright.__aenter__ = AsyncMock(return_value=mock_playwright)
        mock_playwright.__aexit__ = AsyncMock(return_value=None)
        mock_playwright.chromium.launch = AsyncMock(return_value=mock_browser)
        mock_browser.new_context = AsyncMock(return_value=mock_context)
        mock_context.new_page = AsyncMock(return_value=mock_page)
        
        # Create browser with 0.5s rate limit
        rate_limit = 0.5
        browser = PlaywrightBrowser(headless=True, rate_limit=rate_limit)
        await browser.initialize()
        
        # Navigate twice and measure time
        start_time = asyncio.get_event_loop().time()
        
        await browser.navigate_to("https://example.com/page1")
        await browser.navigate_to("https://example.com/page2")
        
        elapsed = asyncio.get_event_loop().time() - start_time
        
        # Should have waited at least rate_limit seconds between requests
        assert elapsed >= rate_limit
        
        # Clean up
        await browser.close()
