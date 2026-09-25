"""Data ingestion pipeline: parse CSV, chunk, embed, and store in FAISS index."""

import json
import logging
from typing import List, Tuple

import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer

from rag_config import (
    EMBEDDING_DIM,
    EMBEDDING_MODEL,
    HADITH_CSV,
    HADITH_INDEX_PATH,
    HADITH_META_PATH,
    QURAN_CSV,
    QURAN_INDEX_PATH,
    QURAN_META_PATH,
)

logger = logging.getLogger(__name__)


def build_quran_chunks(df: pd.DataFrame) -> Tuple[List[str], pd.DataFrame]:
    """Build text chunks and metadata from Quran DataFrame."""
    texts = []
    meta_rows = []

    for _, row in df.iterrows():
        # Build rich text representation
        text_en = str(row.get("text_en_primary", ""))
        if not text_en or text_en == "nan":
            text_en = str(row.get("text_en_yusufali", ""))
        if not text_en or text_en == "nan":
            text_en = str(row.get("text_en_pickthall", ""))

        text_ar = str(row.get("text_ar", ""))
        surah = str(row.get("surah_name_en", ""))
        surah_roman = str(row.get("surah_name_roman", ""))
        topic = str(row.get("topic", ""))
        subtopic = str(row.get("subtopic", ""))

        chunk = (
            f"Surah {row.get('surah_no', '')}: {surah} ({surah_roman})\n"
            f"Ayah {row.get('ayah_no_surah', '')}\n"
            f"Topic: {topic}" + (f" / {subtopic}" if subtopic and subtopic != "nan" else "") + "\n"
        )
        if text_ar and text_ar != "nan":
            chunk += f"Arabic: {text_ar}\n"
        chunk += f"English: {text_en}"

        texts.append(chunk)
        meta_rows.append({
            "type": "quran",
            "surah_no": int(row.get("surah_no", 0)),
            "surah_name_en": surah,
            "surah_name_roman": surah_roman,
            "ayah_no_surah": int(row.get("ayah_no_surah", 0)),
            "ayah_no_quran": int(row.get("ayah_no_quran", 0)),
            "juz_no": int(row.get("juz_no", 0)),
            "text_ar": text_ar if text_ar != "nan" else "",
            "text_en": text_en if text_en != "nan" else "",
            "topic": topic if topic != "nan" else "",
            "subtopic": subtopic if subtopic and subtopic != "nan" else "",
            "place_of_revelation": str(row.get("place_of_revelation", "")),
            "source_display": f"Quran {row.get('surah_no', '')}:{row.get('ayah_no_surah', '')}",
        })

    meta = pd.DataFrame(meta_rows)
    return texts, meta


def build_hadith_chunks(df: pd.DataFrame) -> Tuple[List[str], pd.DataFrame]:
    """Build text chunks and metadata from Hadith DataFrame."""
    texts = []
    meta_rows = []

    for _, row in df.iterrows():
        text_en = str(row.get("text_en", ""))
        if not text_en or text_en == "nan":
            continue  # skip hadith without English text

        text_ar = str(row.get("matn_only_ar", ""))
        if not text_ar or text_ar == "nan":
            text_ar = str(row.get("text_ar", ""))

        collection = str(row.get("collection", ""))
        book_name = str(row.get("book_name_en", ""))
        chapter_name = str(row.get("chapter_name_en", ""))
        narrator = str(row.get("narrator", ""))
        grade = str(row.get("grade", ""))
        strength = str(row.get("strength", ""))
        topic = str(row.get("topic", ""))
        hadith_no = row.get("hadith_no", "")

        chunk = f"Collection: {collection}"
        if book_name and book_name != "nan":
            chunk += f"\nBook: {book_name}"
        if chapter_name and chapter_name != "nan":
            chunk += f"\nChapter: {chapter_name}"
        if hadith_no and hadith_no != "nan":
            chunk += f"\nHadith No: {hadith_no}"
        if narrator and narrator != "nan":
            chunk += f"\nNarrator: {narrator}"
        if grade and grade != "nan":
            chunk += f"\nGrade: {grade}" + (f" ({strength})" if strength and strength != "nan" else "")
        if topic and topic != "nan":
            chunk += f"\nTopic: {topic}"
        chunk += "\n"
        if text_ar and text_ar != "nan":
            chunk += f"Arabic: {text_ar[:500]}\n"
        chunk += f"English: {text_en[:1000]}"

        texts.append(chunk)
        meta_rows.append({
            "type": "hadith",
            "collection": collection,
            "hadith_no": str(hadith_no) if hadith_no != "nan" else "",
            "book_name_en": book_name if book_name != "nan" else "",
            "chapter_name_en": chapter_name if chapter_name != "nan" else "",
            "narrator": narrator if narrator != "nan" else "",
            "grade": grade if grade != "nan" else "",
            "strength": strength if strength != "nan" else "",
            "topic": topic if topic != "nan" else "",
            "source": str(row.get("source", "")),
            "text_en": text_en[:1000] if text_en != "nan" else "",
            "source_display": f"Hadith - {collection}#{hadith_no}",
        })

    meta = pd.DataFrame(meta_rows)
    return texts, meta


