from __future__ import annotations

import asyncio
import hashlib
import json
import os
import uuid
from pathlib import Path

import pymupdf
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import MAX_UPLOAD_BYTES, PAPERS_DIR, PROJECT_ROOT
from .database import connect, initialize_database
from .providers import ModelUnavailable, embed_texts, generate_grounded_claims
from .retrieval import extractive_claims, rank_dense, rank_passages, reciprocal_rank_fusion, split_page


app = FastAPI(
    title="ScholarMind",
    description="Evidence-first research paper workspace with page-level citations.",
    version="0.2.0",
)
FRONTEND_DIR = PROJECT_ROOT / "frontend"
app.mount("/assets", StaticFiles(directory=FRONTEND_DIR / "assets"), name="assets")


class ChatRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1200)
    paper_ids: list[str] = Field(min_length=1, max_length=50)


class CompareRequest(BaseModel):
    paper_ids: list[str] = Field(min_length=2, max_length=12)
    focus: str = Field(default="methods, datasets, metrics, findings, and limitations", min_length=3, max_length=500)


@app.on_event("startup")
def startup() -> None:
    initialize_database()
    # Keep libraries created by the earlier page-only build usable after the upgrade.
    with connect() as connection:
        pages = connection.execute(
            "SELECT p.paper_id, p.page_number, p.text FROM paper_pages p "
            "WHERE NOT EXISTS (SELECT 1 FROM passages c WHERE c.paper_id=p.paper_id AND c.page_number=p.page_number)"
        ).fetchall()
        passage_rows = []
        for row in pages:
            for index, text in enumerate(split_page(row["text"]), start=1):
                passage_rows.append((f"{row['paper_id']}:p{row['page_number']}:c{index}", row["paper_id"], row["page_number"], index, text))
        connection.executemany(
            "INSERT OR IGNORE INTO passages (id, paper_id, page_number, passage_index, text) VALUES (?, ?, ?, ?, ?)",
            passage_rows,
        )


def paper_payload(row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "filename": row["original_filename"],
        "page_count": row["page_count"],
        "created_at": row["created_at"],
        "status": "ready",
    }


def resolve_papers(paper_ids: list[str]) -> list[dict]:
    unique_ids = list(dict.fromkeys(paper_ids))
    placeholders = ",".join("?" for _ in unique_ids)
    with connect() as connection:
        rows = connection.execute(
            f"SELECT * FROM papers WHERE id IN ({placeholders})", unique_ids
        ).fetchall()
    by_id = {row["id"]: row for row in rows}
    missing = [paper_id for paper_id in unique_ids if paper_id not in by_id]
    if missing:
        raise HTTPException(status_code=404, detail="One or more selected papers were not found.")
    return [dict(by_id[paper_id]) for paper_id in unique_ids]


def retrieve(question: str, paper_ids: list[str], limit: int = 8) -> list[dict]:
    papers = resolve_papers(paper_ids)
    placeholders = ",".join("?" for _ in papers)
    ids = [paper["id"] for paper in papers]
    with connect() as connection:
        rows = connection.execute(
            f"SELECT p.id, p.paper_id, p.page_number, p.text, d.title "
            f"FROM passages p JOIN papers d ON d.id = p.paper_id "
            f"WHERE p.paper_id IN ({placeholders})",
            ids,
        ).fetchall()
    passages = [dict(row) for row in rows]
    lexical = rank_passages(question, passages, limit=max(limit * 3, 24))
    model = os.getenv("OPENAI_EMBEDDING_MODEL", "").strip()
    vectors: dict[str, list[float]] = {}
    if model and passages:
        passage_ids = [item["id"] for item in passages]
        id_marks = ",".join("?" for _ in passage_ids)
        with connect() as connection:
            stored = connection.execute(
                f"SELECT passage_id, vector FROM passage_embeddings WHERE model = ? AND passage_id IN ({id_marks})",
                [model, *passage_ids],
            ).fetchall()
        vectors = {row["passage_id"]: json.loads(row["vector"]) for row in stored}
    dense = []
    method = "lexical BM25-style ranking"
    if vectors:
        try:
            query_vector = embed_texts([question], model)[0]
            dense = rank_dense(query_vector, passages, vectors, limit=max(limit * 3, 24))
        except ModelUnavailable:
            dense = []
        if dense:
            ranked = reciprocal_rank_fusion(lexical, dense, limit=limit)
            method = "hybrid lexical + dense (RRF)"
        else:
            ranked = lexical[:limit]
    else:
        ranked = lexical[:limit]
    return [
        {
            **item,
            "retrieval_method": method,
            "citation": f"{item['title']}, p. {item['page_number']}",
            "excerpt": item["text"][:700],
        }
        for item in ranked
    ]


