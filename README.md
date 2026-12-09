# StudyMind AI — Intelligent Smart Study Agent (BTAM531 CIA-3)

**StudyMind AI** is a Python-based **Utility-Based & Learning Intelligent AI Agent** designed for **BTAM531 – Artificial Intelligence (CIA-3)**. It optimizes how students plan daily study sessions, prevent memory decay, respect prerequisite dependencies, and adapt dynamically to quiz performance and fatigue.

## Key AI Features
- **PEAS Agent Loop:** Continuous `Perceive -> Reason -> Act -> Learn` cycle.
- **Knowledge Graph (DAG):** Prerequisite dependency modeling, topological ordering, and cycle prevention using `NetworkX`.
- **Cognitive Memory Model:** Ebbinghaus Forgetting Curve ($R(t) = e^{-t/S}$), Modified SM-2 Spaced Repetition, and Bayesian-style posterior mastery updates.
- **A\* / Best-First Schedule Optimizer:** Generates daily study blocks balancing exam urgency, forgetting risk, knowledge gaps, prerequisite unlocks, subject interleaving, and cognitive load.
- **Explainable AI (XAI) & Offline NLP Coach:** Explains *why* every topic was prioritized and adapts to natural-language queries (e.g., *"I feel tired and only have 2 hours"*) via intent classification and TF-IDF cosine similarity.
- **Interactive Flask Dashboard + SQLite Persistence + CLI Mode.**

## Project Structure
```text
smart_study_ai_agent/
├── app.py                     # Flask web server & REST API
├── cli.py                     # Terminal CLI interface
├── requirements.txt           # Dependencies (Flask, networkx)
├── agent/
│   ├── cognitive_model.py     # Ebbinghaus curve, SM-2, Bayesian mastery update
│   ├── knowledge_graph.py     # Prerequisite DAG & topological reasoning
│   ├── planner.py             # Utility function & A* schedule optimizer
│   ├── coach.py               # Intent + TF-IDF cosine-similarity NLP coach
│   ├── database.py            # SQLite persistence & demo curriculum
│   ├── models.py              # PEAS dataclasses
│   └── study_agent.py         # Main SmartStudyAgent coordinator
├── templates/index.html       # Interactive web dashboard
├── static/style.css           # Dashboard styling
├── static/app.js              # Frontend state, SVG DAG, forgetting curve canvas
├── tests/test_agent.py        # Automated unit & API tests
├── report/
│   └── BTAM531_CIA3_Project_Report.md
└── screenshots/
```

## Quick Start

1. **Install dependencies** (if not already installed):
   ```bash
   pip install -r requirements.txt
   ```
2. **Run unit tests**:
   ```bash
   python -m unittest discover -s tests -v
   ```
3. **Run the Web Application**:
   ```bash
   python app.py
   ```
   Then open **http://127.0.0.1:5000** in your browser.
4. **Run the CLI Demo**:
   ```bash
   python cli.py --hours 4 --energy medium --mode balanced --ask "Why did you prioritize Heuristic Search?"
   ```

## Uploading to GitHub (for Submission Link)
Git was not available in the local environment during setup. To publish this repository to GitHub and obtain your submission URL:
```bash
cd smart_study_ai_agent
git init
git add .
git commit -m "Initial commit: StudyMind AI Smart Study Agent (BTAM531 CIA-3)"
git branch -M main
git remote add origin https://github.com/<your-username>/smart-study-ai-agent.git
git push -u origin main
```
