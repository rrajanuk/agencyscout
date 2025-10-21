"""Role and title detection utilities."""

import logging
import re
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Regex pattern for founder/owner/CEO titles
FOUNDER_TITLE_PATTERN = r'\b(Founder|Co[-\s]?Founder|CEO|Owner|Managing\sDirector|Principal|Partner|Director|President)\b'
FOUNDER_TITLE_REGEX = re.compile(FOUNDER_TITLE_PATTERN, re.IGNORECASE)

# Priority scores for different title types
TITLE_PRIORITY = {
    'founder': 5,
    'co-founder': 5,
    'ceo': 4,
    'owner': 4,
    'managing director': 3,
    'principal': 2,
    'partner': 2,
    'director': 1,
    'president': 1,
}


def is_founder_title(title: str) -> bool:
    """
    Check if a title indicates a founder/owner/CEO.
    
    Args:
        title: The title to check
        
    Returns:
        True if the title indicates a founder/owner/CEO, False otherwise
    """
    return bool(FOUNDER_TITLE_REGEX.search(title))


def get_title_priority(title: str) -> int:
    """
    Get the priority score for a title.
    
    Args:
        title: The title to score
        
    Returns:
        Priority score (higher is more likely to be a founder)
    """
    if not title:
        return 0
    
    title_lower = title.lower()
    
    for key, score in TITLE_PRIORITY.items():
        if key in title_lower:
            return score
    
    return 0


def extract_persons_with_founder_titles(persons: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """
    Filter a list of persons to only include those with founder/owner/CEO titles.
    
    Args:
        persons: List of person dictionaries with name and title
        
    Returns:
        Filtered list of persons with founder/owner/CEO titles
    """
    founders = []
    
    for person in persons:
        name = person.get('name', '')
        title = person.get('title', '')
        
        if not name or not title:
            continue
        
        if is_founder_title(title):
            # Calculate confidence based on title priority
            priority = get_title_priority(title)
            confidence = min(0.5 + (priority * 0.1), 0.9)  # Scale from 0.6 to 0.9
            
            founders.append({
                'name': name,
                'title': title,
                'extraction_method': 'title-match',
                'confidence': confidence,
            })
    
    # Sort by confidence (highest first)
    founders.sort(key=lambda x: x.get('confidence', 0), reverse=True)
    
    return founders


def normalize_title(title: str) -> str:
    """
    Normalize a title by removing extra whitespace and standardizing common variations.
    
    Args:
        title: The title to normalize
        
    Returns:
        Normalized title
    """
    if not title:
        return ""
    
    # Remove extra whitespace
    title = re.sub(r'\s+', ' ', title).strip()
    
    # Standardize common variations
    title = re.sub(r'(?i)co[-\s]?founder', 'Co-Founder', title)
    title = re.sub(r'(?i)\bCEO\b', 'CEO', title)
    title = re.sub(r'(?i)chief\s+executive\s+officer', 'CEO', title)
    title = re.sub(r'(?i)managing\s+director', 'Managing Director', title)
    
    return title


def deduplicate_persons(persons: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """
    Deduplicate a list of persons by name.
    
    Args:
        persons: List of person dictionaries
        
    Returns:
        Deduplicated list of persons
    """
    if not persons:
        return []
    
    # Group by normalized name
    name_groups: Dict[str, List[Dict[str, str]]] = {}
    for person in persons:
        name = person.get('name', '').lower().strip()
        if name:
            if name not in name_groups:
                name_groups[name] = []
            name_groups[name].append(person)
    
    # For each name, keep the record with the highest confidence
    deduplicated = []
    for name, group in name_groups.items():
        if len(group) == 1:
            deduplicated.append(group[0])
        else:
            # Sort by confidence (highest first)
            sorted_group = sorted(group, key=lambda x: x.get('confidence', 0), reverse=True)
            deduplicated.append(sorted_group[0])
    
    # Sort by confidence (highest first)
    deduplicated.sort(key=lambda x: x.get('confidence', 0), reverse=True)
    
    return deduplicated
