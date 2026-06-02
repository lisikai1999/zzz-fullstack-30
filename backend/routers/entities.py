import json
from fastapi import APIRouter, HTTPException, Query
from database import get_db
from models import EntityCreate, EntityUpdate, EntityResponse

router = APIRouter()


@router.post("", response_model=EntityResponse)
def create_entity(entity: EntityCreate):
    db = get_db()
    try:
        cursor = db.execute(
            "INSERT INTO entities (name, entity_type, properties) VALUES (?, ?, ?)",
            (entity.name, entity.entity_type, json.dumps(entity.properties))
        )
        db.commit()
        row = db.execute("SELECT * FROM entities WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return EntityResponse(
            id=row["id"], name=row["name"], entity_type=row["entity_type"],
            properties=json.loads(row["properties"]),
            created_at=row["created_at"], updated_at=row["updated_at"]
        )
    except Exception as e:
        if "UNIQUE constraint" in str(e):
            raise HTTPException(400, "Entity with this name and type already exists")
        raise
    finally:
        db.close()


@router.get("")
def list_entities(
    entity_type: str = None,
    search: str = None,
    skip: int = 0,
    limit: int = Query(default=100, le=1000)
):
    db = get_db()
    try:
        sql = "SELECT * FROM entities WHERE 1=1"
        params = []
        if entity_type:
            sql += " AND entity_type = ?"
            params.append(entity_type)
        if search:
            sql += " AND name LIKE ?"
            params.append(f"%{search}%")
        sql += " ORDER BY id LIMIT ? OFFSET ?"
        params.extend([limit, skip])
        rows = db.execute(sql, params).fetchall()
        return [
            {**dict(row), "properties": json.loads(row["properties"])}
            for row in rows
        ]
    finally:
        db.close()


@router.get("/{entity_id}")
def get_entity(entity_id: int):
    db = get_db()
    try:
        row = db.execute("SELECT * FROM entities WHERE id = ?", (entity_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Entity not found")
        relations_out = db.execute(
            "SELECT r.*, e.name as object_name, e.entity_type as object_type FROM relations r JOIN entities e ON r.object_id = e.id WHERE r.subject_id = ?",
            (entity_id,)
        ).fetchall()
        relations_in = db.execute(
            "SELECT r.*, e.name as subject_name, e.entity_type as subject_type FROM relations r JOIN entities e ON r.subject_id = e.id WHERE r.object_id = ?",
            (entity_id,)
        ).fetchall()
        return {
            **dict(row),
            "properties": json.loads(row["properties"]),
            "relations_outgoing": [dict(r) for r in relations_out],
            "relations_incoming": [dict(r) for r in relations_in],
        }
    finally:
        db.close()


@router.put("/{entity_id}")
def update_entity(entity_id: int, update: EntityUpdate):
    db = get_db()
    try:
        existing = db.execute("SELECT * FROM entities WHERE id = ?", (entity_id,)).fetchone()
        if not existing:
            raise HTTPException(404, "Entity not found")
        fields = []
        params = []
        if update.name is not None:
            fields.append("name = ?")
            params.append(update.name)
        if update.entity_type is not None:
            fields.append("entity_type = ?")
            params.append(update.entity_type)
        if update.properties is not None:
            fields.append("properties = ?")
            params.append(json.dumps(update.properties))
        if fields:
            fields.append("updated_at = CURRENT_TIMESTAMP")
            params.append(entity_id)
            db.execute(f"UPDATE entities SET {', '.join(fields)} WHERE id = ?", params)
            db.commit()
        row = db.execute("SELECT * FROM entities WHERE id = ?", (entity_id,)).fetchone()
        return {**dict(row), "properties": json.loads(row["properties"])}
    finally:
        db.close()


@router.delete("/{entity_id}")
def delete_entity(entity_id: int):
    db = get_db()
    try:
        existing = db.execute("SELECT * FROM entities WHERE id = ?", (entity_id,)).fetchone()
        if not existing:
            raise HTTPException(404, "Entity not found")
        db.execute("DELETE FROM entities WHERE id = ?", (entity_id,))
        db.commit()
        return {"status": "deleted", "id": entity_id}
    finally:
        db.close()


@router.get("/{entity_id}/neighbors")
def get_neighbors(entity_id: int, depth: int = Query(default=1, le=5)):
    db = get_db()
    try:
        existing = db.execute("SELECT * FROM entities WHERE id = ?", (entity_id,)).fetchone()
        if not existing:
            raise HTTPException(404, "Entity not found")

        nodes = []
        edges = []
        visited = {entity_id}
        current_layer = [entity_id]

        nodes.append({
            "id": entity_id,
            "name": existing["name"],
            "entity_type": existing["entity_type"],
            "properties": json.loads(existing["properties"]),
        })

        for _ in range(depth):
            next_layer = []
            for nid in current_layer:
                out_rels = db.execute(
                    "SELECT r.*, e.name, e.entity_type, e.properties FROM relations r JOIN entities e ON r.object_id = e.id WHERE r.subject_id = ?",
                    (nid,)
                ).fetchall()
                for rel in out_rels:
                    if rel["object_id"] not in visited:
                        visited.add(rel["object_id"])
                        next_layer.append(rel["object_id"])
                        nodes.append({
                            "id": rel["object_id"],
                            "name": rel["name"],
                            "entity_type": rel["entity_type"],
                            "properties": json.loads(rel["properties"]),
                        })
                    edges.append({
                        "id": rel["id"],
                        "from": nid,
                        "to": rel["object_id"],
                        "label": rel["predicate"],
                    })

                in_rels = db.execute(
                    "SELECT r.*, e.name, e.entity_type, e.properties FROM relations r JOIN entities e ON r.subject_id = e.id WHERE r.object_id = ?",
                    (nid,)
                ).fetchall()
                for rel in in_rels:
                    if rel["subject_id"] not in visited:
                        visited.add(rel["subject_id"])
                        next_layer.append(rel["subject_id"])
                        nodes.append({
                            "id": rel["subject_id"],
                            "name": rel["name"],
                            "entity_type": rel["entity_type"],
                            "properties": json.loads(rel["properties"]),
                        })
                    edges.append({
                        "id": rel["id"],
                        "from": rel["subject_id"],
                        "to": nid,
                        "label": rel["predicate"],
                    })

            current_layer = next_layer

        return {"nodes": nodes, "edges": edges}
    finally:
        db.close()
