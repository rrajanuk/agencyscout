"""Generic directory scraper with Cloudflare bypass capabilities."""

import asyncio
import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, AsyncIterator
from urllib.parse import urlparse, parse_qs, unquote
import html

import lxml.html
import yaml
from lxml.html import HtmlElement

from agentscout.core.cloudflare_browser import CloudflareBrowser
from agentscout.core.utils import normalize_domain, get_current_timestamp
from agentscout.adapters.generic_scraper import GenericScraperAdapter

logger = logging.getLogger(__name__)


class CloudflareScraperAdapter(GenericScraperAdapter):
    """Adapter for scraping directory listings with Cloudflare bypass."""
    
    def __init__(
        self,
        base_url: str,
        rate_limit: float = 3.0,
        max_retries: int = 3,
        headless: bool = True,
        config_path: Optional[Path] = None,
        site_name: str = "generic",
        user_data_dir: Optional[str] = None,
        browser_executable_path: Optional[str] = None,
        manual_navigation: bool = False,
    ):
        """
        Initialize the Cloudflare-bypassing scraper adapter.
        
        Args:
            base_url: Base URL for the directory
            rate_limit: Minimum interval between requests in seconds
            max_retries: Maximum number of retries for failed requests
            headless: Whether to run the browser in headless mode
            config_path: Path to config.yaml for saving/loading selectors
            site_name: Name to use for this site in config and output
            user_data_dir: Path to Chrome user data directory for persistent context
        """
        super().__init__(
            base_url=base_url,
            rate_limit=rate_limit,
            max_retries=max_retries,
            headless=headless,
            config_path=config_path,
            site_name=site_name,
        )
        self.user_data_dir = user_data_dir
        self.browser_executable_path = browser_executable_path
        self.manual_navigation = manual_navigation
        
        # Override the selectors from config if available
        if config_path and config_path.exists():
            self._load_selectors_from_config()
    
    def _load_selectors_from_config(self) -> None:
        """Load selectors from config.yaml with proper structure for CloudflareScraperAdapter."""
        try:
            with open(self.config_path, 'r') as f:
                config = yaml.safe_load(f)
            
            logger.info(f"Loading selectors for {self.site_name} from config")
            
            if config and 'selectors' in config and self.site_name in config['selectors']:
                site_config = config['selectors'][self.site_name]
                logger.info(f"Found site config for {self.site_name}: {site_config}")
                
                # Handle container selector
                if 'container' in site_config:
                    self.selectors['container'] = site_config['container']
                    logger.info(f"Loaded container selector: {self.selectors['container']}")
                
                # Handle fields if present
                if 'fields' in site_config:
                    fields = site_config['fields']
                    if 'company_name' in fields:
                        self.selectors['company_name'] = fields['company_name']
                        logger.info(f"Loaded company_name selector: {self.selectors['company_name']}")
                    if 'website' in fields:
                        self.selectors['website'] = fields['website']
                        logger.info(f"Loaded website selector: {self.selectors['website']}")
                    if 'location' in fields:
                        self.selectors['location'] = fields['location']
                        logger.info(f"Loaded location selector: {self.selectors['location']}")
                    if 'tagline' in fields:
                        self.selectors['tagline'] = fields['tagline']
                        logger.info(f"Loaded tagline selector: {self.selectors['tagline']}")
                
                # Handle pagination
                if 'pagination' in site_config:
                    self.selectors['pagination_next'] = site_config['pagination']
                    logger.info(f"Loaded pagination selector: {self.selectors['pagination_next']}")
                
                # Log which selectors were loaded
                loaded = [k for k, v in self.selectors.items() if v]
                logger.info(f"Loaded selectors: {', '.join(loaded)}")
                
                # Log which selectors are missing
                missing = [k for k, v in self.selectors.items() if not v]
                if missing:
                    logger.warning(f"Missing selectors: {', '.join(missing)}")
            else:
                logger.error(f"No selectors found for {self.site_name} in config")
                if config and 'selectors' in config:
                    logger.info(f"Available sites in config: {list(config['selectors'].keys())}")
        except Exception as e:
            logger.error(f"Error loading selectors from config: {e}")
            print(f"Error loading selectors from config: {e}")
            import traceback
            logger.error(traceback.format_exc())
    
    async def search(self, *, start_url: Optional[str] = None, limit: Optional[int] = None, interactive: bool = True) -> AsyncIterator[Dict[str, str]]:
        """
        Search the directory using Cloudflare-bypassing browser.
        
        Args:
            start_url: URL to start scraping from
            limit: Maximum number of results to return
            interactive: Whether to run in interactive mode for selector discovery
            
        Yields:
            Company dictionaries
        """
        # Initialize browser with Cloudflare bypass capabilities
        browser = CloudflareBrowser(
            headless=False if interactive else self.headless,
            user_data_dir=self.user_data_dir,
            browser_executable_path=self.browser_executable_path,
            rate_limit=self.rate_limit,
            manual_navigation=self.manual_navigation,
        )
        
        try:
            # Start the browser
            await browser.start()
            
            # In manual navigation mode, the user will navigate to the page themselves
            # Otherwise, navigate to the start URL
            if self.manual_navigation:
                # Browser is already open and user will navigate manually
                # Don't try to navigate automatically
                success = True
            else:
                # For automatic navigation, we need a start URL
                if not start_url:
                    logger.error("No start URL provided for automatic navigation mode")
                    return
                    
                # Navigate to start URL automatically
                success = await browser.navigate(start_url)
                
                if not success:
                    logger.error(f"Failed to navigate to page")
                    return
            
            # Get page content
            html_content = await browser.get_page_content()
            if not html_content:
                logger.error("Failed to get page content")
                return
            
            # Debug log the selectors we have
            logger.info(f"Using selectors for {self.site_name}: {self.selectors}")
            
            # Check if we need to discover selectors
            # Check if container selector exists
            has_container = bool(self.selectors.get("container", ""))
            
            # Check if company_name selector exists
            has_company_name = bool(self.selectors.get("company_name", ""))
            
            # Check if website selector exists
            has_website = bool(self.selectors.get("website", ""))
            
            selectors_needed = not (has_container and has_company_name and has_website)
            
            logger.info(f"Selectors check - container: {has_container}, company_name: {has_company_name}, website: {has_website}")
            logger.info(f"Selectors needed: {selectors_needed}")
            
            # If selectors are missing, try to reload them from config
            if selectors_needed and self.config_path and self.config_path.exists():
                logger.info("Attempting to reload selectors from config")
                self._load_selectors_from_config()
                
                # Check again after reloading
                has_container = bool(self.selectors.get("container", ""))
                has_company_name = bool(self.selectors.get("company_name", ""))
                has_website = bool(self.selectors.get("website", ""))
                
                selectors_needed = not (has_container and has_company_name and has_website)
                logger.info(f"After reload - Selectors check - container: {has_container}, company_name: {has_company_name}, website: {has_website}")
                logger.info(f"After reload - Selectors needed: {selectors_needed}")
                
                # If still missing selectors, check if we need to initialize them from parent class
                if selectors_needed:
                    logger.info("Selectors still missing, checking if parent class initialization is needed")
                    super()._load_selectors_from_config()
            
            if selectors_needed and interactive:
                print(f"\nSome required selectors are missing for {self.site_name}. Starting interactive discovery...")
                # We need to implement a custom discover_selectors method for CloudflareBrowser
                # For now, we'll use the parent class's method but this would need to be adapted
                # to work with Selenium instead of Playwright
                
                # This is a placeholder - in a real implementation, you'd need to adapt the 
                # discover_selectors method to work with Selenium/undetected_chromedriver
                print("Interactive selector discovery not yet implemented for CloudflareBrowser.")
                print("Please add selectors manually to config.yaml.")
                return
            elif selectors_needed and not interactive:
                logger.error(f"Required selectors missing for {self.site_name} and not in interactive mode")
                print(f"\nError: Required selectors are missing for {self.site_name}.")
                print("Please run in interactive mode first or add selectors to config.yaml.")
                return
            
            # Process the first page
            companies = self._parse_listing_page(html_content, start_url)
            results_count = len(companies)
            
            # Yield companies from the first page
            for company in companies:
                if limit and results_count > limit:
                    break
                yield company
            
            # Check if we have a pagination selector
            if not self.selectors["pagination_next"]:
                logger.info("No pagination selector found, only processing first page")
                print("\nNo pagination selector found. Only processing the first page.")
                return
            
            # Process additional pages
            current_url = browser.get_current_url() if self.manual_navigation else start_url
            page_num = 1
            
            while True:
                if limit and results_count >= limit:
                    logger.info(f"Reached result limit ({limit}), stopping pagination")
                    break
                
                # For manual navigation, ask the user to navigate to the next page
                if self.manual_navigation:
                    # Wait for user to manually navigate to the next page
                    continue_scraping = await browser.wait_for_manual_pagination()
                    if not continue_scraping:
                        logger.info("User chose to stop scraping")
                        break
                    
                    # Get the new page content after manual navigation
                    html_content = await browser.get_page_content()
                    if not html_content:
                        logger.error(f"Failed to get content for page {page_num + 1}")
                        break
                    
                    # Update current URL
                    current_url = browser.get_current_url()
                    logger.info(f"Manually navigated to page: {current_url}")
                else:
                    # Automatic pagination (original code)
                    # Find the next page link
                    root = lxml.html.fromstring(html_content)
                    next_links = root.cssselect(self.selectors["pagination_next"])
                    
                    if not next_links:
                        logger.info("No next page link found, reached end of results")
                        print("\nNo next page link found. Reached end of results.")
                        break
                    
                    # Get next page URL
                    next_url = next_links[0].get("href", "")
                    if not next_url:
                        logger.info("Next page link has no href, reached end of results")
                        print("\nNext page link has no href. Reached end of results.")
                        break
                    
                    # Make absolute URL if needed
                    if not next_url.startswith("http"):
                        if next_url.startswith("/"):
                            next_url = f"{self.base_url.rstrip('/')}{next_url}"
                        else:
                            next_url = f"{self.base_url.rstrip('/')}/{next_url}"
                    
                    logger.info(f"Found next page URL: {next_url}")
                    print(f"Found next page. Continuing to page {page_num + 1}...")
                    
                    # Navigate to next page with human-like delay
                    await asyncio.sleep(3 + (2 * asyncio.get_event_loop().time() % 1))  # Add 3-5 second random delay
                    
                    # Use ActionChains for more human-like clicking if possible
                    try:
                        # Try to click the next button instead of navigating directly
                        await browser.click(self.selectors["pagination_next"])
                        current_url = browser.get_current_url()
                    except Exception as e:
                        logger.warning(f"Could not click next button, navigating directly: {e}")
                        success = await browser.navigate(next_url)
                        if not success:
                            logger.error(f"Failed to navigate to next page {next_url}")
                            break
                        current_url = next_url
                    
                    # Get page content
                    html_content = await browser.get_page_content()
                    if not html_content:
                        logger.error(f"Failed to get content for page {page_num + 1}")
                        break
                    
                    # Check for Cloudflare challenge after navigation
                    if "Checking your browser" in html_content or "challenge-form" in html_content:
                        logger.warning("Cloudflare challenge detected after pagination")
                        print("\nCloudflare challenge detected. Waiting for resolution...")
                        # Wait for potential manual intervention
                        await asyncio.sleep(20)
                        
                        # Get page content again
                        html_content = await browser.get_page_content()
                
                # Parse the page
                page_companies = self._parse_listing_page(html_content, current_url)
                
                # Update results count
                results_count += len(page_companies)
                
                # Yield companies from this page
                for company in page_companies:
                    if limit and results_count > limit:
                        break
                    yield company
                
                # Increment page number
                page_num += 1
                
                # Add a delay between pages to avoid triggering rate limits (only for automatic mode)
                if not self.manual_navigation:
                    await asyncio.sleep(3 + (4 * asyncio.get_event_loop().time() % 1))  # 3-7 seconds
            
            print(f"\nScraping complete. Found {results_count} companies from {page_num} pages.")
        
        finally:
            # Close browser
            await browser.stop()
