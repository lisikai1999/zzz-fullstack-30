from collections import deque
from database import get_db
from services.graph_store import get_neighbors, get_entity_by_id


def multi_hop_query(
    start_entity_id: int,
    target_predicates: list[str] = None,
    max_hops: int = 3,
    direction: str = "both"
) -> dict:
    """
    BFS multi-hop traversal with per-path cycle detection.
    Each hop matches predicates in BOTH directions automatically —
    if a predicate exists on an edge touching the current node (as subject or object),
    it's followed regardless of stored direction.
    """
    results = []
    cycles_detected = []
    queue = deque([(start_entity_id, [], {start_entity_id}, 0)])

    entity_name_cache = {}

    def get_name(eid):
        if eid not in entity_name_cache:
            e = get_entity_by_id(eid)
            entity_name_cache[eid] = e["name"] if e else str(eid)
        return entity_name_cache[eid]

    while queue:
        current_id, path, visited, hop_idx = queue.popleft()

        if hop_idx > 0:
            results.append({
                "entity_id": current_id,
                "entity": get_entity_by_id(current_id),
                "path": path,
                "hops": hop_idx
            })

        if hop_idx >= max_hops:
            continue

        predicate = None
        if target_predicates and hop_idx < len(target_predicates):
            predicate = target_predicates[hop_idx]

        # Always search both directions for the predicate
        neighbors = get_neighbors(current_id, predicate=predicate, direction="both")

        for neighbor_id, relation in neighbors:
            if neighbor_id in visited:
                # Record cycle: this edge would form a loop back
                cycles_detected.append({
                    "from_id": current_id,
                    "from_name": get_name(current_id),
                    "relation": relation["predicate"],
                    "to_id": neighbor_id,
                    "to_name": get_name(neighbor_id),
                    "at_hop": hop_idx + 1,
                })
                continue

            # Build path step — record actual direction of the edge
            if relation["direction"] == "outgoing":
                step = {
                    "from_id": current_id,
                    "from_name": get_name(current_id),
                    "relation": relation["predicate"],
                    "direction": "outgoing",
                    "to_id": neighbor_id,
                    "to_name": relation["target_name"],
                    "edge_id": relation["id"],
                }
            else:
                step = {
                    "from_id": neighbor_id,
                    "from_name": relation["target_name"],
                    "relation": relation["predicate"],
                    "direction": "incoming",
                    "to_id": current_id,
                    "to_name": get_name(current_id),
                    "traversal_from": current_id,
                    "traversal_to": neighbor_id,
                    "edge_id": relation["id"],
                }

            new_path = path + [step]
            new_visited = visited | {neighbor_id}
            queue.append((neighbor_id, new_path, new_visited, hop_idx + 1))

    return {
        "start": start_entity_id,
        "results": results,
        "cycles_detected": cycles_detected,
    }


def general_bfs_traverse(
    start_id: int,
    max_depth: int = 3,
    predicate_filter: str = None
) -> dict:
    """
    General BFS from a starting node. Uses global visited for shortest paths.
    Always traverses both directions.
    """
    visited = {start_id}
    queue = deque([(start_id, 0, [])])
    layers = {}
    paths = {}
    cycles_detected = []

    while queue:
        current_id, depth, path = queue.popleft()

        if depth > 0:
            layers.setdefault(depth, []).append(current_id)
            paths[current_id] = path

        if depth >= max_depth:
            continue

        neighbors = get_neighbors(current_id, predicate=predicate_filter, direction="both")

        for neighbor_id, relation in neighbors:
            if neighbor_id in visited:
                cycles_detected.append({
                    "from_id": current_id,
                    "to_id": neighbor_id,
                    "relation": relation["predicate"],
                })
                continue
            visited.add(neighbor_id)
            new_path = path + [{
                "from_id": current_id,
                "predicate": relation["predicate"],
                "direction": relation["direction"],
                "to_id": neighbor_id,
                "to_name": relation["target_name"],
                "edge_id": relation["id"],
            }]
            queue.append((neighbor_id, depth + 1, new_path))

    return {"layers": layers, "paths": paths, "cycles_detected": cycles_detected}


def detect_all_cycles() -> list[dict]:
    """
    Detect all cycles in the directed graph using DFS coloring.
    Returns list of cycles found, each as a list of edges forming the cycle.
    """
    db = get_db()
    try:
        entities = db.execute("SELECT id, name FROM entities").fetchall()
        relations = db.execute(
            "SELECT r.id, r.subject_id, r.predicate, r.object_id, s.name as subject_name, o.name as object_name "
            "FROM relations r JOIN entities s ON r.subject_id = s.id JOIN entities o ON r.object_id = o.id"
        ).fetchall()
    finally:
        db.close()

    adj = {}
    for rel in relations:
        adj.setdefault(rel["subject_id"], []).append({
            "target": rel["object_id"],
            "predicate": rel["predicate"],
            "edge_id": rel["id"],
            "subject_name": rel["subject_name"],
            "object_name": rel["object_name"],
        })

    entity_names = {e["id"]: e["name"] for e in entities}
    all_ids = [e["id"] for e in entities]

    WHITE, GRAY, BLACK = 0, 1, 2
    color = {eid: WHITE for eid in all_ids}
    parent = {}
    cycles = []

    def dfs(node, path):
        color[node] = GRAY
        for edge in adj.get(node, []):
            target = edge["target"]
            if color[target] == GRAY:
                # Found a back edge → cycle
                cycle_path = []
                # Trace back from node to target through path
                cycle_start_idx = None
                for i, (pid, eid) in enumerate(path):
                    if pid == target:
                        cycle_start_idx = i
                        break
                if cycle_start_idx is not None:
                    for i in range(cycle_start_idx, len(path)):
                        pid, eid = path[i]
                        cycle_path.append(eid)
                    cycle_path.append({
                        "from_id": node,
                        "from_name": entity_names.get(node, str(node)),
                        "relation": edge["predicate"],
                        "to_id": target,
                        "to_name": entity_names.get(target, str(target)),
                        "edge_id": edge["edge_id"],
                    })
                else:
                    cycle_path.append({
                        "from_id": node,
                        "from_name": entity_names.get(node, str(node)),
                        "relation": edge["predicate"],
                        "to_id": target,
                        "to_name": entity_names.get(target, str(target)),
                        "edge_id": edge["edge_id"],
                    })
                cycles.append(cycle_path)
            elif color[target] == WHITE:
                new_path = path + [(node, {
                    "from_id": node,
                    "from_name": entity_names.get(node, str(node)),
                    "relation": edge["predicate"],
                    "to_id": target,
                    "to_name": entity_names.get(target, str(target)),
                    "edge_id": edge["edge_id"],
                })]
                dfs(target, new_path)
        color[node] = BLACK

    for eid in all_ids:
        if color[eid] == WHITE:
            dfs(eid, [])

    # Normalize cycles: extract edge details
    normalized = []
    for cycle in cycles:
        edges = []
        node_ids = set()
        for item in cycle:
            if isinstance(item, dict):
                edges.append(item)
                node_ids.add(item["from_id"])
                node_ids.add(item["to_id"])
            elif isinstance(item, tuple) and len(item) == 2:
                _, edge_info = item
                if isinstance(edge_info, dict):
                    edges.append(edge_info)
                    node_ids.add(edge_info["from_id"])
                    node_ids.add(edge_info["to_id"])
        if edges:
            normalized.append({
                "edges": edges,
                "node_ids": list(node_ids),
            })

    return normalized
