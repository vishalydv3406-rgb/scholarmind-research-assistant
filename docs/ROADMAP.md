# Build roadmap

## Milestone 0 — Product and repository foundation

- [x] Define the evidence-first product direction and MVP boundaries.
- [x] Record engineering rules and staged architecture.
- [x] Choose local-development settings: FastAPI, SQLite, local PDF storage, and a browser UI served by the API.

## Milestone 1 — One-paper vertical slice

- [x] Build PDF upload, file validation, content-hash duplicate detection, and page-aware extraction.
- [x] Store stable passage IDs with page provenance.
- [x] Build the library, paper search, status display, and original PDF viewer.
- [x] Document local setup and optional model configuration.

**Exit check:** users can add a paper, find a source passage, and open the corresponding page in the original PDF.

## Milestone 2 — Grounded Q&A baseline

- [x] Add paper-filtered BM25-style lexical retrieval.
- [x] Add optional hosted dense embeddings and reciprocal-rank fusion with cosine similarity.
- [x] Return structured claim and passage references when a model is configured.
- [x] Filter citations to retrieved passage IDs and attach title, page, and excerpt.
- [x] Provide extractive answers without a hosted model and abstain when retrieval finds no evidence.
- [x] Save local retrieval traces and add a Recall@K/MRR evaluation runner.
- [ ] Add reranking behind the same retrieval boundary and compare modes on a curated corpus.

**Baseline check:** generated claims point to retrieved passage IDs. This validates reference resolution, not full semantic entailment. Review citation support and abstention quality separately.

## Milestone 3 — Research workflows

- [x] Select and filter papers in the library.
- [x] Summarize objective, methods, data/evaluation, findings, and limitations with passage citations.
- [x] Compare selected papers and show evidence paper by paper.
- [x] Mark missing retrieved evidence instead of filling cells from model memory.
- [x] Add optional cited synthesis when a model is configured.
- [ ] Add structured comparison attributes and explicit contradiction detection with evidence on both sides.

## Milestone 4 — Research-grade evaluation

- [x] Add an evaluation runner for a manually curated JSONL set.
- [ ] Compare lexical, dense, hybrid, and reranked retrieval over the same questions.
- [ ] Measure citation validity, citation support, answer correctness, abstention quality, latency, and cost.
- [ ] Publish a reproducible report with corpus size, query count, configuration, and limits.

## Milestone 5 — Advanced research tools

- [ ] Add OCR for scanned pages while preserving source page provenance.
- [ ] Add external paper discovery with source attribution and API limits.
- [ ] Add table/figure extraction with separate evidence and confidence.
- [ ] Add citation/network exploration or a concept graph only where it improves measured workflows.
- [ ] Phrase research-gap output as corpus-level hypotheses and require wider literature search before novelty claims.

## Deployment and collaboration

The current implementation is a local single-user prototype. Before public or multi-user deployment, add authentication, per-user access controls, upload quotas, background ingestion, production database/object storage, rate limiting, security review, and data-retention controls.
