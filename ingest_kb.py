"""Step 3b: load the kb/ documents into the ISMS RAG platform and test retrieval.

Reuses the platform's own DocumentProcessor and VectorStore, in a separate
ChromaDB collection ("velmora_kb") so it never mixes with framework documents.

Usage:  py ingest_kb.py <path/to/isms-rag-platform> ["test question"]
Needs:  the platform's requirements installed (chromadb, sentence-transformers).
"""
import shutil
import os
import sys
from pathlib import Path

HERE = Path(__file__).parent
COLLECTION = "velmora_kb"
# Embedding model: set KB_MODEL to compare models; each model gets its own database.
MODEL = os.environ.get("KB_MODEL", "BAAI/bge-base-en-v1.5")
DB_DIR = Path(__file__).parent / "chroma_db" / MODEL.replace("/", "__")
DEFAULT_QUESTION = "Do you have an exit strategy for your cloud providers?"


def main(platform_dir, question):
    sys.path.insert(0, str(platform_dir))
    from src.document_processor import DocumentProcessor
    from src.vector_store import VectorStore, RAGRetriever

    chunks = DocumentProcessor().process_directory(HERE / "kb", framework="velmora", show_progress=False)
    # Start from an empty database each run. The platform's clear_collection()
    # recreates the collection without cosine similarity, which breaks the scores.
    db_dir = DB_DIR
    if db_dir.exists():
        shutil.rmtree(db_dir)
    store = VectorStore(collection_name=COLLECTION, persist_directory=str(db_dir), embedding_model=MODEL)
    store.add_documents(chunks, show_progress=False)
    print(f"{len(chunks)} chunks loaded into collection '{COLLECTION}'.")

    print(f"\nTest question: {question}")
    for r in RAGRetriever(store).retrieve(question, k=3, min_score=0.0):
        first_lines = " | ".join(r.content.strip().splitlines()[1:3])
        print(f"  {r.rank + 1}. score {r.score:.2f}  {first_lines}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else DEFAULT_QUESTION)
