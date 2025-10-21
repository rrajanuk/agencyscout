"""Generic directory scraper with interactive selector discovery."""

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
from playwright.async_api import Page

from agentscout.core.browser import PlaywrightBrowser
from agentscout.core.utils import normalize_domain, get_current_timestamp

logger = logging.getLogger(__name__)


class GenericScraperAdapter:
    """Adapter for scraping any directory listing with interactive selector discovery."""
    
    def __init__(
        self,
        base_url: str,
        rate_limit: float = 2.0,
        max_retries: int = 3,
        headless: bool = True,
        config_path: Optional[Path] = None,
        site_name: str = "generic",
    ):
        """
        Initialize the generic scraper adapter.
        
        Args:
            base_url: Base URL for the directory
            rate_limit: Minimum interval between requests in seconds
            max_retries: Maximum number of retries for failed requests
            headless: Whether to run the browser in headless mode
            config_path: Path to config.yaml for saving/loading selectors
            site_name: Name to use for this site in config and output
        """
        self.base_url = base_url
        self.rate_limit = rate_limit
        self.max_retries = max_retries
        self.headless = headless
        self.config_path = config_path
        self.site_name = site_name
        self.directory_source = site_name
        
        # Default selectors (will be overridden by interactive selection)
        self.selectors = {
            "container": "",
            "company_name": "",
            "website": "",
            "size_band": "",
            "location": "",
            "profile_url": "",
            "category": "",
            "pagination_next": "",
        }
        
        # Load selectors from config if available
        if config_path and config_path.exists():
            self._load_selectors_from_config()
    
    def _load_selectors_from_config(self) -> None:
        """Load selectors from config.yaml."""
        try:
            with open(self.config_path, 'r') as f:
                config = yaml.safe_load(f)
            
            if config and 'selectors' in config and self.site_name in config['selectors']:
                site_config = config['selectors'][self.site_name]
                
                # Handle container selector
                if 'container' in site_config:
                    self.selectors['container'] = site_config['container']
                
                # Handle fields if present
                if 'fields' in site_config:
                    fields = site_config['fields']
                    if 'company_name' in fields:
                        self.selectors['company_name'] = fields['company_name']
                    if 'website' in fields:
                        self.selectors['website'] = fields['website']
                    if 'location' in fields:
                        self.selectors['location'] = fields['location']
                    if 'size_band' in fields:
                        self.selectors['size_band'] = fields['size_band']
                    if 'category' in fields:
                        self.selectors['category'] = fields['category']
                    if 'profile_url' in fields:
                        self.selectors['profile_url'] = fields['profile_url']
                
                # Handle pagination
                if 'pagination' in site_config:
                    self.selectors['pagination_next'] = site_config['pagination']
                
                logger.info(f"Loaded selectors for {self.site_name} from config")
                
                # Log which selectors were loaded
                loaded = [k for k, v in self.selectors.items() if v]
                logger.info(f"Loaded selectors: {', '.join(loaded)}")
                
                # Log which selectors are missing
                missing = [k for k, v in self.selectors.items() if not v]
                if missing:
                    logger.warning(f"Missing selectors: {', '.join(missing)}")
        except Exception as e:
            logger.error(f"Error loading selectors from config: {e}")
    
    def _save_selectors_to_config(self) -> None:
        """Save selectors to config.yaml."""
        if not self.config_path:
            logger.warning("No config path provided, selectors will not be saved")
            return
        
        try:
            # Load existing config
            config = {}
            if self.config_path.exists():
                with open(self.config_path, 'r') as f:
                    config = yaml.safe_load(f) or {}
            
            # Update with new selectors
            if 'selectors' not in config:
                config['selectors'] = {}
            
            # Create structure for this site
            site_config = {
                'container': self.selectors['container'],
                'fields': {
                    'company_name': self.selectors['company_name'],
                    'website': self.selectors['website'],
                    'location': self.selectors['location'],
                },
                'pagination': self.selectors['pagination_next']
            }
            
            # Add optional fields if they have values
            if self.selectors['size_band']:
                site_config['fields']['size_band'] = self.selectors['size_band']
            if self.selectors['category']:
                site_config['fields']['category'] = self.selectors['category']
            if self.selectors['profile_url']:
                site_config['fields']['profile_url'] = self.selectors['profile_url']
            
            # Update config
            config['selectors'][self.site_name] = site_config
            
            # Save back to file
            with open(self.config_path, 'w') as f:
                yaml.dump(config, f, default_flow_style=False)
            
            logger.info(f"Saved selectors for {self.site_name} to config")
            print(f"\nSelectors for {self.site_name} have been saved to {self.config_path}")
            print("You can now run the scraper without interactive mode using these selectors.")
        except Exception as e:
            logger.error(f"Error saving selectors to config: {e}")
    
    async def discover_selectors(self, browser: PlaywrightBrowser) -> bool:
        """
        Interactively discover selectors for the current page.
        
        Args:
            browser: Initialized PlaywrightBrowser instance
            
        Returns:
            True if selectors were successfully discovered, False otherwise
        """
        html_content = await browser.get_page_content()
        if not html_content:
            logger.error("Failed to get page content for selector discovery")
            return False
        
        # Parse HTML
        root = lxml.html.fromstring(html_content)
        
        # Step 1: Discover container selectors
        container_candidates = self._find_container_candidates(root)
        if not container_candidates:
            logger.error("No container candidates found")
            return False
        
        # Display container candidates
        print("\n=== CONTAINER SELECTOR DISCOVERY ===")
        print("Found potential container selectors for company listings:")
        for i, (selector, sample) in enumerate(container_candidates[:5], 1):
            print(f"\n{i}. Selector: '{selector}'")
            print(f"   Sample content: {sample[:100]}...")
            print(f"   Count: {len(root.cssselect(selector))}")
        
        # Get user selection
        container_idx = self._get_user_selection("Choose container selector (1-5, or 0 to skip): ", 
                                               max_val=len(container_candidates))
        
        if container_idx == 0:
            logger.warning("Container selector selection skipped")
            return False
        
        self.selectors["container"] = container_candidates[container_idx - 1][0]
        print(f"Selected container: '{self.selectors['container']}'")
        
        # Step 2: Discover field selectors
        container_elements = root.cssselect(self.selectors["container"])
        if not container_elements:
            logger.error("No elements found with the selected container selector")
            return False
        
        # Use first two containers as samples
        sample_containers = container_elements[:2]
        
        # Fields to discover
        fields = {
            "company_name": ["h1", "h2", "h3", ".name", ".title", "a.company", ".company-name"],
            "website": ["a.website", "a[href^='http']", ".website a", ".domain"],
            "size_band": [".size", ".employees", ".team-size"],
            "location": [".location", ".address", ".city", ".country"],
            "profile_url": ["a.profile", "h3 a", ".company-info a"],
            "category": [".category", ".tags", ".service"]
        }
        
        print("\n=== FIELD SELECTOR DISCOVERY ===")
        for field, hint_selectors in fields.items():
            print(f"\nDiscovering selector for '{field}':")
            
            # Find candidates for this field
            candidates = self._find_field_candidates(sample_containers, field, hint_selectors)
            
            if not candidates:
                print(f"No candidates found for '{field}', skipping.")
                continue
            
            # Display candidates
            for i, (selector, samples) in enumerate(candidates[:3], 1):
                print(f"{i}. Selector: '{selector}'")
                print(f"   Sample values: {', '.join(samples)}")
            
            # Get user selection
            field_idx = self._get_user_selection(f"Choose selector for '{field}' (1-{len(candidates)}, or 0 to skip): ", 
                                               max_val=len(candidates))
            
            if field_idx > 0:
                self.selectors[field] = candidates[field_idx - 1][0]
                print(f"Selected '{field}' selector: '{self.selectors[field]}'")
        
        # Step 3: Discover pagination selector
        pagination_candidates = self._find_pagination_candidates(root)
        
        if pagination_candidates:
            print("\n=== PAGINATION SELECTOR DISCOVERY ===")
            print("Found potential pagination selectors:")
            
            for i, (selector, text, href) in enumerate(pagination_candidates[:3], 1):
                print(f"{i}. Selector: '{selector}'")
                print(f"   Text: {text}, Link: {href}")
            
            # Get user selection
            pag_idx = self._get_user_selection("Choose pagination selector (1-3, or 0 to skip): ", 
                                             max_val=len(pagination_candidates))
            
            if pag_idx > 0:
                self.selectors["pagination_next"] = pagination_candidates[pag_idx - 1][0]
                print(f"Selected pagination selector: '{self.selectors['pagination_next']}'")
        
        # Save selectors to config
        self._save_selectors_to_config()
        
        return True
    
    def _find_container_candidates(self, root: HtmlElement) -> List[Tuple[str, str]]:
        """
        Find potential container selectors.
        
        Args:
            root: Parsed HTML root element
            
        Returns:
            List of (selector, sample_content) tuples
        """
        candidates = []
        
        # Common container patterns
        patterns = [
            # Lists
            "ul li", "ol li", 
            # Cards
            ".card", "[class*='card']", ".provider-card", ".company-card", ".listing-card",
            # Grids
            ".grid > div", ".grid-item", ".row > div", ".results > div",
            # Tables
            "table tr", "tbody tr",
            # Generic containers
            ".provider", ".company", ".listing", ".result", ".item"
        ]
        
        for pattern in patterns:
            elements = root.cssselect(pattern)
            if len(elements) >= 3:  # At least 3 items to be a listing
                # Get sample content
                sample = elements[0].text_content().strip()
                candidates.append((pattern, sample))
        
        # Look for repeated div patterns with similar structure
        div_patterns = self._find_repeated_div_patterns(root)
        candidates.extend(div_patterns)
        
        return candidates
    
    def _find_repeated_div_patterns(self, root: HtmlElement) -> List[Tuple[str, str]]:
        """Find repeated div patterns that might be listing containers."""
        candidates = []
        
        # Look for divs with classes that appear multiple times
        class_counts = {}
        for element in root.cssselect("div[class]"):
            classes = element.get("class", "").split()
            for cls in classes:
                if cls not in class_counts:
                    class_counts[cls] = 0
                class_counts[cls] += 1
        
        # Check classes that appear 3+ times
        for cls, count in class_counts.items():
            if count >= 3:
                selector = f"div.{cls}"
                elements = root.cssselect(selector)
                if elements:
                    sample = elements[0].text_content().strip()
                    candidates.append((selector, sample))
        
        return candidates
    
    def _find_field_candidates(self, containers: List[HtmlElement], field: str, hint_selectors: List[str]) -> List[Tuple[str, List[str]]]:
        """
        Find potential selectors for a specific field.
        
        Args:
            containers: Sample container elements
            field: Field name to find selectors for
            hint_selectors: List of hint selectors to try
            
        Returns:
            List of (selector, sample_values) tuples
        """
        candidates = []
        
        # Try hint selectors first
        for hint in hint_selectors:
            values = []
            for container in containers:
                elements = container.cssselect(hint)
                if elements:
                    if field == "website":
                        value = elements[0].get("href", "").strip()
                    elif field == "profile_url":
                        value = elements[0].get("href", "").strip()
                    else:
                        value = elements[0].text_content().strip()
                    
                    if value:
                        values.append(value)
            
            if len(values) >= len(containers) / 2:  # Found in at least half of containers
                candidates.append((hint, values))
        
        # Try generic selectors based on field name
        generic_selectors = [
            f"[class*='{field}']", 
            f"[id*='{field}']",
            f"[data-*='{field}']"
        ]
        
        for selector in generic_selectors:
            values = []
            for container in containers:
                elements = container.cssselect(selector)
                if elements:
                    value = elements[0].text_content().strip()
                    if value:
                        values.append(value)
            
            if len(values) >= len(containers) / 2:
                candidates.append((selector, values))
        
        return candidates
    
    def _extract_real_url_from_clutch_redirect(self, redirect_url: str) -> Tuple[str, str]:
        """
        Extract the real website URL from a Clutch redirect URL.
        
        Args:
            redirect_url: The Clutch redirect URL
            
        Returns:
            Tuple of (real_url, domain)
        """
        try:
            # Check if this is a Clutch redirect URL
            if not redirect_url or 'r.clutch.co/redirect' not in redirect_url:
                return '', normalize_domain(redirect_url)
            
            # Parse the URL and extract the 'u' parameter
            parsed_url = urlparse(redirect_url)
            query_params = parse_qs(parsed_url.query)
            
            if 'u' not in query_params:
                logger.warning(f"No 'u' parameter found in Clutch redirect URL: {redirect_url}")
                return '', normalize_domain(redirect_url)
            
            # Extract and decode the real URL
            encoded_url = query_params['u'][0]
            real_url = unquote(encoded_url)
            
            # Decode any HTML entities
            real_url = html.unescape(real_url)
            
            # Extract the domain
            domain = normalize_domain(real_url)
            
            return real_url, domain
            
        except Exception as e:
            logger.error(f"Error extracting real URL from Clutch redirect: {e}")
            return '', normalize_domain(redirect_url)
    
    def _find_pagination_candidates(self, root: HtmlElement) -> List[Tuple[str, str, str]]:
        """
        Find potential pagination selectors.
        
        Args:
            root: Parsed HTML root element
            
        Returns:
            List of (selector, text, href) tuples
        """
        candidates = []
        
        # Common pagination patterns
        patterns = [
            "a.next", ".pagination a.next", ".pagination a:last-child",
            "a[rel='next']", "a[aria-label='Next']", ".next a",
            ".pagination a:contains('Next')", "a:contains('»')", "a.page-link:contains('Next')"
        ]
        
        for pattern in patterns:
            # Handle :contains() pseudo-selector
            if ":contains(" in pattern:
                base_selector, text = pattern.split(":contains(")
                text = text.rstrip(")")
                text = text.strip("'\"")
                
                elements = root.cssselect(base_selector)
                for el in elements:
                    if text.lower() in el.text_content().lower():
                        href = el.get("href", "")
                        if href:
                            candidates.append((pattern, el.text_content().strip(), href))
            else:
                elements = root.cssselect(pattern)
                if elements:
                    href = elements[0].get("href", "")
                    if href:
                        candidates.append((pattern, elements[0].text_content().strip(), href))
        
        return candidates
    
    def _get_user_selection(self, prompt: str, max_val: int) -> int:
        """Get user selection with validation."""
        while True:
            try:
                selection = input(prompt)
                if not selection.strip():
                    return 0
                
                val = int(selection)
                if 0 <= val <= max_val:
                    return val
                print(f"Please enter a number between 0 and {max_val}")
            except ValueError:
                print("Please enter a valid number")
    
    async def search(
        self,
        *,
        start_url: str,
        limit: Optional[int] = None,
        interactive: bool = True,
    ) -> AsyncIterator[Dict[str, str]]:
        """
        Search for listings on the directory.
        
        Args:
            start_url: Starting URL for scraping
            limit: Maximum number of results to return
            interactive: Whether to run in interactive mode for selector discovery
            
        Yields:
            Company dictionaries with normalized fields
        """
        logger.info(f"Searching {self.directory_source} with URL: {start_url}")
        
        # Initialize browser
        browser = PlaywrightBrowser(headless=False if interactive else self.headless)
        try:
            await browser.start()
            logger.info("Browser started successfully")
        except Exception as e:
            logger.error(f"Failed to start browser: {e}")
            print(f"\nError: Failed to start browser: {e}")
            return
        
        try:
            # Navigate to start URL
            logger.info(f"Navigating to {start_url}")
            print(f"\nNavigating to {start_url}...")
            response = await browser.navigate(start_url)
            if not response:
                logger.error(f"Failed to navigate to {start_url}")
                print(f"\nError: Failed to navigate to {start_url}")
                print("Please check if the URL is correct and accessible.")
                return
            
            if interactive:
                print("\nBrowser opened. Please interact with the page to navigate to the desired listing.")
                print("Apply filters, search, or navigate as needed.")
                input("Press Enter when ready to start scraping...")
                
                # Get the current URL after user interaction
                current_url = browser.get_current_url()
                if current_url != start_url:
                    logger.info(f"URL changed to: {current_url}")
                    start_url = current_url
                    
                    # Navigate again to ensure we're on the right page
                    response = await browser.navigate(start_url)
                    if not response:
                        logger.error(f"Failed to navigate to {start_url}")
                        return
                
                # Check if we have selectors already
                has_selectors = self.selectors['container'] and self.selectors['company_name']
                
                # If we don't have selectors, try to discover them
                if not has_selectors:
                    print(f"\n===== SELECTOR DISCOVERY FOR {self.site_name.upper()} =====")
                    print(f"No selectors found in config for {self.site_name}. Starting interactive discovery.")
                    print("Follow the prompts to select the appropriate selectors for this site.")
                    print("These will be saved to your config.yaml file for future use.\n")
                    
                    if not await self.discover_selectors(browser):
                        logger.error("Failed to discover selectors")
                        print("\nSelector discovery failed. Please add selectors manually to your config.yaml file.")
                        print(f"Required structure in config.yaml:\n")
                        print(f"selectors:\n  {self.site_name}:\n    container: '.example-container'")
                        print(f"    fields:\n      company_name: '.example-name'\n      website: '.example-website'")
                        print(f"    pagination: '.next-button'")
                        return
            
            # Start scraping
            page_num = 0
            results_count = 0
            current_url = start_url
            
            # Check if we have the required selectors for scraping
            required_selectors = ['container', 'company_name']
            missing_selectors = [s for s in required_selectors if not self.selectors[s]]
            
            if missing_selectors:
                logger.error(f"Missing required selectors: {', '.join(missing_selectors)}")
                print(f"\nError: Missing required selectors: {', '.join(missing_selectors)}")
                print(f"Please add these selectors to your config.yaml file under selectors.{self.site_name}")
                print(f"Or run with interactive=True to discover selectors interactively.")
                return
            
            print(f"\n===== SCRAPING {self.site_name.upper()} =====")
            print(f"Starting to scrape {self.site_name} using selectors from config")
            if not self.selectors['pagination_next']:
                print("Note: No pagination selector found. Will only scrape the first page.")
                print("Add a 'pagination' selector to config.yaml to enable multi-page scraping.")
            
            while True:
                # Navigate to the page (first page is already loaded)
                if page_num > 0:
                    logger.info(f"Navigating to page {page_num}: {current_url}")
                    print(f"Navigating to page {page_num}...")
                    response = await browser.navigate(current_url)
                    if not response:
                        logger.error(f"Failed to navigate to {current_url}")
                        print(f"Failed to navigate to page {page_num}. Stopping.")
                        break
                
                # Get page content
                html_content = await browser.get_page_content()
                if not html_content:
                    logger.error("Failed to get page content")
                    print("Failed to get page content. Stopping.")
                    break
                
                # Parse the page
                page_num += 1
                logger.info(f"Parsing page {page_num}")
                print(f"Parsing page {page_num}...")
                companies = self._parse_listing_page(html_content, current_url)
                
                # Yield companies
                for company in companies:
                    results_count += 1
                    company_name = company.get('company_name', 'Unknown')
                    domain = company.get('domain', 'No domain')
                    logger.info(f"Found company: {company_name} - {domain}")
                    yield company
                    
                    # Check if we've reached the limit
                    if limit and results_count >= limit:
                        logger.info(f"Reached limit of {limit} results")
                        print(f"\nReached limit of {limit} results. Stopping.")
                        return
                
                # Find next page link
                if not self.selectors["pagination_next"]:
                    logger.info("No pagination selector defined, stopping after first page")
                    print("\nNo pagination selector defined. Stopping after first page.")
                    print("Add a 'pagination' selector to config.yaml to enable multi-page scraping.")
                    break
                
                # Parse HTML again to find next page link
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
                current_url = next_url
                
            print(f"\nScraping complete. Found {results_count} companies from {page_num} pages.")
        
        finally:
            # Close browser
            await browser.stop()
    
    def _parse_listing_page(self, html_content: str, page_url: str) -> List[Dict[str, str]]:
        """
        Parse a listing page using the discovered selectors.
        
        Args:
            html_content: HTML content of the page
            page_url: URL of the page
            
        Returns:
            List of company dictionaries
        """
        companies = []
        
        try:
            # Parse HTML
            root = lxml.html.fromstring(html_content)
            
            # Find all container elements
            if not self.selectors["container"]:
                logger.error("No container selector defined in config.yaml")
                print(f"\nError: Missing 'container' selector for {self.site_name}.")
                print(f"Please add it to your config.yaml file under selectors.{self.site_name}.container")
                return []
            
            containers = root.cssselect(self.selectors["container"])
            logger.info(f"Found {len(containers)} container elements using selector '{self.selectors['container']}'")
            
            if not containers:
                logger.warning(f"No containers found with selector '{self.selectors['container']}'. Check if the selector is correct.")
                print(f"\nWarning: No containers found with selector '{self.selectors['container']}'.")
                print("This might indicate the selector is incorrect or the page structure has changed.")
                return []
            
            for container in containers:
                company = {}
                
                # Extract company name
                if self.selectors["company_name"]:
                    name_elems = container.cssselect(self.selectors["company_name"])
                    if name_elems:
                        company["company_name"] = name_elems[0].text_content().strip()
                    else:
                        logger.debug(f"No company name found with selector '{self.selectors['company_name']}'")
                else:
                    logger.warning("Missing 'company_name' selector")
                
                # Extract website
                if self.selectors["website"]:
                    website_elems = container.cssselect(self.selectors["website"])
                    if website_elems:
                        redirect_url = website_elems[0].get("href", "").strip()
                        
                        # Process the URL based on the directory source
                        if self.site_name.lower() == 'clutch':
                            real_url, domain = self._extract_real_url_from_clutch_redirect(redirect_url)
                            if real_url:
                                company["redirect_url"] = redirect_url
                                company["website"] = real_url
                                company["domain"] = domain
                                logger.debug(f"Extracted real URL from Clutch redirect: {real_url}")
                            else:
                                company["website"] = redirect_url
                                company["domain"] = normalize_domain(redirect_url)
                                logger.debug(f"Could not extract real URL from Clutch redirect: {redirect_url}")
                        else:
                            # For other directories, use the URL as is
                            company["website"] = redirect_url
                            company["domain"] = normalize_domain(redirect_url)
                    else:
                        logger.debug(f"No website found with selector '{self.selectors['website']}'")
                else:
                    logger.warning("Missing 'website' selector")
                
                # Extract company size
                if self.selectors["size_band"]:
                    size_elems = container.cssselect(self.selectors["size_band"])
                    if size_elems:
                        company["size_band"] = size_elems[0].text_content().strip()
                
                # Extract location
                if self.selectors["location"]:
                    location_elems = container.cssselect(self.selectors["location"])
                    if location_elems:
                        location = location_elems[0].text_content().strip()
                        # Try to split city and country
                        if "," in location:
                            city, country = location.split(",", 1)
                            company["city"] = city.strip()
                            company["country"] = country.strip()
                        else:
                            company["city"] = location
                
                # Extract profile URL
                if self.selectors["profile_url"]:
                    profile_elems = container.cssselect(self.selectors["profile_url"])
                    if profile_elems:
                        profile_url = profile_elems[0].get("href", "").strip()
                        if not profile_url.startswith("http"):
                            if profile_url.startswith("/"):
                                profile_url = f"{self.base_url.rstrip('/')}{profile_url}"
                            else:
                                profile_url = f"{self.base_url.rstrip('/')}/{profile_url}"
                        company["directory_profile_url"] = profile_url
                
                # Extract category
                if self.selectors["category"]:
                    category_elems = container.cssselect(self.selectors["category"])
                    if category_elems:
                        company["category"] = category_elems[0].text_content().strip()
                
                # Add metadata
                company["directory_source"] = self.directory_source
                company["last_seen_iso"] = get_current_timestamp()
                
                # Only add if we have the minimum required fields
                if company.get("company_name") or company.get("domain"):
                    companies.append(company)
                else:
                    logger.debug("Skipping company with no name or domain")
            
            logger.info(f"Extracted {len(companies)} companies from page")
            if not companies:
                print(f"\nWarning: No companies were extracted from the page.")
                print("This could be due to missing or incorrect selectors in config.yaml.")
                print(f"Check the selectors for {self.site_name} in your config.yaml file.")
            
            return companies
        
        except Exception as e:
            logger.error(f"Error parsing listing page {page_url}: {e}")
            print(f"\nError parsing page: {str(e)}")
            print("This could be due to invalid selectors or changes in the page structure.")
            return []
