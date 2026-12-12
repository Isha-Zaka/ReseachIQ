import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.graph import build_graph
from app.schemas import ResearchPlan, ResearchTask


class ParallelResearchTest(unittest.TestCase):
    def test_three_independent_workers_join_once(self):
        plan = ResearchPlan(tasks=[
            ResearchTask(title=f"Topic {i}", objective=f"Research topic {i}",
                         questions=[f"Question {i}?"])
            for i in range(1, 4)
        ])
        # All three must reach the barrier to demonstrate overlap.
        barrier = threading.Barrier(3, timeout=10)
        lock = threading.Lock()
        prompts = []
        synthesis_inputs = []

        class FakeAgent:
            def invoke(self, inputs, config):
                prompt = inputs["messages"][0]["content"]
                with lock:
                    prompts.append(prompt)
                barrier.wait()
                return {"messages": [SimpleNamespace(text="Mock finding")]}

        class FakeModel:
            def invoke(self, inputs):
                synthesis_inputs.append(inputs)
                return SimpleNamespace(text="Mock final report")

        with patch("app.graph.create_research_plan", return_value=plan), \
             patch("app.graph.create_research_agent", side_effect=FakeAgent) as factory, \
             patch("app.graph.get_model", return_value=FakeModel()):
            result = build_graph().invoke(
                {"research_query": "Compare topics", "findings": []},
                config={"max_concurrency": 3, "recursion_limit": 30},
            )

        self.assertEqual(factory.call_count, 3)
        self.assertEqual(sorted(f.task_id for f in result["findings"]), [1, 2, 3])
        self.assertEqual(len(synthesis_inputs), 1)
        self.assertEqual(result["final_report"], "Mock final report")
        for i in range(1, 4):
            matching = [p for p in prompts if f'"title": "Topic {i}"' in p]
            self.assertEqual(len(matching), 1)
            for other in set(range(1, 4)) - {i}:
                self.assertNotIn(f'"title": "Topic {other}"', matching[0])


if __name__ == "__main__":
    unittest.main()
