"""Cloudflare-bypassing browser implementation using undetected_chromedriver."""

import asyncio
import logging
import os
import random
import time
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import undetected_chromedriver as uc
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from selenium_stealth import stealth

logger = logging.getLogger(__name__)

# List of common user agents for rotation
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/117.0",
]


class CloudflareBrowser:
    """A browser implementation that can bypass Cloudflare protection using undetected_chromedriver."""
    
    def __init__(
        self,
        headless: bool = True,
        user_data_dir: Optional[str] = None,
        browser_executable_path: Optional[str] = None,
        timeout: int = 30,
        rate_limit: float = 2.0,
        manual_navigation: bool = False,
    ):
        """
        Initialize the CloudflareBrowser.
        
        Args:
            headless: Whether to run the browser in headless mode
            user_data_dir: Path to user data directory for persistent context
            browser_executable_path: Path to Chrome executable
            timeout: Default timeout for operations in seconds
            rate_limit: Minimum interval between requests in seconds
            manual_login_prompt: Whether to prompt for manual login after browser start
        """
        self.headless = headless
        
        # Default Chrome profile path if not provided
        self.user_data_dir = user_data_dir or r"C:\Users\Robin Rajan\AppData\Local\Google\Chrome\User Data\Profile 1"
        
        # Default Chrome executable path if not provided
        if not browser_executable_path:
            # Check common Chrome locations
            chrome_paths = [
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                r"C:\Users\Robin Rajan\AppData\Local\Google\Chrome\Application\chrome.exe"
            ]
            
            for path in chrome_paths:
                if os.path.exists(path):
                    browser_executable_path = path
                    break
        
        self.browser_executable_path = browser_executable_path or r"C:\Program Files\Google\Chrome\Application\chrome.exe"
        
        self.timeout = timeout
        self.driver = None
        self.manual_navigation = manual_navigation
        
        # Rate limiting
        self.last_request_time = 0
        self.min_request_interval = rate_limit
    
    async def start(self) -> None:
        """Start the undetected_chromedriver browser."""
        try:
            # Set up Chrome options
            options = uc.ChromeOptions()
            
            # Add arguments to make detection harder
            options.add_argument("--disable-blink-features=AutomationControlled")
            options.add_argument("--disable-extensions")
            options.add_argument("--disable-infobars")
            options.add_argument("--disable-popup-blocking")
            options.add_argument("--disable-notifications")
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-gpu")
            
            # Set user agent
            user_agent = random.choice(USER_AGENTS)
            options.add_argument(f"--user-agent={user_agent}")
            
            # Set user data directory if provided
            if self.user_data_dir:
                options.add_argument(f"--user-data-dir={self.user_data_dir}")
            
            # Configure headless mode if requested
            if self.headless:
                options.add_argument("--headless=new")  # new headless mode for Chrome >= 109
            
            # Verify Chrome executable exists
            if not os.path.exists(self.browser_executable_path):
                logger.error(f"Chrome executable not found at: {self.browser_executable_path}")
                raise FileNotFoundError(f"Chrome executable not found at: {self.browser_executable_path}")
            
            logger.info(f"Using Chrome executable: {self.browser_executable_path}")
            
            # Force undetected_chromedriver to use our Chrome executable
            # This is the most reliable way to ensure Chrome is used instead of Chromium
            os.environ["UC_CHROME_BINARY"] = self.browser_executable_path
            
            # Create the driver with specific Chrome executable and user data directory
            try:
                # Try with the most common parameter name
                self.driver = uc.Chrome(
                    options=options,
                    browser_executable_path=self.browser_executable_path,
                    user_data_dir=self.user_data_dir,
                    use_subprocess=True,  # Important for stability
                )
            except (TypeError, AttributeError):
                try:
                    # Fall back to older parameter name if the above fails
                    logger.info("Falling back to alternate parameter name for Chrome executable")
                    self.driver = uc.Chrome(
                        options=options,
                        executable_path=self.browser_executable_path,
                        user_data_dir=self.user_data_dir,
                        use_subprocess=True,
                    )
                except Exception as e:
                    # Last resort: try without specifying the path directly
                    logger.info(f"Falling back to environment variable only: {e}")
                    self.driver = uc.Chrome(
                        options=options,
                        user_data_dir=self.user_data_dir,
                        use_subprocess=True,
                    )
            
            # Log the paths being used
            logger.info(f"Using Chrome executable: {self.browser_executable_path}")
            logger.info(f"Using Chrome profile: {self.user_data_dir}")
            
            # Set window size
            self.driver.set_window_size(1920, 1080)
            
            # Apply selenium-stealth
            stealth(
                self.driver,
                languages=["en-US", "en"],
                vendor="Google Inc.",
                platform="Win32",
                webgl_vendor="Intel Inc.",
                renderer="Intel Iris OpenGL Engine",
                fix_hairline=True,
            )
            
            # Set default timeout
            self.driver.implicitly_wait(self.timeout)
            
            logger.info("CloudflareBrowser started successfully")
            
            # Prompt for manual navigation if requested
            if self.manual_navigation:
                print("\n" + "="*80)
                print("MANUAL NAVIGATION REQUIRED")
                print("Browser opened. Manually visit the site and resolve any challenges, then press Enter to start scraping...")
                
                # Use asyncio.run_in_executor to run input() in a separate thread
                # so it doesn't block the event loop
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(None, lambda: input("Press Enter when you're ready to scrape the current page..."))
                
                print("="*80 + "\n")
                logger.info("Manual navigation completed by user")
            
        except Exception as e:
            logger.error(f"Error starting CloudflareBrowser: {e}")
            raise
    
    async def stop(self) -> None:
        """Close the browser."""
        if self.driver:
            try:
                self.driver.quit()
                self.driver = None
                logger.info("CloudflareBrowser closed")
            except Exception as e:
                logger.error(f"Error closing CloudflareBrowser: {e}")
    
    async def __aenter__(self) -> "CloudflareBrowser":
        """Initialize the browser when entering the context manager."""
        await self.start()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Close the browser when exiting the context manager."""
        await self.stop()
    
    async def _respect_rate_limit(self) -> None:
        """Ensure we respect the minimum interval between requests."""
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time
        
        if time_since_last_request < self.min_request_interval:
            delay = self.min_request_interval - time_since_last_request
            # Add random delay (1-3 seconds) to appear more human-like
            random_delay = random.uniform(1, 3)
            total_delay = delay + random_delay
            logger.debug(f"Rate limiting: waiting {total_delay:.2f} seconds")
            await asyncio.sleep(total_delay)
        
        self.last_request_time = time.time()
    
    async def navigate(self, url: str = None) -> bool:
        """
        Navigate to a URL and wait for the page to load.
        If url is None and manual_navigation is True, it will use the current page.
        
        Args:
            url: The URL to navigate to, or None to use current page
            
        Returns:
            True if navigation was successful, False otherwise
        """
        if not self.driver:
            await self.start()
        
        # If manual navigation is enabled, don't navigate automatically
        if self.manual_navigation:
            logger.info("Manual navigation mode - not navigating automatically")
            return True
        
        # If a URL is provided, navigate to it
        if url:
            await self._respect_rate_limit()
            
            try:
                logger.info(f"Navigating to {url}")
                self.driver.get(url)
                
                # Wait for page to load
                await asyncio.sleep(random.uniform(2, 4))
                
                # Check for Cloudflare challenge
                if await self._check_for_cloudflare():
                    logger.warning("Cloudflare challenge detected. Waiting for manual resolution...")
                    # Wait longer for potential manual intervention
                    await asyncio.sleep(30)
                    
                    # Check again
                    if await self._check_for_cloudflare():
                        logger.error("Cloudflare challenge still present after waiting")
                        return False
                
                return True
                
            except Exception as e:
                logger.error(f"Error navigating to {url}: {e}")
                return False
        
        return False
    
    async def _check_for_cloudflare(self) -> bool:
        """
        Check if the current page has a Cloudflare challenge.
        
        Returns:
            True if Cloudflare challenge is detected, False otherwise
        """
        try:
            # Common Cloudflare challenge indicators
            cloudflare_elements = [
                "//div[@id='challenge-form']",
                "//div[@class='cf-browser-verification']",
                "//div[contains(text(), 'Checking your browser')]",
                "//h2[contains(text(), 'Please wait')]",
                "//span[contains(text(), 'DDoS protection by')]"
            ]
            
            for xpath in cloudflare_elements:
                try:
                    elements = self.driver.find_elements(By.XPATH, xpath)
                    if elements:
                        return True
                except:
                    pass
            
            return False
            
        except Exception as e:
            logger.error(f"Error checking for Cloudflare: {e}")
            return False
    
    async def get_page_content(self) -> str:
        """
        Get the HTML content of the current page.
        
        Returns:
            The HTML content of the page
        """
        if not self.driver:
            logger.error("Browser not initialized")
            return ""
        
        try:
            return self.driver.page_source
        except Exception as e:
            logger.error(f"Error getting page content: {e}")
            return ""
    
    async def click(self, selector: str, by: By = By.CSS_SELECTOR) -> bool:
        """
        Click on an element using ActionChains for more human-like interaction.
        
        Args:
            selector: Selector for the element
            by: Selector type (By.CSS_SELECTOR, By.XPATH, etc.)
            
        Returns:
            True if successful, False otherwise
        """
        if not self.driver:
            logger.error("Browser not initialized")
            return False
        
        try:
            # Wait for element to be clickable
            element = WebDriverWait(self.driver, self.timeout).until(
                EC.element_to_be_clickable((by, selector))
            )
            
            # Scroll element into view
            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
            
            # Small random delay
            await asyncio.sleep(random.uniform(0.5, 1.5))
            
            # Move to element with random offset and click
            action = ActionChains(self.driver)
            action.move_to_element_with_offset(element, random.randint(1, 5), random.randint(1, 5))
            action.pause(random.uniform(0.1, 0.3))
            action.click()
            action.perform()
            
            # Wait after click
            await asyncio.sleep(random.uniform(1, 3))
            
            return True
            
        except Exception as e:
            logger.error(f"Error clicking on {selector}: {e}")
            return False
    
    async def wait_for_selector(self, selector: str, by: By = By.CSS_SELECTOR, timeout: Optional[int] = None) -> bool:
        """
        Wait for an element to be visible.
        
        Args:
            selector: Selector for the element
            by: Selector type (By.CSS_SELECTOR, By.XPATH, etc.)
            timeout: Timeout in seconds (uses default if None)
            
        Returns:
            True if the element is visible, False otherwise
        """
        if not self.driver:
            logger.error("Browser not initialized")
            return False
        
        try:
            wait_timeout = timeout if timeout is not None else self.timeout
            WebDriverWait(self.driver, wait_timeout).until(
                EC.visibility_of_element_located((by, selector))
            )
            return True
            
        except Exception as e:
            logger.error(f"Error waiting for selector {selector}: {e}")
            return False
    
    def get_current_url(self) -> str:
        """
        Get the URL of the current page.
        
        Returns:
            The current URL or empty string if browser is not initialized
        """
        if not self.driver:
            logger.error("Browser not initialized")
            return ""
        
        try:
            return self.driver.current_url
        except Exception as e:
            logger.error(f"Error getting current URL: {e}")
            return ""
    
    def set_rate_limit(self, min_interval: float) -> None:
        """
        Set the minimum interval between requests.
        
        Args:
            min_interval: Minimum interval in seconds
        """
        self.min_request_interval = min_interval
        logger.info(f"Rate limit set to {min_interval} seconds")

    async def wait_for_manual_pagination(self) -> bool:
        """
        Wait for the user to manually navigate to the next page.
        
        Returns:
            True if the user wants to continue, False if they want to stop
        """
        try:
            print("\n" + "="*80)
            print("Scraping of current page finished.")
            print("If next page is available, navigate to it manually in the browser,")
            print("then press Enter to continue scraping.")
            print("Or type 'stop' to finish scraping.")
            
            # Use asyncio.run_in_executor to run input() in a separate thread
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(None, input, "Enter to continue, 'stop' to finish: ")
            
            print("="*80 + "\n")
            
            if response.lower().strip() == 'stop':
                logger.info("User chose to stop manual pagination")
                return False
            
            logger.info("User continued to next page manually")
            return True
            
        except Exception as e:
            logger.error(f"Error during manual pagination: {e}")
            return False
