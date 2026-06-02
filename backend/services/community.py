import random
from database import get_db
from services.graph_store import get_all_entity_ids, build_undirected_adjacency


def label_propagation(max_iterations: int = 50) -> dict:
    db = get_db()
    try:
        all_entities = get_all_entity_ids()
        if not all_entities:
            return {"communities": [], "num_communities": 0}

        adjacency = build_undirected_adjacency()

        labels = {eid: eid for eid in all_entities}

        iterations_run = 0
        for iteration in range(max_iterations):
            iterations_run = iteration + 1
            changed = False
            nodes = list(all_entities)
            random.shuffle(nodes)

            for node in nodes:
                neighbors = adjacency.get(node, [])
                if not neighbors:
                    continue

                label_counts = {}
                for neighbor in neighbors:
                    lbl = labels[neighbor]
                    label_counts[lbl] = label_counts.get(lbl, 0) + 1

                max_count = max(label_counts.values())
                candidates = [lbl for lbl, cnt in label_counts.items() if cnt == max_count]

                if labels[node] in candidates:
                    new_label = labels[node]
                else:
                    new_label = random.choice(candidates)

                if new_label != labels[node]:
                    labels[node] = new_label
                    changed = True

            if not changed:
                break

        community_groups = {}
        for eid, label in labels.items():
            community_groups.setdefault(label, []).append(eid)

        communities = []
        for label, members in community_groups.items():
            member_details = []
            for mid in members:
                entity = db.execute("SELECT name, entity_type FROM entities WHERE id = ?", (mid,)).fetchone()
                if entity:
                    member_details.append({
                        "id": mid,
                        "name": entity["name"],
                        "entity_type": entity["entity_type"]
                    })
            communities.append({
                "id": label,
                "members": member_details,
                "size": len(members)
            })

        communities.sort(key=lambda x: x["size"], reverse=True)

        return {
            "communities": communities,
            "num_communities": len(communities),
            "iterations": iterations_run
        }
    finally:
        db.close()
