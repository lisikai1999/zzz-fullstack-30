import json
from fastapi import APIRouter
from database import get_db
from models import TextIngestionRequest, TripleIngestionRequest
from services.extraction import extract_from_text

router = APIRouter()


@router.post("/text")
def ingest_text(req: TextIngestionRequest):
    result = extract_from_text(req.text)
    return result


@router.post("/triples")
def ingest_triples(req: TripleIngestionRequest):
    db = get_db()
    entities_created = []
    relations_created = []
    try:
        for triple in req.triples:
            subject_name = triple.get("subject", "")
            subject_type = triple.get("subject_type", "Entity")
            predicate = triple.get("predicate", "")
            object_name = triple.get("object", "")
            object_type = triple.get("object_type", "Entity")

            if not subject_name or not predicate or not object_name:
                continue

            sub_row = db.execute(
                "SELECT id FROM entities WHERE name = ? AND entity_type = ?",
                (subject_name, subject_type)
            ).fetchone()
            if not sub_row:
                cursor = db.execute(
                    "INSERT INTO entities (name, entity_type) VALUES (?, ?)",
                    (subject_name, subject_type)
                )
                sub_id = cursor.lastrowid
                entities_created.append({"id": sub_id, "name": subject_name, "type": subject_type})
            else:
                sub_id = sub_row["id"]

            obj_row = db.execute(
                "SELECT id FROM entities WHERE name = ? AND entity_type = ?",
                (object_name, object_type)
            ).fetchone()
            if not obj_row:
                cursor = db.execute(
                    "INSERT INTO entities (name, entity_type) VALUES (?, ?)",
                    (object_name, object_type)
                )
                obj_id = cursor.lastrowid
                entities_created.append({"id": obj_id, "name": object_name, "type": object_type})
            else:
                obj_id = obj_row["id"]

            existing_rel = db.execute(
                "SELECT id FROM relations WHERE subject_id = ? AND predicate = ? AND object_id = ?",
                (sub_id, predicate, obj_id)
            ).fetchone()
            if not existing_rel:
                cursor = db.execute(
                    "INSERT INTO relations (subject_id, predicate, object_id, source) VALUES (?, ?, ?, 'imported')",
                    (sub_id, predicate, obj_id)
                )
                relations_created.append({
                    "id": cursor.lastrowid,
                    "subject": subject_name,
                    "predicate": predicate,
                    "object": object_name,
                })

        db.commit()
    finally:
        db.close()

    return {
        "entities_created": entities_created,
        "relations_created": relations_created,
        "total_triples_processed": len(req.triples),
    }
