"""Crossref read-only data access and metadata normalization."""
import re
from urllib.parse import quote

BASE_URL = 'https://api.crossref.org/works'
DOI_PATTERN = re.compile(r'10\.\d{4,9}/[^\s<>\\]+', re.I)


def clean_doi(value: str) -> str:
    value = value.strip()
    if len(value) > 512 or not DOI_PATTERN.fullmatch(value):
        raise ValueError('Expected a DOI such as 10.1234/example')
    return value.lower()


def record_url(doi: str) -> str:
    return f'{BASE_URL}/{quote(clean_doi(doi), safe="/")}'


def normalize_record(item: dict) -> dict:
    doi = clean_doi(item['DOI'])
    title = (item.get('title') or [''])[0]
    venue = (item.get('container-title') or [''])[0]
    issued = (item.get('issued') or {}).get('date-parts') or [[]]
    year = issued[0][0] if issued[0] else None
    return {'doi': doi, 'title': title, 'venue': venue,
            'year': year, 'type': item.get('type') or ''}
