"""An interactive tool to find, test, and update CSS selectors for a scraper."""

import asyncio
from typing import Dict, Optional

import typer
import yaml
from playwright.async_api import Page
from rich import print
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt

from agentscout.core.browser import PlaywrightBrowser
from agentscout.core.utils import get_config, save_config


async def get_element_count(page: Page, selector: str) -> int:
    """Get the number of elements matching a selector."""
    if not selector:
        return 0
    try:
        return await page.locator(selector).count()
    except Exception as e:
        print(f"[bold red]Invalid selector '{selector}': {e}[/bold red]")
        return 0

def print_selector_status(count: int, selector_name: str):
    """Print the status of a selector based on the count of matched elements."""
    if count > 0:
        print(f"[bold green]Found {count} element(s) for '{selector_name}'.[/bold green]")
    else:
        print(f"[bold yellow]No elements found for '{selector_name}'.[/bold yellow]")


async def find_selectors_for_site(page: Page, existing_selectors: Optional[Dict] = None) -> Dict:
    """Interactively find and test CSS selectors, with optional pre-filled values."""
    if existing_selectors is None:
        existing_selectors = {}
    
    selectors: Dict[str, Optional[str]] = {
        "container": existing_selectors.get("container"),
        "fields": existing_selectors.get("fields", {}),
        "pagination": existing_selectors.get("pagination"),
    }

    # 1. Find the main container selector
    while True:
        container_selector = Prompt.ask("\nEnter CSS selector for the main item container", default=selectors.get("container"))
        count = await get_element_count(page, container_selector)
        print_selector_status(count, "Container")
        if count > 0:
            selectors["container"] = container_selector
            break

    # 2. Find field selectors
    print("\n[bold]Now, find selectors for data fields inside a container.[/bold]")
    print("Enter field names (e.g., 'company_name', 'website'). Press Enter with an empty field name when done.")
    while True:
        field_name = Prompt.ask("\nEnter field name (or press Enter to finish)").strip()
        if not field_name:
            break
        
        default_selector = selectors["fields"].get(field_name)
        field_selector = Prompt.ask(f"Enter selector for '{field_name}'", default=default_selector)
        full_selector = f"{selectors['container']}:first-child {field_selector}"
        count = await get_element_count(page, full_selector)
        print_selector_status(count, field_name)
        if count > 0:
            selectors["fields"][field_name] = field_selector

    # 3. Find the pagination selector
    print("\n[bold]Finally, find the selector for the 'Next Page' link.[/bold]")
    pagination_selector = Prompt.ask("Enter selector for the pagination link (or press Enter to skip)", default=selectors.get("pagination"))
    if pagination_selector:
        count = await get_element_count(page, pagination_selector)
        print_selector_status(count, "Pagination")
        selectors["pagination"] = pagination_selector
    else:
        selectors["pagination"] = None

    return selectors

async def selector_finder_flow():
    """Main logic flow for finding and saving selectors."""
    console = Console()
    console.print(Panel("[bold cyan]Interactive Selector Finder[/bold cyan]", expand=False))

    config = get_config()
    selectors_config = config.get("selectors", {})

    if not selectors_config:
        console.print("[bold yellow]No selectors found in config.yaml.[/bold yellow]")
        console.print("Please add a new site configuration manually to your config.yaml before running this tool.")
        return

    existing_sites = list(selectors_config.keys())
    action = Prompt.ask("Which site's selectors would you like to update?", choices=existing_sites)

    site_name = action
    existing_selectors = config["selectors"].get(site_name)

    url = Prompt.ask(f"Enter the URL to inspect for '{site_name}'")

    async with PlaywrightBrowser(headless=False) as browser:
        await browser.navigate(url)
        page = browser.page
        if not page:
            console.print("[bold red]Failed to load the page.[/bold red]")
            return
        
        new_selectors = await find_selectors_for_site(page, existing_selectors)

    # Display and save the results
    console.print("\n[bold green]Selector discovery complete! Here is the updated configuration:[/bold green]")
    output_yaml = yaml.dump({site_name: new_selectors}, indent=2, sort_keys=False)
    console.print(f"\n{output_yaml}")

    if Confirm.ask(f"Do you want to save this configuration for '{site_name}' to your config.yaml?", default=True):
        config["selectors"][site_name] = new_selectors
        save_config(config)
        console.print(f"[bold green]Configuration for '{site_name}' saved successfully![/bold green]")
    else:
        console.print("Configuration not saved. You can copy it manually.")

def main():
    """Run the interactive selector finder tool."""
    asyncio.run(selector_finder_flow())

if __name__ == "__main__":
    typer.run(main)
