import asyncpg
from app.config import config

pool: asyncpg.Pool | None = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    phone TEXT,
    school TEXT,
    grade TEXT,
    district TEXT,
    joined_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS lessons (
    id BIGSERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    media_type TEXT,
    media_file_id TEXT,
    day_number INTEGER NOT NULL DEFAULT 1,
    is_published BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS lesson_questions (
    id BIGSERIAL PRIMARY KEY,
    lesson_id BIGINT NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    question TEXT NOT NULL,
    option_a TEXT NOT NULL,
    option_b TEXT NOT NULL,
    option_c TEXT NOT NULL,
    option_d TEXT NOT NULL,
    correct TEXT NOT NULL CHECK (correct IN ('A','B','C','D')),
    explanation TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS lesson_attempts (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    lesson_id BIGINT NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    correct_count INTEGER NOT NULL,
    total_count INTEGER NOT NULL,
    percentage NUMERIC(6,2) NOT NULL,
    completed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(user_id, lesson_id)
);

CREATE TABLE IF NOT EXISTS exam_questions (
    id BIGSERIAL PRIMARY KEY,
    question TEXT NOT NULL,
    option_a TEXT NOT NULL,
    option_b TEXT NOT NULL,
    option_c TEXT NOT NULL,
    option_d TEXT NOT NULL,
    correct TEXT NOT NULL CHECK (correct IN ('A','B','C','D')),
    explanation TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS exam_attempts (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    question_ids BIGINT[] NOT NULL,
    answers JSONB NOT NULL DEFAULT '{}'::jsonb,
    correct_count INTEGER NOT NULL DEFAULT 0,
    total_count INTEGER NOT NULL,
    percentage NUMERIC(6,2) NOT NULL DEFAULT 0,
    is_submitted BOOLEAN NOT NULL DEFAULT FALSE,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    submitted_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS certificates (
    user_id BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    certificate_code TEXT UNIQUE NOT NULL,
    total_score NUMERIC(7,2) NOT NULL,
    issued_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""

async def init_db():
    global pool
    dsn = config.database_url
    if dsn.startswith("postgres://"):
        dsn = dsn.replace("postgres://", "postgresql://", 1)
    pool = await asyncpg.create_pool(dsn=dsn, min_size=1, max_size=10, command_timeout=60)
    async with pool.acquire() as conn:
        await conn.execute(SCHEMA)

async def close_db():
    if pool:
        await pool.close()

def get_pool():
    if pool is None:
        raise RuntimeError("Database hali ishga tushmagan.")
    return pool
