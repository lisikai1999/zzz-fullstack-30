import heapq
from collections import deque
from services.graph_store import get_neighbors, get_entity_by_id


def bfs_shortest_path(start_id: int, end_id: int) -> dict | None:
    if start_id == end_id:
        entity = get_entity_by_id(start_id)
        return {"path": [entity], "edges": [], "length": 0}

    visited = {start_id}
    queue = deque([(start_id, [start_id], [])])

    while queue:
        current, path_ids, edges = queue.popleft()
        neighbors = get_neighbors(current, direction="both")

        for neighbor_id, relation in neighbors:
            edge_entry = {
                "from_id": current,
                "to_id": neighbor_id,
                "predicate": relation["predicate"],
                "direction": relation["direction"],
                "edge_id": relation["id"],
            }
            if neighbor_id == end_id:
                final_path_ids = path_ids + [end_id]
                final_edges = edges + [edge_entry]
                path_entities = [get_entity_by_id(eid) for eid in final_path_ids]
                return {
                    "path": path_entities,
                    "edges": final_edges,
                    "length": len(final_edges)
                }
            if neighbor_id not in visited:
                visited.add(neighbor_id)
                queue.append((neighbor_id, path_ids + [neighbor_id], edges + [edge_entry]))

    return None


def dijkstra_shortest_path(start_id: int, end_id: int) -> dict | None:
    heap = [(0.0, start_id, [start_id], [])]
    best_cost = {}

    while heap:
        cost, current, path_ids, edges = heapq.heappop(heap)

        if current == end_id:
            path_entities = [get_entity_by_id(eid) for eid in path_ids]
            return {
                "path": path_entities,
                "edges": edges,
                "length": len(edges),
                "total_weight": cost
            }

        if current in best_cost:
            continue
        best_cost[current] = cost

        neighbors = get_neighbors(current, direction="both")
        for neighbor_id, relation in neighbors:
            if neighbor_id not in best_cost:
                new_cost = cost + relation["weight"]
                heapq.heappush(heap, (
                    new_cost,
                    neighbor_id,
                    path_ids + [neighbor_id],
                    edges + [{
                        "from_id": current,
                        "to_id": neighbor_id,
                        "predicate": relation["predicate"],
                        "direction": relation["direction"],
                        "weight": relation["weight"],
                        "edge_id": relation["id"],
                    }]
                ))

    return None
