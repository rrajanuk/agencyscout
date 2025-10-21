"""Tests for title detection functionality."""

import pytest

from agentscout.core.titles import (
    is_founder_title,
    get_title_priority,
    extract_persons_with_founder_titles,
    normalize_title,
    deduplicate_persons,
)


def test_is_founder_title():
    """Test founder title detection."""
    # Positive cases
    assert is_founder_title("Founder")
    assert is_founder_title("Co-Founder")
    assert is_founder_title("CEO")
    assert is_founder_title("Owner")
    assert is_founder_title("Managing Director")
    assert is_founder_title("Principal")
    assert is_founder_title("Partner")
    assert is_founder_title("Director")
    assert is_founder_title("President")
    
    # Mixed case and context
    assert is_founder_title("John Smith, Founder")
    assert is_founder_title("CHIEF EXECUTIVE OFFICER (CEO)")
    assert is_founder_title("Co-Founder & Creative Director")
    
    # Negative cases
    assert not is_founder_title("Developer")
    assert not is_founder_title("Designer")
    assert not is_founder_title("Marketing Manager")
    assert not is_founder_title("")
    assert not is_founder_title(None)


def test_get_title_priority():
    """Test title priority scoring."""
    # Check relative priorities
    assert get_title_priority("Founder") > get_title_priority("Director")
    assert get_title_priority("CEO") > get_title_priority("Partner")
    assert get_title_priority("Co-Founder") == get_title_priority("Founder")
    
    # Check specific scores
    assert get_title_priority("Founder") == 5
    assert get_title_priority("CEO") == 4
    assert get_title_priority("Managing Director") == 3
    assert get_title_priority("Partner") == 2
    assert get_title_priority("Director") == 1
    
    # Non-matching titles
    assert get_title_priority("Developer") == 0
    assert get_title_priority("") == 0
    assert get_title_priority(None) == 0


def test_extract_persons_with_founder_titles():
    """Test extracting persons with founder titles."""
    # Create test data
    persons = [
        {"name": "John Smith", "title": "Founder & CEO"},
        {"name": "Jane Doe", "title": "Co-Founder"},
        {"name": "Bob Johnson", "title": "CTO"},
        {"name": "Alice Brown", "title": "Marketing Director"},
        {"name": "Charlie Wilson", "title": "Developer"},
    ]
    
    # Extract founders
    founders = extract_persons_with_founder_titles(persons)
    
    # Check results
    assert len(founders) == 3  # John, Jane, and Alice
    
    # Check that they're in the right order (by confidence/priority)
    assert founders[0]["name"] == "John Smith"
    assert founders[1]["name"] == "Jane Doe"
    assert founders[2]["name"] == "Alice Brown"
    
    # Check confidence values
    assert founders[0]["confidence"] > founders[2]["confidence"]


def test_normalize_title():
    """Test title normalization."""
    assert normalize_title("co-founder") == "Co-Founder"
    assert normalize_title("CEO") == "CEO"
    assert normalize_title("chief executive officer") == "CEO"
    assert normalize_title("managing director") == "Managing Director"
    assert normalize_title("  founder  ") == "founder"
    assert normalize_title("") == ""
    assert normalize_title(None) == ""


def test_deduplicate_persons():
    """Test person deduplication."""
    # Create test data with duplicates
    persons = [
        {"name": "John Smith", "title": "Founder", "confidence": 0.9},
        {"name": "John Smith", "title": "CEO", "confidence": 0.8},
        {"name": "Jane Doe", "title": "Co-Founder", "confidence": 0.85},
    ]
    
    # Deduplicate
    deduped = deduplicate_persons(persons)
    
    # Check results
    assert len(deduped) == 2  # Two unique names
    
    # Should keep the higher confidence version
    john = next(p for p in deduped if p["name"] == "John Smith")
    assert john["title"] == "Founder"
    assert john["confidence"] == 0.9
