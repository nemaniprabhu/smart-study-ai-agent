# BTAM531 – Artificial Intelligence (CIA-3 Project Report)

**Project Title:** StudyMind AI: An Intelligent Utility-Based & Learning Agent for Smart Study Planning and Adaptive Mastery Optimization  
**Course Code:** BTAM531 – Artificial Intelligence  
**Assessment Type:** CIA-3 Practical / Software Development Assignment (5 Marks)  
**Submission Date:** 7th December 2026  

---

## 1. Abstract

Students preparing for multiple technical courses face a complex sequential decision-making problem: deciding *what* to study, *when* to review decaying concepts, *how* to respect prerequisite dependencies, and *how* to adapt schedules when energy levels or quiz results change. Static to-do lists and fixed timetables fail because they ignore human memory decay and prerequisite structure.

**StudyMind AI** is a software-based Intelligent AI Agent built in Python that addresses this real-world problem using classical and modern Artificial Intelligence principles. Grounded in the **PEAS (Performance, Environment, Actuators, Sensors)** framework, the agent operates in a continuous **Perceive → Reason → Act → Learn** loop. It combines:
1. **Directed Acyclic Graph (DAG) Knowledge Representation** (`NetworkX`) for prerequisite ordering and cycle prevention.
2. **Ebbinghaus Forgetting Curve Modeling** ($R(t) = e^{-t/S}$) and **Modified SM-2 Spaced Repetition** to predict retention decay.
3. **Bayesian-Style Posterior Mastery Belief Updates** driven by diagnostic quiz performance and confidence.
4. **Multi-Factor Utility Evaluation & A\* Best-First Constraint-Satisfying Search** for daily timetable generation with cognitive load balancing.
5. **Explainable AI (XAI) & Offline NLP Study Coach** using intent classification and TF-IDF cosine similarity.

---

## 2. Problem Statement

Traditional study planning tools suffer from four major limitations:
- **No Memory Decay Awareness:** Students forget unreviewed topics exponentially over time, yet static calendars do not prioritize concepts approaching critical forgetting thresholds.
- **No Prerequisite Enforcement:** Studying advanced topics (e.g., *Constraint Satisfaction & Adversarial Search*) before mastering foundational topics (e.g., *Heuristic Search & A\**) leads to poor comprehension.
- **One-Size-Fits-All Scheduling:** Static planners cannot dynamically adapt when a student has low energy, limited time (e.g., 2 hours), or suddenly fails a practice quiz.
- **Opaque Recommendations:** Many tools give generic suggestions without explaining *why* a task was prioritized.

---

## 3. Objectives

1. Design a true **Intelligent AI Agent** following the Russell & Norvig PEAS specification.
2. Model topic dependencies as a valid **Directed Acyclic Graph (DAG)** with automatic cycle detection.
3. Implement a **Cognitive Memory & Learning Module** combining Ebbinghaus retention decay, Bayesian mastery belief updates, and SM-2 spaced repetition.
4. Build an **A\* / Best-First Utility Optimizer** that generates conflict-free daily study schedules respecting time budgets, prerequisites, subject interleaving, and cognitive load constraints.
5. Provide an interactive **Flask Web Application** and **CLI Mode** with Explainable AI (XAI) rationales and an **NLP Study Coach**.

---

## 4. PEAS Agent Specification

| PEAS Component | Implementation in StudyMind AI |
| :--- | :--- |
| **Performance Measure** | Maximize Overall Exam Readiness Index, maintain retention above 70%, meet exam deadlines, and prevent burnout (avoid consecutive high-difficulty blocks). |
| **Environment** | Partially observable, dynamic academic state: subjects, exam dates, topic difficulties, prerequisite DAG, SQLite study logs, quiz responses, and daily student energy/time. |
| **Actuators** | Optimized daily study schedule, topic priority rankings, XAI decision explanations, adaptive next-review dates, diagnostic feedback, and NLP coach responses. |
| **Sensors** | Available hours slider, energy level selector (`low`/`medium`/`high`), strategy mode (`balanced`/`exam_crunch`/`revision`), diagnostic quiz answers + confidence, and natural-language chat queries. |

