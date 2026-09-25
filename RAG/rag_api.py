"""FastAPI server for the Quran & Hadith RAG system."""

import logging
from contextlib import asynccontextmanager
from typing import Optional

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from rag_config import API_HOST, API_KEY, API_PORT
from rag_generator import Generator
from rag_guardrails import InputGuardrails, OutputGuardrails
from rag_ingest import QuranHadithIngester
from rag_metrics import HallucinationDetector, HallucinationMetrics
from rag_retriever import Retriever

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


# --- Global state ---
class RAGState:
    def __init__(self):
        self.retriever: Optional[Retriever] = None
        self.generator: Optional[Generator] = None
        self.input_guard = InputGuardrails()
        self.output_guard = OutputGuardrails()
        self.hallucination_detector = HallucinationDetector()
        self.ingester: Optional[QuranHadithIngester] = None


state = RAGState()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize RAG components on startup."""
    logger.info("Initializing RAG system...")
    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer("all-MiniLM-L6-v2")
        state.retriever = Retriever(model)
        state.generator = Generator()
        # Ingester reuses same model to avoid double-load
        from rag_ingest import QuranHadithIngester as Ingester
        state.ingester = Ingester.__new__(Ingester)
        state.ingester.model = model
        state.ingester.dimension = 384
        logger.info("RAG system initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize RAG: {e}")
    yield


app = FastAPI(
    title="Quran & Hadith RAG API",
    description="Enterprise RAG system for Islamic texts with hallucination metrics and guardrails",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve the chat UI
STATIC_DIR = Path(__file__).parent / "static"
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# --- Auth ---
async def verify_api_key(request: Request):
    if API_KEY:
        key = request.headers.get("X-API-Key", "")
        if key != API_KEY:
            raise HTTPException(status_code=401, detail="Invalid API key")


# --- Schemas ---
class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000, description="The question to ask")
    top_k: int = Field(default=5, ge=1, le=20, description="Number of sources to retrieve")
    source_type: Optional[str] = Field(default=None, pattern="^(quran|hadith)?$")
    temperature: Optional[float] = Field(default=None, ge=0.0, le=2.0)
    include_metrics: bool = Field(default=True, description="Include hallucination metrics")


class SourceDocument(BaseModel):
    index_type: str
    score: float
    source_display: str
    text_en: str
    topic: Optional[str] = None
    surah_name_en: Optional[str] = None
    ayah_no_surah: Optional[int] = None
    collection: Optional[str] = None
    hadith_no: Optional[str] = None
    grade: Optional[str] = None
    narrator: Optional[str] = None


class QueryResponse(BaseModel):
    answer: str
    sources: list[SourceDocument]
    guardrail: dict
    metrics: Optional[HallucinationMetrics] = None
    model: str


class HealthResponse(BaseModel):
    status: str
    retriever_ready: bool
    vector_stats: dict
    llm_connected: bool
    version: str = "1.0.0"


class IngestResponse(BaseModel):
    status: str
    results: dict


# --- Endpoints ---
@app.get("/health", response_model=HealthResponse)
async def health():
    """Health check endpoint."""
    llm_ok = state.generator.health_check() if state.generator else False
    return HealthResponse(
        status="ok" if state.retriever and state.retriever.is_ready() else "degraded",
        retriever_ready=state.retriever.is_ready() if state.retriever else False,
        vector_stats=state.retriever.get_stats() if state.retriever else {},
        llm_connected=llm_ok,
    )


@app.post("/query", response_model=QueryResponse)
async def query(request: QueryRequest):
    """Main RAG query endpoint."""
    # 1. Input guardrails
    guardrail_result = state.input_guard.validate(request.query)
    if guardrail_result.action == "block":
        raise HTTPException(status_code=400, detail=guardrail_result.reason)

    # 2. Check if retriever is ready
    if not state.retriever or not state.retriever.is_ready():
        raise HTTPException(status_code=503, detail="RAG system not ready. Run ingestion first.")

    # 3. Retrieve relevant sources
    results = state.retriever.search(
        query=request.query,
        top_k=request.top_k,
        source_type=request.source_type,
    )

    if not results:
        return QueryResponse(
            answer="No relevant sources found for your query.",
            sources=[],
            guardrail={"action": "allow", "note": "No sources retrieved"},
            model=state.generator.model if state.generator else "unknown",
        )

    # 4. Format context
    context = state.retriever.format_context(results)

    # 5. Generate answer
    if state.generator:
        gen_result = state.generator.chat_generate(context, request.query)
        answer = gen_result.answer
    else:
        answer = "LLM not available. Retrieved sources:\n\n" + context

    # 6. Output guardrails
    output_check = state.output_guard.validate(answer)

    # 7. Hallucination metrics
    metrics = None
    if request.include_metrics:
        metrics = state.hallucination_detector.compute_metrics(answer, context)

    # 8. Format sources
    sources = []
    for r in results:
        sources.append(SourceDocument(
            index_type=r.get("index_type", ""),
            score=r.get("score", 0.0),
            source_display=r.get("source_display", ""),
            text_en=r.get("text_en", ""),
            topic=r.get("topic"),
            surah_name_en=r.get("surah_name_en"),
            ayah_no_surah=r.get("ayah_no_surah"),
            collection=r.get("collection"),
            hadith_no=r.get("hadith_no"),
            grade=r.get("grade"),
            narrator=r.get("narrator"),
        ))

    return QueryResponse(
        answer=answer,
        sources=sources,
        guardrail={
            "action": output_check.action,
            "risk": output_check.risk,
            "reason": output_check.reason,
        },
        metrics=metrics,
        model=state.generator.model if state.generator else "none",
    )


@app.post("/ingest")
async def ingest():
    """Run data ingestion pipeline."""
    if not state.ingester:
        raise HTTPException(status_code=503, detail="Ingester not initialized")
    try:
        results = state.ingester.ingest_all()
        # Reload retriever
        if state.retriever:
            state.retriever._load_indices()
        return IngestResponse(status="ok", results=results)
    except Exception as e:
        logger.error(f"Ingestion failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/")
async def root():
    from fastapi.responses import HTMLResponse
    html_path = STATIC_DIR / "index.html"
    if html_path.exists():
        return HTMLResponse(content=html_path.read_text(encoding="utf-8"), status_code=200)
    return {
        "service": "Quran & Hadith RAG",
        "version": "1.0.0",
        "docs": "/docs",
        "endpoints": {
            "POST /query": "Ask a question",
            "POST /ingest": "Run data ingestion",
            "GET /health": "Health check",
        },
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=API_HOST, port=API_PORT)
