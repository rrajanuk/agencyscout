"""JSON-LD extraction and parsing utilities using extruct."""

import json
import logging
from typing import Any, Dict, List, Optional, Union

import extruct
from w3lib.html import get_base_url

logger = logging.getLogger(__name__)


def extract_jsonld(html: str, url: str) -> List[Dict[str, Any]]:
    """
    Extract JSON-LD data from HTML.
    
    Args:
        html: HTML string to extract JSON-LD from
        url: URL of the page (for resolving relative URLs)
        
    Returns:
        List of JSON-LD objects
    """
    try:
        base_url = get_base_url(html, url)
        data = extruct.extract(
            html,
            base_url=base_url,
            syntaxes=['json-ld'],
            uniform=True,
        )
        
        return data.get('json-ld', [])
    except Exception as e:
        logger.error(f"Error extracting JSON-LD: {e}")
        return []


def find_organization_data(jsonld_data: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    Find Organization data in JSON-LD.
    
    Args:
        jsonld_data: List of JSON-LD objects
        
    Returns:
        Organization data or None if not found
    """
    for item in jsonld_data:
        if item.get('@type') in ['Organization', 'Corporation', 'LocalBusiness', 'Company']:
            return item
        
        # Check for nested Organization
        if isinstance(item.get('publisher'), dict) and item['publisher'].get('@type') == 'Organization':
            return item['publisher']
    
    return None


def find_person_data(jsonld_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Find Person data in JSON-LD.
    
    Args:
        jsonld_data: List of JSON-LD objects
        
    Returns:
        List of Person objects
    """
    persons = []
    
    for item in jsonld_data:
        # Direct Person objects
        if item.get('@type') == 'Person':
            persons.append(item)
        
        # Persons in founder property
        if isinstance(item.get('founder'), dict) and item['founder'].get('@type') == 'Person':
            persons.append(item['founder'])
        elif isinstance(item.get('founder'), list):
            for founder in item['founder']:
                if isinstance(founder, dict) and founder.get('@type') == 'Person':
                    persons.append(founder)
        
        # Persons in employee property
        if isinstance(item.get('employee'), dict) and item['employee'].get('@type') == 'Person':
            persons.append(item['employee'])
        elif isinstance(item.get('employee'), list):
            for employee in item['employee']:
                if isinstance(employee, dict) and employee.get('@type') == 'Person':
                    persons.append(employee)
        
        # Persons in member property
        if isinstance(item.get('member'), dict) and item['member'].get('@type') == 'Person':
            persons.append(item['member'])
        elif isinstance(item.get('member'), list):
            for member in item['member']:
                if isinstance(member, dict) and member.get('@type') == 'Person':
                    persons.append(member)
    
    return persons


def extract_founder_from_jsonld(jsonld_data: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    """
    Extract founder information from JSON-LD data.
    
    Args:
        jsonld_data: List of JSON-LD objects
        
    Returns:
        List of founder dictionaries with name and title
    """
    founders = []
    
    # Find organization data
    org_data = find_organization_data(jsonld_data)
    
    # Extract founder information from organization
    if org_data:
        # Check for founder property
        if isinstance(org_data.get('founder'), dict):
            founder = org_data['founder']
            name = founder.get('name', '')
            job_title = founder.get('jobTitle', '')
            if name:
                founders.append({
                    'name': name,
                    'title': job_title,
                    'extraction_method': 'json-ld-founder',
                    'confidence': 0.95,
                })
        elif isinstance(org_data.get('founder'), list):
            for founder in org_data['founder']:
                if isinstance(founder, dict):
                    name = founder.get('name', '')
                    job_title = founder.get('jobTitle', '')
                    if name:
                        founders.append({
                            'name': name,
                            'title': job_title,
                            'extraction_method': 'json-ld-founder',
                            'confidence': 0.95,
                        })
    
    # Find all persons
    persons = find_person_data(jsonld_data)
    
    # Check each person for founder/CEO/owner indicators
    for person in persons:
        name = person.get('name', '')
        job_title = person.get('jobTitle', '')
        
        if not name:
            continue
        
        # If already found as explicit founder, skip
        if any(f['name'] == name and f['extraction_method'] == 'json-ld-founder' for f in founders):
            continue
        
        # Check job title for founder/CEO/owner indicators
        if job_title:
            job_title_lower = job_title.lower()
            if any(term in job_title_lower for term in ['founder', 'co-founder', 'ceo', 'owner', 'president', 'managing director']):
                founders.append({
                    'name': name,
                    'title': job_title,
                    'extraction_method': 'json-ld-job-title',
                    'confidence': 0.9,
                })
    
    return founders


def extract_company_info_from_jsonld(jsonld_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Extract company information from JSON-LD data.
    
    Args:
        jsonld_data: List of JSON-LD objects
        
    Returns:
        Dictionary of company information
    """
    company_info = {}
    
    # Find organization data
    org_data = find_organization_data(jsonld_data)
    
    if org_data:
        # Extract basic company information
        company_info['company_name'] = org_data.get('name', '')
        
        # Extract location information
        if isinstance(org_data.get('address'), dict):
            address = org_data['address']
            company_info['city'] = address.get('addressLocality', '')
            company_info['country'] = address.get('addressCountry', '')
        
        # Extract employee count if available
        if 'numberOfEmployees' in org_data:
            employees = org_data['numberOfEmployees']
            if isinstance(employees, dict) and 'value' in employees:
                company_info['size_band'] = str(employees['value'])
        
        # Extract industry/category
        if 'industry' in org_data:
            company_info['category'] = org_data['industry']
    
    return company_info
