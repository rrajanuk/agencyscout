"""HTML parsing utilities using lxml and BeautifulSoup."""

import logging
import re
from typing import Dict, List, Optional, Set, Tuple, Union
from urllib.parse import urljoin, urlparse

import lxml.html
from bs4 import BeautifulSoup
import trafilatura

logger = logging.getLogger(__name__)


def parse_html_lxml(html: str) -> Optional[lxml.html.HtmlElement]:
    """
    Parse HTML using lxml.
    
    Args:
        html: HTML string to parse
        
    Returns:
        Parsed HTML element or None if parsing failed
    """
    try:
        return lxml.html.fromstring(html)
    except Exception as e:
        logger.error(f"Error parsing HTML with lxml: {e}")
        return None


def parse_html_bs4(html: str, parser: str = "html.parser") -> Optional[BeautifulSoup]:
    """
    Parse HTML using BeautifulSoup.
    
    Args:
        html: HTML string to parse
        parser: Parser to use
        
    Returns:
        Parsed BeautifulSoup object or None if parsing failed
    """
    try:
        return BeautifulSoup(html, parser)
    except Exception as e:
        logger.error(f"Error parsing HTML with BeautifulSoup: {e}")
        return None


def extract_clean_text(html: str) -> str:
    """
    Extract clean text from HTML using trafilatura.
    
    Args:
        html: HTML string to extract text from
        
    Returns:
        Extracted text
    """
    try:
        text = trafilatura.extract(html, include_tables=False, include_images=False, include_links=False)
        if text:
            return text
        # Fallback to simple extraction if trafilatura fails
        return extract_text_bs4(html)
    except Exception as e:
        logger.error(f"Error extracting text with trafilatura: {e}")
        return extract_text_bs4(html)


def extract_text_bs4(html: str) -> str:
    """
    Extract text from HTML using BeautifulSoup.
    
    Args:
        html: HTML string to extract text from
        
    Returns:
        Extracted text
    """
    try:
        soup = parse_html_bs4(html)
        if soup:
            # Remove script and style elements
            for script in soup(["script", "style", "noscript", "iframe", "head"]):
                script.extract()
            
            # Get text
            text = soup.get_text(separator=" ", strip=True)
            
            # Remove extra whitespace
            text = re.sub(r'\s+', ' ', text).strip()
            return text
        return ""
    except Exception as e:
        logger.error(f"Error extracting text with BeautifulSoup: {e}")
        return ""


def extract_links(
    html: str,
    base_url: str,
    internal_only: bool = False,
    path_contains: Optional[List[str]] = None,
) -> List[str]:
    """
    Extract links from HTML.
    
    Args:
        html: HTML string to extract links from
        base_url: Base URL for resolving relative links
        internal_only: Only return links to the same domain
        path_contains: Only return links whose path contains one of these strings
        
    Returns:
        List of extracted links
    """
    links = []
    base_domain = urlparse(base_url).netloc
    
    try:
        root = parse_html_lxml(html)
        if root is None:
            return links
        
        for a_tag in root.xpath("//a[@href]"):
            href = a_tag.get("href", "").strip()
            if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
                continue
            
            # Resolve relative URLs
            full_url = urljoin(base_url, href)
            parsed_url = urlparse(full_url)
            
            # Filter internal links if requested
            if internal_only and parsed_url.netloc != base_domain:
                continue
            
            # Filter by path if requested
            if path_contains:
                if not any(substr in parsed_url.path.lower() for substr in path_contains):
                    continue
            
            links.append(full_url)
        
        return list(set(links))  # Remove duplicates
    
    except Exception as e:
        logger.error(f"Error extracting links: {e}")
        return links


def find_about_team_pages(html: str, base_url: str) -> List[str]:
    """
    Find links to about/team/leadership pages.
    
    Args:
        html: HTML string to search in
        base_url: Base URL for resolving relative links
        
    Returns:
        List of URLs to about/team pages
    """
    about_keywords = ["about", "team", "leadership", "management", "people", "staff", "founders", "executives"]
    
    # Look for links containing these keywords
    links = extract_links(html, base_url, internal_only=True)
    about_links = []
    
    for link in links:
        parsed = urlparse(link)
        path_lower = parsed.path.lower()
        
        # Check if the path contains any of the keywords
        if any(keyword in path_lower for keyword in about_keywords):
            about_links.append(link)
    
    return about_links


def extract_meta_tags(html: str) -> Dict[str, str]:
    """
    Extract meta tags from HTML.
    
    Args:
        html: HTML string to extract meta tags from
        
    Returns:
        Dictionary of meta tags
    """
    meta_tags = {}
    
    try:
        root = parse_html_lxml(html)
        if root is None:
            return meta_tags
        
        # Extract standard meta tags
        for meta in root.xpath("//meta"):
            name = meta.get("name", "")
            property_name = meta.get("property", "")
            content = meta.get("content", "")
            
            if name and content:
                meta_tags[name] = content
            elif property_name and content:
                meta_tags[property_name] = content
        
        # Extract title
        title = root.xpath("//title/text()")
        if title:
            meta_tags["title"] = title[0]
        
        return meta_tags
    
    except Exception as e:
        logger.error(f"Error extracting meta tags: {e}")
        return meta_tags


def extract_person_cards(html: str) -> List[Dict[str, str]]:
    """
    Extract person cards from HTML (common pattern on team/about pages).
    
    Args:
        html: HTML string to extract person cards from
        
    Returns:
        List of person dictionaries with name and title
    """
    persons = []
    
    try:
        soup = parse_html_bs4(html)
        if not soup:
            return persons
        
        # Common patterns for team/person cards
        # Pattern 1: div/li with class containing "team", "member", "person", etc.
        team_containers = soup.select(
            'div[class*="team"], div[class*="member"], div[class*="person"], '
            'li[class*="team"], li[class*="member"], li[class*="person"], '
            'div[class*="staff"], div[class*="employee"], '
            'article[class*="team"], article[class*="member"], article[class*="person"]'
        )
        
        for container in team_containers:
            person = {}
            
            # Look for name in headings
            name_elem = container.select_one('h1, h2, h3, h4, h5, h6, [class*="name"]')
            if name_elem:
                person["name"] = name_elem.get_text(strip=True)
            
            # Look for title/role
            title_elem = container.select_one(
                '[class*="title"], [class*="role"], [class*="position"], '
                '[class*="job"], p, [class*="designation"]'
            )
            if title_elem and title_elem != name_elem:
                person["title"] = title_elem.get_text(strip=True)
            
            if person.get("name"):
                persons.append(person)
        
        # If no structured cards found, try to find name-title pairs
        if not persons:
            # Look for headings followed by paragraphs
            headings = soup.select('h1, h2, h3, h4, h5, h6')
            for heading in headings:
                name = heading.get_text(strip=True)
                next_elem = heading.find_next_sibling()
                if next_elem and next_elem.name in ['p', 'div', 'span']:
                    title = next_elem.get_text(strip=True)
                    if name and title:
                        persons.append({"name": name, "title": title})
        
        return persons
    
    except Exception as e:
        logger.error(f"Error extracting person cards: {e}")
        return persons
