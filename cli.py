"""Interactive CLI interface for demonstrating the Smart Study AI Agent in terminal."""

import argparse
import os
from agent.study_agent import SmartStudyAgent


def main() -> None:
    parser = argparse.ArgumentParser(description="StudyMind AI — Smart Study Agent CLI (BTAM531)")
    parser.add_argument("--hours", type=float, default=4.0, help="Available study hours today")
    parser.add_argument("--energy", choices=["low", "medium", "high"], default="medium", help="Current energy level")
    parser.add_argument("--mode", choices=["balanced", "exam_crunch", "revision"], default="balanced", help="Planner strategy")
    parser.add_argument("--ask", type=str, default=None, help="Ask the NLP Study Coach a question")
    args = parser.parse_args()

    base_dir = os.path.dirname(os.path.abspath(__file__))
    agent = SmartStudyAgent(db_path=os.path.join(base_dir, "data", "study_agent.db"))
    perception = agent.perceive(
        available_hours=args.hours,
        energy_level=args.energy,
        study_mode=args.mode,
    )
    state = agent.reason_and_act(perception)

    print("=" * 72)
    print("  StudyMind AI — Intelligent Smart Study Agent (BTAM531 CIA-3)")
    print("=" * 72)
    m = state["metrics"]
    print(
        f"Readiness: {m['overall_readiness']}% | Topics: {m['total_topics']} | "
        f"Critical: {m['critical_count']} | At Risk: {m['at_risk_count']} | "
        f"DAG Valid: {m['dag_valid']}"
    )
    print(
        f"Sensors -> Hours: {args.hours}h | Energy: {args.energy} | Mode: {args.mode}\n"
    )

    print("Top Topic Utility Rankings:")
    for ev in state["evaluations"][:5]:
        print(
            f"  [{ev['status']:13}] {ev['title']} ({ev['subject_name']}) "
            f"| Utility={ev['utility_score']:5.1f} | Retention={int(ev['retention']*100):3d}% "
            f"| Exam={ev['days_to_exam']}d"
        )

    print("\nOptimized Daily Schedule (A* / CSP):")
    for b in state["schedule"]:
        print(
            f"  Slot {b['slot_index']}: {b['topic_title']} [{b['duration_hours']}h, {b['activity_type']}] "
            f"-> {b['rationale']}"
        )

    if args.ask:
        print("\nNLP Study Coach:")
        resp = agent.ask_coach(args.ask, perception)
        print(f"  Intent: {resp['intent']}")
        print(f"  Reply:\n{resp['reply']}")


if __name__ == "__main__":
    main()
