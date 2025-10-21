"""Tests for utility functions."""

import json
import os
import tempfile
from pathlib import Path

import pytest

from agentscout.core.utils import (
    normalize_domain,
    save_jsonl,
    load_jsonl,
    save_csv,
    load_csv,
    dedupe_companies,
)


def test_normalize_domain():
    """Test domain normalization."""
    # Test with various URL formats
    assert normalize_domain("https://www.example.com") == "example.com"
    assert normalize_domain("http://example.co.uk/page") == "example.co.uk"
    assert normalize_domain("www.subdomain.example.org") == "example.org"
    assert normalize_domain("example.net") == "example.net"
    
    # Test with empty input
    assert normalize_domain("") == ""
    assert normalize_domain(None) == ""


def test_save_load_jsonl():
    """Test saving and loading JSONL files."""
    # Create test data
    test_data = [
        {"name": "Company 1", "domain": "company1.com"},
        {"name": "Company 2", "domain": "company2.com"},
    ]
    
    # Create a temporary file
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_file = Path(temp_dir) / "test.jsonl"
        
        # Save data
        save_jsonl(test_data, temp_file)
        
        # Check that the file exists
        assert temp_file.exists()
        
        # Load data
        loaded_data = load_jsonl(temp_file)
        
        # Check that the loaded data matches the original
        assert len(loaded_data) == len(test_data)
        assert loaded_data[0]["name"] == test_data[0]["name"]
        assert loaded_data[1]["domain"] == test_data[1]["domain"]


def test_save_load_csv():
    """Test saving and loading CSV files."""
    # Create test data
    test_data = [
        {"name": "Company 1", "domain": "company1.com"},
        {"name": "Company 2", "domain": "company2.com"},
    ]
    
    # Create a temporary file
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_file = Path(temp_dir) / "test.csv"
        
        # Save data
        save_csv(test_data, temp_file)
        
        # Check that the file exists
        assert temp_file.exists()
        
        # Load data
        loaded_data = load_csv(temp_file)
        
        # Check that the loaded data matches the original
        assert len(loaded_data) == len(test_data)
        assert loaded_data[0]["name"] == test_data[0]["name"]
        assert loaded_data[1]["domain"] == test_data[1]["domain"]


def test_dedupe_companies():
    """Test company deduplication."""
    # Create test data with duplicates
    test_data = [
        {"domain": "example.com", "company_name": "Example Inc", "size_band": "10-49"},
        {"domain": "example.com", "company_name": "Example Inc", "country": "US"},
        {"domain": "another.com", "company_name": "Another Co", "size_band": "50-249"},
    ]
    
    # Deduplicate
    deduped = dedupe_companies(test_data)
    
    # Check results
    assert len(deduped) == 2  # Two unique domains
    
    # Find the example.com company
    example_company = next(c for c in deduped if c["domain"] == "example.com")
    
    # It should have both size_band and country fields
    assert "size_band" in example_company
    assert "country" in example_company
