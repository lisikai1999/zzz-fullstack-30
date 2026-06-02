import time
import json
from fastapi import APIRouter
from database import get_db
from models import QueryRequest, QueryResponse
from services.nlp_parser import parse_question, resolve_entities, resolve_by_predicate
from services.traversal import multi_hop_query, general_bfs_traverse
from services.graph_store import get_entity_by_id, get_neighbors

router = APIRouter()


def predicate_chain_query(parsed) -> dict:
    """
    For multi-predicate queries without named entities (e.g. "哪些产品依赖了已停止维护的组件"):
    Strategy: find the LAST predicate's entities, then traverse backwards through preceding predicates.

    Example: predicates=["依赖", "停止维护"], type_filter="Product"
    1. Find all entities with "停止维护" relation → get their subjects/objects
    2. Find entities connected to those via "依赖" relation
    3. Filter by type_filter if specified
    """
    predicates = parsed.predicates
    entity_type_filter = parsed.entity_type_filter

    if not predicates:
        return {"results": [], "paths": [], "cycles_detected": []}

    # Start from the last (deepest) predicate — find entities involved
    db = get_db()
    try:
        # Find entities that are subjects of the last predicate
        last_pred = predicates[-1]
        anchor_rows = db.execute(
            "SELECT r.subject_id, r.object_id, r.id as rel_id, r.predicate, "
            "s.name as subject_name, s.entity_type as subject_type, "
            "o.name as object_name, o.entity_type as object_type "
            "FROM relations r "
            "JOIN entities s ON r.subject_id = s.id "
            "JOIN entities o ON r.object_id = o.id "
            "WHERE r.predicate = ?",
            (last_pred,)
        ).fetchall()
    finally:
        db.close()

    if not anchor_rows:
        return {"results": [], "paths": [], "cycles_detected": []}

    # The "anchors" are the subjects of the last predicate (entities that HAVE that predicate)
    anchor_entities = set()
    anchor_info = {}
    for row in anchor_rows:
        anchor_entities.add(row["subject_id"])
        anchor_info[row["subject_id"]] = {
            "id": row["subject_id"],
            "name": row["subject_name"],
            "entity_type": row["subject_type"],
            "last_rel_id": row["rel_id"],
            "last_rel_to_id": row["object_id"],
            "last_rel_to_name": row["object_name"],
        }

    # Now traverse backwards from anchors through remaining predicates
    results = []
    all_paths = []

    if len(predicates) >= 2:
        # For each anchor, find entities connected via the first predicate(s)
        earlier_predicates = predicates[:-1]

        for anchor_id in anchor_entities:
            info = anchor_info[anchor_id]
            # Find entities connected to this anchor via earlier predicates (as object → subject has the predicate TO anchor)
            neighbors = get_neighbors(anchor_id, predicate=earlier_predicates[0] if earlier_predicates else None, direction="both")
            for neighbor_id, relation in neighbors:
                entity = get_entity_by_id(neighbor_id)
                if not entity:
                    continue
                # Apply type filter
                if entity_type_filter and entity["entity_type"] != entity_type_filter:
                    continue

                # Build the reasoning path
                path = []
                # First hop: neighbor --[predicate]--> anchor
                if relation["direction"] == "outgoing":
                    path.append({
                        "from_id": anchor_id,
                        "from_name": info["name"],
                        "relation": relation["predicate"],
                        "direction": "outgoing",
                        "to_id": neighbor_id,
                        "to_name": entity["name"],
                        "edge_id": relation["id"],
                    })
                else:
                    path.append({
                        "from_id": neighbor_id,
                        "from_name": entity["name"],
                        "relation": relation["predicate"],
                        "direction": "outgoing",
                        "to_id": anchor_id,
                        "to_name": info["name"],
                        "edge_id": relation["id"],
                        "traversal_from": anchor_id,
                        "traversal_to": neighbor_id,
                    })

                # Second hop: anchor --[last_pred]--> object
                path.append({
                    "from_id": info["id"],
                    "from_name": info["name"],
                    "relation": last_pred,
                    "direction": "outgoing",
                    "to_id": info["last_rel_to_id"],
                    "to_name": info["last_rel_to_name"],
                    "edge_id": info["last_rel_id"],
                })

                results.append({
                    "entity_id": neighbor_id,
                    "entity": entity,
                    "path": path,
                    "hops": 2,
                })
                all_paths.append(path)
    else:
        # Single predicate, no named entity: return all subjects/objects filtered by type
        for anchor_id in anchor_entities:
            entity = get_entity_by_id(anchor_id)
            if not entity:
                continue
            if entity_type_filter and entity["entity_type"] != entity_type_filter:
                continue
            results.append({
                "entity_id": anchor_id,
                "entity": entity,
                "path": [],
                "hops": 1,
            })

    return {"results": results, "paths": all_paths, "cycles_detected": []}


