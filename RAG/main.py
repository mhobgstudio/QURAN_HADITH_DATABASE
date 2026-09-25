"""Entry point for the Quran & Hadith RAG system.

Usage:
    # Run ingestion
    python main.py ingest

    # Query (after ingestion)
    python main.py query "What does the Quran say about patience?"

    # Start API server
    python main.py serve

    # Health check
    python main.py health
"""

import argparse
import json
import logging
import sys

from rag_config import API_HOST, API_PORT

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def cmd_ingest():
    """Run data ingestion pipeline."""
    from rag_ingest import QuranHadithIngester
    ingester = QuranHadithIngester()
    results = ingester.ingest_all()
    print(json.dumps(results, indent=2))
    return results


def cmd_query(args):
    """Run a single RAG query from CLI."""
    from sentence_transformers import SentenceTransformer
    from rag_generator import Generator
    from rag_guardrails import InputGuardrails, OutputGuardrails
    from rag_metrics import HallucinationDetector
    from rag_retriever import Retriever

    # Check indices exist
    from rag_config import QURAN_INDEX_PATH, HADITH_INDEX_PATH
    if not QURAN_INDEX_PATH.exists() and not HADITH_INDEX_PATH.exists():
        print("ERROR: No vector indices found. Run 'python main.py ingest' first.")
        sys.exit(1)

    query_text = " ".join(args.query)

    # Guard input
    input_guard = InputGuardrails()
    guard = input_guard.validate(query_text)
    if guard.action == "block":
        print(f"BLOCKED: {guard.reason}")
        sys.exit(1)
    if guard.action == "warn":
        print(f"(Note: {guard.reason})")

    # Load models
    print("Loading embedding model...")
    model = SentenceTransformer("all-MiniLM-L6-v2")
    retriever = Retriever(model)

    if not retriever.is_ready():
        print("ERROR: Retriever not ready. Run ingestion first.")
        sys.exit(1)

    print(f"Searching for: {query_text}")
    results = retriever.search(query_text, top_k=args.top_k)
    context = retriever.format_context(results)

    print(f"\nRetrieved {len(results)} sources:\n")
    for r in results:
        print(f"  [{r['index_type']}] {r['source_display']} (score: {r['score']:.3f})")

    print(f"\nGenerating answer with {args.model}...")
    generator = Generator(model=args.model)
    gen_result = generator.chat_generate(context, query_text)

    print("\n" + "=" * 60)
    print("ANSWER:")
    print("=" * 60)
    print(gen_result.answer)
    print("=" * 60)

    # Metrics
    detector = HallucinationDetector()
    metrics = detector.compute_metrics(gen_result.answer, context)
    print(f"\nHallucination Score: {metrics.hallucination_score:.3f}")
    print(f"Groundedness Score:  {metrics.groundedness_score:.3f}")
    print(f"Claims: {metrics.claims_supported} supported, {metrics.claims_unsupported} unsupported")
    print(f"Citations: {'Yes' if metrics.has_citation else 'No'}")

    # Output guardrails
    output_guard = OutputGuardrails()
    out_check = output_guard.validate(gen_result.answer)
    if out_check.action == "warn":
        print(f"Warning: {out_check.reason}")


def cmd_serve():
    """Start the API server."""
    from rag_api import app
    import uvicorn
    print(f"Starting RAG API on {API_HOST}:{API_PORT}...")
    uvicorn.run(app, host=API_HOST, port=API_PORT)


def cmd_health():
    """Check system health."""
    from sentence_transformers import SentenceTransformer
    from rag_generator import Generator
    from rag_retriever import Retriever

    print("Checking RAG system health...")

    # Check embedding model
    try:
        model = SentenceTransformer("all-MiniLM-L6-v2")
        print(f"  [OK] Embedding model: all-MiniLM-L6-v2")
    except Exception as e:
        print(f"  [FAIL] Embedding model: {e}")

    # Check indices
    from rag_config import QURAN_INDEX_PATH, HADITH_INDEX_PATH
    quran_ok = QURAN_INDEX_PATH.exists()
    hadith_ok = HADITH_INDEX_PATH.exists()
    print(f"  [{'OK' if quran_ok else 'MISSING'}] Quran index: {QURAN_INDEX_PATH}")
    print(f"  [{'OK' if hadith_ok else 'MISSING'}] Hadith index: {HADITH_INDEX_PATH}")

    # Check retriever
    try:
        retriever = Retriever(model)
        stats = retriever.get_stats()
        print(f"  [OK] Retriever: {stats['total_vectors']} total vectors")
    except Exception as e:
        print(f"  [FAIL] Retriever: {e}")

    # Check LLM
    try:
        gen = Generator()
        ok = gen.health_check()
        print(f"  [{'OK' if ok else 'FAIL'}] LLM ({gen.model}): {'connected' if ok else 'not reachable'}")
    except Exception as e:
        print(f"  [FAIL] LLM: {e}")


def main():
    parser = argparse.ArgumentParser(description="Quran & Hadith RAG System")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # ingest
    subparsers.add_parser("ingest", help="Run data ingestion pipeline")

    # query
    query_parser = subparsers.add_parser("query", help="Ask a question")
    query_parser.add_argument("query", nargs="+", help="Question text")
    query_parser.add_argument("--top-k", type=int, default=5, help="Number of sources to retrieve")
    query_parser.add_argument("--model", default="gemma2:2b", help="Ollama model to use")

    # serve
    serve_parser = subparsers.add_parser("serve", help="Start the API server")
    serve_parser.add_argument("--port", type=int, default=API_PORT, help="Port to listen on")
    serve_parser.add_argument("--host", default=API_HOST, help="Host to bind to")

    # health
    subparsers.add_parser("health", help="Check system health")

    args = parser.parse_args()

    if args.command == "ingest":
        cmd_ingest()
    elif args.command == "query":
        cmd_query(args)
    elif args.command == "serve":
        cmd_serve()
    elif args.command == "health":
        cmd_health()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
