# ScholarMind product requirements

## 1. Product summary

ScholarMind is an evidence-first workspace for understanding a collection of research papers. Users upload papers, organize them into a library, ask questions across selected documents, compare studies, and generate research notes whose claims can be checked against page-level evidence.

## 2. Target users

- Students conducting course projects or literature reviews.
- Researchers screening and comparing papers in a focused topic area.
- Developers evaluating retrieval and citation-grounding techniques on scientific documents.

## 3. User problem

Reading a large paper collection is slow. General-purpose assistants can summarize papers, but users still have to verify claims, track page references, and reconcile differences between studies. ScholarMind should shorten that work while keeping the evidence visible and auditable.

## 4. Product differentiator

The core unit is not a chat answer; it is a **claim with evidence**. Each generated claim should map to one or more retrieved passages with paper identity, page number, and source text. The system should distinguish:

- Directly supported findings.
- Synthesis across multiple papers.
- Conflicting or inconsistent evidence.
- Questions the selected papers cannot answer.

Research-gap suggestions are explicitly tentative hypotheses derived from the selected corpus, never claims that a topic has never been studied.

## 5. MVP scope

### Required

1. Create and browse a personal research library.
2. Upload PDF papers and show ingestion status, title, and page count.
3. Extract text while preserving page numbers and basic document metadata.
4. Search a paper or selected library using natural-language and keyword queries.
5. Ask questions across selected papers and receive answers with claim-level citations.
6. Open a cited source and inspect the page and supporting excerpt.
7. Return an explicit insufficient-evidence response when retrieval is weak or no source supports the answer.
8. Keep a small history of questions and answers for a library.

### Not in the first MVP

- Autonomous multi-agent loops.
- Knowledge graph database and graph-based retrieval.
- Figure/chart interpretation and OCR for scanned papers.
- Automatic paper discovery from external scholarly APIs.
- Generated PDF reports, team collaboration, and user billing.
- Broad claims of novelty or automatic research-gap verification.

These can be considered after the evidence-grounded workflow is useful and evaluated.

## 6. Key user flows

### Add a paper

1. User selects a PDF.
2. System validates file type and size, computes a content hash, and detects duplicates.
3. System extracts text page by page and derives metadata where possible.
4. User sees processing state and can correct title, authors, year, and DOI.
5. Paper becomes searchable only after successful indexing; extraction errors are visible.

### Ask a question

1. User selects one or more papers or a collection.
2. User asks a question.
3. System retrieves candidate passages, records retrieval details, and assesses evidence coverage.
4. System returns a concise answer with citations attached to claims.
5. User selects a citation to inspect the passage and page in the source viewer.

### Compare papers

1. User selects papers and asks for a comparison dimension, or chooses a standard comparison.
2. System fills a structured matrix (question, methods, data, sample, metrics, results, limitations).
3. Every populated cell cites evidence; absent fields are marked “not found in source.”
4. A synthesis section identifies agreements and disagreements with evidence on both sides.

## 7. Functional requirements

### Library and ingestion

- Store stable paper IDs, original filenames, content hashes, extracted metadata, page count, processing state, and error details.
- Preserve source page number on every extracted block and chunk.
- Make ingestion idempotent for identical file content.
- Support removal of a paper and all derived search data.
- Keep the original file separate from extracted text and derived embeddings.

### Retrieval and answering

- Filter retrieval to the selected papers.
- Combine lexical and semantic retrieval when both are available.
- Rerank candidates before context assembly once a baseline exists.
- Deduplicate overlapping passages and retain enough context for interpretation.
- Require generated claims to reference known retrieved passage IDs.
- Validate that citations resolve to stored passages and source pages.
- Provide an abstention path when evidence coverage is insufficient.

### Comparison and synthesis

- Use a stable schema for study attributes so papers can be compared consistently.
- Preserve per-cell citations in comparison output.
- Separate reported results from the assistant's cross-paper interpretation.
- Mark missing values instead of inferring them from unrelated text.

### Evaluation and observability

- Save query, selected paper IDs, retrieved passage IDs, ranks, answer, citations, model/config versions, latency, and token/cost metadata when available.
- Support a small curated evaluation set with reference evidence passages and expected answers.
- Report retrieval recall/ranking, citation validity, citation support, answer quality, latency, and cost separately.

## 8. Non-functional requirements

- A user can tell whether a paper is processing, ready, or failed.
- The application never silently drops page provenance.
- User content is private to its owner in the multi-user version.
- Upload limits and accepted formats are explicit.
- Secrets are supplied through environment configuration and are never logged.
- Model and retrieval providers can be changed without rewriting product workflows.
- Long-running parsing and embedding work can move to a background queue without changing API contracts.

## 9. Success measures

Initial success is demonstrated by:

- A new user can upload and question a small set of papers without setup beyond documented configuration.
- Citations resolve to the correct paper and page.
- On a curated question set, relevant evidence retrieval and citation support are measured and reported.
- The system abstains on deliberately unanswerable questions more often than it fabricates an answer.
- Comparison tables expose missing and contradictory evidence rather than hiding it.

Do not claim production-grade accuracy until these measures have been run on a representative corpus.

## 10. Risks and mitigations

| Risk | Mitigation |
|---|---|
| PDF reading order or page extraction is wrong | Preserve page-level source text, show excerpts, and add parser fixtures for difficult layouts |
| Plausible but unsupported answers | Claim-level citations, evidence coverage checks, abstention, and citation-support evaluation |
| Conflicting results are flattened into one conclusion | Explicit agreement/disagreement synthesis with evidence on both sides |
| Embedding or model cost grows quickly | Track usage and latency; support local models and configurable limits |
| Advanced architecture delays a usable product | Build a single-paper vertical slice before adding agents, graph storage, or multimodal analysis |
| False research-gap claims | Phrase gap findings as corpus-level hypotheses and require external literature search before novelty claims |
