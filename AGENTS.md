# Project instructions

## Product goal
Build ScholarMind, an evidence-first research paper workspace. Researchers can organize papers, ask questions across a selected library, compare findings, and inspect page-level evidence for every claim.

## Product principles
- Treat uploaded papers as the source of truth. Never present unsupported model knowledge as a paper finding.
- Keep citations attached to individual claims and include paper title, page, and a short supporting excerpt.
- Say when evidence is missing, ambiguous, or contradictory. Do not invent certainty or research gaps.
- Make retrieval and evaluation observable. Record which passages were retrieved and why they were used.
- Build a small working vertical slice before adding agents, graphs, or multimodal features.
- Keep model providers and vector stores behind interfaces so local and hosted options can be swapped.

## Build order
1. Product and data model foundations.
2. PDF ingestion with page-aware extraction and stable paper/chunk identifiers.
3. Library search and evidence retrieval.
4. Cited question answering with explicit insufficient-evidence behavior.
5. Comparison and review workflows.
6. Evaluation, then optional graph, discovery, and multimodal features.

## Engineering conventions
- Prefer typed schemas and small modules with clear boundaries.
- Preserve source page numbers and extraction provenance through every pipeline stage.
- Keep secrets out of source control; use `.env.example` for configuration names only.
- Handle duplicate uploads idempotently and report ingestion failures clearly.
- Add tests for behavior as features are implemented; do not weaken evidence checks to make a demo look successful.
- Document setup commands and architectural decisions in the repository.
