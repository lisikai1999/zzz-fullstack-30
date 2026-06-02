import re
import json
from database import get_db


ENTITY_TYPE_PATTERNS = {
    "Person": [
        r"[一-鿿]{2,4}(?=\s*(?:负责|管理|主管|参与|开发|维护|汇报|领导|带领))",
    ],
    "Project": [
        r"[A-Z][\w\-]*(?:\s*项目)",
        r"(?:项目\s*)[A-Z][\w\-]*",
    ],
    "Product": [
        r"[A-Z][\w\-]*(?:\s*产品|系统|平台|服务)",
    ],
    "Department": [
        r"[一-鿿]*(?:部|组|团队|中心)",
    ],
    "Component": [
        r"[A-Za-z][\w\-\.]*(?:\s*组件|模块|库|SDK|API)",
    ],
}

RELATION_PATTERNS = [
    (r"(.+?)(?:负责|管理|主管)(.+)", "负责"),
    (r"(.+?)(?:属于|隶属于?)(.+)", "属于"),
    (r"(.+?)(?:依赖|使用|基于)(.+)", "依赖"),
    (r"(.+?)(?:参与|加入)(.+)", "参与"),
    (r"(.+?)(?:开发|研发|维护)(.+)", "开发"),
    (r"(.+?)(?:包含|包括)(.+)", "包含"),
    (r"(.+?)(?:位于|在)(.+)", "位于"),
    (r"(.+?)(?:创建|创立|创办)了?(.+)", "创建"),
    (r"(.+?)(?:是|为)(.+?)(?:的(?:负责人|主管|经理|组长))", "负责"),
    (r"(.+?)(?:汇报给|report\s*to)(.+)", "汇报"),
    (r"(.+?)(?:已停止维护|已废弃|deprecated)", "停止维护"),
]


def extract_from_text(text: str) -> dict:
    db = get_db()
    entities_created = []
    relations_created = []

    try:
        sentences = re.split(r'[。！？;\n]+', text)
        sentences = [s.strip() for s in sentences if s.strip()]

        extracted_entities = {}
        extracted_relations = []

        for sentence in sentences:
            for entity_type, patterns in ENTITY_TYPE_PATTERNS.items():
                for pattern in patterns:
                    matches = re.findall(pattern, sentence)
                    for match in matches:
                        name = match.strip()
                        if name and len(name) >= 2:
                            extracted_entities[name] = entity_type

            for pattern, predicate in RELATION_PATTERNS:
                m = re.search(pattern, sentence)
                if m:
                    subject = m.group(1).strip().rstrip("，,、 ")
                    obj = m.group(2).strip().rstrip("，,、 ")
                    if subject and obj and len(subject) >= 2 and len(obj) >= 2:
                        extracted_relations.append((subject, predicate, obj))
                        if subject not in extracted_entities:
                            extracted_entities[subject] = _guess_type(subject)
                        if obj not in extracted_entities:
                            extracted_entities[obj] = _guess_type(obj)

        for name, entity_type in extracted_entities.items():
            existing = db.execute(
                "SELECT id FROM entities WHERE name = ? AND entity_type = ?",
                (name, entity_type)
            ).fetchone()
            if existing:
                entities_created.append({"id": existing["id"], "name": name, "type": entity_type, "status": "existing"})
            else:
                cursor = db.execute(
                    "INSERT INTO entities (name, entity_type) VALUES (?, ?)",
                    (name, entity_type)
                )
                entities_created.append({"id": cursor.lastrowid, "name": name, "type": entity_type, "status": "created"})

        db.commit()

        for subject_name, predicate, object_name in extracted_relations:
            sub_row = db.execute("SELECT id FROM entities WHERE name = ?", (subject_name,)).fetchone()
            obj_row = db.execute("SELECT id FROM entities WHERE name = ?", (object_name,)).fetchone()
            if sub_row and obj_row:
                existing = db.execute(
                    "SELECT id FROM relations WHERE subject_id = ? AND predicate = ? AND object_id = ?",
                    (sub_row["id"], predicate, obj_row["id"])
                ).fetchone()
                if not existing:
                    cursor = db.execute(
                        "INSERT INTO relations (subject_id, predicate, object_id, source) VALUES (?, ?, ?, 'extracted')",
                        (sub_row["id"], predicate, obj_row["id"])
                    )
                    relations_created.append({
                        "id": cursor.lastrowid,
                        "subject": subject_name,
                        "predicate": predicate,
                        "object": object_name,
                        "status": "created"
                    })
                else:
                    relations_created.append({
                        "id": existing["id"],
                        "subject": subject_name,
                        "predicate": predicate,
                        "object": object_name,
                        "status": "existing"
                    })

        db.commit()
    finally:
        db.close()

    return {
        "entities": entities_created,
        "relations": relations_created,
    }


def _guess_type(name: str) -> str:
    if re.search(r'项目$', name):
        return "Project"
    if re.search(r'部|组|团队|中心$', name):
        return "Department"
    if re.search(r'产品|系统|平台|服务$', name):
        return "Product"
    if re.search(r'组件|模块|库|SDK|API$', name):
        return "Component"
    if re.match(r'[一-鿿]{2,4}$', name):
        return "Person"
    return "Entity"
