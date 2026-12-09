"""Cognitive Memory & Bayesian Mastery Model for the Smart Study AI Agent.

Implements:
1. Ebbinghaus Forgetting Curve: R(t) = exp(-t / S)
2. Modified SM-2 Spaced Repetition for Stability (S) and Ease Factor (EF)
3. Bayesian-style Posterior Mastery Belief Update after study/quiz observations
"""

from datetime import datetime, timedelta
import math
from typing import Dict, List, Optional, Tuple


class CognitiveModel:
    """Models student memory retention, forgetting risk, and mastery adaptation."""

    @staticmethod
    def days_since(last_studied: Optional[str], current_date: str) -> float:
        """Compute elapsed days between last_studied and current_date."""
        if not last_studied:
            return 7.0  # Unstudied topics carry elevated baseline decay
        try:
            last_dt = datetime.fromisoformat(last_studied[:10])
            curr_dt = datetime.fromisoformat(current_date[:10])
            return max(0.0, float((curr_dt - last_dt).days))
        except ValueError:
            return 3.0

    @classmethod
    def compute_retention(
        cls,
        stability_days: float,
        last_studied: Optional[str],
        current_date: str,
        baseline_mastery: float = 0.0,
    ) -> float:
        """Estimate memory retention R in [0.05, 1.0] using R(t) = exp(-t / S)."""
        if not last_studied:
            # Never studied yet: retention reflects prior baseline only
            return round(max(0.05, min(0.95, baseline_mastery * 0.85)), 4)

        elapsed = cls.days_since(last_studied, current_date)
        safe_stability = max(0.75, stability_days)
        retention = math.exp(-elapsed / safe_stability)
        return round(max(0.05, min(1.0, retention)), 4)

    @staticmethod
    def bayesian_mastery_update(
        prior_mastery: float,
        observed_score: float,
        evidence_weight: float = 0.45,
    ) -> float:
        """Update posterior mastery belief given new quiz/session performance.

        Uses a bounded conjugate-like weighted update so high-performing quizzes
        boost belief smoothly while low scores reveal gaps without collapsing prior history.
        """
        prior = max(0.05, min(0.99, prior_mastery))
        obs = max(0.0, min(1.0, observed_score))
        posterior = (1.0 - evidence_weight) * prior + evidence_weight * obs
        return round(max(0.05, min(0.99, posterior)), 4)

    @classmethod
    def update_spaced_repetition(
        cls,
        mastery: float,
        stability_days: float,
        ease_factor: float,
        repetitions: int,
        performance_score: float,
        current_date: str,
    ) -> Tuple[float, float, float, int, str]:
        """Apply modified SM-2 + Bayesian update after a quiz or study session.

        Returns:
            (new_mastery, new_stability_days, new_ease_factor, new_repetitions, next_review_date)
        """
        score = max(0.0, min(1.0, performance_score))
        # Map score [0, 1] to SM-2 quality grade q in [0, 5]
        quality = round(score * 5.0, 2)

        new_mastery = cls.bayesian_mastery_update(mastery, score, evidence_weight=0.45)

        # Update SM-2 Ease Factor
        ef = ease_factor + (0.1 - (5.0 - quality) * (0.08 + (5.0 - quality) * 0.02))
        ef = round(max(1.3, min(3.2, ef)), 3)

        if quality < 3.0:
            # Recall lapse: reset repetition streak and shrink stability
            new_reps = 0
            new_stability = max(1.0, round(stability_days * 0.55, 2))
            interval_days = 1
        else:
            new_reps = repetitions + 1
            if new_reps == 1:
                interval_days = 1
                new_stability = max(2.0, round(stability_days * 1.35, 2))
            elif new_reps == 2:
                interval_days = 3
                new_stability = max(4.0, round(stability_days * 1.5, 2))
            else:
                interval_days = max(2, round(stability_days * (ef / 1.8)))
                new_stability = round(min(60.0, stability_days * (1.25 + 0.25 * score)), 2)

        try:
            curr_dt = datetime.fromisoformat(current_date[:10])
        except ValueError:
            curr_dt = datetime.now()
        next_review = (curr_dt + timedelta(days=int(interval_days))).strftime("%Y-%m-%d")

        return new_mastery, new_stability, ef, new_reps, next_review

    @classmethod
    def forgetting_curve_series(
        cls,
        stability_days: float,
        horizon_days: int = 14,
    ) -> List[Dict[str, float]]:
        """Generate projected retention points over the next `horizon_days`."""
        safe_s = max(0.75, stability_days)
        return [
            {
                "day": d,
                "retention": round(math.exp(-d / safe_s) * 100.0, 1),
            }
            for d in range(0, horizon_days + 1)
        ]
