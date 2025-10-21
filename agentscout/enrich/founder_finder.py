"""Founder finder module for extracting founder information from company websites."""

import asyncio
import logging
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple, Union
from urllib.parse import urljoin, urlparse

from agentscout.core.browser import PlaywrightBrowser
from agentscout.core.jsonld import extract_jsonld, extract_founder_from_jsonld
from agentscout.core.parse import (
    extract_links,
    find_about_team_pages,
    extract_person_cards,
    extract_clean_text,
)
from agentscout.core.titles import extract_persons_with_founder_titles, deduplicate_persons
from agentscout.core.utils import normalize_domain

logger = logging.getLogger(__name__)


class FounderFinder:
    """Class for finding founder information on company websites."""
    
    def __init__(
        self,
        max_pages: int = 15,
        rate_limit: float = 2.0,
        headless: bool = True,
    ):
        """
        Initialize the FounderFinder.
        
        Args:
            max_pages: Maximum number of pages to visit per domain
            rate_limit: Minimum interval between requests in seconds
            headless: Whether to run the browser in headless mode
        """
        self.max_pages = max_pages
        self.rate_limit = rate_limit
        self.headless = headless
    
    async def find_founders(
        self,
        domain: str,
        company_name: Optional[str] = None,
        first_only: bool = False,
    ) -> List[Dict[str, str]]:
        """
        Find founders for a given domain.
        
        Args:
            domain: Company domain
            company_name: Optional company name
            first_only: Whether to return only the first founder found
            
        Returns:
            List of founder dictionaries with name, title, source_page, extraction_method, and confidence
        """
        # Normalize domain and create URL
        domain = normalize_domain(domain)
        if not domain:
            logger.error("Invalid domain")
            return []
        
        url = f"https://{domain}"
        
        # Initialize browser
        async with PlaywrightBrowser(headless=self.headless) as browser:
            browser.set_rate_limit(self.rate_limit)
            
            # Start with the homepage
            response = await browser.navigate(url)
            if not response:
                logger.error(f"Failed to navigate to {url}")
                return []
            
            # Get homepage content
            homepage_html = await browser.get_page_content()
            if not homepage_html:
                logger.error(f"Failed to get content for {url}")
                return []
            
            # Extract JSON-LD data from homepage
            jsonld_data = extract_jsonld(homepage_html, url)
            founders_from_jsonld = extract_founder_from_jsonld(jsonld_data)
            
            # Add source page to founders from JSON-LD
            for founder in founders_from_jsonld:
                founder["source_page"] = url
            
            # Find about/team pages
            about_team_urls = find_about_team_pages(homepage_html, url)
            logger.info(f"Found {len(about_team_urls)} about/team pages for {domain}")
            
            # Visit about/team pages and extract person cards
            founders_from_pages = []
            visited_urls = {url}  # Track visited URLs to avoid duplicates
            
            # Limit the number of pages to visit
            about_team_urls = about_team_urls[:self.max_pages - 1]  # -1 for homepage
            
            for page_url in about_team_urls:
                if page_url in visited_urls:
                    continue
                
                visited_urls.add(page_url)
                
                # Navigate to the page
                response = await browser.navigate(page_url)
                if not response:
                    logger.warning(f"Failed to navigate to {page_url}")
                    continue
                
                # Get page content
                page_html = await browser.get_page_content()
                if not page_html:
                    logger.warning(f"Failed to get content for {page_url}")
                    continue
                
                # Extract JSON-LD data from the page
                page_jsonld = extract_jsonld(page_html, page_url)
                page_founders_jsonld = extract_founder_from_jsonld(page_jsonld)
                
                # Add source page to founders from JSON-LD
                for founder in page_founders_jsonld:
                    founder["source_page"] = page_url
                
                founders_from_jsonld.extend(page_founders_jsonld)
                
                # Extract person cards from the page
                person_cards = extract_person_cards(page_html)
                
                # Filter person cards to only include those with founder/CEO/owner titles
                page_founders = extract_persons_with_founder_titles(person_cards)
                
                # Add source page to founders from person cards
                for founder in page_founders:
                    founder["source_page"] = page_url
                
                founders_from_pages.extend(page_founders)
            
            # Combine founders from JSON-LD and person cards
            all_founders = founders_from_jsonld + founders_from_pages
            
            # Deduplicate founders
            unique_founders = deduplicate_persons(all_founders)
            
            # Add domain and company name
            for founder in unique_founders:
                founder["domain"] = domain
                if company_name:
                    founder["company_name"] = company_name
            
            # Return only the first founder if requested
            if first_only and unique_founders:
                return [unique_founders[0]]
            
            return unique_founders


async def enrich_companies_with_founders(
    companies: List[Dict[str, str]],
    max_pages: int = 15,
    rate_limit: float = 2.0,
    headless: bool = True,
    first_only: bool = False,
    concurrency: int = 5,
) -> List[Dict[str, str]]:
    """
    Enrich a list of companies with founder information.
    
    Args:
        companies: List of company dictionaries with domain and company_name
        max_pages: Maximum number of pages to visit per domain
        rate_limit: Minimum interval between requests in seconds
        headless: Whether to run the browser in headless mode
        first_only: Whether to return only the first founder found
        concurrency: Maximum number of concurrent requests
        
    Returns:
        List of founder dictionaries with domain, company_name, person_name, person_title,
        source_page, extraction_method, and confidence
    """
    founder_finder = FounderFinder(
        max_pages=max_pages,
        rate_limit=rate_limit,
        headless=headless,
    )
    
    all_founders = []
    semaphore = asyncio.Semaphore(concurrency)
    
    async def process_company(company: Dict[str, str]) -> None:
        async with semaphore:
            domain = company.get("domain", "")
            company_name = company.get("company_name", "")
            
            if not domain:
                logger.warning(f"Skipping company with no domain: {company}")
                return
            
            logger.info(f"Finding founders for {domain}")
            
            try:
                founders = await founder_finder.find_founders(
                    domain=domain,
                    company_name=company_name,
                    first_only=first_only,
                )
                
                # Transform to output format
                for founder in founders:
                    all_founders.append({
                        "domain": domain,
                        "company_name": company_name,
                        "person_name": founder.get("name", ""),
                        "person_title": founder.get("title", ""),
                        "source_page": founder.get("source_page", ""),
                        "extraction_method": founder.get("extraction_method", ""),
                        "confidence": str(founder.get("confidence", 0.0)),
                    })
                
                logger.info(f"Found {len(founders)} founders for {domain}")
            
            except Exception as e:
                logger.error(f"Error finding founders for {domain}: {e}")
    
    # Process companies concurrently
    tasks = [process_company(company) for company in companies]
    await asyncio.gather(*tasks)
    
    return all_founders
