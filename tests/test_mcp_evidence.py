import unittest
from pydantic import ValidationError
from app.evidence import EvidenceRegistry
from app.tools.mcp_evidence import capture_publications
from app.tools.mcp_policy import allowed_tools
from app.tools.mcp_client import ScholarlyClient
from mcp_servers.crossref_data import normalize_record, record_url


class MCPTests(unittest.TestCase):
    def test_allowlist_and_scope(self):
        discovered = ['search_publications', 'lookup_publication', 'delete_records']
        self.assertEqual(allowed_tools(discovered, 'scholarly', True), {'search_publications', 'lookup_publication'})
        self.assertEqual(allowed_tools(discovered, 'web', True), set())
        self.assertEqual(allowed_tools(discovered, 'scholarly', False), set())

    def test_metadata_evidence(self):
        row = normalize_record({'DOI':'10.1234/test', 'title':['Study title'], 'container-title':['Journal'], 'issued':{'date-parts':[[2024]]}, 'type':'journal-article'})
        reg = EvidenceRegistry('worker-1')
        result = capture_publications({'records':[row]}, reg)
        self.assertEqual(len(reg.snapshot()), 1)
        self.assertEqual(reg.snapshot()[0].kind, 'metadata')
        self.assertEqual(reg.snapshot()[0].url, 'https://api.crossref.org/works/10.1234/test')
        self.assertIn('Publication year: 2024', result['evidence'][0]['text'])
        capture_publications({'records':[row]}, reg)
        self.assertEqual(len(reg.snapshot()), 1)

    def test_malformed_payload_rejected(self):
        reg = EvidenceRegistry('worker-1')
        with self.assertRaises(ValidationError):
            capture_publications({'records':[{'doi':'10.1234/test'}]}, reg)
        self.assertEqual(reg.snapshot(), [])

    def test_invalid_doi_rejected(self):
        with self.assertRaises(ValueError): record_url('https://untrusted.example')

    def test_client_rejects_unknown_tool_and_unsafe_endpoint(self):
        with self.assertRaises(ValueError): ScholarlyClient().call('delete_records', {})
        with self.assertRaises(ValueError): ScholarlyClient('http://untrusted.example/mcp')

    def test_registry_records_operational_notes(self):
        reg = EvidenceRegistry('worker-1')
        reg.note('MCP unavailable')
        self.assertEqual(reg.notes(), ['MCP unavailable'])

if __name__ == '__main__': unittest.main()
