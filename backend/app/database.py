import sqlite3
from contextlib import contextmanager
from typing import Iterator

from .config import DATABASE_PATH, ensure_data_dirs


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS papers (
    id TEXT PRIMARY KEY,
    sha256 TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    page_count INTEGER NOT NULL,
    file_path TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS paper_pages (
    paper_id TEXT NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
    page_number INTEGER NOT NULL,
    text TEXT NOT NULL,
    PRIMARY KEY (paper_id, page_number)
);
CREATE TABLE IF NOT EXISTS passages (
    id TEXT PRIMARY KEY,
    paper_id TEXT NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
    page_number INTEGER NOT NULL,
    passage_index INTEGER NOT NULL,
    text TEXT NOT NULL,
    UNIQUE (paper_id, page_number, passage_index)
);
CREATE TABLE IF NOT EXISTS passage_embeddings (
    passage_id TEXT NOT NULL REFERENCES passages(id) ON DELETE CASCADE,
    model TEXT NOT NULL,
    vector TEXT NOT NULL,
    PRIMARY KEY (passage_id, model)
);
CREATE TABLE IF NOT EXISTS retrieval_traces (
    id TEXT PRIMARY KEY,
    question TEXT NOT NULL,
    selected_paper_ids TEXT NOT NULL,
    retrieved_passage_ids TEXT NOT NULL,
    provider TEXT NOT NULL,
    retrieval_method TEXT NOT NULL DEFAULT 'lexical BM25-style ranking',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_paper_pages_paper_page
    ON paper_pages(paper_id, page_number);
CREATE INDEX IF NOT EXISTS idx_passages_paper_page
    ON passages(paper_id, page_number, passage_index);
"""


def initialize_database() -> None:
    ensure_data_dirs()
    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.executescript(SCHEMA)
        trace_columns = {row[1] for row in connection.execute("PRAGMA table_info(retrieval_traces)")}
        if "retrieval_method" not in trace_columns:
            connection.execute(
                "ALTER TABLE retrieval_traces ADD COLUMN retrieval_method TEXT NOT NULL DEFAULT 'lexical BM25-style ranking'"
            )


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    ensure_data_dirs()
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
