from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from database import init_db
from routers import entities, relations, ingestion, query, analysis, graph


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Knowledge Graph Q&A", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(entities.router, prefix="/api/entities", tags=["entities"])
app.include_router(relations.router, prefix="/api/relations", tags=["relations"])
app.include_router(ingestion.router, prefix="/api/ingest", tags=["ingestion"])
app.include_router(query.router, prefix="/api/query", tags=["query"])
app.include_router(analysis.router, prefix="/api/analysis", tags=["analysis"])
app.include_router(graph.router, prefix="/api/graph", tags=["graph"])


@app.get("/api/health")
def health():
    return {"status": "ok"}
