"""Knowledge Graph & Prerequisite DAG Reasoning using NetworkX."""

from typing import Dict, List, Set, Tuple
import networkx as nx

from agent.models import Topic


class KnowledgeGraph:
    """Models curriculum topics and prerequisite dependencies as a DAG."""

    def __init__(self, topics: List[Topic]) -> None:
        self.topics_by_id: Dict[int, Topic] = {t.id: t for t in topics}
        self.graph = nx.DiGraph()

        for topic in topics:
            self.graph.add_node(
                topic.id,
                title=topic.title,
                subject=topic.subject_name,
                mastery=topic.mastery,
            )

        for topic in topics:
            for prereq_id in topic.prerequisites:
                if prereq_id in self.topics_by_id and prereq_id != topic.id:
                    # Edge prereq -> topic means prereq must be learned before topic
                    self.graph.add_edge(prereq_id, topic.id)

    def has_cycle(self) -> bool:
        """Return True if the prerequisite graph contains a cycle."""
        return not nx.is_directed_acyclic_graph(self.graph)

    def would_create_cycle(self, prereq_id: int, topic_id: int) -> bool:
        """Check whether adding edge prereq_id -> topic_id would introduce a cycle."""
        if prereq_id == topic_id:
            return True
        if prereq_id not in self.graph or topic_id not in self.graph:
            return False
        return nx.has_path(self.graph, topic_id, prereq_id)

    def topological_order(self) -> List[int]:
        """Return topic IDs in valid learning order (falls back gracefully if cyclic)."""
        if not self.has_cycle():
            return list(nx.topological_sort(self.graph))
        # Fallback: sort by number of prerequisites then mastery
        return sorted(
            self.topics_by_id.keys(),
            key=lambda tid: (len(self.topics_by_id[tid].prerequisites), -self.topics_by_id[tid].mastery),
        )

    def prerequisites_met(self, topic_id: int, mastery_threshold: float = 0.55) -> Tuple[bool, List[str]]:
        """Check if all direct prerequisites have reached minimum mastery."""
        unmet: List[str] = []
        for prereq_id in self.graph.predecessors(topic_id):
            prereq_topic = self.topics_by_id.get(prereq_id)
            if prereq_topic and prereq_topic.mastery < mastery_threshold:
                unmet.append(prereq_topic.title)
        return (len(unmet) == 0, unmet)

    def downstream_unlock_count(self, topic_id: int) -> int:
        """Count how many downstream topics depend (directly or transitively) on this topic."""
        if topic_id not in self.graph:
            return 0
        descendants: Set[int] = nx.descendants(self.graph, topic_id)
        return len(descendants)

    def to_serializable(self) -> Dict[str, List[Dict]]:
        """Export graph nodes and edges for interactive UI visualization."""
        order = self.topological_order()
        rank_map = {tid: idx for idx, tid in enumerate(order)}

        # Compute topological layer (depth) for clean left-to-right DAG layout
        depths: Dict[int, int] = {}
        for tid in order:
            preds = list(self.graph.predecessors(tid))
            depths[tid] = max((depths.get(p, 0) + 1 for p in preds), default=0)

        nodes = []
        for tid, topic in self.topics_by_id.items():
            met, unmet = self.prerequisites_met(tid)
            nodes.append(
                {
                    "id": tid,
                    "title": topic.title,
                    "subject_id": topic.subject_id,
                    "subject_name": topic.subject_name,
                    "mastery": round(topic.mastery, 3),
                    "difficulty": topic.difficulty,
                    "layer": depths.get(tid, 0),
                    "order": rank_map.get(tid, 0),
                    "prerequisites_met": met,
                    "unmet": unmet,
                    "unlocks": self.downstream_unlock_count(tid),
                }
            )

        edges = [
            {"source": u, "target": v}
            for u, v in self.graph.edges()
        ]
        return {"nodes": nodes, "edges": edges}
