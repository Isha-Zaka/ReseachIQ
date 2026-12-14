import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from pydantic import ValidationError
from app.config import MAX_REVISION_ROUNDS
from app.graph import build_graph
from app.schemas import ResearchPlan, ResearchTask, VerificationResult


def task(name):
    return ResearchTask(title=name, objective=f"Research {name}", questions=[f"What about {name}?"])


def review(verdict):
    return VerificationResult(
        verdict=verdict, evidence_notes="Mock evidence review",
        gaps=[] if verdict == "ready" else ["Missing pricing evidence"],
        follow_up_tasks=[task("Pricing follow-up")] if verdict == "needs_research" else [],
    )


class ResearchGraphTest(unittest.TestCase):
    def run_graph(self, reviews, tasks=None, barrier=None):
        prompts = []
        lock = threading.Lock()
        plan = ResearchPlan(tasks=tasks or [task("Initial")])

        class FakeWorker:
            def invoke(self, inputs, config):
                with lock:
                    prompts.append(inputs["messages"][0]["content"])
                if barrier:
                    barrier.wait()
                return {"messages": [SimpleNamespace(text="Mock findings")]}

        verifier = SimpleNamespace(invoke=unittest.mock.Mock(
            side_effect=[{"structured_response": item} for item in reviews]
        ))
        model = SimpleNamespace(invoke=unittest.mock.Mock(return_value=SimpleNamespace(text="Mock report")))
        with patch("app.graph.create_research_plan", return_value=plan), \
             patch("app.graph.create_research_agent", side_effect=FakeWorker), \
             patch("app.graph.create_verification_agent", return_value=verifier), \
             patch("app.graph.get_model", return_value=model):
            result = build_graph().invoke(
                {"research_query": "Compare topics", "findings": []},
                config={"max_concurrency": 3, "recursion_limit": 30},
            )
        self.assertEqual(model.invoke.call_count, 1)
        self.assertEqual(verifier.invoke.call_count, len(reviews))
        return result, prompts, verifier

    def test_ready_after_parallel_workers(self):
        result, prompts, _ = self.run_graph(
            [review("ready")], [task(f"Topic {i}") for i in range(1, 4)],
            threading.Barrier(3, timeout=10),
        )
        self.assertEqual(sorted(f.task_id for f in result["findings"]), [1, 2, 3])
        self.assertEqual(result["revision_round"], 0)
        self.assertEqual(result["report_status"], "reviewed")
        for i in range(1, 4):
            matches = [p for p in prompts if f'"title": "Topic {i}"' in p]
            self.assertEqual(len(matches), 1)
            for other in set(range(1, 4)) - {i}:
                self.assertNotIn(f'"title": "Topic {other}"', matches[0])

    def test_follow_up_then_ready(self):
        result, prompts, verifier = self.run_graph([review("needs_research"), review("ready")])
        self.assertEqual(result["revision_round"], 1)
        self.assertEqual(sorted(f.task_id for f in result["findings"]), [1, 2])
        self.assertEqual(len(prompts), 2)
        self.assertEqual(result["report_status"], "reviewed")
        final_context = verifier.invoke.call_args.args[0]["messages"][0]["content"]
        self.assertIn("Initial", final_context)
        self.assertIn("Pricing follow-up", final_context)

    def test_budget_exhaustion_returns_partial_report(self):
        reviews = [review("needs_research") for _ in range(MAX_REVISION_ROUNDS + 1)]
        result, prompts, _ = self.run_graph(reviews)
        self.assertEqual(result["revision_round"], MAX_REVISION_ROUNDS)
        self.assertEqual(len(prompts), MAX_REVISION_ROUNDS + 1)
        self.assertEqual(result["report_status"], "partial")
        self.assertIn("Maximum follow-up research rounds reached", result["final_report"])
        self.assertIn("Missing pricing evidence", result["final_report"])

    def test_incomplete_stops_without_retry(self):
        result, prompts, _ = self.run_graph([review("incomplete")])
        self.assertEqual(len(prompts), 1)
        self.assertEqual(result["report_status"], "partial")

    def test_inconsistent_verdict_is_rejected(self):
        with self.assertRaises(ValidationError):
            VerificationResult(verdict="ready", evidence_notes="Review", gaps=["Missing"], follow_up_tasks=[])


if __name__ == "__main__":
    unittest.main()
