import unittest
from app.evidence import EvidenceRegistry, validate_worker_output, merge_evidence
from app.schemas import WorkerOutput, ClaimDraft, EvidenceReference, ReportOutline
from app.report import render_report


class EvidenceTest(unittest.TestCase):
    def setUp(self):
        self.registry = EvidenceRegistry('worker-1')
        self.record = self.registry.add('https://example.org/docs#intro', 'Example',
                                        'The system supports versioned records.', 'extract')
        self.quote = 'supports versioned records'

    def output(self, eid, quote):
        return WorkerOutput(claims=[ClaimDraft(statement='The system supports versioned records.',
            references=[EvidenceReference(evidence_id=eid, quote=quote)])], unanswered_questions=[])

    def test_valid_claim_and_citation(self):
        finding = validate_worker_output(1, 'topic', self.output(self.record.evidence_id, self.quote), self.registry.snapshot())
        self.assertEqual(len(finding.claims), 1)
        outline = ReportOutline(summary_claim_ids=['C-1-1'], ordered_claim_ids=['C-1-1'])
        report = render_report(finding.claims, merge_evidence([finding]), outline, 'reviewed', [])
        self.assertIn('[1](#source-1)', report)
        self.assertIn('https://example.org/docs', report)
        self.assertEqual(report.count('](<https://example.org/docs>)'), 1)

    def test_hallucinated_evidence_id(self):
        finding = validate_worker_output(1, 'topic', self.output('invented', self.quote), self.registry.snapshot())
        self.assertFalse(finding.claims)
        self.assertTrue(finding.issues)

    def test_fabricated_quote(self):
        finding = validate_worker_output(1, 'topic', self.output(self.record.evidence_id, 'invented quotation'), self.registry.snapshot())
        self.assertFalse(finding.claims)

    def test_deduplication_and_distinct_excerpt(self):
        duplicate = self.registry.add('https://example.org/docs#other', 'Example', self.record.text, 'extract')
        self.assertEqual(duplicate.evidence_id, self.record.evidence_id)
        second = self.registry.add('https://example.org/docs', 'Example', 'Other retrieved information.', 'extract')
        self.assertEqual(second.source_id, self.record.source_id)
        self.assertNotEqual(second.evidence_id, self.record.evidence_id)
        self.assertEqual(len(self.registry.snapshot()), 2)

    def test_invalid_outline_falls_back(self):
        finding = validate_worker_output(1, 'topic', self.output(self.record.evidence_id, self.quote), self.registry.snapshot())
        outline = ReportOutline(summary_claim_ids=['fake'], ordered_claim_ids=['fake'])
        report = render_report(finding.claims, merge_evidence([finding]), outline, 'partial', ['Missing evidence'])
        self.assertIn('[1](#source-1)', report)
        self.assertNotIn('fake', report)
        self.assertIn('Missing evidence', report)

    def test_unknown_url_is_not_registered(self):
        self.assertFalse(self.registry.knows('https://example.org/new'))
        self.assertTrue(self.registry.knows('https://example.org/docs'))

if __name__ == '__main__':
    unittest.main()
