"""SQLite persistence layer and realistic academic seed dataset."""

from contextlib import contextmanager
from datetime import datetime, timedelta
import json
import os
import sqlite3
from typing import Dict, Iterator, List, Optional

from agent.models import QuizQuestion, Subject, Topic


class StudyDatabase:
    """Handles SQLite storage for subjects, topics, prerequisites, quizzes, and logs."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self._init_schema()
        if self.is_empty():
            self.seed_demo_data()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS subjects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    code TEXT NOT NULL,
                    exam_date TEXT NOT NULL,
                    target_mastery REAL DEFAULT 0.85,
                    color TEXT DEFAULT '#6366f1'
                );

                CREATE TABLE IF NOT EXISTS topics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    subject_id INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    difficulty INTEGER NOT NULL,
                    estimated_hours REAL NOT NULL,
                    mastery REAL NOT NULL,
                    stability_days REAL NOT NULL,
                    ease_factor REAL NOT NULL DEFAULT 2.5,
                    repetitions INTEGER NOT NULL DEFAULT 0,
                    last_studied TEXT,
                    next_review TEXT,
                    notes TEXT DEFAULT '',
                    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS prerequisites (
                    topic_id INTEGER NOT NULL,
                    prereq_id INTEGER NOT NULL,
                    PRIMARY KEY (topic_id, prereq_id),
                    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE,
                    FOREIGN KEY (prereq_id) REFERENCES topics(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS quiz_questions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic_id INTEGER NOT NULL,
                    question TEXT NOT NULL,
                    options_json TEXT NOT NULL,
                    correct_index INTEGER NOT NULL,
                    explanation TEXT NOT NULL,
                    difficulty INTEGER DEFAULT 3,
                    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS study_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic_id INTEGER NOT NULL,
                    event_type TEXT NOT NULL,
                    score REAL NOT NULL,
                    duration_hours REAL NOT NULL,
                    previous_mastery REAL NOT NULL,
                    new_mastery REAL NOT NULL,
                    timestamp TEXT NOT NULL,
                    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
                );
                """
            )

    def is_empty(self) -> bool:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM subjects").fetchone()
            return row["cnt"] == 0

    def reset_demo_data(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                DELETE FROM study_logs;
                DELETE FROM quiz_questions;
                DELETE FROM prerequisites;
                DELETE FROM topics;
                DELETE FROM subjects;
                DELETE FROM sqlite_sequence;
                """
            )
        self.seed_demo_data()

    def seed_demo_data(self) -> None:
        """Populate a realistic Computer Science & AI semester dataset."""
        today = datetime.now().date()
        d = lambda offset: (today + timedelta(days=offset)).strftime("%Y-%m-%d")

        with self._connect() as conn:
            subjects = [
                ("Artificial Intelligence", "BTAM531", d(4), 0.88, "#6366f1"),
                ("Machine Learning", "CS540", d(9), 0.85, "#06b6d4"),
                ("Data Structures & Algorithms", "CS301", d(14), 0.85, "#10b981"),
                ("Database Management Systems", "CS410", d(20), 0.80, "#f59e0b"),
            ]
            subj_ids: Dict[str, int] = {}
            for name, code, exam_date, target, color in subjects:
                cur = conn.execute(
                    "INSERT INTO subjects (name, code, exam_date, target_mastery, color) VALUES (?, ?, ?, ?, ?)",
                    (name, code, exam_date, target, color),
                )
                subj_ids[code] = cur.lastrowid

            # Topics: (subject_code, title, difficulty, hours, mastery, stability, ef, reps, last_studied, next_review, notes)
            topic_specs = [
                # AI (BTAM531) - exam in 4 days!
                ("BTAM531", "Intelligent Agents & PEAS", 2, 1.5, 0.86, 9.0, 2.6, 3, d(-2), d(3), "PEAS framework, reflex vs utility vs learning agents"),
                ("BTAM531", "Uninformed Search (BFS & DFS)", 3, 2.0, 0.72, 4.5, 2.4, 2, d(-4), d(0), "Breadth-first, depth-first, uniform cost search complexity"),
                ("BTAM531", "Heuristic Search & A* Algorithm", 4, 2.5, 0.42, 2.2, 2.3, 1, d(-5), d(-1), "Admissible heuristics, f(n) = g(n) + h(n), optimality"),
                ("BTAM531", "Constraint Satisfaction & Adversarial Search", 5, 2.5, 0.30, 2.0, 2.2, 0, None, d(0), "CSP backtracking, AC-3, Minimax & Alpha-Beta pruning"),
                # Machine Learning (CS540) - exam in 9 days
                ("CS540", "Linear & Logistic Regression", 2, 2.0, 0.78, 6.0, 2.5, 2, d(-3), d(2), "Gradient descent, MSE, sigmoid, cross-entropy loss"),
                ("CS540", "Decision Trees & Ensemble Methods", 3, 2.0, 0.58, 3.0, 2.4, 1, d(-4), d(-1), "Entropy, Gini impurity, Random Forest, boosting"),
                ("CS540", "Neural Networks & Backpropagation", 5, 3.0, 0.35, 2.0, 2.3, 0, None, d(0), "Chain rule, activation functions, vanishing gradients"),
                # DSA (CS301) - exam in 14 days
                ("CS301", "Trees & Graph Traversals", 3, 2.0, 0.81, 7.5, 2.6, 3, d(-2), d(4), "Binary trees, adjacency lists, topological sort"),
                ("CS301", "Dynamic Programming Patterns", 5, 3.0, 0.48, 2.5, 2.2, 1, d(-6), d(-2), "Memoization, tabulation, knapsack, LCS"),
                # DBMS (CS410) - exam in 20 days
                ("CS410", "ER Modeling & Normalization", 2, 1.5, 0.88, 10.0, 2.7, 3, d(-1), d(6), "1NF, 2NF, 3NF, BCNF decomposition"),
                ("CS410", "Transactions & Concurrency Control", 4, 2.0, 0.52, 3.2, 2.4, 1, d(-5), d(0), "ACID properties, 2PL, serializability"),
            ]

            topic_ids: Dict[str, int] = {}
            for code, title, diff, hrs, mastery, stab, ef, reps, last_s, next_r, notes in topic_specs:
                cur = conn.execute(
                    """
                    INSERT INTO topics (
                        subject_id, title, difficulty, estimated_hours, mastery,
                        stability_days, ease_factor, repetitions, last_studied, next_review, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (subj_ids[code], title, diff, hrs, mastery, stab, ef, reps, last_s, next_r, notes),
                )
                topic_ids[title] = cur.lastrowid

            # Prerequisite DAG edges: (topic_title, prereq_title)
            prereqs = [
                ("Uninformed Search (BFS & DFS)", "Intelligent Agents & PEAS"),
                ("Heuristic Search & A* Algorithm", "Uninformed Search (BFS & DFS)"),
                ("Constraint Satisfaction & Adversarial Search", "Heuristic Search & A* Algorithm"),
                ("Neural Networks & Backpropagation", "Linear & Logistic Regression"),
                ("Dynamic Programming Patterns", "Trees & Graph Traversals"),
                ("Transactions & Concurrency Control", "ER Modeling & Normalization"),
            ]
            for topic_title, prereq_title in prereqs:
                conn.execute(
                    "INSERT INTO prerequisites (topic_id, prereq_id) VALUES (?, ?)",
                    (topic_ids[topic_title], topic_ids[prereq_title]),
                )

            # Diagnostic quiz questions per topic
            quizzes = [
                (
                    "Intelligent Agents & PEAS",
                    "In the PEAS framework for an AI agent, what does the 'A' stand for?",
                    ["Algorithms", "Actuators", "Accuracy", "Agents"],
                    1,
                    "PEAS stands for Performance measure, Environment, Actuators, and Sensors.",
                    2,
                ),
                (
                    "Uninformed Search (BFS & DFS)",
                    "Which uninformed search strategy is guaranteed to find the shortest path in an unweighted graph?",
                    ["Depth-First Search (DFS)", "Breadth-First Search (BFS)", "Random Walk", "Hill Climbing"],
                    1,
                    "BFS explores level by level, guaranteeing the shallowest (shortest unweighted) goal node first.",
                    2,
                ),
                (
                    "Heuristic Search & A* Algorithm",
                    "For A* tree search to be optimal, the heuristic h(n) must be:",
                    ["Always zero", "Greater than true cost", "Admissible (never overestimates)", "Exponential"],
                    2,
                    "An admissible heuristic satisfies 0 <= h(n) <= h*(n), ensuring A* never skips the optimal path.",
                    4,
                ),
                (
                    "Heuristic Search & A* Algorithm",
                    "What evaluation function does A* use to select the next node to expand?",
                    ["f(n) = h(n)", "f(n) = g(n) + h(n)", "f(n) = g(n) - h(n)", "f(n) = g(n) * h(n)"],
                    1,
                    "A* combines actual path cost g(n) from start and estimated remaining cost h(n) to goal.",
                    3,
                ),
                (
                    "Constraint Satisfaction & Adversarial Search",
                    "What is the primary benefit of Alpha-Beta pruning in Minimax search?",
                    ["Increases branching factor", "Eliminates suboptimal branches without changing the optimal move", "Removes the need for an evaluation function", "Converts search to BFS"],
                    1,
                    "Alpha-Beta pruning safely prunes branches that cannot influence the final Minimax decision.",
                    4,
                ),
                (
                    "Linear & Logistic Regression",
                    "Which activation function maps real-valued logits to probabilities in binary logistic regression?",
                    ["ReLU", "Sigmoid", "Tanh", "Identity"],
                    1,
                    "The sigmoid function 1 / (1 + exp(-z)) squashes outputs cleanly into (0, 1).",
                    2,
                ),
                (
                    "Decision Trees & Ensemble Methods",
                    "How does Random Forest reduce variance compared to a single Decision Tree?",
                    ["Training deeper single trees", "Bagging + random feature subsampling across multiple trees", "Removing all pruning", "Using only 1 feature"],
                    1,
                    "Random Forest averages predictions over bootstrapped trees trained on random feature subsets.",
                    3,
                ),
                (
                    "Neural Networks & Backpropagation",
                    "Which calculus rule enables backpropagation to compute gradients across hidden layers?",
                    ["L'Hopital's Rule", "Chain Rule", "Simpson's Rule", "Cramer's Rule"],
                    1,
                    "Backpropagation recursively applies the chain rule of differentiation from output loss to weights.",
                    4,
                ),
                (
                    "Trees & Graph Traversals",
                    "Topological sorting is valid only for which type of graph?",
                    ["Undirected cyclic graph", "Directed Acyclic Graph (DAG)", "Complete undirected graph", "Weighted disconnected graph only"],
                    1,
                    "A topological ordering exists if and only if the directed graph contains no cycles (DAG).",
                    3,
                ),
                (
                    "Dynamic Programming Patterns",
                    "Which two properties characterize problems solvable with Dynamic Programming?",
                    ["Greedy choice & randomness", "Overlapping subproblems & optimal substructure", "Bipartite & planar", "Linear & convex"],
                    1,
                    "DP caches overlapping subproblems to build globally optimal solutions from optimal sub-solutions.",
                    4,
                ),
                (
                    "ER Modeling & Normalization",
                    "Second Normal Form (2NF) primarily eliminates which anomaly?",
                    ["Transitive dependencies", "Partial dependencies on a composite primary key", "Multi-valued dependencies", "Foreign keys"],
                    1,
                    "2NF requires that every non-prime attribute depends on the whole candidate key, not part of it.",
                    2,
                ),
                (
                    "Transactions & Concurrency Control",
                    "In ACID database transactions, what does 'I' (Isolation) guarantee?",
                    ["Data is encrypted", "Concurrent transactions do not interfere to leave inconsistent intermediate state", "Backups are automatic", "Tables are indexed"],
                    1,
                    "Isolation ensures concurrent execution yields the same outcome as some serial execution.",
                    3,
                ),
            ]
            for topic_title, q, opts, correct_idx, exp, diff in quizzes:
                conn.execute(
                    """
                    INSERT INTO quiz_questions (topic_id, question, options_json, correct_index, explanation, difficulty)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (topic_ids[topic_title], q, json.dumps(opts), correct_idx, exp, diff),
                )

            # Seed a few recent study logs for realistic analytics history
            seed_logs = [
                (topic_ids["Intelligent Agents & PEAS"], "quiz", 0.90, 1.0, 0.78, 0.86, f"{d(-2)} 18:30:00"),
                (topic_ids["Linear & Logistic Regression"], "study", 0.80, 1.5, 0.70, 0.78, f"{d(-3)} 16:00:00"),
                (topic_ids["Trees & Graph Traversals"], "quiz", 0.85, 1.0, 0.75, 0.81, f"{d(-2)} 20:15:00"),
                (topic_ids["ER Modeling & Normalization"], "study", 0.92, 1.0, 0.82, 0.88, f"{d(-1)} 11:00:00"),
            ]
            conn.executemany(
                """
                INSERT INTO study_logs (topic_id, event_type, score, duration_hours, previous_mastery, new_mastery, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                seed_logs,
            )

    def get_subjects(self) -> List[Subject]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM subjects ORDER BY exam_date ASC").fetchall()
            return [
                Subject(
                    id=r["id"],
                    name=r["name"],
                    code=r["code"],
                    exam_date=r["exam_date"],
                    target_mastery=r["target_mastery"],
                    color=r["color"],
                )
                for r in rows
            ]

    def get_topics(self) -> List[Topic]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT t.*, s.name AS subject_name
                FROM topics t
                JOIN subjects s ON t.subject_id = s.id
                ORDER BY t.id ASC
                """
            ).fetchall()
            prereq_rows = conn.execute("SELECT topic_id, prereq_id FROM prerequisites").fetchall()
            prereq_map: Dict[int, List[int]] = {}
            for pr in prereq_rows:
                prereq_map.setdefault(pr["topic_id"], []).append(pr["prereq_id"])

            return [
                Topic(
                    id=r["id"],
                    subject_id=r["subject_id"],
                    subject_name=r["subject_name"],
                    title=r["title"],
                    difficulty=r["difficulty"],
                    estimated_hours=r["estimated_hours"],
                    mastery=r["mastery"],
                    stability_days=r["stability_days"],
                    ease_factor=r["ease_factor"],
                    repetitions=r["repetitions"],
                    last_studied=r["last_studied"],
                    next_review=r["next_review"],
                    prerequisites=prereq_map.get(r["id"], []),
                    notes=r["notes"] or "",
                )
                for r in rows
            ]

    def get_topic(self, topic_id: int) -> Optional[Topic]:
        for t in self.get_topics():
            if t.id == topic_id:
                return t
        return None

    def add_subject(self, name: str, code: str, exam_date: str, target_mastery: float = 0.85, color: str = "#8b5cf6") -> int:
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO subjects (name, code, exam_date, target_mastery, color) VALUES (?, ?, ?, ?, ?)",
                (name.strip(), code.strip().upper(), exam_date, target_mastery, color),
            )
            return cur.lastrowid

    def add_topic(
        self,
        subject_id: int,
        title: str,
        difficulty: int,
        estimated_hours: float,
        mastery: float = 0.25,
        prereq_ids: Optional[List[int]] = None,
        notes: str = "",
    ) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO topics (
                    subject_id, title, difficulty, estimated_hours, mastery,
                    stability_days, ease_factor, repetitions, last_studied, next_review, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    subject_id,
                    title.strip(),
                    max(1, min(5, int(difficulty))),
                    max(0.5, float(estimated_hours)),
                    max(0.05, min(0.99, float(mastery))),
                    2.0,
                    2.5,
                    0,
                    None,
                    datetime.now().strftime("%Y-%m-%d"),
                    notes.strip(),
                ),
            )
            topic_id = cur.lastrowid
            for pid in prereq_ids or []:
                if pid != topic_id:
                    conn.execute(
                        "INSERT OR IGNORE INTO prerequisites (topic_id, prereq_id) VALUES (?, ?)",
                        (topic_id, pid),
                    )
            return topic_id

    def delete_topic(self, topic_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM topics WHERE id = ?", (topic_id,))

    def update_topic_cognitive_state(
        self,
        topic_id: int,
        mastery: float,
        stability_days: float,
        ease_factor: float,
        repetitions: int,
        last_studied: str,
        next_review: str,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE topics
                SET mastery = ?, stability_days = ?, ease_factor = ?,
                    repetitions = ?, last_studied = ?, next_review = ?
                WHERE id = ?
                """,
                (mastery, stability_days, ease_factor, repetitions, last_studied, next_review, topic_id),
            )

    def add_study_log(
        self,
        topic_id: int,
        event_type: str,
        score: float,
        duration_hours: float,
        previous_mastery: float,
        new_mastery: float,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO study_logs (topic_id, event_type, score, duration_hours, previous_mastery, new_mastery, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    topic_id,
                    event_type,
                    round(score, 3),
                    round(duration_hours, 2),
                    round(previous_mastery, 3),
                    round(new_mastery, 3),
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )

    def get_recent_logs(self, limit: int = 15) -> List[Dict]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT l.*, t.title AS topic_title, s.name AS subject_name
                FROM study_logs l
                JOIN topics t ON l.topic_id = t.id
                JOIN subjects s ON t.subject_id = s.id
                ORDER BY l.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_quiz_questions(self, topic_id: Optional[int] = None) -> List[QuizQuestion]:
        with self._connect() as conn:
            if topic_id is not None:
                rows = conn.execute(
                    "SELECT * FROM quiz_questions WHERE topic_id = ? ORDER BY id ASC",
                    (topic_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM quiz_questions ORDER BY id ASC").fetchall()

            return [
                QuizQuestion(
                    id=r["id"],
                    topic_id=r["topic_id"],
                    question=r["question"],
                    options=json.loads(r["options_json"]),
                    correct_index=r["correct_index"],
                    explanation=r["explanation"],
                    difficulty=r["difficulty"],
                )
                for r in rows
            ]
