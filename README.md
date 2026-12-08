# DocIntel

Upload PDFs, ask questions, and get answers with clickable citations back to the exact page and passage.

**Stack:** FastAPI · PostgreSQL + pgvector · React · OpenAI

> Work in progress. Built step by step; see the roadmap below.

## Run it locally

Prerequisites: Python 3.11+, Docker Desktop, Git. Commands below are for Windows PowerShell.

```powershell
# 1. Start Postgres (with pgvector) on port 5433
docker compose up -d

# 2. Set up the backend
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# then open .env and set JWT_SECRET (see the comment in the file)

# 3. Create the database tables
alembic upgrade head

# 4. Run the API
uvicorn app.main:app --reload
```

- Health check: http://localhost:8000/health
- Interactive API docs: http://localhost:8000/docs

Run the tests with `pytest` from the `backend` folder.

## Security notes

- Passwords are hashed with Argon2; plaintext passwords are never stored.
- Auth uses short-lived signed JWTs; the signing secret comes from the environment and the app refuses to start without one.
- Login returns the same error for an unknown email and a wrong password, so accounts can't be enumerated.
- User ids are UUIDs, not sequential numbers.
- Every document query is filtered by owner in one helper (`get_owned_document`). Other users' documents return 404, so their existence isn't revealed.
- Uploads are checked by their actual bytes (`%PDF-` signature), not the filename, and size-limited while streaming.
- Files are stored under server-generated ids, never the user's filename, which prevents path-traversal attacks.

## Roadmap

- [x] 0. Project setup: Docker, Postgres + pgvector, FastAPI
- [x] 1. Accounts and secure login (JWT)
- [x] 2. PDF uploads with per-user access control
- [ ] 3. Background processing: text extraction and chunking
- [ ] 4. Embeddings and hybrid vector search
- [ ] 5. RAG answers with page citations, streamed
- [ ] 6. Answer evaluation (trust score) and error handling
- [ ] 7. React frontend with click-to-source citations
- [ ] 8. Tests, CI, deployment
