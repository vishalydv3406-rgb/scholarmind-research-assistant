# Next Codex build prompts

The local end-to-end baseline, optional dense embeddings, and hybrid retrieval are implemented. Use these prompts in sequence to extend it without losing page provenance or the current runnable setup.

## Prompt 1 — Dense and hybrid retrieval

> Read `AGENTS.md`, `README.md`, `docs/ROADMAP.md`, and `docs/EVALUATION.md`. Inspect the existing lexical and dense retrieval modes. Add an optional cross-encoder reranker behind the retrieval boundary, preserve the no-key fallback, and evaluate it against current modes on identical queries when a curated corpus exists. Do not claim an improvement without measured results.

## Prompt 2 — Structured comparisons and disagreements

> Extend the comparison workflow using the existing page-level passage IDs. Create structured cells for question, methods, data, metrics, findings, and limitations. Each populated cell must cite supporting passages. Report disagreements only when retrieved passages support both sides; distinguish a conflict from differences in population, task, or metric. Keep “not found in retrieved passages” distinct from “not reported by the paper.” Add focused tests for missing fields and conflicting evidence.

## Prompt 3 — Evaluation and quality report

> Read `docs/EVALUATION.md` and inspect the curated evaluation set. Compare lexical, dense, hybrid, and reranked modes on identical queries. Add citation validity, human-reviewed citation support, answer correctness, abstention quality, latency, and token/cost reporting where those measurements are available. Record corpus size, question count, configuration, and limitations. Do not invent evaluation results or tune on the held-out set.

## Prompt 4 — Choose one advanced capability

> Review measured failure cases and user workflows. Recommend one of OCR, external paper discovery, table/figure extraction, or citation graph exploration. Explain what measurable problem it solves. Implement one capability behind a clear interface while preserving source provenance. Add a focused evaluation plan and document data handling and limitations.

## Prompt 5 — Prepare a deployment design

> Review the local single-user prototype. Propose a deployment design that adds authentication, per-user access controls, upload quotas, background processing, production database and object storage, rate limiting, and retention controls. Do not publish or deploy it. Implement only the local code changes that are safe and reviewable without external credentials or infrastructure.
