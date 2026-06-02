from pydantic import BaseModel
from typing import Optional


class EntityCreate(BaseModel):
    name: str
    entity_type: str
    properties: dict = {}


class EntityUpdate(BaseModel):
    name: Optional[str] = None
    entity_type: Optional[str] = None
    properties: Optional[dict] = None


class EntityResponse(BaseModel):
    id: int
    name: str
    entity_type: str
    properties: dict = {}
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class RelationCreate(BaseModel):
    subject_id: int
    predicate: str
    object_id: int
    weight: float = 1.0
    properties: dict = {}
    source: str = "manual"
    confidence: float = 1.0


class RelationResponse(BaseModel):
    id: int
    subject_id: int
    predicate: str
    object_id: int
    weight: float = 1.0
    properties: dict = {}
    source: str = "manual"
    confidence: float = 1.0
    subject_name: Optional[str] = None
    object_name: Optional[str] = None


class QueryRequest(BaseModel):
    question: str


class QueryResponse(BaseModel):
    question: str
    answer: str
    reasoning_paths: list = []
    entities_found: list = []
    hops: int = 0
    execution_time_ms: float = 0
    cycles_detected: list = []


class TextIngestionRequest(BaseModel):
    text: str


class TripleIngestionRequest(BaseModel):
    triples: list[dict]


class PathResponse(BaseModel):
    path: list = []
    edges: list = []
    length: int = 0
    total_weight: float = 0


class CentralityResponse(BaseModel):
    metric: str
    scores: list[dict] = []


class CommunityResponse(BaseModel):
    communities: list[dict] = []
    num_communities: int = 0


class SubgraphResponse(BaseModel):
    nodes: list[dict] = []
    edges: list[dict] = []
