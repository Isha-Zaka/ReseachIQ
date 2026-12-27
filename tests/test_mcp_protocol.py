import unittest
from app.tools.mcp_client import ScholarlyClient

class ProtocolTests(unittest.TestCase):
    def test_discovery_over_stdio(self):
        self.assertEqual(ScholarlyClient().discover(), {'search_publications', 'lookup_publication'})

if __name__ == '__main__': unittest.main()
