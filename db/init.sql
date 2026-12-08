-- Runs once, the first time the database container starts.
-- Turns on pgvector so Postgres can store and search embeddings.
CREATE EXTENSION IF NOT EXISTS vector;
