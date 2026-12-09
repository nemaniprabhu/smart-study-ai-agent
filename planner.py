"""Utility-Based Reasoner & Heuristic A*/CSP Schedule Optimizer.

Implements:
1. Multi-factor Utility Function U(topic, perception)
2. A* / Best-First Search over study slot allocations with cognitive load balancing
3. Explainable AI (XAI) human-readable rationale for every recommendation
"""

from datetime import datetime
import heapq
import math
from typing import Dict, List, Optional, Tuple

from agent.cognitive_model import CognitiveModel
from agent.knowledge_graph import KnowledgeGraph
from agent.models import (
    AgentPerception,
    ScheduledBlock,
    Subject,
    Topic,
    TopicEvaluation,
)


MODE_WEIGHTS: Dict[str, Dict[str, float]] = {
    "balanced": {
        "urgency": 0.30,
        "forgetting": 0.25,
        "gap": 0.28,
        "unlock": 0.17,
        "cognitive_penalty": 0.14,
    },
    "exam_crunch": {
        "urgency": 0.48,
        "forgetting": 0.18,
        "gap": 0.26,
        "unlock": 0.08,
        "cognitive_penalty": 0.10,
    },
    "revision": {
        "urgency": 0.18,
        "forgetting": 0.45,
        "gap": 0.22,
        "unlock": 0.15,
        "cognitive_penalty": 0.12,
    },
}

ENERGY_DIFFICULTY_FIT: Dict[str, Tuple[int, int]] = {
    "low": (1, 2),
    "medium": (2, 4),
    "high": (3, 5),
}


