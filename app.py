"""Flask Web Application & REST API for the Smart Study Intelligent AI Agent."""

from dataclasses import asdict
import os
from flask import Flask, jsonify, render_template, request

from agent.knowledge_graph import KnowledgeGraph
from agent.study_agent import SmartStudyAgent

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "study_agent.db")

app = Flask(__name__)
study_agent = SmartStudyAgent(db_path=DB_PATH)


@app.route("/")
def index():
    """Render the Smart Study AI Agent dashboard."""
    return render_template("index.html")


@app.route("/api/state", methods=["GET"])
def get_agent_state():
    """Run Perceive -> Reason -> Act and return full agent state."""
    hours = request.args.get("hours", default=4.0, type=float)
    energy = request.args.get("energy", default="medium", type=str)
    mode = request.args.get("mode", default="balanced", type=str)
    subject_id = request.args.get("subject_id", default=None, type=int)

    perception = study_agent.perceive(
        available_hours=hours,
        energy_level=energy,
        study_mode=mode,
        preferred_subject_id=subject_id if subject_id and subject_id > 0 else None,
    )
    return jsonify(study_agent.reason_and_act(perception))


@app.route("/api/study-session", methods=["POST"])
def record_study_session():
    """Record a completed study session and update cognitive memory model."""
    data = request.get_json(silent=True) or {}
    topic_id = data.get("topic_id")
    score = data.get("score", 0.85)
    duration = data.get("duration_hours", 1.0)
    if topic_id is None:
        return jsonify({"error": "topic_id is required"}), 400
    try:
        result = study_agent.learn_from_session(
            topic_id=int(topic_id),
            performance_score=float(score),
            duration_hours=float(duration),
            event_type="study",
        )
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404


@app.route("/api/quizzes", methods=["GET"])
def list_quizzes():
    """Return diagnostic quiz questions (optionally filtered by topic_id)."""
    topic_id = request.args.get("topic_id", default=None, type=int)
    questions = study_agent.db.get_quiz_questions(topic_id=topic_id)
    topics_by_id = {t.id: t for t in study_agent.db.get_topics()}
    payload = []
    for q in questions:
        t = topics_by_id.get(q.topic_id)
        payload.append(
            {
                "id": q.id,
                "topic_id": q.topic_id,
                "topic_title": t.title if t else "Unknown",
                "subject_name": t.subject_name if t else "Unknown",
                "question": q.question,
                "options": q.options,
                "difficulty": q.difficulty,
            }
        )
    return jsonify({"questions": payload})


@app.route("/api/quiz/submit", methods=["POST"])
def submit_quiz():
    """Evaluate quiz answer and trigger Bayesian + SM-2 agent learning."""
    data = request.get_json(silent=True) or {}
    question_id = data.get("question_id")
    selected_index = data.get("selected_index")
    confidence = data.get("confidence", "medium")
    if question_id is None or selected_index is None:
        return jsonify({"error": "question_id and selected_index are required"}), 400
    try:
        result = study_agent.evaluate_quiz_answer(
            question_id=int(question_id),
            selected_index=int(selected_index),
            confidence=str(confidence),
        )
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404


@app.route("/api/forgetting-curve/<int:topic_id>", methods=["GET"])
def get_curve(topic_id: int):
    """Return 14-day Ebbinghaus retention projection for a topic."""
    try:
        return jsonify(study_agent.get_forgetting_curve(topic_id))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404


@app.route("/api/coach", methods=["POST"])
def ask_coach():
    """Handle natural-language queries to the Smart Study NLP Coach."""
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify({"error": "message is required"}), 400

    perception = study_agent.perceive(
        available_hours=float(data.get("hours", 4.0)),
        energy_level=str(data.get("energy", "medium")),
        study_mode=str(data.get("mode", "balanced")),
    )
    return jsonify(study_agent.ask_coach(message, perception))


@app.route("/api/subjects", methods=["POST"])
def create_subject():
    """Add a new academic subject."""
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    code = (data.get("code") or "").strip()
    exam_date = (data.get("exam_date") or "").strip()
    color = (data.get("color") or "#8b5cf6").strip()
    if not name or not code or not exam_date:
        return jsonify({"error": "name, code, and exam_date are required"}), 400

    subj_id = study_agent.db.add_subject(name=name, code=code, exam_date=exam_date, color=color)
    return jsonify({"id": subj_id, "message": f"Subject '{name}' added."}), 201


@app.route("/api/topics", methods=["POST"])
def create_topic():
    """Add a new topic with DAG cycle validation on prerequisites."""
    data = request.get_json(silent=True) or {}
    subject_id = data.get("subject_id")
    title = (data.get("title") or "").strip()
    difficulty = int(data.get("difficulty", 3))
    estimated_hours = float(data.get("estimated_hours", 2.0))
    mastery = float(data.get("mastery", 0.25))
    prereq_ids = [int(p) for p in (data.get("prereq_ids") or [])]
    notes = (data.get("notes") or "").strip()

    if not subject_id or not title:
        return jsonify({"error": "subject_id and title are required"}), 400

    topic_id = study_agent.db.add_topic(
        subject_id=int(subject_id),
        title=title,
        difficulty=difficulty,
        estimated_hours=estimated_hours,
        mastery=mastery,
        prereq_ids=prereq_ids,
        notes=notes,
    )
    kg = KnowledgeGraph(study_agent.db.get_topics())
    if kg.has_cycle():
        study_agent.db.delete_topic(topic_id)
        return jsonify({"error": "Prerequisite cycle detected; topic rejected to preserve DAG."}), 400

    return jsonify({"id": topic_id, "message": f"Topic '{title}' added."}), 201


@app.route("/api/topics/<int:topic_id>", methods=["DELETE"])
def remove_topic(topic_id: int):
    """Delete a topic from the syllabus."""
    study_agent.db.delete_topic(topic_id)
    return jsonify({"message": "Topic deleted."})


@app.route("/api/reset", methods=["POST"])
def reset_demo():
    """Reset the SQLite database to the initial demo curriculum."""
    study_agent.db.reset_demo_data()
    return jsonify({"message": "Demo curriculum reset successfully."})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port, debug=False)
