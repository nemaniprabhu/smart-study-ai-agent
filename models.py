"""Data models for the Smart Study Intelligent AI Agent (PEAS architecture)."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class Subject:
    """Represents an academic course with an upcoming exam deadline."""

    id: int
    name: str
    code: str
    exam_date: str  # ISO date YYYY-MM-DD
    target_mastery: float = 0.85
    color: str = "#6366f1"


@dataclass
class Topic:
    """Represents a study topic inside a subject with cognitive memory state."""

    id: int
    subject_id: int
    subject_name: str
    title: str
    difficulty: int  # 1 (Easy) to 5 (Hard)
    estimated_hours: float
    mastery: float  # Posterior mastery belief in [0.0, 1.0]
    stability_days: float  # Memory stability S in Ebbinghaus curve R = exp(-t / S)
    ease_factor: float  # SM-2 ease factor (default 2.5)
    repetitions: int
    last_studied: Optional[str]  # ISO timestamp or date YYYY-MM-DD
    next_review: Optional[str]  # ISO date YYYY-MM-DD
    prerequisites: List[int] = field(default_factory=list)
    notes: str = ""


@dataclass
class QuizQuestion:
    """Diagnostic question used by the agent to sense real mastery."""

    id: int
    topic_id: int
    question: str
    options: List[str]
    correct_index: int
    explanation: str
    difficulty: int = 3


@dataclass
class AgentPerception:
    """Snapshot of environment inputs perceived by the agent at decision time."""

    current_date: str
    available_hours: float
    energy_level: str  # "low", "medium", "high"
    study_mode: str  # "balanced", "exam_crunch", "revision"
    preferred_subject_id: Optional[int] = None


@dataclass
class TopicEvaluation:
    """Multi-factor utility & cognitive analysis for a single topic."""

    topic_id: int
    title: str
    subject_name: str
    utility_score: float
    retention: float
    forgetting_risk: float
    urgency: float
    knowledge_gap: float
    unlock_bonus: float
    cognitive_penalty: float
    prerequisites_met: bool
    unmet_prereq_titles: List[str]
    status: str  # "Critical", "At Risk", "Consolidating", "Mastered", "Locked"
    recommended_action: str
    explanation: str
    days_to_exam: int


@dataclass
class ScheduledBlock:
    """Actuator output: a concrete study block in the daily plan."""

    slot_index: int
    topic_id: int
    subject_id: int
    subject_name: str
    subject_color: str
    topic_title: str
    duration_hours: float
    activity_type: str  # "Deep Learning", "Spaced Review", "Active Recall Quiz", "Exam Sprint"
    difficulty: int
    utility_score: float
    expected_mastery_gain: float
    rationale: str
    factor_breakdown: Dict[str, float]