def store_trace(question: str, paper_ids: list[str], evidence: list[dict], provider: str, retrieval_method: str) -> None:
    with connect() as connection:
        connection.execute(
            "INSERT INTO retrieval_traces (id, question, selected_paper_ids, retrieved_passage_ids, provider, retrieval_method) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                str(uuid.uuid4()), question, json.dumps(paper_ids),
                json.dumps([item["id"] for item in evidence]), provider, retrieval_method,
            ),
        )


def answer(question: str, paper_ids: list[str]) -> dict:
    evidence = retrieve(question, paper_ids)
    if not evidence:
        store_trace(question, paper_ids, evidence, "abstain", "lexical BM25-style ranking")
        return {
            "question": question,
            "status": "insufficient_evidence",
            "message": "I could not find supporting passages in the selected papers. Try a more specific query or select other papers.",
            "claims": [],
            "citations": [],
            "retrieval": {"method": "lexical BM25-style ranking", "candidate_count": 0},
        }

    provider = "extractive"
    try:
        claims = generate_grounded_claims(question, evidence)
        provider = "configured model"
    except ModelUnavailable:
        claims = extractive_claims(question, evidence)
    valid_ids = {item["id"] for item in evidence}
    claims = [
        {"text": claim["text"], "evidence_ids": [value for value in claim["evidence_ids"] if value in valid_ids]}
        for claim in claims
        if claim.get("text") and any(value in valid_ids for value in claim.get("evidence_ids", []))
    ]
    citations_by_id = {
        item["id"]: {
            "id": item["id"],
            "paper_id": item["paper_id"],
            "title": item["title"],
            "page_number": item["page_number"],
            "citation": item["citation"],
            "excerpt": item["excerpt"],
            "score": item["score"],
        }
        for item in evidence
    }
    retrieval_method = evidence[0]["retrieval_method"]
    store_trace(question, paper_ids, evidence, provider, retrieval_method)
    if not claims:
        return {
            "question": question,
            "status": "insufficient_evidence",
            "message": "Relevant passages were found, but they did not contain a complete answer. Review the evidence below.",
            "claims": [],
            "citations": list(citations_by_id.values()),
            "retrieval": {"method": retrieval_method, "candidate_count": len(evidence), "provider": provider},
        }
    return {
        "question": question,
        "status": "answered",
        "claims": claims,
        "citations": list(citations_by_id.values()),
        "retrieval": {"method": retrieval_method, "candidate_count": len(evidence), "provider": provider},
    }


