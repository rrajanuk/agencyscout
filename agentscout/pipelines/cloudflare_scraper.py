"""Pipeline for scraping directories with Cloudflare bypass capabilities."""

import asyncio
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional

from agentscout.adapters.cloudflare_scraper import CloudflareScraperAdapter
from agentscout.core.utils import save_jsonl

logger = logging.getLogger(__name__)


async def scrape_with_cloudflare_bypass(
    url: Optional[str],
    output_path: str,
    site_name: str = "generic",
    limit: Optional[int] = None,
    interactive: bool = True,
    headless: bool = False,
    rate_limit: float = 3.0,
    dry_run: bool = False,
    user_data_dir: Optional[str] = None,
    browser_executable_path: Optional[str] = None,
    manual_navigation: bool = False,
    config_path: Optional[Path] = None,
) -> List[Dict[str, str]]:
    """
    Scrape a directory using Cloudflare bypass techniques.
    
    Args:
        url: URL of the directory to scrape
        output_path: Path to save results
        site_name: Name to use for this site in config and output
        limit: Maximum number of results
        interactive: Run in interactive mode for selector discovery
        headless: Run browser in headless mode
        rate_limit: Minimum interval between requests in seconds
        dry_run: Don't actually scrape, just test
        user_data_dir: Chrome user data directory for persistent sessions
        browser_executable_path: Path to Chrome executable
        manual_navigation: Enable manual navigation mode with pauses between pages
        
    Returns:
        List of company dictionaries
    """
    if url:
        logger.info(f"Starting Cloudflare-bypassing scrape of {url}")
        base_url = url
    else:
        logger.info("Starting Cloudflare-bypassing scrape with manual navigation")
        # Use a placeholder base URL when in manual navigation mode
        base_url = "https://example.com"
    
    # Initialize the scraper
    scraper = CloudflareScraperAdapter(
        base_url=base_url,
        rate_limit=rate_limit,
        headless=headless,
        site_name=site_name,
        user_data_dir=user_data_dir,
        browser_executable_path=browser_executable_path,
        manual_navigation=manual_navigation,
        config_path=config_path or Path("agentscout/config.yaml"),
    )
    
    # Collect results
    companies = []
    
    try:
        # Start scraping
        async for company in scraper.search(start_url=url, limit=limit, interactive=interactive):
            if not dry_run:
                companies.append(company)
                logger.info(f"Found company: {company.get('company_name', 'Unknown')}")
            else:
                logger.info(f"[DRY RUN] Found company: {company.get('company_name', 'Unknown')}")
    
    except Exception as e:
        logger.error(f"Error during scraping: {e}")
        raise
    
    # Save results if not a dry run
    if not dry_run and companies:
        logger.info(f"Saving {len(companies)} companies to {output_path}")
        # Convert string path to Path object to avoid 'str' has no attribute 'parent' error
        save_jsonl(companies, Path(output_path))
    
    return companies
