import os
import psycopg
from fastapi import FastAPI, UploadFile, File, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

from app.ingest import ingest_pdf
from app.retrieval import hybrid_search, generate_cited_answer

app = FastAPI(title="Hybrid RAG & Citation-Verified Knowledge Engine")

from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class QueryRequest(BaseModel):
    question: str
    top_k: int = 5


@app.get("/health")
def health_check():
    with psycopg.connect(os.getenv("DATABASE_URL")) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT extname FROM pg_extension WHERE extname = 'vector';")
            row = cur.fetchone()
    return {"status": "ok", "pgvector_enabled": bool(row)}


@app.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")
    file_bytes = await file.read()
    return ingest_pdf(file.filename, file_bytes)


@app.get("/documents")
def list_documents():
    with psycopg.connect(os.getenv("DATABASE_URL")) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT d.id, d.filename, d.uploaded_at, COUNT(c.id) AS chunk_count
                FROM documents d
                LEFT JOIN chunks c ON d.id = c.document_id
                GROUP BY d.id
                ORDER BY d.uploaded_at DESC;
                """
            )
            rows = cur.fetchall()
    return [
        {
            "id": r[0],
            "filename": r[1],
            "uploaded_at": str(r[2]),
            "chunk_count": r[3],
        }
        for r in rows
    ]


@app.post("/query")
def query_documents(req: QueryRequest):
    chunks = hybrid_search(req.question, top_k=req.top_k)
    answer = generate_cited_answer(req.question, chunks)
    return {
        "question": req.question,
        "answer": answer,
        "sources": chunks,
    }
@app.delete("/documents/{doc_id}")
def delete_document(doc_id: str):
    try:
        with psycopg.connect(os.getenv("DATABASE_URL")) as conn:
            with conn.cursor() as cur:
                # Delete associated chunks first so no orphaned rows remain
                cur.execute("DELETE FROM chunks WHERE document_id = %s;", (doc_id,))
                cur.execute("DELETE FROM documents WHERE id = %s RETURNING id;", (doc_id,))
                deleted = cur.fetchone()
                if not deleted:
                    raise HTTPException(status_code=404, detail="Document not found")
            conn.commit()
        return {"status": "deleted", "id": doc_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))