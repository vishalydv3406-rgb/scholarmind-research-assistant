# ScholarMind

**An evidence-first research workspace for reading, comparing, and synthesizing papers.**

ScholarMind turns a local collection of research PDFs into a searchable workspace. Answers cite retrieved passages by paper and page, expose the excerpt, and abstain when retrieval finds no support. The comparison workflow keeps evidence paper by paper and labels missing passages instead of filling gaps by guesswork.

## Features

- PDF upload, duplicate detection, page-aware extraction, and a searchable library.
- Page-preserving passage chunking and paper-filtered lexical retrieval.
- Optional dense embeddings with cosine similarity and reciprocal-rank fusion for hybrid retrieval.
- Cited Q&A with a verified list of passage IDs and an explicit insufficient-evidence path.
- Paper summaries organized into objective, methods, data/evaluation, findings, and limitations.
- Paper comparison with per-paper evidence, optional generated synthesis, and missing-evidence labels.
- Original PDF viewer opened at the cited page.
- Retrieval traces saved locally for later inspection.
- Optional OpenAI-compatible chat-completions endpoint; no API key is needed for extractive mode.

## Quick start (Windows PowerShell)

Requirements: Python 3.11 or newer.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn backend.app.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) for the app or [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) for the API. Add PDF papers, select them in the library, then use **Ask papers** or **Compare**.

### Optional model-backed synthesis

Without model credentials, answers use retrieved sentences copied from the PDFs and are labeled as extractive. To enable generated, evidence-constrained synthesis, set `OPENAI_API_KEY` and `OPENAI_MODEL` in `.env`. To enable dense and hybrid retrieval, also set `OPENAI_EMBEDDING_MODEL`; the app embeds passages during upload and each query during retrieval. `OPENAI_BASE_URL` defaults to the OpenAI API and can be changed to an OpenAI-compatible endpoint.

## Data and privacy

The default database and uploaded PDFs are stored under `storage/`, which is ignored by Git. The app has no accounts or authentication and is intended to run on your own machine at `127.0.0.1`; do not expose it to a network or deploy it publicly without adding authentication, access controls, upload quotas, and a production storage design. A configured model receives retrieved excerpts for synthesis. A configured embedding service receives extracted passages at upload and user queries during retrieval.

Scanned PDFs with no embedded text can be stored, but OCR is not implemented. They are marked **Needs OCR** and will not produce searchable passages.

## Repository layout

```text
.
├── backend/app/       FastAPI routes, SQLite storage, retrieval, model adapter
├── frontend/          Static responsive browser app served by FastAPI
├── docs/              Product requirements, roadmap, and build prompts
├── storage/           Local PDFs and database (created at runtime; gitignored)
├── AGENTS.md          Repository instructions
├── .env.example       Optional configuration template
└── requirements.txt   Python dependencies
```

## API overview

| Route | Purpose |
|---|---|
| `GET /api/papers` | List papers and indexing status |
| `POST /api/papers` | Upload and index a PDF |
| `GET /api/papers/{id}/search?q=...` | Search one paper and return page-level passages |
| `GET /api/papers/{id}/file` | Open the original PDF |
| `POST /api/chat` | Ask a question across selected paper IDs |
| `POST /api/summaries/{id}` | Generate an evidence-backed paper outline |
| `POST /api/compare` | Compare evidence across selected papers |
| `GET /api/retrieval-traces` | Inspect recent questions and retrieved passage IDs |
| `DELETE /api/papers/{id}` | Remove a paper and its derived data |

See [docs/PRD.md](docs/PRD.md) for product requirements, [docs/ROADMAP.md](docs/ROADMAP.md) for planned research-grade extensions, and [docs/BUILD_PROMPTS.md](docs/BUILD_PROMPTS.md) for staged Codex tasks.

## Current limits

- Lexical retrieval works without an API key. Dense and hybrid retrieval are optional and depend on the configured embedding provider; reranking remains a measured future improvement.
- PDF text extraction preserves pages but does not guarantee correct reading order for complex layouts, tables, or equations.
- Citation IDs are checked against retrieved passages. That confirms citation references resolve, not that each generated statement is perfectly entailed; verify important claims in the PDF.
- Comparison is based on the retrieved passages and does not claim comprehensive coverage of a paper.
- This is a local single-user prototype, not a production multi-user deployment.