@router.post("", response_model=QueryResponse)
def ask_question(req: QueryRequest):
    start_time = time.time()

    parsed = parse_question(req.question)
    resolved = resolve_entities(parsed.entities)

    all_results = []
    all_paths = []
    all_cycles = []

    if resolved:
        # Named entity found: do graph traversal from those entities
        for entity in resolved:
            result = multi_hop_query(
                start_entity_id=entity["id"],
                target_predicates=parsed.predicates if parsed.predicates else None,
                max_hops=parsed.hops,
                direction="both",
            )
            all_results.extend(result["results"])
            for r in result["results"]:
                all_paths.append(r["path"])
            all_cycles.extend(result.get("cycles_detected", []))
    elif parsed.predicates:
        # No named entity but predicates detected: predicate-driven query
        result = predicate_chain_query(parsed)
        all_results = result["results"]
        all_paths = result["paths"]
        all_cycles = result.get("cycles_detected", [])
    else:
        elapsed = (time.time() - start_time) * 1000
        return QueryResponse(
            question=req.question,
            answer="未能识别到相关实体或关系，请尝试更具体的描述或使用引号标注实体名称。",
            reasoning_paths=[],
            entities_found=[],
            hops=0,
            execution_time_ms=round(elapsed, 2),
        )

    # Filter by type if applicable and we have many results
    if parsed.entity_type_filter and resolved:
        typed_results = [r for r in all_results if r.get("entity") and r["entity"].get("entity_type") == parsed.entity_type_filter]
        if typed_results:
            all_results = typed_results
            all_paths = [r["path"] for r in typed_results]

    # For multi-predicate queries with named entities, prefer full-chain results
    if parsed.predicates and len(parsed.predicates) > 1 and resolved:
        full_predicate_results = []
        for r in all_results:
            path_predicates = [step.get("relation") for step in r["path"]]
            if all(p in path_predicates for p in parsed.predicates):
                full_predicate_results.append(r)
        if full_predicate_results:
            all_results = full_predicate_results
            all_paths = [r["path"] for r in full_predicate_results]

    seen_ids = set()
    unique_entities = []
    for r in all_results:
        if r["entity_id"] not in seen_ids:
            seen_ids.add(r["entity_id"])
            unique_entities.append(r.get("entity") or get_entity_by_id(r["entity_id"]))

    if unique_entities:
        entity_names = [e["name"] for e in unique_entities if e]
        answer = f"找到 {len(entity_names)} 个相关实体：{'、'.join(entity_names[:20])}"
        if len(entity_names) > 20:
            answer += f"...等共 {len(entity_names)} 个"
    else:
        answer = "未找到符合条件的结果。请尝试其他问法或检查实体名称。"

    if all_cycles:
        answer += f"\n（遍历过程中检测到 {len(all_cycles)} 处环路，已自动跳过避免死循环）"

    elapsed = (time.time() - start_time) * 1000

    db = get_db()
    try:
        db.execute(
            "INSERT INTO query_log (question, parsed_query, answer, reasoning_path, hops, execution_time_ms) VALUES (?, ?, ?, ?, ?, ?)",
            (req.question, json.dumps({"intent": parsed.intent, "entities": parsed.entities, "predicates": parsed.predicates}),
             answer, json.dumps(all_paths[:10]), parsed.hops, round(elapsed, 2))
        )
        db.commit()
    finally:
        db.close()

    return QueryResponse(
        question=req.question,
        answer=answer,
        reasoning_paths=all_paths[:10],
        entities_found=[{"id": e["id"], "name": e["name"], "type": e["entity_type"]} for e in unique_entities if e],
        hops=parsed.hops,
        execution_time_ms=round(elapsed, 2),
        cycles_detected=all_cycles,
    )


@router.get("/history")
def query_history(limit: int = 20):
    db = get_db()
    try:
        rows = db.execute(
            "SELECT * FROM query_log ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        db.close()