class UtilityStudyPlanner:
    """Evaluates topic utilities and searches for an optimal daily study plan."""

    @staticmethod
    def days_until(exam_date: str, current_date: str) -> int:
        """Compute non-negative days remaining until exam_date."""
        try:
            exam_dt = datetime.fromisoformat(exam_date[:10])
            curr_dt = datetime.fromisoformat(current_date[:10])
            return max(0, (exam_dt - curr_dt).days)
        except ValueError:
            return 14

    @classmethod
    def evaluate_topics(
        cls,
        topics: List[Topic],
        subjects_by_id: Dict[int, Subject],
        kg: KnowledgeGraph,
        perception: AgentPerception,
    ) -> List[TopicEvaluation]:
        """Score every topic using the agent's utility function and cognitive model."""
        weights = MODE_WEIGHTS.get(perception.study_mode, MODE_WEIGHTS["balanced"])
        min_ideal_diff, max_ideal_diff = ENERGY_DIFFICULTY_FIT.get(
            perception.energy_level, (2, 4)
        )

        evaluations: List[TopicEvaluation] = []
        for topic in topics:
            subject = subjects_by_id.get(topic.subject_id)
            days_left = cls.days_until(
                subject.exam_date if subject else perception.current_date,
                perception.current_date,
            )

            retention = CognitiveModel.compute_retention(
                stability_days=topic.stability_days,
                last_studied=topic.last_studied,
                current_date=perception.current_date,
                baseline_mastery=topic.mastery,
            )
            forgetting_risk = round(1.0 - retention, 4)

            # Exponential deadline urgency in [0, 1]
            urgency = round(math.exp(-days_left / 9.0), 4)
            target_m = subject.target_mastery if subject else 0.85
            knowledge_gap = round(max(0.0, min(1.0, (target_m - topic.mastery) / max(target_m, 0.1))), 4)

            unlocks = kg.downstream_unlock_count(topic.id)
            unlock_bonus = round(min(1.0, unlocks / 3.0), 4)

            # Cognitive load mismatch penalty based on perceived energy level
            if min_ideal_diff <= topic.difficulty <= max_ideal_diff:
                cognitive_penalty = 0.0
            else:
                distance = min(
                    abs(topic.difficulty - min_ideal_diff),
                    abs(topic.difficulty - max_ideal_diff),
                )
                cognitive_penalty = round(min(1.0, distance * 0.35), 4)

            prereqs_met, unmet_titles = kg.prerequisites_met(topic.id)

            raw_utility = (
                weights["urgency"] * urgency
                + weights["forgetting"] * forgetting_risk
                + weights["gap"] * knowledge_gap
                + weights["unlock"] * unlock_bonus
                - weights["cognitive_penalty"] * cognitive_penalty
            )

            if perception.preferred_subject_id and topic.subject_id == perception.preferred_subject_id:
                raw_utility += 0.12

            # Prerequisite gate: strongly penalize locked topics so prerequisites go first
            if not prereqs_met:
                raw_utility *= 0.25

            utility_score = round(max(0.01, raw_utility) * 100.0, 2)

            # Determine status & recommended action
            if not prereqs_met:
                status = "Locked"
                action = f"Complete prerequisite(s) first: {', '.join(unmet_titles)}"
            elif topic.mastery >= target_m and retention >= 0.72:
                status = "Mastered"
                action = "Light active recall check only"
            elif (days_left <= 5 and topic.mastery < 0.65) or forgetting_risk >= 0.55:
                status = "Critical"
                action = "Immediate deep study + diagnostic quiz"
            elif forgetting_risk >= 0.35 or topic.mastery < 0.65:
                status = "At Risk"
                action = "Scheduled spaced review & practice"
            else:
                status = "Consolidating"
                action = "Targeted problem-solving session"

            explanation = cls._build_explanation(
                topic=topic,
                days_left=days_left,
                retention=retention,
                forgetting_risk=forgetting_risk,
                unlocks=unlocks,
                prereqs_met=prereqs_met,
                unmet_titles=unmet_titles,
                energy_level=perception.energy_level,
                cognitive_penalty=cognitive_penalty,
            )

            evaluations.append(
                TopicEvaluation(
                    topic_id=topic.id,
                    title=topic.title,
                    subject_name=topic.subject_name,
                    utility_score=utility_score,
                    retention=retention,
                    forgetting_risk=forgetting_risk,
                    urgency=urgency,
                    knowledge_gap=knowledge_gap,
                    unlock_bonus=unlock_bonus,
                    cognitive_penalty=cognitive_penalty,
                    prerequisites_met=prereqs_met,
                    unmet_prereq_titles=unmet_titles,
                    status=status,
                    recommended_action=action,
                    explanation=explanation,
                    days_to_exam=days_left,
                )
            )

        evaluations.sort(key=lambda e: e.utility_score, reverse=True)
        return evaluations

    @staticmethod
    def _build_explanation(
        topic: Topic,
        days_left: int,
        retention: float,
        forgetting_risk: float,
        unlocks: int,
        prereqs_met: bool,
        unmet_titles: List[str],
        energy_level: str,
        cognitive_penalty: float,
    ) -> str:
        reasons: List[str] = []
        if not prereqs_met:
            reasons.append(f"blocked by prerequisite ({', '.join(unmet_titles)})")
        if days_left <= 5:
            reasons.append(f"exam in {days_left}d (high urgency)")
        elif days_left <= 12:
            reasons.append(f"exam in {days_left}d")
        if forgetting_risk >= 0.45:
            reasons.append(f"high memory decay ({int(retention * 100)}% retention)")
        if topic.mastery < 0.55:
            reasons.append(f"low mastery ({int(topic.mastery * 100)}%)")
        if unlocks > 0:
            reasons.append(f"unlocks {unlocks} downstream topic(s)")
        if cognitive_penalty == 0.0:
            reasons.append(f"matches {energy_level} energy (difficulty {topic.difficulty}/5)")
        else:
            reasons.append(f"difficulty {topic.difficulty}/5 mismatches {energy_level} energy")

        return "; ".join(reasons).capitalize() + "." if reasons else "Balanced maintenance priority."

    @classmethod
    def generate_schedule(
        cls,
        topics: List[Topic],
        subjects_by_id: Dict[int, Subject],
        evaluations: List[TopicEvaluation],
        perception: AgentPerception,
    ) -> List[ScheduledBlock]:
        """Use A*-style Best-First Search with Constraint Satisfaction to build a daily plan.

        Constraints & Heuristics:
        - Total scheduled hours <= perception.available_hours (discretized in 0.5h or 1.0h slots)
        - Prerequisite-met topics are strongly preferred
        - Avoid scheduling two consecutive high-difficulty (4-5) blocks (burnout guard)
        - Encourage subject interleaving when utilities are close
        """
        total_hours = max(0.5, min(12.0, perception.available_hours))
        slot_step = 0.5 if total_hours < 2.0 else 1.0
        num_slots = max(1, int(round(total_hours / slot_step)))

        eval_map: Dict[int, TopicEvaluation] = {e.topic_id: e for e in evaluations}
        topic_map: Dict[int, Topic] = {t.id: t for t in topics}

        # Filter viable candidates (unlocked first, top N to keep A* search fast & exact)
        unlocked = [e for e in evaluations if e.prerequisites_met and e.status != "Mastered"]
        if len(unlocked) < num_slots:
            unlocked = [e for e in evaluations if e.prerequisites_met]
        if not unlocked:
            unlocked = evaluations[:]

        candidates = unlocked[: min(10, len(unlocked))]
        if not candidates:
            return []

        max_possible_utility = max(c.utility_score for c in candidates)

        # A* State: (-f_score, g_score, slot_idx, chosen_topic_ids, last_diff, last_subj)
        # g_score = accumulated utility; h_score = optimistic remaining utility
        start_h = num_slots * max_possible_utility
        pq: List[Tuple[float, float, int, Tuple[int, ...], int, int]] = [
            (-start_h, 0.0, 0, (), 0, -1)
        ]
        best_sequence: Tuple[int, ...] = ()
        expansions = 0
        max_expansions = 600

        while pq and expansions < max_expansions:
            neg_f, g_score, slot_idx, seq, last_diff, last_subj = heapq.heappop(pq)
            expansions += 1

            if slot_idx == num_slots:
                best_sequence = seq
                break

            for cand in candidates:
                tid = cand.topic_id
                t = topic_map[tid]
                repeat_count = seq.count(tid)

                # Constraint: don't overload same topic beyond its remaining estimated hours
                if repeat_count * slot_step >= max(1.0, t.estimated_hours):
                    continue
                # Constraint: avoid 3+ slots of same topic unless only 1 candidate exists
                if repeat_count >= 2 and len(candidates) > 1:
                    continue

                step_gain = cand.utility_score

                # Burnout guard: penalize back-to-back hard topics (difficulty >= 4)
                if last_diff >= 4 and t.difficulty >= 4:
                    step_gain *= 0.72

                # Interleaving bonus: switching subjects improves retention & reduces fatigue
                if last_subj != -1 and t.subject_id != last_subj:
                    step_gain *= 1.08

                # Diminishing returns for repeating same topic in the same day
                if repeat_count > 0:
                    step_gain *= 0.75

                new_g = g_score + step_gain
                remaining = num_slots - (slot_idx + 1)
                new_h = remaining * max_possible_utility * 1.08
                new_f = new_g + new_h
                heapq.heappush(
                    pq,
                    (-new_f, new_g, slot_idx + 1, seq + (tid,), t.difficulty, t.subject_id),
                )

        if not best_sequence and pq:
            # Pick best partial/top sequence if max_expansions hit
            _, _, _, best_sequence, _, _ = min(pq, key=lambda x: x[0])

        # Fallback if all candidates were constrained out
        if not best_sequence:
            best_sequence = tuple(candidates[i % len(candidates)].topic_id for i in range(num_slots))

        # Merge consecutive identical topic slots for cleaner schedule blocks
        merged: List[Tuple[int, float]] = []
        for tid in best_sequence:
            if merged and merged[-1][0] == tid:
                merged[-1] = (tid, round(merged[-1][1] + slot_step, 2))
            else:
                merged.append((tid, slot_step))

        schedule: List[ScheduledBlock] = []
        for idx, (tid, duration) in enumerate(merged, start=1):
            t = topic_map[tid]
            ev = eval_map[tid]
            subj = subjects_by_id.get(t.subject_id)

            if ev.days_to_exam <= 4:
                activity = "Exam Sprint"
            elif ev.forgetting_risk >= 0.45 and t.repetitions > 0:
                activity = "Spaced Review"
            elif t.mastery >= 0.65:
                activity = "Active Recall Quiz"
            else:
                activity = "Deep Learning"

            expected_gain = round(min(0.28, (0.12 + 0.05 * duration) * (1.0 - t.mastery * 0.5)), 3)

            schedule.append(
                ScheduledBlock(
                    slot_index=idx,
                    topic_id=tid,
                    subject_id=t.subject_id,
                    subject_name=t.subject_name,
                    subject_color=subj.color if subj else "#6366f1",
                    topic_title=t.title,
                    duration_hours=duration,
                    activity_type=activity,
                    difficulty=t.difficulty,
                    utility_score=ev.utility_score,
                    expected_mastery_gain=expected_gain,
                    rationale=ev.explanation,
                    factor_breakdown={
                        "Urgency": round(ev.urgency * 100, 1),
                        "Forgetting Risk": round(ev.forgetting_risk * 100, 1),
                        "Knowledge Gap": round(ev.knowledge_gap * 100, 1),
                        "Unlock Value": round(ev.unlock_bonus * 100, 1),
                    },
                )
            )
        return schedule
