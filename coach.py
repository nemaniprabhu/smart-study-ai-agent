"""Natural-Language Study Coach using Intent Classification + TF-IDF Cosine Similarity."""

import math
import re
from typing import Dict, List, Tuple

from agent.models import AgentPerception, ScheduledBlock, Topic, TopicEvaluation


STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "what", "which", "who",
    "why", "how", "should", "i", "me", "my", "to", "for", "of", "in", "on",
    "and", "or", "with", "do", "does", "can", "could", "would", "about", "today",
    "please", "tell", "explain", "give", "study", "learn", "help",
}


class StudyCoachNLP:
    """Offline NLP assistant that interprets student queries and explains agent decisions."""

    @staticmethod
    def tokenize(text: str) -> List[str]:
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        return [tok for tok in tokens if tok not in STOPWORDS and len(tok) > 1]

    @classmethod
    def tfidf_similarity(cls, query: str, documents: List[str]) -> List[float]:
        """Compute TF-IDF cosine similarity between query and each document."""
        if not documents:
            return []
        q_tokens = cls.tokenize(query)
        doc_tokens = [cls.tokenize(doc) for doc in documents]
        if not q_tokens:
            return [0.0] * len(documents)

        all_docs = [q_tokens] + doc_tokens
        vocab = sorted({tok for tokens in all_docs for tok in tokens})
        n_docs = len(all_docs)

        idf: Dict[str, float] = {}
        for term in vocab:
            df = sum(1 for tokens in all_docs if term in tokens)
            idf[term] = math.log((1 + n_docs) / (1 + df)) + 1.0

        def vectorize(tokens: List[str]) -> Dict[str, float]:
            if not tokens:
                return {}
            counts: Dict[str, int] = {}
            for tok in tokens:
                counts[tok] = counts.get(tok, 0) + 1
            length = len(tokens)
            return {term: (cnt / length) * idf[term] for term, cnt in counts.items()}

        q_vec = vectorize(q_tokens)
        q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

        scores: List[float] = []
        for tokens in doc_tokens:
            d_vec = vectorize(tokens)
            d_norm = math.sqrt(sum(v * v for v in d_vec.values())) or 1.0
            dot = sum(q_vec.get(term, 0.0) * val for term, val in d_vec.items())
            scores.append(round(dot / (q_norm * d_norm), 4))
        return scores

    @classmethod
    def detect_intent(cls, message: str) -> str:
        """Classify user message into actionable agent intents."""
        text = message.lower().strip()
        if any(k in text for k in ("tired", "exhausted", "low energy", "burnout", "stressed", "overwhelmed")):
            return "fatigue_adapt"
        if any(k in text for k in ("why", "reason", "explain", "how did you")):
            return "explain_decision"
        if any(k in text for k in ("critical", "risk", "danger", "weak", "forget", "urgent")):
            return "risk_report"
        if any(k in text for k in ("schedule", "plan", "today", "next", "what should i")):
            return "recommend_plan"
        if any(k in text for k in ("quiz", "test", "practice", "exam")):
            return "quiz_advice"
        return "topic_lookup"

    @classmethod
    def respond(
        cls,
        message: str,
        topics: List[Topic],
        evaluations: List[TopicEvaluation],
        schedule: List[ScheduledBlock],
        perception: AgentPerception,
    ) -> Dict[str, object]:
        """Generate an explainable AI response grounded in live agent state."""
        intent = cls.detect_intent(message)
        eval_by_id = {e.topic_id: e for e in evaluations}

        # Check if user mentions a specific time constraint like "2 hours"
        hours_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:hr|hrs|hour|hours|h)\b", message.lower())
        suggested_hours = float(hours_match.group(1)) if hours_match else None

        # Find best matching topic via TF-IDF cosine similarity
        docs = [f"{t.title} {t.subject_name} {t.notes}" for t in topics]
        sims = cls.tfidf_similarity(message, docs)
        best_topic = None
        best_sim = 0.0
        if sims:
            best_idx = max(range(len(sims)), key=lambda i: sims[i])
            best_sim = sims[best_idx]
            if best_sim >= 0.12:
                best_topic = topics[best_idx]

        if intent == "fatigue_adapt":
            easy_unlocked = [
                e for e in evaluations
                if e.prerequisites_met and any(t.id == e.topic_id and t.difficulty <= 2 for t in topics)
            ]
            pick = easy_unlocked[0] if easy_unlocked else (evaluations[0] if evaluations else None)
            reply = (
                "I sensed low energy / fatigue signals. Switching to **Cognitive Load Protection**: "
                "avoid heavy derivations right now and do short 25-minute Pomodoro recall blocks."
            )
            if pick:
                reply += f" Best low-friction pick: **{pick.title}** ({pick.subject_name}, Utility {pick.utility_score})."
            return {
                "intent": intent,
                "reply": reply,
                "suggested_perception": {
                    "energy_level": "low",
                    "available_hours": min(perception.available_hours, suggested_hours or 2.0),
                    "study_mode": "revision",
                },
            }

        if intent == "explain_decision":
            if best_topic and best_topic.id in eval_by_id:
                ev = eval_by_id[best_topic.id]
                reply = (
                    f"**Explainable AI Breakdown for {ev.title} ({ev.subject_name})**:\n"
                    f"- Utility Score: **{ev.utility_score}/100** | Status: **{ev.status}**\n"
                    f"- Retention: **{int(ev.retention * 100)}%** (Forgetting Risk: {int(ev.forgetting_risk * 100)}%)\n"
                    f"- Exam Countdown: **{ev.days_to_exam} day(s)**\n"
                    f"- Rationale: {ev.explanation}"
                )
            elif schedule:
                top = schedule[0]
                reply = (
                    f"I prioritized **{top.topic_title}** ({top.subject_name}) first for **{top.duration_hours}h** "
                    f"as a **{top.activity_type}** block (Utility **{top.utility_score}**).\n"
                    f"Why: {top.rationale}"
                )
            else:
                reply = "No topics are currently scheduled. Add subjects and topics to compute utility rankings."
            return {"intent": intent, "reply": reply}

        if intent == "risk_report":
            at_risk = [e for e in evaluations if e.status in ("Critical", "At Risk")][:3]
            if not at_risk:
                reply = "Great news — no topics are currently in Critical or At Risk state! Keep doing spaced reviews."
            else:
                lines = [
                    f"- **{e.title}** ({e.subject_name}): {e.status} — {int(e.retention * 100)}% retention, exam in {e.days_to_exam}d"
                    for e in at_risk
                ]
                reply = "**Top At-Risk Topics Detected by Cognitive Model:**\n" + "\n".join(lines)
            return {"intent": intent, "reply": reply}

        if intent == "quiz_advice":
            target = eval_by_id[best_topic.id] if best_topic else (evaluations[0] if evaluations else None)
            if target:
                reply = (
                    f"To test true mastery using the Bayesian belief updater, open the **Adaptive Quiz** tab "
                    f"and run a diagnostic check on **{target.title}** (current retention {int(target.retention * 100)}%)."
                )
            else:
                reply = "Open the Adaptive Quiz tab to test your recall and update memory stability."
            return {"intent": intent, "reply": reply}

        if best_topic and best_topic.id in eval_by_id and intent == "topic_lookup":
            ev = eval_by_id[best_topic.id]
            reply = (
                f"**{best_topic.title}** ({best_topic.subject_name}, TF-IDF match {best_sim:.2f}):\n"
                f"- Mastery: **{int(best_topic.mastery * 100)}%** | Retention: **{int(ev.retention * 100)}%**\n"
                f"- Recommended Action: **{ev.recommended_action}**\n"
                f"- Reasoning: {ev.explanation}"
            )
            return {"intent": intent, "reply": reply}

        # Default: recommend_plan
        if schedule:
            summary = "\n".join(
                f"{b.slot_index}. **{b.topic_title}** ({b.duration_hours}h, {b.activity_type}) — {b.rationale}"
                for b in schedule[:4]
            )
            reply = f"**Recommended Smart Study Plan ({perception.available_hours}h, {perception.energy_level} energy):**\n{summary}"
        else:
            reply = "Your study queue is clear! Try increasing available hours or adding a new topic."

        result: Dict[str, object] = {"intent": intent, "reply": reply}
        if suggested_hours is not None:
            result["suggested_perception"] = {"available_hours": suggested_hours}
        return result