@app.get("/", response_class=HTMLResponse)
def home() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/papers", status_code=201)
async def upload_paper(file: UploadFile = File(...)) -> dict:
    filename = Path(file.filename or "paper.pdf").name
    if Path(filename).suffix.lower() != ".pdf":
        raise HTTPException(status_code=415, detail="Upload a PDF file.")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="PDF exceeds the 50 MB upload limit.")
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="The uploaded file is not a valid PDF.")
    digest = hashlib.sha256(content).hexdigest()
    with connect() as connection:
        existing = connection.execute("SELECT * FROM papers WHERE sha256 = ?", (digest,)).fetchone()
        if existing:
            return {**paper_payload(existing), "duplicate": True}
    try:
        document = pymupdf.open(stream=content, filetype="pdf")
        if document.needs_pass:
            document.close()
            raise HTTPException(status_code=422, detail="Password-protected PDFs are not supported yet.")
        pages = [page.get_text("text", sort=True).strip() for page in document]
        metadata = document.metadata or {}
        title = (metadata.get("title") or "").strip() or Path(filename).stem
        document.close()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Could not read this PDF.") from exc
    if not pages:
        raise HTTPException(status_code=422, detail="The PDF has no pages.")

    paper_id = str(uuid.uuid4())
    passage_rows = []
    for page_number, page_text in enumerate(pages, start=1):
        for passage_index, text in enumerate(split_page(page_text), start=1):
            passage_rows.append((f"{paper_id}:p{page_number}:c{passage_index}", paper_id, page_number, passage_index, text))
    embedding_model = os.getenv("OPENAI_EMBEDDING_MODEL", "").strip()
    embedding_rows = []
    embedding_status = "not_configured"
    if embedding_model and passage_rows:
        try:
            vectors = await asyncio.to_thread(embed_texts, [row[4] for row in passage_rows], embedding_model)
            embedding_rows = [(row[0], embedding_model, json.dumps(vector)) for row, vector in zip(passage_rows, vectors)]
            embedding_status = "ready"
        except ModelUnavailable:
            # Ingestion remains available; retrieval will clearly use the lexical path.
            embedding_status = "lexical_fallback"

    safe_path = PAPERS_DIR / f"{digest}.pdf"
    file_was_present = safe_path.exists()
    safe_path.write_bytes(content)
    try:
        with connect() as connection:
            connection.execute(
                "INSERT INTO papers (id, sha256, title, original_filename, page_count, file_path) VALUES (?, ?, ?, ?, ?, ?)",
                (paper_id, digest, title, filename, len(pages), str(safe_path)),
            )
            connection.executemany(
                "INSERT INTO paper_pages (paper_id, page_number, text) VALUES (?, ?, ?)",
                [(paper_id, number, text) for number, text in enumerate(pages, start=1)],
            )
            connection.executemany(
                "INSERT INTO passages (id, paper_id, page_number, passage_index, text) VALUES (?, ?, ?, ?, ?)",
                passage_rows,
            )
            if embedding_rows:
                connection.executemany(
                    "INSERT INTO passage_embeddings (passage_id, model, vector) VALUES (?, ?, ?)",
                    embedding_rows,
                )
            row = connection.execute("SELECT * FROM papers WHERE id = ?", (paper_id,)).fetchone()
    except Exception:
        if not file_was_present:
            safe_path.unlink(missing_ok=True)
        raise
    text_pages = sum(bool(text.strip()) for text in pages)
    return {
        **paper_payload(row),
        "duplicate": False,
        "text_pages": text_pages,
        "needs_ocr": text_pages == 0,
        "status": "ready" if text_pages else "needs_ocr",
        "embedding_status": embedding_status,
    }


@app.get("/api/papers")
def list_papers() -> list[dict]:
    with connect() as connection:
        rows = connection.execute("SELECT * FROM papers ORDER BY created_at DESC").fetchall()
        counts = {
            row["paper_id"]: row["page_count"]
            for row in connection.execute(
                "SELECT paper_id, COUNT(DISTINCT page_number) AS page_count FROM passages GROUP BY paper_id"
            ).fetchall()
        }
    return [
        {**paper_payload(row), "indexed_pages": counts.get(row["id"], 0), "status": "ready" if counts.get(row["id"], 0) else "needs_ocr"}
        for row in rows
    ]


@app.get("/api/retrieval-traces")
def list_retrieval_traces(limit: int = Query(default=50, ge=1, le=200)) -> list[dict]:
    with connect() as connection:
        rows = connection.execute(
            "SELECT * FROM retrieval_traces ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return [
        {
            "id": row["id"],
            "question": row["question"],
            "selected_paper_ids": json.loads(row["selected_paper_ids"]),
            "retrieved_passage_ids": json.loads(row["retrieved_passage_ids"]),
            "provider": row["provider"],
            "retrieval_method": row["retrieval_method"],
            "created_at": row["created_at"],
        }
        for row in rows
    ]


@app.get("/api/papers/{paper_id}")
def get_paper(paper_id: str) -> dict:
    with connect() as connection:
        row = connection.execute("SELECT * FROM papers WHERE id = ?", (paper_id,)).fetchone()
        indexed = connection.execute("SELECT COUNT(*) FROM passages WHERE paper_id = ?", (paper_id,)).fetchone()[0]
    if not row:
        raise HTTPException(status_code=404, detail="Paper not found.")
    return {**paper_payload(row), "status": "ready" if indexed else "needs_ocr"}


