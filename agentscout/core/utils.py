"""Utility functions for domain normalization, CSV/JSON handling, and deduplication."""

import csv
import json
import logging
import os
import yaml
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Union

import tldextract

logger = logging.getLogger(__name__)


def normalize_domain(url: str) -> str:
    """
    Normalize a URL to its root domain (e.g., https://www.example.co.uk -> example.co.uk).
    
    Args:
        url: The URL to normalize
        
    Returns:
        The normalized domain
    """
    if not url:
        return ""
    
    # Handle cases where URL doesn't have a scheme
    if not url.startswith(("http://", "https://", "ftp://")):
        url = f"https://{url}"
    
    extracted = tldextract.extract(url)
    
    # Return domain + suffix (e.g., example.com)
    if extracted.domain and extracted.suffix:
        return f"{extracted.domain}.{extracted.suffix}"
    return ""


def save_jsonl(data: List[Dict[str, Any]], filepath: Path) -> None:
    """
    Save data as JSONL file.
    
    Args:
        data: List of dictionaries to save
        filepath: Path to save the JSONL file
    """
    filepath.parent.mkdir(parents=True, exist_ok=True)
    
    with open(filepath, "w", encoding="utf-8") as f:
        for item in data:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    
    logger.info(f"Saved {len(data)} records to {filepath}")


def load_jsonl(filepath: Path) -> List[Dict[str, Any]]:
    """
    Load data from a JSONL file.
    
    Args:
        filepath: Path to the JSONL file
        
    Returns:
        List of dictionaries loaded from the file
    """
    if not filepath.exists():
        logger.warning(f"File not found: {filepath}")
        return []
    
    data = []
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                try:
                    data.append(json.loads(line))
                except json.JSONDecodeError:
                    logger.error(f"Invalid JSON in {filepath}: {line}")
    
    logger.info(f"Loaded {len(data)} records from {filepath}")
    return data


def save_csv(data: List[Dict[str, Any]], filepath: Path, fieldnames: Optional[List[str]] = None) -> None:
    """
    Save data as CSV file.
    
    Args:
        data: List of dictionaries to save
        filepath: Path to save the CSV file
        fieldnames: Optional list of field names for the CSV header
    """
    if not data:
        logger.warning(f"No data to save to {filepath}")
        return
    
    filepath.parent.mkdir(parents=True, exist_ok=True)
    
    if not fieldnames:
        fieldnames = list(data[0].keys())
    
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(data)
    
    logger.info(f"Saved {len(data)} records to {filepath}")


def load_csv(filepath: Path) -> List[Dict[str, str]]:
    """
    Load data from a CSV file.
    
    Args:
        filepath: Path to the CSV file
        
    Returns:
        List of dictionaries loaded from the file
    """
    if not filepath.exists():
        logger.warning(f"File not found: {filepath}")
        return []
    
    with open(filepath, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        data = list(reader)
    
    logger.info(f"Loaded {len(data)} records from {filepath}")
    return data


def dedupe_companies(companies: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Deduplicate companies by domain, keeping the most complete record.
    
    Args:
        companies: List of company dictionaries
        
    Returns:
        Deduplicated list of companies
    """
    if not companies:
        return []
    
    # Group by normalized domain
    domain_groups: Dict[str, List[Dict[str, Any]]] = {}
    for company in companies:
        domain = company.get("domain", "")
        if domain:
            if domain not in domain_groups:
                domain_groups[domain] = []
            domain_groups[domain].append(company)
    
    # For each domain, keep the most complete record
    deduplicated = []
    for domain, group in domain_groups.items():
        if len(group) == 1:
            deduplicated.append(group[0])
        else:
            # Score each record by completeness (non-empty fields)
            scored_records = []
            for record in group:
                score = sum(1 for v in record.values() if v)
                scored_records.append((score, record))
            
            # Keep the record with the highest score
            best_record = max(scored_records, key=lambda x: x[0])[1]
            deduplicated.append(best_record)
    
    logger.info(f"Deduplicated {len(companies)} companies to {len(deduplicated)} unique domains")
    return deduplicated


def get_current_timestamp() -> str:
    """
    Get current timestamp in ISO format.
    
    Returns:
        Current timestamp in ISO format
    """
    return datetime.utcnow().isoformat()


def get_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Load configuration from config.yaml file.
    
    Args:
        config_path: Optional path to config file. If None, uses default location.
        
    Returns:
        Dictionary containing configuration values
    """
    if not config_path:
        # Default to config.yaml in the project root
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "config.yaml")
    
    try:
        with open(config_path, "r") as f:
            config = yaml.safe_load(f)
        logger.info(f"Loaded configuration from {config_path}")
        return config or {}
    except FileNotFoundError:
        logger.warning(f"Config file not found at {config_path}, using empty config")
        return {}
    except yaml.YAMLError as e:
        logger.error(f"Error parsing config file: {e}")
        return {}


def save_config(config: Dict[str, Any], config_path: Optional[str] = None) -> None:
    """
    Save configuration to config.yaml file.
    
    Args:
        config: Dictionary containing configuration values
        config_path: Optional path to config file. If None, uses default location.
    """
    if not config_path:
        # Default to config.yaml in the project root
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "config.yaml")
    
    # Create directory if it doesn't exist
    os.makedirs(os.path.dirname(config_path), exist_ok=True)
    
    try:
        with open(config_path, "w") as f:
            yaml.dump(config, f, default_flow_style=False)
        logger.info(f"Saved configuration to {config_path}")
    except Exception as e:
        logger.error(f"Error saving config file: {e}")
