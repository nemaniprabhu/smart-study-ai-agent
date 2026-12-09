"""Main Smart Study Intelligent AI Agent implementing the PEAS Agent Loop."""

from dataclasses import asdict
from datetime import datetime
from typing import Dict, List, Optional

from agent.coach import StudyCoachNLP
from agent.cognitive_model import CognitiveModel
from agent.database import StudyDatabase
from agent.knowledge_graph import KnowledgeGraph
from agent.models import AgentPerception, ScheduledBlock, Subject, Topic, TopicEvaluation
from agent.planner import UtilityStudyPlanner


class SmartStudyAgent:
    """Autonomous Utility-Based & Learning AI Agent for Personalized Study Optimization."""

    def __init__(self, db_path: str = "data/study_agent.db") -> None:
        self.db = StudyDatabase(db_path)

    def perceive(
        self,
        available_hours: float = 4.0,
        energy_level: str = "medium",
        study_mode: str = "balanced",
        preferred_subject_id: Optional[int] = None,
        current_date: Optional[str] = None,
    ) -> AgentPerception:
        """SENSORS: Capture environment parameters and current academic date."""
        today = current_date or datetime.now().strftime("%Y-%m-%d")
        clean_energy = energy_level if energy_level in ("low", "medium", "high") else "medium"
        clean_mode = study_mode if study_mode in ("balanced", "exam_crunch", "revision") else "balanced"
        return AgentPerception(
            current_date=today,
            available_hours=max(0.5, min(12.0, float(available_hours))),
            energy_level=clean_energy,
            study_mode=clean_mode,
            preferred_subject_id=preferred_subject_id,
        )

    def reason_and_act(self, perception: AgentPerception) -> Dict[str, object]:
        """REASON -> ACT: Evaluate utility, resolve DAG constraints, and generate optimal plan."""
        subjects: List[Subject] = self.db.get_subjects()
        subjects_by_id: Dict[int, Subject] = {s.id: s for s in subjects}
        topics: List[Topic] = self.db.get_topics()

        kg = KnowledgeGraph(topics)
        evaluations: List[TopicEvaluation] = UtilityStudyPlanner.evaluate_topics(
            topics=topics,
            subjects_by_id=subjects_by_id,
            kg=kg,
            perception=perception,
        )
        schedule: List[ScheduledBlock] = UtilityStudyPlanner.generate_schedule(
            topics=topics,
            subjects_by_id=subjects_by_id,
            evaluations=evaluations,
            perception=perception,
        )

        # Compute overall Exam Readiness Index (weighted by mastery & retention)
        if evaluations:
            eval_map = {e.topic_id: e for e in evaluations}
            readiness_scores = [
                (0.65 * t.mastery + 0.35 * eval_map[t.id].retention) * 100.0
                for t in topics
            ]
            overall_readiness = round(sum(readiness_scores) / len(readiness_scores), 1)
        else:
            overall_readiness = 0.0

        critical_count = sum(1 for e in evaluations if e.status == "Critical")
        at_risk_count = sum(1 for e in evaluations if e.status == "At Risk")
        mastered_count = sum(1 for e in evaluations if e.status == "Mastered")

        # Subject-level summary
        subject_summaries = []
        eval_map = {e.topic_id: e for e in evaluations}
        for subj in subjects:
            s_topics = [t for t in topics if t.subject_id == subj.id]
            avg_mastery = (
                round(sum(t.mastery for t in s_topics) / len(s_topics) * 100.0, 1)
                if s_topics
                else 0.0
            )
            avg_retention = (
                round(sum(eval_map[t.id].retention for t in s_topics) / len(s_topics) * 100.0, 1)
                if s_topics
                else 0.0
            )
            days_left = UtilityStudyPlanner.days_until(subj.exam_date, perception.current_date)
            subject_summaries.append(
                {
                    **asdict(subj),
                    "topic_count": len(s_topics),
                    "avg_mastery": avg_mastery,
                    "avg_retention": avg_retention,
                    "days_left": days_left,
                }
            )

        return {
            "perception": asdict(perception),
            "metrics": {
                "overall_readiness": overall_readiness,
                "total_topics": len(topics),
                "critical_count": critical_count,
                "at_risk_count": at_risk_count,
                "mastered_count": mastered_count,
                "dag_valid": not kg.has_cycle(),
            },
            "subjects": subject_summaries,
            "topics": [asdict(t) for t in topics],
            "evaluations": [asdict(e) for e in evaluations],
            "schedule": [asdict(b) for b in schedule],
            "knowledge_graph": kg.to_serializable(),
            "recent_logs": self.db.get_recent_logs(limit=12),
        }

    def learn_from_session(
        self,
        topic_id: int,
        performance_score: float,
        duration_hours: float = 1.0,
        event_type: str = "study",
        current_date: Optional[str] = None,
    ) -> Dict[str, object]:
        """LEARN: Update Bayesian mastery, SM-2 stability, and next review date from feedback."""
        topic = self.db.get_topic(topic_id)
        if not topic:
            raise ValueError(f"Topic ID {topic_id} not found.")

        today = current_date or datetime.now().strftime("%Y-%m-%d")
        score = max(0.0, min(1.0, float(performance_score)))

        new_mastery, new_stability, new_ef, new_reps, next_review = CognitiveModel.update_spaced_repetition(
            mastery=topic.mastery,
            stability_days=topic.stability_days,
            ease_factor=topic.ease_factor,
            repetitions=topic.repetitions,
            performance_score=score,
            current_date=today,
        )

        self.db.update_topic_cognitive_state(
            topic_id=topic_id,
            mastery=new_mastery,
            stability_days=new_stability,
            ease_factor=new_ef,
            repetitions=new_reps,
            last_studied=today,
            next_review=next_review,
        )
        self.db.add_study_log(
            topic_id=topic_id,
            event_type=event_type,
            score=score,
            duration_hours=duration_hours,
            previous_mastery=topic.mastery,
            new_mastery=new_mastery,
        )

        return {
            "topic_id": topic_id,
            "topic_title": topic.title,
            "previous_mastery": round(topic.mastery * 100.0, 1),
            "new_mastery": round(new_mastery * 100.0, 1),
            "previous_stability": topic.stability_days,
            "new_stability": new_stability,
            "new_ease_factor": new_ef,
            "repetitions": new_reps,
            "next_review": next_review,
            "forgetting_curve": CognitiveModel.forgetting_curve_series(new_stability),
        }

    def evaluate_quiz_answer(
        self,
        question_id: int,
        selected_index: int,
        confidence: str = "medium",
        current_date: Optional[str] = None,
    ) -> Dict[str, object]:
        """Sense quiz response, verify answer, and feed result into agent learning loop."""
        questions = self.db.get_quiz_questions()
        question = next((q for q in questions if q.id == question_id), None)
        if not question:
            raise ValueError(f"Quiz question ID {question_id} not found.")

        is_correct = int(selected_index) == question.correct_index
        confidence_map = {"low": 0.72, "medium": 0.88, "high": 1.0}
        conf_weight = confidence_map.get(confidence, 0.88)
        score = conf_weight if is_correct else (0.18 if confidence == "high" else 0.30)

        learning_update = self.learn_from_session(
            topic_id=question.topic_id,
            performance_score=score,
            duration_hours=0.5,
            event_type="quiz",
            current_date=current_date,
        )

        return {
            "question_id": question.id,
            "is_correct": is_correct,
            "correct_index": question.correct_index,
            "correct_option": question.options[question.correct_index],
            "explanation": question.explanation,
            "score_recorded": round(score * 100.0, 1),
            "learning_update": learning_update,
        }

    def ask_coach(self, message: str, perception: AgentPerception) -> Dict[str, object]:
        """Answer natural-language student queries grounded in live agent reasoning."""
        subjects = {s.id: s for s in self.db.get_subjects()}
        topics = self.db.get_topics()
        kg = KnowledgeGraph(topics)
        evaluations = UtilityStudyPlanner.evaluate_topics(topics, subjects, kg, perception)
        schedule = UtilityStudyPlanner.generate_schedule(topics, subjects, evaluations, perception)
        return StudyCoachNLP.respond(message, topics, evaluations, schedule, perception)

    def get_forgetting_curve(self, topic_id: int) -> Dict[str, object]:
        """Return 14-day projected retention curve for a given topic."""
        topic = self.db.get_topic(topic_id)
        if not topic:
            raise ValueError(f"Topic ID {topic_id} not found.")
        return {
            "topic_id": topic.id,
            "topic_title": topic.title,
            "stability_days": topic.stability_days,
            "series": CognitiveModel.forgetting_curve_series(topic.stability_days, horizon_days=14),
        }
