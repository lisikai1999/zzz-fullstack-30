from fastapi import APIRouter, HTTPException, Query
from services.shortest_path import bfs_shortest_path, dijkstra_shortest_path
from services.centrality import compute_degree_centrality, compute_pagerank
from services.community import label_propagation
from services.traversal import detect_all_cycles
from database import get_db

router = APIRouter()


@router.get("/shortest-path")
def shortest_path(
    from_id: int = Query(..., alias="from"),
    to_id: int = Query(..., alias="to"),
    weighted: bool = False
):
    if weighted:
        result = dijkstra_shortest_path(from_id, to_id)
    else:
        result = bfs_shortest_path(from_id, to_id)

    if result is None:
        raise HTTPException(404, "No path found between the specified entities")
    return result


@router.get("/centrality")
def centrality(metric: str = "degree"):
    if metric == "degree":
        scores = compute_degree_centrality()
    elif metric == "pagerank":
        scores = compute_pagerank()
    else:
        raise HTTPException(400, "Metric must be 'degree' or 'pagerank'")
    return {"metric": metric, "scores": scores}


@router.get("/communities")
def communities():
    result = label_propagation()
    return result


@router.get("/stats")
def graph_stats():
    db = get_db()
    try:
        entity_count = db.execute("SELECT COUNT(*) as cnt FROM entities").fetchone()["cnt"]
        relation_count = db.execute("SELECT COUNT(*) as cnt FROM relations").fetchone()["cnt"]
        type_counts = db.execute(
            "SELECT entity_type, COUNT(*) as cnt FROM entities GROUP BY entity_type"
        ).fetchall()
        predicate_counts = db.execute(
            "SELECT predicate, COUNT(*) as cnt FROM relations GROUP BY predicate ORDER BY cnt DESC"
        ).fetchall()
        return {
            "entity_count": entity_count,
            "relation_count": relation_count,
            "entity_types": {row["entity_type"]: row["cnt"] for row in type_counts},
            "predicates": {row["predicate"]: row["cnt"] for row in predicate_counts},
        }
    finally:
        db.close()


@router.get("/cycles")
def find_cycles():
    cycles = detect_all_cycles()
    return {
        "cycles": cycles,
        "num_cycles": len(cycles),
        "has_cycles": len(cycles) > 0,
    }