class QuranHadithIngester:
    """Ingests Quran and Hadith data into search indices.

    Quran uses FAISS (dense embeddings for semantic search).
    Hadith uses TF-IDF (efficient sparse retrieval for 90k+ texts).
    """

    def __init__(self, model_name: str = EMBEDDING_MODEL):
        logger.info(f"Loading embedding model: {model_name}")
        self.model = SentenceTransformer(model_name)
        self.dimension = EMBEDDING_DIM
        self.tfidf_vectorizer = None

    def ingest_quran(self, csv_path=QURAN_CSV) -> dict:
        """Ingest Quran CSV into FAISS index."""
        logger.info(f"Reading Quran CSV: {csv_path}")
        df = pd.read_csv(csv_path)
        logger.info(f"Loaded {len(df)} Quran verses")

        texts, meta = build_quran_chunks(df)
        logger.info(f"Built {len(texts)} Quran chunks")

        embeddings = self.model.encode(texts, show_progress_bar=True, normalize_embeddings=True)
        embeddings = np.array(embeddings).astype(np.float32)

        import faiss
        index = faiss.IndexFlatIP(self.dimension)
        index.add(embeddings)

        faiss.write_index(index, str(QURAN_INDEX_PATH))
        meta.to_parquet(QURAN_META_PATH, index=False)

        logger.info(f"Quran index saved: {QURAN_INDEX_PATH} ({index.ntotal} vectors)")
        return {"type": "quran", "count": len(texts), "vectors": index.ntotal}

    def ingest_hadith(self, csv_path=HADITH_CSV) -> dict:
        """Ingest Hadith CSV into TF-IDF index (fast, memory-efficient for 90k+ texts)."""
        from sklearn.feature_extraction.text import TfidfVectorizer
        import joblib

        logger.info(f"Reading Hadith CSV: {csv_path}")
        df = pd.read_csv(csv_path, on_bad_lines="warn")
        logger.info(f"Loaded {len(df)} hadith entries")

        texts, meta = build_hadith_chunks(df)
        logger.info(f"Built {len(texts)} Hadith chunks for TF-IDF indexing")

        if len(texts) == 0:
            logger.warning("No valid Hadith texts to index")
            return {"type": "hadith", "count": 0, "vectors": 0}

        # Build TF-IDF matrix
        logger.info("Building TF-IDF matrix (this may take a moment)...")
        self.tfidf_vectorizer = TfidfVectorizer(
            max_features=50000,
            stop_words="english",
            sublinear_tf=True,
        )
        tfidf_matrix = self.tfidf_vectorizer.fit_transform(texts)
        logger.info(f"TF-IDF matrix shape: {tfidf_matrix.shape}")

        # Save vectorizer and matrix
        joblib.dump(self.tfidf_vectorizer, str(HADITH_INDEX_PATH.with_suffix(".tfidf_vec.joblib")))
        joblib.dump(tfidf_matrix, str(HADITH_INDEX_PATH.with_suffix(".tfidf_mat.joblib")))
        meta.to_parquet(HADITH_META_PATH, index=False)

        logger.info(f"Hadith TF-IDF index saved ({len(texts)} texts, {tfidf_matrix.shape[1]} features)")
        return {"type": "hadith", "count": len(texts), "vectors": len(texts)}

    def ingest_all(self) -> dict:
        """Ingest all data sources."""
        results = {}
        results["quran"] = self.ingest_quran()
        results["hadith"] = self.ingest_hadith()
        results["total_vectors"] = sum(r["vectors"] for r in results.values())
        logger.info(f"Ingestion complete: {results['total_vectors']} total vectors")
        return results

    def get_model(self):
        return self.model


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    ingester = QuranHadithIngester()
    result = ingester.ingest_all()
    print(json.dumps(result, indent=2))
