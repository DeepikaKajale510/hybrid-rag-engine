import os
import psycopg
from pgvector.psycopg import register_vector
from google import genai
from app.ingest import embed_model

# Initialize Gemini client (reads GEMINI_API_KEY from .env)
gemini_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


def hybrid_search(query: str, top_k: int = 5, candidate_k: int = 15, rrf_k: int = 60) -> list[dict]:
    """Combine pgvector semantic search and PostgreSQL full-text search using RRF."""
    query_embedding = embed_model.encode([query], normalize_embeddings=True)[0].tolist()
    db_url = os.getenv("DATABASE_URL")

    with psycopg.connect(db_url) as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            # 1. Semantic vector search (cosine distance)
            cur.execute(
                """
                SELECT c.id, d.filename, c.page_number, c.content
                FROM chunks c
                JOIN documents d ON c.document_id = d.id
                ORDER BY c.embedding <=> %s::vector
                LIMIT %s;
                """,
                (query_embedding, candidate_k),
            )
            vec_results = cur.fetchall()

            # 2. Keyword full-text search (PostgreSQL tsvector)
            cur.execute(
                """
                SELECT c.id, d.filename, c.page_number, c.content
                FROM chunks c
                JOIN documents d ON c.document_id = d.id
                WHERE c.tsv @@ plainto_tsquery('english', %s)
                ORDER BY ts_rank_cd(c.tsv, plainto_tsquery('english', %s)) DESC
                LIMIT %s;
                """,
                (query, query, candidate_k),
            )
            kw_results = cur.fetchall()

    # 3. Reciprocal Rank Fusion (RRF)
    scores: dict[int, float] = {}
    chunk_map: dict[int, dict] = {}

    for rank, row in enumerate(vec_results, start=1):
        cid, filename, page_num, content = row
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (rrf_k + rank)
        chunk_map[cid] = {
            "chunk_id": cid,
            "filename": filename,
            "page_number": page_num,
            "content": content,
        }

    for rank, row in enumerate(kw_results, start=1):
        cid, filename, page_num, content = row
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (rrf_k + rank)
        chunk_map[cid] = {
            "chunk_id": cid,
            "filename": filename,
            "page_number": page_num,
            "content": content,
        }

    ranked_ids = sorted(scores.keys(), key=lambda cid: scores[cid], reverse=True)[:top_k]
    results = []
    for cid in ranked_ids:
        item = chunk_map[cid]
        item["rrf_score"] = round(scores[cid], 5)
        results.append(item)

    return results


def generate_cited_answer(query: str, chunks: list[dict]) -> str:
    """Generate a grounded, citation-verified answer using Gemini."""
    if not chunks:
        return "I couldn't find any relevant information in the uploaded documents."

    context_blocks = []
    for i, c in enumerate(chunks, start=1):
        context_blocks.append(
            f"[Source {i} | {c['filename']}, Page {c['page_number']}]\n{c['content']}"
        )
    context_text = "\n\n".join(context_blocks)

    prompt = f"""You are a precise knowledge assistant. Answer the user's question using ONLY the provided sources below.
Rules:
1. Every factual claim MUST include an inline citation in the exact format [Source N, p.X] where N is the source number and X is the page number.
2. If the provided sources do not contain the answer, say: "I cannot find this information in the uploaded documents."
3. Do not invent or assume facts outside the sources.

Sources:
{context_text}

Question: {query}

Answer:"""

    response = gemini_client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    return response.text