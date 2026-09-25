"""Retrieval module: embed query, search FAISS (Quran) + TF-IDF (Hadith), return ranked results."""

import logging
from typing import List, Optional
from pathlib import Path

import faiss
import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from scipy.sparse import csr_matrix

from rag_config import (
    HADITH_META_PATH,
    HADITH_TFIDF_MAT_PATH,
    HADITH_TFIDF_VEC_PATH,
    QURAN_INDEX_PATH,
    QURAN_META_PATH,
    SCORE_THRESHOLD,
    TOP_K,
)

logger = logging.getLogger(__name__)


class Retriever:
    """Retrieves relevant Quran (FAISS) and Hadith (TF-IDF) chunks for a query."""

    def __init__(self, model: SentenceTransformer):
        self.model = model
        # Quran: FAISS dense index
        self.quran_index: Optional[faiss.Index] = None
        self.quran_meta: Optional[pd.DataFrame] = None
        # Hadith: TF-IDF sparse index
        self.hadith_vectorizer: Optional[TfidfVectorizer] = None
        self.hadith_matrix: Optional[csr_matrix] = None
        self.hadith_meta: Optional[pd.DataFrame] = None

        self._load_indices()

    def _load_indices(self):
        """Load FAISS (Quran) and TF-IDF (Hadith) indices from disk."""
        import joblib

        # Load Quran FAISS index
        if QURAN_INDEX_PATH.exists():
            self.quran_index = faiss.read_index(str(QURAN_INDEX_PATH))
            self.quran_meta = pd.read_parquet(QURAN_META_PATH)
            logger.info(f"Loaded Quran FAISS index: {self.quran_index.ntotal} vectors")
        else:
            logger.warning("Quran index not found. Run ingestion first.")

        # Load Hadith TF-IDF index
        if HADITH_TFIDF_VEC_PATH.exists() and HADITH_TFIDF_MAT_PATH.exists():
            self.hadith_vectorizer = joblib.load(str(HADITH_TFIDF_VEC_PATH))
            self.hadith_matrix = joblib.load(str(HADITH_TFIDF_MAT_PATH))
            self.hadith_meta = pd.read_parquet(HADITH_META_PATH)
            logger.info(f"Loaded Hadith TF-IDF index: {self.hadith_matrix.shape[0]} texts")
        else:
            logger.warning("Hadith TF-IDF index not found. Run ingestion first.")

    def is_ready(self) -> bool:
        """Check if at least one index is loaded."""
        quran_ok = self.quran_index is not None and self.quran_index.ntotal > 0
        hadith_ok = self.hadith_matrix is not None and self.hadith_matrix.shape[0] > 0
        return quran_ok or hadith_ok

    def _search_quran(self, query_vec: np.ndarray, top_k: int, threshold: float) -> List[dict]:
        """Search FAISS Quran index."""
        results = []
        if self.quran_index is None:
            return results

        scores, idxs = self.quran_index.search(query_vec, top_k)
        for score, idx in zip(scores[0], idxs[0]):
            if score < threshold:
                continue
            meta = self.quran_meta.iloc[idx].to_dict()
            meta["score"] = float(score)
            meta["index_type"] = "quran"
            results.append(meta)
        return results

    def _search_hadith(self, query: str, top_k: int, threshold: float) -> List[dict]:
        """Search Hadith TF-IDF index."""
        results = []
        if self.hadith_vectorizer is None or self.hadith_matrix is None:
            return results

        query_vec = self.hadith_vectorizer.transform([query])
        scores = (self.hadith_matrix @ query_vec.T).toarray().flatten()

        # Get top-k indices
        top_indices = np.argsort(scores)[::-1][:top_k]
        for idx in top_indices:
            score = float(scores[idx])
            if score < threshold:
                continue
            meta = self.hadith_meta.iloc[idx].to_dict()
            meta["score"] = score
            meta["index_type"] = "hadith"
            results.append(meta)
        return results

    def search(
        self,
        query: str,
        top_k: int = TOP_K,
        threshold: float = SCORE_THRESHOLD,
        source_type: Optional[str] = None,
    ) -> List[dict]:
        """Search across all indices and return ranked results."""
        query_vec = self.model.encode([query], normalize_embeddings=True)
        query_vec = np.array(query_vec).astype(np.float32)

        results = []

        if source_type is None or source_type == "quran":
            quran_results = self._search_quran(query_vec, top_k, threshold)
            results.extend(quran_results)

        if source_type is None or source_type == "hadith":
            hadith_results = self._search_hadith(query, top_k, threshold)
            results.extend(hadith_results)

        # Sort by score descending and limit to top_k
        results.sort(key=lambda r: r["score"], reverse=True)
        return results[:top_k]

    def format_context(self, results: List[dict]) -> str:
        """Format retrieved results into a context string for the LLM."""
        parts = []
        for i, r in enumerate(results, 1):
            if r["index_type"] == "quran":
                part = (
                    f"[Source {i}: Quran {r['surah_no']}:{r['ayah_no_surah']} "
                    f"({r['surah_name_en']}) - Score: {r['score']:.3f}]\n"
                )
                if r.get("text_ar"):
                    part += f"Arabic: {r['text_ar']}\n"
                part += f"English: {r['text_en']}\n"
                if r.get("topic"):
                    part += f"Topic: {r['topic']}\n"
            else:
                part = (
                    f"[Source {i}: Hadith - {r['collection']}"
                    + (f" #{r['hadith_no']}" if r.get("hadith_no") else "")
                    + f" - Score: {r['score']:.3f}]\n"
                )
                if r.get("narrator"):
                    part += f"Narrator: {r['narrator']}\n"
                if r.get("grade"):
                    part += f"Grade: {r['grade']}" + (f" ({r['strength']})" if r.get("strength") else "") + "\n"
                part += f"English: {r['text_en'][:500]}\n"
            parts.append(part)

        return "\n".join(parts) if parts else "No relevant sources found."

    def get_stats(self) -> dict:
        """Get retriever statistics."""
        import joblib
        hadith_size = 0
        if HADITH_TFIDF_VEC_PATH.exists():
            hadith_size = Path(HADITH_TFIDF_VEC_PATH).stat().st_size
        hadith_mat_size = 0
        if HADITH_TFIDF_MAT_PATH.exists():
            hadith_mat_size = Path(HADITH_TFIDF_MAT_PATH).stat().st_size

        return {
            "quran_vectors": self.quran_index.ntotal if self.quran_index else 0,
            "hadith_texts": self.hadith_matrix.shape[0] if self.hadith_matrix is not None else 0,
            "total_vectors": (
                (self.quran_index.ntotal if self.quran_index else 0)
                + (self.hadith_matrix.shape[0] if self.hadith_matrix is not None else 0)
            ),
            "quran_method": "FAISS (dense)",
            "hadith_method": "TF-IDF (sparse)",
            "ready": self.is_ready(),
        }