---

## 5. System Architecture

```mermaid
flowchart TD
    U[Student / User] -->|Time, Energy, Quiz, NLP Query| S[Sensors Layer]
    S --> P[AgentPerception Snapshot]
    P --> KG[Knowledge Graph DAG - NetworkX]
    P --> CM[Cognitive Model: Ebbinghaus + Bayesian + SM-2]
    KG --> UP[Utility Reasoner & A* Schedule Optimizer]
    CM --> UP
    UP -->|Optimized Schedule + XAI Rationales| A[Actuators: Flask UI / CLI / NLP Coach]
    A --> U
    U -->|Study Session / Quiz Score| L[Learn Loop: Update Mastery, Stability, Next Review]
    L --> DB[(SQLite Persistence)]
    DB --> KG
    DB --> CM
```

### Module Breakdown
- `agent/models.py`: Typed dataclasses (`Subject`, `Topic`, `QuizQuestion`, `AgentPerception`, `TopicEvaluation`, `ScheduledBlock`).
- `agent/knowledge_graph.py`: Builds a `networkx.DiGraph` of prerequisite edges, performs topological sorting, detects cycles (`nx.is_directed_acyclic_graph`), checks prerequisite readiness, and counts downstream unlocked topics.
- `agent/cognitive_model.py`: Implements Ebbinghaus retention $R(t) = e^{-t/S}$, Bayesian posterior mastery updates, and modified SM-2 spaced repetition intervals.
- `agent/planner.py`: Computes multi-factor utility scores and runs an **A\* Best-First Search** (using `heapq`) over study slot allocations with burnout guards and subject interleaving.
- `agent/coach.py`: Offline NLP coach performing keyword intent classification and TF-IDF cosine-similarity matching against live syllabus topics.
- `agent/database.py`: SQLite storage with realistic Computer Science & AI seed curriculum (`BTAM531`, `CS540`, `CS301`, `CS410`).
- `agent/study_agent.py`: Orchestrates `perceive()`, `reason_and_act()`, `learn_from_session()`, `evaluate_quiz_answer()`, and `ask_coach()`.
- `app.py` & `cli.py`: Flask REST API + interactive web dashboard and terminal CLI runner.

---

## 6. AI Algorithms & Mathematical Formulations

### 6.1 Ebbinghaus Forgetting Curve
For any topic with memory stability $S$ (in days) and elapsed time $t$ since last review:
$$R(t) = \exp\left(-\frac{t}{S}\right)$$
Forgetting Risk is defined as $F(t) = 1 - R(t)$. When $R(t)$ drops below 0.50, the topic enters elevated review urgency.

### 6.2 Bayesian-Style Posterior Mastery Update
Given prior mastery belief $M_{\text{prior}} \in [0.05, 0.99]$ and observed session/quiz score $O \in [0, 1]$ with evidence weight $\alpha = 0.45$:
$$M_{\text{post}} = (1 - \alpha)\, M_{\text{prior}} + \alpha\, O$$

