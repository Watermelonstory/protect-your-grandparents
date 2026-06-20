"""
ingest.py — Load scam knowledge documents into Qdrant

This script:
  1. Reads all .md files from the /knowledge folder
  2. Splits them into chunks
  3. Generates embeddings using Ollama (nomic-embed-text)
  4. Stores the chunks + embeddings in Qdrant

Run this once before starting the chatbot, and again any time
you add or update files in the /knowledge folder.

Requirements:
  pip install qdrant-client requests

Usage:
  python backend/ingest.py
"""

import os
import sys
import json
import uuid
import requests
from pathlib import Path

# ============================================================
#  CONFIGURATION — adjust if your ports differ
# ============================================================
OLLAMA_URL       = os.getenv("OLLAMA_URL",   "http://localhost:11434")
QDRANT_URL       = os.getenv("QDRANT_URL",   "http://localhost:6333")
EMBED_MODEL      = os.getenv("EMBED_MODEL",  "nomic-embed-text")
COLLECTION_NAME  = os.getenv("COLLECTION",   "scam_knowledge")
KNOWLEDGE_DIR    = Path(__file__).parent.parent / "knowledge"

# nomic-embed-text produces 768-dimensional vectors
VECTOR_SIZE = 768

# Chunk settings
CHUNK_SIZE    = 600   # characters per chunk
CHUNK_OVERLAP = 100   # overlap between chunks


# ============================================================
#  Step 1 — Read and chunk documents
# ============================================================

def read_documents(folder: Path) -> list[dict]:
    """Read all .md files and return list of {source, text} dicts."""
    docs = []
    md_files = list(folder.glob("*.md"))
    if not md_files:
        print(f"ERROR: No .md files found in {folder}")
        sys.exit(1)

    for path in sorted(md_files):
        text = path.read_text(encoding="utf-8")
        docs.append({"source": path.name, "text": text})
        print(f"  Read: {path.name} ({len(text)} chars)")

    return docs


def chunk_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    """Split text into overlapping chunks by character count."""
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start += chunk_size - overlap
    return chunks


def prepare_chunks(docs: list[dict]) -> list[dict]:
    """Return list of {source, chunk_text, chunk_index} dicts."""
    all_chunks = []
    for doc in docs:
        chunks = chunk_text(doc["text"], CHUNK_SIZE, CHUNK_OVERLAP)
        for i, chunk in enumerate(chunks):
            all_chunks.append({
                "source":      doc["source"],
                "chunk_index": i,
                "text":        chunk,
            })
    return all_chunks


# ============================================================
#  Step 2 — Generate embeddings with Ollama
# ============================================================

def embed_text(text: str) -> list[float]:
    """Call Ollama /api/embeddings and return the vector."""
    resp = requests.post(
        f"{OLLAMA_URL}/api/embeddings",
        json={"model": EMBED_MODEL, "prompt": text},
        timeout=60,
    )
    if resp.status_code != 200:
        raise RuntimeError(
            f"Ollama embedding failed: {resp.status_code} {resp.text}"
        )
    return resp.json()["embedding"]


# ============================================================
#  Step 3 — Set up Qdrant collection
# ============================================================

def ensure_collection():
    """Create the Qdrant collection if it does not exist."""
    # Check if collection exists
    resp = requests.get(f"{QDRANT_URL}/collections/{COLLECTION_NAME}")
    if resp.status_code == 200:
        print(f"  Collection '{COLLECTION_NAME}' already exists — recreating it.")
        requests.delete(f"{QDRANT_URL}/collections/{COLLECTION_NAME}")

    # Create fresh collection
    resp = requests.put(
        f"{QDRANT_URL}/collections/{COLLECTION_NAME}",
        json={
            "vectors": {
                "size":     VECTOR_SIZE,
                "distance": "Cosine",
            }
        },
        timeout=30,
    )
    if resp.status_code not in (200, 201):
        raise RuntimeError(
            f"Failed to create Qdrant collection: {resp.status_code} {resp.text}"
        )
    print(f"  Created collection '{COLLECTION_NAME}'")