@app.get("/api/papers/{paper_id}/file")
def paper_file(paper_id: str) -> FileResponse:
    with connect() as connection:
        row = connection.execute("SELECT file_path, original_filename FROM papers WHERE id = ?", (paper_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Paper not found.")
    file_path = Path(row["file_path"]).resolve()
    if not file_path.is_relative_to(PAPERS_DIR.resolve()) or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Paper file is unavailable.")
    return FileResponse(
        file_path,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline"},
    )


@app.get("/api/papers/{paper_id}/pages/{page_number}")
def paper_page(paper_id: str, page_number: int) -> dict:
    with connect() as connection:
        row = connection.execute(
            "SELECT d.title, p.page_number, p.text FROM paper_pages p JOIN papers d ON d.id = p.paper_id "
            "WHERE p.paper_id = ? AND p.page_number = ?",
            (paper_id, page_number),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Paper page not found.")
    return dict(row)


@app.get("/api/papers/{paper_id}/search")
def search_paper(
    paper_id: str,
    q: str = Query(min_length=2, max_length=300),
    limit: int = Query(default=10, ge=1, le=50),
) -> dict:
    results = retrieve(q, [paper_id], limit)
    with connect() as connection:
        paper = connection.execute("SELECT title FROM papers WHERE id = ?", (paper_id,)).fetchone()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found.")
    return {"paper_id": paper_id, "title": paper["title"], "query": q, "results": results}


@app.post("/api/chat")
def chat(request: ChatRequest) -> dict:
    return answer(request.question.strip(), request.paper_ids)


@app.post("/api/summaries/{paper_id}")
def summarize_paper(paper_id: str) -> dict:
    paper = resolve_papers([paper_id])[0]
    fields = {
        "Objective": "research objective motivation aim",
        "Methods": "method methodology approach model algorithm",
        "Data and evaluation": "dataset data participants benchmark metrics evaluation",
        "Findings": "results findings performance outcomes",
        "Limitations": "limitations threats to validity future work",
    }
    sections = []
    all_citations = {}
    for label, query in fields.items():
        result = answer(query, [paper_id])
        sections.append({"section": label, "claims": result["claims"], "status": result["status"]})
        all_citations.update({item["id"]: item for item in result["citations"]})
    return {"paper": paper_payload(paper), "sections": sections, "citations": list(all_citations.values())}


@app.post("/api/compare")
def compare_papers(request: CompareRequest) -> dict:
    papers = resolve_papers(request.paper_ids)
    prompt = f"Compare the selected research papers on {request.focus}. Identify similarities and differences only when supported by passages."
    # Give every selected paper its own retrieval slots so one long paper cannot crowd the rest out.
    evidence = []
    for paper_id in request.paper_ids:
        evidence.extend(retrieve(prompt, [paper_id], limit=4))
    by_paper = {paper["id"]: [] for paper in papers}
    for item in evidence:
        by_paper[item["paper_id"]].append(item)
    matrix = []
    for paper in papers:
        items = by_paper[paper["id"]]
        matrix.append({
            "paper": paper_payload(paper),
            "evidence": [
                {"id": item["id"], "page_number": item["page_number"], "excerpt": item["excerpt"], "score": item["score"]}
                for item in items[:5]
            ],
            "status": "evidence_found" if items else "not_found",
        })
    provider = "extractive"
    try:
        claims = generate_grounded_claims(prompt, evidence)
        provider = "configured model"
    except ModelUnavailable:
        claims = []
    citations = [
        {"id": item["id"], "paper_id": item["paper_id"], "title": item["title"], "page_number": item["page_number"], "excerpt": item["excerpt"]}
        for item in evidence
    ]
    retrieval_method = evidence[0]["retrieval_method"] if evidence else "lexical BM25-style ranking"
    store_trace(prompt, request.paper_ids, evidence, provider, retrieval_method)
    return {
        "focus": request.focus,
        "papers": matrix,
        "synthesis": claims,
        "message": "Cells marked ‘not found’ mean the selected passages did not yield evidence for this comparison. This is not proof the paper omitted the information.",
        "citations": citations,
        "retrieval": {"method": retrieval_method, "candidate_count": len(evidence), "provider": provider},
    }


@app.delete("/api/papers/{paper_id}", status_code=204)
def delete_paper(paper_id: str) -> None:
    with connect() as connection:
        row = connection.execute("SELECT file_path FROM papers WHERE id = ?", (paper_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Paper not found.")
        file_path = Path(row["file_path"])
        connection.execute("DELETE FROM papers WHERE id = ?", (paper_id,))
    if file_path.resolve().is_relative_to(PAPERS_DIR.resolve()):
        file_path.unlink(missing_ok=True)
