"""Pipeline for enriching companies with founder information."""

import asyncio
import logging
from pathlib import Path
from typing import Dict, List, Optional, Union

from agentscout.core.utils import load_csv, save_csv
from agentscout.enrich.founder_finder import enrich_companies_with_founders

logger = logging.getLogger(__name__)


async def enrich_companies(
    input_file: Path,
    output_file: Path,
    max_pages: int = 15,
    rate_limit: float = 2.0,
    headless: bool = True,
    first_only: bool = False,
    concurrency: int = 5,
    dry_run: bool = False,
) -> int:
    """
    Enrich companies with founder information.
    
    Args:
        input_file: Input CSV file with companies
        output_file: Output CSV file for founders
        max_pages: Maximum number of pages to visit per domain
        rate_limit: Minimum interval between requests in seconds
        headless: Whether to run the browser in headless mode
        first_only: Whether to return only the first founder found
        concurrency: Maximum number of concurrent requests
        dry_run: If True, don't actually enrich
        
    Returns:
        Number of founders found
    """
    # Load companies
    companies = load_csv(input_file)
    logger.info(f"Loaded {len(companies)} companies from {input_file}")
    
    if dry_run:
        logger.info(f"Dry run: would enrich {len(companies)} companies and save to {output_file}")
        return 0
    
    # Enrich companies with founder information
    founders = await enrich_companies_with_founders(
        companies=companies,
        max_pages=max_pages,
        rate_limit=rate_limit,
        headless=headless,
        first_only=first_only,
        concurrency=concurrency,
    )
    
    logger.info(f"Found {len(founders)} founders for {len(companies)} companies")
    
    # Define the CSV fields in the required order
    fieldnames = [
        "domain",
        "company_name",
        "person_name",
        "person_title",
        "source_page",
        "extraction_method",
        "confidence",
    ]
    
    # Save to CSV
    save_csv(founders, output_file, fieldnames=fieldnames)
    
    return len(founders)
