from database import get_db
from services.graph_store import get_all_entity_ids, build_adjacency_lists


def compute_degree_centrality() -> list[dict]:
    db = get_db()
    try:
        all_entities = get_all_entity_ids()
        n = len(all_entities) - 1
        if n <= 0:
            return []

        results = []
        for eid in all_entities:
            in_deg = db.execute(
                "SELECT COUNT(*) as cnt FROM relations WHERE object_id = ?", (eid,)
            ).fetchone()["cnt"]
            out_deg = db.execute(
                "SELECT COUNT(*) as cnt FROM relations WHERE subject_id = ?", (eid,)
            ).fetchone()["cnt"]
            entity = db.execute("SELECT name, entity_type FROM entities WHERE id = ?", (eid,)).fetchone()
            results.append({
                "entity_id": eid,
                "name": entity["name"],
                "entity_type": entity["entity_type"],
                "in_degree": in_deg,
                "out_degree": out_deg,
                "total_degree": in_deg + out_deg,
                "in_centrality": round(in_deg / n, 4),
                "out_centrality": round(out_deg / n, 4),
                "total_centrality": round((in_deg + out_deg) / (2 * n), 4),
            })

        results.sort(key=lambda x: x["total_degree"], reverse=True)
        return results
    finally:
        db.close()


def compute_pagerank(damping: float = 0.85, max_iterations: int = 100, tolerance: float = 1e-6) -> list[dict]:
    db = get_db()
    try:
        all_entities = get_all_entity_ids()
        n = len(all_entities)
        if n == 0:
            return []

        out_links, in_links = build_adjacency_lists()

        scores = {eid: 1.0 / n for eid in all_entities}
        out_degree = {eid: len(out_links.get(eid, [])) for eid in all_entities}

        for _ in range(max_iterations):
            new_scores = {}
            dangling_sum = sum(scores[eid] for eid in all_entities if out_degree[eid] == 0)
            dangling_contribution = damping * dangling_sum / n

            for eid in all_entities:
                incoming_rank = 0.0
                for source_id in in_links.get(eid, []):
                    if out_degree[source_id] > 0:
                        incoming_rank += scores[source_id] / out_degree[source_id]
                new_scores[eid] = (1 - damping) / n + damping * incoming_rank + dangling_contribution

            diff = sum(abs(new_scores[eid] - scores[eid]) for eid in all_entities)
            scores = new_scores
            if diff < tolerance:
                break

        results = []
        for eid in all_entities:
            entity = db.execute("SELECT name, entity_type FROM entities WHERE id = ?", (eid,)).fetchone()
            results.append({
                "entity_id": eid,
                "name": entity["name"],
                "entity_type": entity["entity_type"],
                "score": round(scores[eid], 6),
            })

        results.sort(key=lambda x: x["score"], reverse=True)
        return results
    finally:
        db.close()
