"""Unit tests verifying AI algorithms and PEAS loop in StudyMind AI."""

import os
import tempfile
import unittest

from agent.cognitive_model import CognitiveModel
from agent.knowledge_graph import KnowledgeGraph
from agent.models import Topic
from agent.study_agent import SmartStudyAgent


class TestSmartStudyAgent(unittest.TestCase):
    """Test suite for KnowledgeGraph, CognitiveModel, UtilityPlanner, and NLP Coach."""

    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "test_study.db")
        self.agent = SmartStudyAgent(db_path=self.db_path)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_ebbinghaus_forgetting_curve_decays_monotonically(self) -> None:
        series = CognitiveModel.forgetting_curve_series(stability_days=4.0, horizon_days=10)
        self.assertEqual(len(series), 11)
        self.assertEqual(series[0]["retention"], 100.0)
        for i in range(len(series) - 1):
            self.assertGreater(series[i]["retention"], series[i + 1]["retention"])

    def test_sm2_and_bayesian_learning_increases_mastery_on_success(self) -> None:
        m, s, ef, reps, next_rev = CognitiveModel.update_spaced_repetition(
            mastery=0.40,
            stability_days=2.0,
            ease_factor=2.5,
            repetitions=0,
            performance_score=0.95,
            current_date="2026-12-07",
        )
        self.assertGreater(m, 0.40)
        self.assertGreater(s, 2.0)
        self.assertEqual(reps, 1)
        self.assertEqual(next_rev, "2026-12-08")

    def test_sm2_lapse_resets_streak_and_reduces_stability(self) -> None:
        m, s, ef, reps, next_rev = CognitiveModel.update_spaced_repetition(
            mastery=0.70,
            stability_days=8.0,
            ease_factor=2.5,
            repetitions=3,
            performance_score=0.20,
            current_date="2026-12-07",
        )
        self.assertLess(m, 0.70)
        self.assertLess(s, 8.0)
        self.assertEqual(reps, 0)
        self.assertEqual(next_rev, "2026-12-08")

    def test_knowledge_graph_dag_valid_and_prerequisite_gating(self) -> None:
        topics = self.agent.db.get_topics()
        kg = KnowledgeGraph(topics)
        self.assertFalse(kg.has_cycle())
        order = kg.topological_order()
        self.assertEqual(len(order), len(topics))

        # Constraint Satisfaction & Adversarial Search depends on Heuristic Search (mastery 0.42 < 0.55)
        csp_topic = next(t for t in topics if "Adversarial Search" in t.title)
        met, unmet = kg.prerequisites_met(csp_topic.id)
        self.assertFalse(met)
        self.assertTrue(any("Heuristic Search" in u for u in unmet))

    def test_knowledge_graph_cycle_detection(self) -> None:
        t1 = Topic(
            id=1, subject_id=1, subject_name="AI", title="A",
            difficulty=2, estimated_hours=1.0, mastery=0.5,
            stability_days=2.0, ease_factor=2.5, repetitions=1,
            last_studied=None, next_review=None, prerequisites=[2],
        )
        t2 = Topic(
            id=2, subject_id=1, subject_name="AI", title="B",
            difficulty=2, estimated_hours=1.0, mastery=0.5,
            stability_days=2.0, ease_factor=2.5, repetitions=1,
            last_studied=None, next_review=None, prerequisites=[1],
        )
        kg = KnowledgeGraph([t1, t2])
        self.assertTrue(kg.has_cycle())

    def test_flask_api_endpoints(self) -> None:
        from app import app
        client = app.test_client()
        resp = client.get("/api/state?hours=4&energy=medium&mode=balanced")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIn("schedule", data)
        self.assertIn("evaluations", data)
        self.assertGreater(len(data["schedule"]), 0)

        coach_resp = client.post("/api/coach", json={"message": "What should I study today?"})
        self.assertEqual(coach_resp.status_code, 200)
        self.assertIn("reply", coach_resp.get_json())

    def test_peas_reason_and_act_schedule_respects_hours(self) -> None:
        perception = self.agent.perceive(available_hours=3.0, energy_level="medium", study_mode="balanced")
        state = self.agent.reason_and_act(perception)
        scheduled_hours = sum(b["duration_hours"] for b in state["schedule"])
        self.assertGreater(scheduled_hours, 0.0)
        self.assertLessEqual(scheduled_hours, 3.0)
        self.assertTrue(state["metrics"]["dag_valid"])

    def test_quiz_evaluation_updates_agent_memory(self) -> None:
        questions = self.agent.db.get_quiz_questions()
        self.assertGreater(len(questions), 0)
        q = questions[0]
        before = self.agent.db.get_topic(q.topic_id)
        result = self.agent.evaluate_quiz_answer(q.id, q.correct_index, confidence="high")
        self.assertTrue(result["is_correct"])
        after = self.agent.db.get_topic(q.topic_id)
        self.assertGreaterEqual(after.mastery, before.mastery)

    def test_nlp_coach_fatigue_adaptation(self) -> None:
        perception = self.agent.perceive(available_hours=5.0, energy_level="high", study_mode="balanced")
        resp = self.agent.ask_coach("I feel tired and only have 2 hours today", perception)
        self.assertEqual(resp["intent"], "fatigue_adapt")
        self.assertIn("suggested_perception", resp)
        self.assertEqual(resp["suggested_perception"]["energy_level"], "low")


if __name__ == "__main__":
    unittest.main()
