import io
import os
import psycopg
from pypdf import PdfReader
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

# Load the embedding model once at startup (384-dimensional vectors)
embed_model = SentenceTransformer("all-MiniLM-L6-v2")


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 100) -> list[str]:
    """Split text into overlapping character chunks."""
    text = " ".join(text.split())  # normalize whitespace
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += chunk_size - overlap
    return chunks


def ingest_pdf(filename: str, file_bytes: bytes) -> dict:
    """Extract PDF pages, chunk, embed, and store in PostgreSQL."""
    reader = PdfReader(io.BytesIO(file_bytes))

    all_chunks = []
    chunk_index = 0
    for page_num, page in enumerate(reader.pages, start=1):
        page_text = page.extract_text() or ""
        for chunk in chunk_text(page_text):
            all_chunks.append((page_num, chunk_index, chunk))
            chunk_index += 1

    if not all_chunks:
        return {"filename": filename, "pages": len(reader.pages), "chunks_saved": 0}

    texts = [c[2] for c in all_chunks]
    embeddings = embed_model.encode(texts, normalize_embeddings=True).tolist()

    db_url = os.getenv("DATABASE_URL")
    with psycopg.connect(db_url) as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO documents (filename) VALUES (%s) RETURNING id;",
                (filename,),
            )
            doc_id = cur.fetchone()[0]

            rows = [
                (doc_id, page_num, c_idx, content, emb)
                for (page_num, c_idx, content), emb in zip(all_chunks, embeddings)
            ]
            cur.executemany(
                """
                INSERT INTO chunks (document_id, page_number, chunk_index, content, embedding)
                VALUES (%s, %s, %s, %s, %s);
                """,
                rows,
            )
        conn.commit()

    return {
        "document_id": doc_id,
        "filename": filename,
        "pages": len(reader.pages),
        "chunks_saved": len(all_chunks),
    }