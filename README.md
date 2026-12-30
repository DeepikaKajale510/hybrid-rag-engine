# Hybrid RAG & Citation-Verified Knowledge Engine

A full-stack, Dockerized Retrieval-Augmented Generation (RAG) workspace built with **React/Vite**, **FastAPI**, **PostgreSQL (`pgvector`)**, and the **Google Gemini API**. Upload PDFs, run hybrid vector + keyword search, verify answers with clickable inline citations, and benchmark quality with an automated LLM-as-a-judge evaluation script.

## Key Features
* **Hybrid Retrieval:** Combines semantic vector search (`pgvector`) with keyword matching inside PostgreSQL.
* **Citation-Verified Answers:** Inline `[Source N]` badges smoothly scroll to and highlight the exact supporting chunk.
* **Document Management:** Drag-and-drop PDF upload, indexed document listing, and deletion (`DELETE /documents/{doc_id}`).
* **Automated Evaluation:** Synchronous Gemini-as-a-judge benchmark (`backend/eval/run_eval.py`) measuring Faithfulness, Answer Relevancy, and Context Recall.
* **Fully Containerized:** One-command startup for PostgreSQL (`pgvector`), FastAPI backend, and Nginx-served React frontend via Docker Compose.

## Tech Stack
* **Frontend:** React, Vite, CSS3 (dark-themed split-pane UI)
* **Backend:** Python, FastAPI, Uvicorn, `sentence-transformers` (CPU-only PyTorch in Docker)
* **Database:** PostgreSQL 16 with `pgvector`
* **LLM & Evaluation:** Google Gemini API (`gemini-2.5-flash` / `gemini-3.8-flash`)
* **Containerization:** Docker & Docker Compose

## Evaluation Results
Benchmarked using `backend/eval/run_eval.py` with `gemini-2.5-flash` as the judge on the 2-question test set (`AIML_ASS_1.pdf`):

| Metric | Score |
| :--- | :--- |
| **Faithfulness** | `1.000` |
| **Answer Relevancy** | `1.000` |
| **Context Recall** | `1.000` |

## Quick Start (Docker)

1. **Clone the repository**
   ```bash
   git clone <your-repo-url>
   cd hybrid-rag-engine