"""Command-line interface for AgencyScout."""

import asyncio
import logging
from pathlib import Path
from typing import List, Optional

import structlog
import typer
from typing_extensions import Annotated

from agentscout.pipelines.step2_domain_to_founders import enrich_companies
from agentscout.pipelines.generic_scraper import scrape_generic_directory
from agentscout.pipelines.cloudflare_scraper import scrape_with_cloudflare_bypass

# Set up logging
structlog.configure(
    processors=[
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
    cache_logger_on_first_use=False,
)

logger = structlog.get_logger()

# Create Typer app
app = typer.Typer(help="AgencyScout: A toolkit for scraping agency listings and enriching with founder information")
step1_app = typer.Typer(help="Step 1: Directory to companies")
step2_app = typer.Typer(help="Step 2: Domain to founders")

# Add subcommands
app.add_typer(step1_app, name="step1")
app.add_typer(step2_app, name="step2")




@step1_app.command("generic-scrape")
def step1_generic_scrape(
    url: Annotated[Optional[str], typer.Option(help="URL of the directory to scrape. Optional when using manual navigation.")] = None,
    site_name: Annotated[str, typer.Option(help="Name to use for this site in config and output")] = "generic",
    limit: Annotated[Optional[int], typer.Option(help="Maximum number of results")] = None,
    output_dir: Annotated[Path, typer.Option(help="Output directory")] = Path("output"),
    dry_run: Annotated[bool, typer.Option(help="Dry run (don't actually scrape)")] = False,
    headless: Annotated[bool, typer.Option(help="Run browser in headless mode")] = False,
    rate_limit: Annotated[float, typer.Option(help="Minimum interval between requests in seconds")] = 2.0,
    interactive: Annotated[bool, typer.Option(help="Run in interactive mode")] = True,
    bypass_cloudflare: Annotated[bool, typer.Option(help="Use undetected_chromedriver to bypass Cloudflare")] = False,
    user_data_dir: Annotated[Optional[str], typer.Option(help="Chrome user data directory for persistent sessions")] = r"C:\Users\Robin Rajan\AppData\Local\Google\Chrome\User Data\Profile 1",
    chrome_executable_path: Annotated[Optional[str], typer.Option(help="Path to Chrome executable")] = r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    manual_navigation: Annotated[bool, typer.Option(help="Enable manual navigation mode with pauses between pages")] = False,
):
    """
    Scrape any directory using interactive selector discovery.
    
    Opens a visible browser for manual filtering and interactive selector discovery.
    Saves selectors to config.yaml for reuse.
    
    Use --bypass-cloudflare to enable Cloudflare protection bypass with undetected_chromedriver.
    Use --user-data-dir to specify a Chrome profile directory for persistent sessions.
    Use --chrome-executable-path to specify the Chrome executable path.
    Use --manual-navigation to enable manual navigation mode with pauses between pages.
    """
    # Check if URL is required but not provided
    if not url and not manual_navigation:
        typer.echo("Error: URL is required when not using manual navigation mode.")
        raise typer.Exit(code=1)
    
    # Create output path
    output_file = output_dir / f"{site_name}_companies.jsonl"
    
    if url:
        typer.echo(f"Scraping generic directory: {url}")
    else:
        typer.echo("Manual navigation mode: Browser will open for manual navigation")
    
    if bypass_cloudflare:
        typer.echo("Using Cloudflare bypass mode with undetected_chromedriver")
        # Run with Cloudflare bypass
        config_path = Path("agentscout/config.yaml")
        companies = asyncio.run(scrape_with_cloudflare_bypass(
            url=url,  # This can be None in manual navigation mode
            output_path=str(output_file),
            site_name=site_name,
            limit=limit,
            interactive=interactive,
            headless=headless,
            rate_limit=rate_limit,
            dry_run=dry_run,
            user_data_dir=user_data_dir,
            browser_executable_path=chrome_executable_path,
            manual_navigation=manual_navigation,
            config_path=config_path,
        ))
    else:
        # Run the standard scrape_generic_directory function
        companies = asyncio.run(scrape_generic_directory(
            url=url,
            output_path=str(output_file),
            site_name=site_name,
            limit=limit,
            interactive=interactive,
            headless=headless,
            rate_limit=rate_limit,
            dry_run=dry_run,
        ))
    
    if not dry_run:
        typer.echo(f"Scraped {len(companies)} companies, saved to {output_file}")
    else:
        typer.echo(f"Dry run: found {len(companies)} companies (not saved)")




@step2_app.command("enrich")
def step2_enrich(
    input: Annotated[Path, typer.Option(help="Input CSV file with companies")],
    out: Annotated[Path, typer.Option(help="Output CSV file for founders")] = Path("output/founders_enriched.csv"),
    max_pages: Annotated[int, typer.Option(help="Maximum number of pages to visit per domain")] = 15,
    rate_limit: Annotated[float, typer.Option(help="Minimum interval between requests in seconds")] = 2.0,
    headless: Annotated[bool, typer.Option(help="Run browser in headless mode")] = True,
    first_only: Annotated[bool, typer.Option(help="Return only the first founder found")] = False,
    concurrency: Annotated[int, typer.Option(help="Maximum number of concurrent requests")] = 5,
    dry_run: Annotated[bool, typer.Option(help="Dry run (don't actually enrich)")] = False,
):
    """Enrich companies with founder information."""
    typer.echo(f"Enriching companies from {input}...")
    
    # Run the enrich_companies function
    count = asyncio.run(enrich_companies(
        input_file=input,
        output_file=out,
        max_pages=max_pages,
        rate_limit=rate_limit,
        headless=headless,
        first_only=first_only,
        concurrency=concurrency,
        dry_run=dry_run,
    ))
    
    typer.echo(f"Found {count} founders, saved to {out}")


if __name__ == "__main__":
    # Configure logging to file
    log_dir = Path("logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    
    file_handler = logging.FileHandler(log_dir / "agentscout.log")
    file_handler.setLevel(logging.INFO)
    
    error_handler = logging.FileHandler(log_dir / "errors.jsonl")
    error_handler.setLevel(logging.ERROR)
    
    logging.basicConfig(
        level=logging.INFO,
        handlers=[file_handler, error_handler],
    )
    
    # Run the CLI
    app()
