import json
from database import get_db


def get_neighbors(entity_id: int, predicate: str = None, direction: str = "both") -> list:
    db = get_db()
    results = []
    try:
        if direction in ("outgoing", "both"):
            sql = "SELECT r.*, e.name as target_name, e.entity_type as target_type FROM relations r JOIN entities e ON r.object_id = e.id WHERE r.subject_id = ?"
            params = [entity_id]
            if predicate:
                sql += " AND r.predicate = ?"
                params.append(predicate)
            rows = db.execute(sql, params).fetchall()
            for row in rows:
                results.append((row["object_id"], {
                    "id": row["id"],
                    "predicate": row["predicate"],
                    "direction": "outgoing",
                    "weight": row["weight"],
                    "target_name": row["target_name"],
                    "target_type": row["target_type"],
                }))

        if direction in ("incoming", "both"):
            sql = "SELECT r.*, e.name as target_name, e.entity_type as target_type FROM relations r JOIN entities e ON r.subject_id = e.id WHERE r.object_id = ?"
            params = [entity_id]
            if predicate:
                sql += " AND r.predicate = ?"
                params.append(predicate)
            rows = db.execute(sql, params).fetchall()
            for row in rows:
                results.append((row["subject_id"], {
                    "id": row["id"],
                    "predicate": row["predicate"],
                    "direction": "incoming",
                    "weight": row["weight"],
                    "target_name": row["target_name"],
                    "target_type": row["target_type"],
                }))
    finally:
        db.close()
    return results


def get_all_entity_ids() -> list[int]:
    db = get_db()
    try:
        rows = db.execute("SELECT id FROM entities").fetchall()
        return [row["id"] for row in rows]
    finally:
        db.close()


def get_entity_by_id(entity_id: int) -> dict | None:
    db = get_db()
    try:
        row = db.execute("SELECT * FROM entities WHERE id = ?", (entity_id,)).fetchone()
        if row:
            return dict(row)
        return None
    finally:
        db.close()


def build_adjacency_lists() -> tuple[dict, dict]:
    db = get_db()
    try:
        rows = db.execute("SELECT subject_id, object_id FROM relations").fetchall()
        out_links = {}
        in_links = {}
        for row in rows:
            s, o = row["subject_id"], row["object_id"]
            out_links.setdefault(s, []).append(o)
            in_links.setdefault(o, []).append(s)
        return out_links, in_links
    finally:
        db.close()


def build_undirected_adjacency() -> dict:
    db = get_db()
    try:
        rows = db.execute("SELECT subject_id, object_id FROM relations").fetchall()
        adj = {}
        for row in rows:
            s, o = row["subject_id"], row["object_id"]
            adj.setdefault(s, []).append(o)
            adj.setdefault(o, []).append(s)
        return adj
    finally:
        db.close()
