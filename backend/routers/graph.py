import json
from fastapi import APIRouter, Query
from database import get_db

router = APIRouter()


@router.get("/subgraph")
def get_subgraph(
    center: int = Query(...),
    depth: int = Query(default=2, le=5)
):
    db = get_db()
    try:
        center_entity = db.execute("SELECT * FROM entities WHERE id = ?", (center,)).fetchone()
        if not center_entity:
            return {"nodes": [], "edges": []}

        nodes = []
        edges = []
        visited = set()
        current_layer = [center]
        visited.add(center)

        nodes.append({
            "id": center,
            "label": center_entity["name"],
            "entity_type": center_entity["entity_type"],
            "properties": json.loads(center_entity["properties"]),
        })

        for _ in range(depth):
            next_layer = []
            for nid in current_layer:
                out_rels = db.execute(
                    "SELECT r.id as rel_id, r.predicate, r.object_id, e.name, e.entity_type, e.properties FROM relations r JOIN entities e ON r.object_id = e.id WHERE r.subject_id = ?",
                    (nid,)
                ).fetchall()
                for rel in out_rels:
                    oid = rel["object_id"]
                    if oid not in visited:
                        visited.add(oid)
                        next_layer.append(oid)
                        nodes.append({
                            "id": oid,
                            "label": rel["name"],
                            "entity_type": rel["entity_type"],
                            "properties": json.loads(rel["properties"]),
                        })
                    edges.append({
                        "id": rel["rel_id"],
                        "from": nid,
                        "to": oid,
                        "label": rel["predicate"],
                    })

                in_rels = db.execute(
                    "SELECT r.id as rel_id, r.predicate, r.subject_id, e.name, e.entity_type, e.properties FROM relations r JOIN entities e ON r.subject_id = e.id WHERE r.object_id = ?",
                    (nid,)
                ).fetchall()
                for rel in in_rels:
                    sid = rel["subject_id"]
                    if sid not in visited:
                        visited.add(sid)
                        next_layer.append(sid)
                        nodes.append({
                            "id": sid,
                            "label": rel["name"],
                            "entity_type": rel["entity_type"],
                            "properties": json.loads(rel["properties"]),
                        })
                    edges.append({
                        "id": rel["rel_id"],
                        "from": sid,
                        "to": nid,
                        "label": rel["predicate"],
                    })

            current_layer = next_layer

        return {"nodes": nodes, "edges": edges}
    finally:
        db.close()


@router.get("/full")
def get_full_graph(limit: int = Query(default=200, le=1000)):
    db = get_db()
    try:
        entity_rows = db.execute("SELECT * FROM entities LIMIT ?", (limit,)).fetchall()
        entity_ids = {row["id"] for row in entity_rows}

        nodes = [{
            "id": row["id"],
            "label": row["name"],
            "entity_type": row["entity_type"],
            "properties": json.loads(row["properties"]),
        } for row in entity_rows]

        relation_rows = db.execute(
            "SELECT * FROM relations WHERE subject_id IN ({}) AND object_id IN ({})".format(
                ",".join("?" * len(entity_ids)),
                ",".join("?" * len(entity_ids)),
            ),
            list(entity_ids) + list(entity_ids)
        ).fetchall()

        edges = [{
            "id": row["id"],
            "from": row["subject_id"],
            "to": row["object_id"],
            "label": row["predicate"],
        } for row in relation_rows]

        return {"nodes": nodes, "edges": edges}
    finally:
        db.close()