def upsert_points(chunks: list[dict], vectors: list[list[float]]):
    """Upload all chunks and their vectors to Qdrant."""
    points = []
    for chunk, vector in zip(chunks, vectors):
        points.append({
            "id":      str(uuid.uuid4()),
            "vector":  vector,
            "payload": {
                "source":      chunk["source"],
                "chunk_index": chunk["chunk_index"],
                "text":        chunk["text"],
            },
        })

    # Qdrant accepts up to 100 points per batch — chunk if needed
    batch_size = 64
    for i in range(0, len(points), batch_size):
        batch = points[i : i + batch_size]
        resp = requests.put(
            f"{QDRANT_URL}/collections/{COLLECTION_NAME}/points",
            json={"points": batch},
            timeout=60,
        )
        if resp.status_code not in (200, 206):
            raise RuntimeError(
                f"Qdrant upsert failed: {resp.status_code} {resp.text}"
            )
        print(f"  Uploaded batch {i // batch_size + 1} ({len(batch)} points)")


# ============================================================
#  Main
# ============================================================

def main():
    print("\n=== Protect Your Grandparents — Knowledge Ingestion ===\n")

    # --- Check Ollama is reachable ---
    print("Checking Ollama connection...")
    try:
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=10)
        models = [m["name"] for m in r.json().get("models", [])]
        print(f"  Ollama is running. Available models: {models}")
        if not any(EMBED_MODEL in m for m in models):
            print(f"\n  WARNING: Embedding model '{EMBED_MODEL}' not found.")
            print(f"  Run:  ollama pull {EMBED_MODEL}")
            print("  Then run this script again.\n")
            sys.exit(1)
    except Exception as e:
        print(f"  ERROR: Cannot reach Ollama at {OLLAMA_URL}")
        print(f"  Make sure Ollama is running. Details: {e}")
        sys.exit(1)

    # --- Check Qdrant is reachable ---
    print("\nChecking Qdrant connection...")
    try:
        r = requests.get(f"{QDRANT_URL}/", timeout=10)
        print(f"  Qdrant is running at {QDRANT_URL}")
    except Exception as e:
        print(f"  ERROR: Cannot reach Qdrant at {QDRANT_URL}")
        print(f"  Make sure Qdrant is running.")
        print(f"  Run:  docker run -d --name qdrant -p 6333:6333 -p 6334:6334 -v qdrant_storage:/qdrant/storage qdrant/qdrant")
        print(f"  Details: {e}")
        sys.exit(1)

    # --- Read documents ---
    print(f"\nReading documents from: {KNOWLEDGE_DIR}")
    docs = read_documents(KNOWLEDGE_DIR)
    print(f"  Found {len(docs)} documents")

    # --- Chunk ---
    print("\nChunking documents...")
    chunks = prepare_chunks(docs)
    print(f"  Created {len(chunks)} chunks")

    # --- Embed ---
    print(f"\nGenerating embeddings with '{EMBED_MODEL}'...")
    print("  (This may take a minute or two for the first run)")
    vectors = []
    for i, chunk in enumerate(chunks):
        vec = embed_text(chunk["text"])
        vectors.append(vec)
        if (i + 1) % 10 == 0 or i == len(chunks) - 1:
            print(f"  Embedded {i + 1}/{len(chunks)} chunks...")

    # --- Set up Qdrant collection ---
    print("\nSetting up Qdrant collection...")
    ensure_collection()

    # --- Upload ---
    print("\nUploading to Qdrant...")
    upsert_points(chunks, vectors)

    print(f"\n✅ Done! {len(chunks)} knowledge chunks loaded into Qdrant.")
    print(f"   Collection: '{COLLECTION_NAME}'")
    print(f"   Qdrant dashboard: {QDRANT_URL}/dashboard\n")


if __name__ == "__main__":
    main()
