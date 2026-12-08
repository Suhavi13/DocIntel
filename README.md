# DocIntel

Upload PDFs, ask questions, and get answers with clickable citations back to the exact page and passage.

**Stack:** FastAPI · PostgreSQL + pgvector · React · OpenAI

> Work in progress. Built step by step; see the roadmap below.

## Run it locally

Prerequisites: Python 3.11+, Docker Desktop, Git.

```bash
# 1. Start Postgres (with pgvector)
docker compose up -d

# 2. Set up the backend
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env

# 3. Run the API
uvicorn app.main:app --reload
```

Open http://localhost:8000/health. You should see `"status": "ok"`.
Interactive API docs are at http://localhost:8000/docs.

## Roadmap

- [x] 0. Project setup: Docker, Postgres + pgvector, FastAPI
- [ ] 1. Accounts and secure login (JWT)
- [ ] 2. PDF uploads with per-user access control
- [ ] 3. Background processing: text extraction and chunking
- [ ] 4. Embeddings and hybrid vector search
- [ ] 5. RAG answers with page citations, streamed
- [ ] 6. Answer evaluation (trust score) and error handling
- [ ] 7. React frontend with click-to-source citations
- [ ] 8. Tests, CI, deployment
