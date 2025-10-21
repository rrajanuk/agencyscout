"""Pipeline for generic directory scraping with interactive selector discovery."""

import asyncio
import json
import logging
import os
from pathlib import Path
from typing import Dict, List, Optional

import structlog
from tqdm import tqdm

from agentscout.adapters.generic_scraper import GenericScraperAdapter
from agentscout.core.utils import get_config, save_jsonl

logger = structlog.get_logger()


async def scrape_generic_directory(
    url: str,
    output_path: str,
    site_name: str = "generic",
    limit: Optional[int] = None,
    interactive: bool = True,
    headless: bool = False,
    rate_limit: float = 2.0,
    dry_run: bool = False,
) -> List[Dict[str, str]]:
    """
    Scrape a generic directory using interactive selector discovery.
    
    Args:
        url: URL of the directory to scrape
        output_path: Path to save results
        site_name: Name to use for this site in config and output
        limit: Maximum number of results to return
        interactive: Whether to run in interactive mode
        headless: Whether to run the browser in headless mode
        rate_limit: Minimum interval between requests in seconds
        dry_run: If True, don't save results to disk
        
    Returns:
        List of company dictionaries
    """
    logger.info(
        "Starting generic directory scraper",
        url=url,
        site_name=site_name,
        limit=limit,
        interactive=interactive,
        headless=headless,
        rate_limit=rate_limit,
        dry_run=dry_run,
    )
    
    # If not in interactive mode, check if a selector configuration exists for the given site name
    if not interactive:
        config = get_config()
        if site_name not in config.get("selectors", {}):
            logger.error(
                "Selector configuration not found for site.",
                site_name=site_name,
                advice=f"A configuration for '{site_name}' is required for non-interactive mode. Please run in interactive mode first to generate it.",
            )
            return []

    # Determine the correct config path relative to the utils module
    from agentscout.core import utils
    config_path = Path(utils.__file__).parent.parent / "config.yaml"
    
    # Initialize adapter
    adapter = GenericScraperAdapter(
        base_url=url,
        rate_limit=rate_limit,
        headless=headless,
        config_path=config_path,
        site_name=site_name,
    )
    
    # Collect results
    companies = []
    
    try:
        # Set up progress bar if limit is known
        progress = None
        if limit:
            progress = tqdm(total=limit, desc=f"Scraping {site_name}")
        
        # Start scraping
        async for company in adapter.search(
            start_url=url,
            limit=limit,
            interactive=interactive,
        ):
            companies.append(company)
            logger.debug("Found company", company_name=company.get("company_name", "Unknown"), domain=company.get("domain", "Unknown"))
            
            # Update progress bar
            if progress:
                progress.update(1)
                progress.set_postfix({"companies": len(companies)})
        
        # Close progress bar
        if progress:
            progress.close()
        
        logger.info("Scraping completed", companies_found=len(companies))
        
        # Save results if not dry run
        if not dry_run and companies:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            save_jsonl(companies, Path(output_path))
            logger.info("Saved results", output_path=output_path, count=len(companies))
        elif dry_run:
            logger.info("Dry run - not saving results", count=len(companies))
        
        return companies
    
    except Exception as e:
        logger.exception("Error scraping directory", error=str(e))
        
        # Save partial results if not dry run
        if not dry_run and companies:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            save_jsonl(companies, Path(output_path))
            logger.info("Saved partial results", output_path=output_path, count=len(companies))
        
        return companies
