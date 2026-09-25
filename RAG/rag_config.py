"""Configuration for the Quran & Hadith RAG system."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).parent
INFO_DIR = BASE_DIR / "info"
DATA_DIR = BASE_DIR / "data"
VECTOR_DIR = DATA_DIR / "vectors"

# Ensure directories exist
for d in [DATA_DIR, VECTOR_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# --- Data Sources ---
QURAN_CSV = INFO_DIR / "Quran_DB.csv"
HADITH_CSV = INFO_DIR / "hadith_DB.csv"

# --- Embedding ---
EMBEDDING_MODEL = os.getenv("RAG_EMBEDDING_MODEL", "all-MiniLM-L6-v2")
EMBEDDING_DIM = 384

# --- Vector Store ---
QURAN_INDEX_PATH = VECTOR_DIR / "quran.index"
QURAN_META_PATH = VECTOR_DIR / "quran_meta.parquet"
# Hadith uses TF-IDF for efficiency with 90k+ texts
HADITH_INDEX_PATH = VECTOR_DIR / "hadith.index"  # kept for API compat
HADITH_TFIDF_VEC_PATH = VECTOR_DIR / "hadith.tfidf_vec.joblib"
HADITH_TFIDF_MAT_PATH = VECTOR_DIR / "hadith.tfidf_mat.joblib"
HADITH_META_PATH = VECTOR_DIR / "hadith_meta.parquet"

# --- Retrieval ---
TOP_K = int(os.getenv("RAG_TOP_K", "5"))
SCORE_THRESHOLD = float(os.getenv("RAG_SCORE_THRESHOLD", "0.3"))

# --- Generation ---
LLM_MODEL = os.getenv("RAG_LLM_MODEL", "llama3.2:1b")
LLM_BASE_URL = os.getenv("RAG_LLM_BASE_URL", "http://localhost:11434")
MAX_TOKENS = int(os.getenv("RAG_MAX_TOKENS", "512"))
TEMPERATURE = float(os.getenv("RAG_TEMPERATURE", "0.1"))

# --- API ---
API_HOST = os.getenv("RAG_API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("RAG_API_PORT", "8080"))
API_KEY = os.getenv("RAG_API_KEY", "")

# --- Hallucination Detection ---
HALLUCINATION_MODEL = os.getenv("RAG_HALLUCINATION_MODEL", "llama3:latest")
GROUNDEDNESS_THRESHOLD = float(os.getenv("RAG_GROUNDEDNESS_THRESHOLD", "0.5"))

# --- Prompt Templates ---
RAG_SYSTEM_PROMPT = """You are an Islamic scholar assistant specializing in Quran and Hadith. Answer questions based SOLELY on the provided context. If the context does not contain enough information to answer, say so.

Rules:
1. ALWAYS cite the exact source (Surah:Ayah for Quran, Collection:Book:HadithNo for Hadith).
2. Never fabricate sources or verses.
3. Distinguish clearly between Quranic verses and Hadith.
4. When providing Quranic verses, include the Arabic text when available.
5. For Hadith, include the grade (Sahih/Daif/etc.) and narrator.
6. If the question is outside Islamic knowledge, politely redirect."""

RAG_PROMPT_TEMPLATE = """Context:
{context}

Question: {question}

Answer based strictly on the context provided above. Include source citations."""
