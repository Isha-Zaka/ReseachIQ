import unittest
from unittest.mock import patch
from app.graph import build_graph
from app.schemas import (ResearchTask, ResearchPlan, WorkerOutput, ClaimDraft,
                         EvidenceReference, VerificationResult, ReportOutline)


def task(name):
    return ResearchTask(title=name, objective=name, questions=['What is supported?'])


class FakeWorker:
    def __init__(self, registry, source_scope="web"): self.registry = registry
    def invoke(self, inputs, config):
        record = self.registry.add('https://example.org/docs', 'Example', 'The system supports versioned records.', 'extract')
        return {'structured_response': WorkerOutput(claims=[ClaimDraft(statement='The system supports versioned records.', references=[EvidenceReference(evidence_id=record.evidence_id, quote='supports versioned records')])], unanswered_questions=[])}


class FakeVerifier:
    def __init__(self, review): self.review = review
    def invoke(self, inputs, config): return {'structured_response': self.review}


class FakeModel:
    def with_structured_output(self, *args, **kwargs): return self
    def invoke(self, inputs):
        # Intentionally invalid outline: renderer must fall back safely.
        return ReportOutline(summary_claim_ids=['bad'], ordered_claim_ids=['bad'])


class GraphTest(unittest.TestCase):
    def test_follow_up_and_approved_claims_only(self):
        plan = ResearchPlan(tasks=[task('A'), task('B')])
        reviews = [VerificationResult(verdict='needs_research', approved_claim_ids=['C-1-1'], evidence_notes='Needs additional source', gaps=['More detail'], follow_up_tasks=[task('C')]),
                   VerificationResult(verdict='ready', approved_claim_ids=['C-1-1','C-3-1'], evidence_notes='Reviewed', gaps=[], follow_up_tasks=[])]
        with patch('app.graph.create_research_plan', return_value=plan), patch('app.graph.create_research_agent', side_effect=FakeWorker), patch('app.graph.create_verification_agent', side_effect=[FakeVerifier(r) for r in reviews]), patch('app.graph.get_model', return_value=FakeModel()):
            result = build_graph().invoke({'research_query':'Research system','findings':[]}, config={'max_concurrency':3,'recursion_limit':30})
        self.assertEqual(sorted(f.task_id for f in result['findings']), [1,2,3])
        self.assertEqual(result['revision_round'], 1)
        self.assertEqual(result['report_status'], 'reviewed')
        self.assertIn('1 candidate claim(s) omitted', result['final_report'])
        self.assertEqual(result['final_report'].count('](<https://example.org/docs>)'), 1)

    def test_unknown_approval_fails_closed(self):
        review = VerificationResult(verdict='ready', approved_claim_ids=['invented'], evidence_notes='Review', gaps=[], follow_up_tasks=[])
        with patch('app.graph.create_research_plan', return_value=ResearchPlan(tasks=[task('A')])), patch('app.graph.create_research_agent', side_effect=FakeWorker), patch('app.graph.create_verification_agent', return_value=FakeVerifier(review)):
            result = build_graph().invoke({'research_query':'Research system','findings':[]})
        self.assertEqual(result['report_status'], 'partial')
        self.assertIn('No approved claims available', result['final_report'])

if __name__ == '__main__': unittest.main()
