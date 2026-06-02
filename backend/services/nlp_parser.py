import re
from dataclasses import dataclass, field
from database import get_db


@dataclass
class ParsedQuery:
    intent: str = "find_entity"
    entities: list = field(default_factory=list)
    predicates: list = field(default_factory=list)
    hops: int = 1
    direction: str = "both"
    entity_type_filter: str = ""
    raw: str = ""


PREDICATE_PATTERNS = {
    r"负责|管理|主管": "负责",
    r"属于|隶属|归属": "属于",
    r"依赖|使用|用了|基于": "依赖",
    r"参与|参加|加入": "参与",
    r"开发|研发": "开发",
    r"包含|包括|含有": "包含",
    r"合作|协作": "合作",
    r"汇报|report": "汇报",
    r"works?\s*(?:at|for)|工作于|就职": "工作于",
    r"located|位于|坐落": "位于",
    r"founded|创建|创立|创办": "创建",
    r"owns?|拥有": "拥有",
    r"depends?\s*on|依赖于": "依赖",
    r"maintains?|维护(?!.*停止)": "维护",
    r"leads?|领导|带领": "负责",
    r"停止维护|已废弃|deprecated|已停止": "停止维护",
    r"产出|输出|产生": "产出",
}

MULTI_HOP_INDICATORS = [
    (r"还.+哪些|也.+什么", 2),
    (r"的.+的", 2),
    (r"通过.+的", 2),
    (r"间接", 2),
    (r"链路|链条|路径", 3),
    (r"已.+的", 2),
]

INTENT_PATTERNS = [
    (r"最短路径|怎么连|如何关联|path", "shortest_path"),
    (r"谁|哪些人|哪个人|who", "find_entity"),
    (r"什么|哪些|哪个|what|which", "find_entity"),
    (r"多少|数量|几个|count", "count"),
    (r"关系|关联|连接|connect", "find_relation"),
    (r"重要|核心|关键|中心", "centrality"),
]

TYPE_KEYWORDS = {
    r"产品": "Product",
    r"项目": "Project",
    r"人|员工|同事|负责人": "Person",
    r"部门|团队|组": "Department",
    r"组件|模块|库|SDK|服务": "Component",
}


def parse_question(question: str) -> ParsedQuery:
    q = question.strip()

    intent = "find_entity"
    for pattern, detected_intent in INTENT_PATTERNS:
        if re.search(pattern, q, re.IGNORECASE):
            intent = detected_intent
            break

    entities = []
    quoted = re.findall(r'["""]([^"""]+)["""]', q)
    entities.extend(quoted)

    db = get_db()
    try:
        all_entities = db.execute("SELECT id, name, entity_type FROM entities").fetchall()
        for entity in all_entities:
            if entity["name"] in q and entity["name"] not in entities:
                entities.append(entity["name"])
    finally:
        db.close()

    predicates = []
    for pattern, predicate in PREDICATE_PATTERNS.items():
        if re.search(pattern, q, re.IGNORECASE):
            if predicate not in predicates:
                predicates.append(predicate)

    hops = 1
    for pattern, hop_count in MULTI_HOP_INDICATORS:
        if re.search(pattern, q):
            hops = max(hops, hop_count)
            break
    if len(predicates) > 1:
        hops = max(hops, len(predicates))

    # Detect entity type filter from question
    entity_type_filter = ""
    for pattern, etype in TYPE_KEYWORDS.items():
        if re.search(pattern, q):
            entity_type_filter = etype
            break

    direction = "both"

    if hops >= 2 and intent == "find_entity":
        intent = "multi_hop"

    return ParsedQuery(
        intent=intent,
        entities=entities,
        predicates=predicates,
        hops=hops,
        direction=direction,
        entity_type_filter=entity_type_filter,
        raw=q,
    )


def resolve_entities(entity_names: list[str]) -> list[dict]:
    db = get_db()
    resolved = []
    try:
        for name in entity_names:
            row = db.execute(
                "SELECT id, name, entity_type FROM entities WHERE name = ?", (name,)
            ).fetchone()
            if row:
                resolved.append(dict(row))
                continue
            row = db.execute(
                "SELECT id, name, entity_type FROM entities WHERE name LIKE ?",
                (f"%{name}%",)
            ).fetchone()
            if row:
                resolved.append(dict(row))
    finally:
        db.close()
    return resolved


def resolve_by_predicate(predicate: str) -> list[dict]:
    """Find entities involved in a specific predicate (as subject or object)."""
    db = get_db()
    results = []
    try:
        rows = db.execute(
            "SELECT DISTINCT e.id, e.name, e.entity_type FROM relations r "
            "JOIN entities e ON r.subject_id = e.id WHERE r.predicate = ?",
            (predicate,)
        ).fetchall()
        results.extend([dict(r) for r in rows])
        rows = db.execute(
            "SELECT DISTINCT e.id, e.name, e.entity_type FROM relations r "
            "JOIN entities e ON r.object_id = e.id WHERE r.predicate = ?",
            (predicate,)
        ).fetchall()
        results.extend([dict(r) for r in rows])
    finally:
        db.close()
    # Deduplicate
    seen = set()
    unique = []
    for r in results:
        if r["id"] not in seen:
            seen.add(r["id"])
            unique.append(r)
    return unique
