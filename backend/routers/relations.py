import json
from fastapi import APIRouter, HTTPException, Query
from database import get_db
from models import RelationCreate, RelationResponse

router = APIRouter()


@router.post("", response_model=RelationResponse)
def create_relation(relation: RelationCreate):
    db = get_db()
    try:
        sub = db.execute("SELECT id, name FROM entities WHERE id = ?", (relation.subject_id,)).fetchone()
        obj = db.execute("SELECT id, name FROM entities WHERE id = ?", (relation.object_id,)).fetchone()
        if not sub:
            raise HTTPException(400, f"Subject entity {relation.subject_id} not found")
        if not obj:
            raise HTTPException(400, f"Object entity {relation.object_id} not found")

        cursor = db.execute(
            "INSERT INTO relations (subject_id, predicate, object_id, weight, properties, source, confidence) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (relation.subject_id, relation.predicate, relation.object_id,
             relation.weight, json.dumps(relation.properties), relation.source, relation.confidence)
        )
        db.commit()
        return RelationResponse(
            id=cursor.lastrowid,
            subject_id=relation.subject_id,
            predicate=relation.predicate,
            object_id=relation.object_id,
            weight=relation.weight,
            properties=relation.properties,
            source=relation.source,
            confidence=relation.confidence,
            subject_name=sub["name"],
            object_name=obj["name"],
        )
    except Exception as e:
        if "UNIQUE constraint" in str(e):
            raise HTTPException(400, "This relation triple already exists")
        raise
    finally:
        db.close()


@router.get("")
def list_relations(
    subject_id: int = None,
    object_id: int = None,
    predicate: str = None,
    skip: int = 0,
    limit: int = Query(default=100, le=1000)
):
    db = get_db()
    try:
        sql = """SELECT r.*, s.name as subject_name, o.name as object_name
                 FROM relations r
                 JOIN entities s ON r.subject_id = s.id
                 JOIN entities o ON r.object_id = o.id
                 WHERE 1=1"""
        params = []
        if subject_id is not None:
            sql += " AND r.subject_id = ?"
            params.append(subject_id)
        if object_id is not None:
            sql += " AND r.object_id = ?"
            params.append(object_id)
        if predicate:
            sql += " AND r.predicate = ?"
            params.append(predicate)
        sql += " ORDER BY r.id LIMIT ? OFFSET ?"
        params.extend([limit, skip])
        rows = db.execute(sql, params).fetchall()
        return [
            {**dict(row), "properties": json.loads(row["properties"])}
            for row in rows
        ]
    finally:
        db.close()


@router.delete("/{relation_id}")
def delete_relation(relation_id: int):
    db = get_db()
    try:
        existing = db.execute("SELECT * FROM relations WHERE id = ?", (relation_id,)).fetchone()
        if not existing:
            raise HTTPException(404, "Relation not found")
        db.execute("DELETE FROM relations WHERE id = ?", (relation_id,))
        db.commit()
        return {"status": "deleted", "id": relation_id}
    finally:
        db.close()
