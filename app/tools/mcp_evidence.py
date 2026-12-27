"""Validate MCP output and capture metadata, never model-authored source URLs."""
from pydantic import BaseModel, Field
from mcp_servers.crossref_data import record_url


class Publication(BaseModel):
    doi: str = Field(max_length=512)
    title: str = Field(min_length=1, max_length=2000)
    venue: str = Field(max_length=1000)
    year: int | None = Field(ge=1000, le=3000)
    type: str = Field(max_length=100)


class PublicationResult(BaseModel):
    records: list[Publication] = Field(max_length=5)


def capture_publications(payload, registry):
    parsed = PublicationResult.model_validate(payload)
    # Validate the entire result before registering anything.
    rows = [(item, record_url(item.doi)) for item in parsed.records]
    evidence = []
    for item, url in rows:
        text = (f'Title: {item.title}\nDOI: {item.doi}\n'
                f'Journal/venue: {item.venue}\nPublication year: {item.year or "Unknown"}\n'
                f'Publication type: {item.type}')
        record = registry.add(url, f'Crossref metadata: {item.title}', text, 'metadata')
        evidence.append(record.model_dump())
    return {'evidence': evidence, 'scope': 'Bibliographic metadata only; not article findings or full text.'}