### 6.3 Modified SM-2 Spaced Repetition
Quiz performance maps to quality $q = 5 \cdot O \in [0, 5]$. Ease factor $EF$ updates as:
$$EF' = \max\left(1.3,\; EF + 0.1 - (5 - q)(0.08 + (5 - q)\cdot 0.02)\right)$$
- If $q < 3.0$ (recall lapse): repetition streak resets to $0$, stability contracts ($S' = \max(1.0, 0.55 S)$), and next review is scheduled in 1 day.
- If $q \ge 3.0$: repetition streak increments and stability grows multiplicatively, extending the optimal review interval.

### 6.4 Multi-Factor Utility Function
For each topic, the agent computes a normalized utility score:
$$U = \left(w_u \cdot \text{Urgency} + w_f \cdot \text{ForgettingRisk} + w_g \cdot \text{KnowledgeGap} + w_k \cdot \text{UnlockBonus} - w_c \cdot \text{CognitivePenalty}\right) \times 100$$
Where:
- $\text{Urgency} = \exp(-\text{days\_to\_exam} / 9)$
- $\text{KnowledgeGap} = \max(0, (M_{\text{target}} - M) / M_{\text{target}})$
- $\text{UnlockBonus} = \min(1, \text{downstream\_descendants} / 3)$
- If prerequisites are unmet ($M_{\text{prereq}} < 0.55$), utility is gated by $0.25\times$ and the topic is marked `Locked`.

### 6.5 A\* Best-First Schedule Search
Study time is discretized into 1.0h (or 0.5h) slots. An A\* search explores slot sequences with:
- $g(s)$ = cumulative utility adjusted by interleaving bonus ($\times 1.08$ on subject switch), burnout penalty ($\times 0.72$ for consecutive difficulty $\ge 4$), and diminishing returns on same-day repeats ($\times 0.75$).
- $h(s)$ = optimistic upper bound on remaining slot utility.

---

## 7. Implementation & Verification

### Running the Application
```bash
pip install -r requirements.txt
python app.py
# Open http://127.0.0.1:5000 in browser
```

### CLI Demonstration
```bash
python cli.py --hours 4 --energy medium --mode balanced --ask "Why did you prioritize Heuristic Search?"
```

### Automated Unit & API Integration Tests
9 automated tests in `tests/test_agent.py` verify:
- Monotonic decay of the Ebbinghaus forgetting curve
- SM-2 stability & Bayesian mastery growth on high scores and contraction on lapses
- DAG validity, prerequisite gating, and cycle detection
- A\* schedule hour constraints and burnout-safe planning
- Quiz submission learning loop & Flask REST API endpoints (`/api/state`, `/api/coach`)
- NLP Coach fatigue detection & automatic sensor adaptation

---

## 8. Viva Preparation: Key Questions & Answers

1. **Why is this an Intelligent Agent and not just a CRUD app?**  
   Because it implements a closed **Perceive → Reason → Act → Learn** loop. It perceives environment constraints (time, energy, quiz scores), reasons over a Knowledge Graph + Utility Function + A\* search, acts by generating explainable schedules, and learns by updating Bayesian mastery and SM-2 memory stability parameters.
2. **How does the agent guarantee prerequisites are respected?**  
   It represents topics in a `networkx.DiGraph`, validates acyclicity (rejecting cyclic insertions), and gates any topic whose prerequisite mastery is below `0.55` as `Locked`.
3. **Why use A\* Search instead of simple greedy sorting?**  
   Greedy sorting ignores sequential interactions between adjacent study slots—such as cognitive fatigue from back-to-back difficulty-5 topics or the retention benefit of interleaving different subjects. A\* optimizes the whole sequence jointly.
4. **How does the NLP Coach work offline without external LLM APIs?**  
   It uses deterministic intent classification paired with TF-IDF vectorization and cosine similarity over live topic descriptions, grounding every answer in the agent's real-time utility scores and forgetting risk metrics.

---

## 9. Conclusion & Future Scope

**StudyMind AI** demonstrates how symbolic AI (Knowledge Graphs, A\* search, Constraint Satisfaction), probabilistic/cognitive modeling (Bayesian belief updates, Ebbinghaus decay, SM-2), and NLP (TF-IDF similarity) combine into a practical, explainable Intelligent AI Agent.

**Future Scope:**
- Integrating Pomodoro live focus timers and calendar export (`.ics`).
- Adding collaborative filtering across anonymized student cohorts to refine initial topic difficulty estimates.
- Supporting PDF syllabus parsing to auto-construct the prerequisite DAG.
