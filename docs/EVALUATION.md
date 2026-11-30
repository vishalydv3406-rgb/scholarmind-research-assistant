# Retrieval evaluation

ScholarMind includes an evaluation runner for curated retrieval questions. It measures evidence retrieval; it does not establish that a generated answer is scientifically correct.

## Dataset format

Create a UTF-8 JSONL file with one query per line. Paper and passage IDs are from the local library/API.

```json
{"question":"Which dataset is used to evaluate the proposed method?","paper_ids":["paper-uuid"],"relevant_passage_ids":["paper-uuid:p4:c2"]}
```

For answerable questions, annotate the relevant evidence passages. Include unanswerable questions in a separate abstention review set. Passage IDs stay stable while the paper remains in the library and extraction settings do not change.

## Run

```powershell
python -m backend.evaluate path\to\research_eval.jsonl --k 8 --output evaluation-results.json
```

The runner reports Recall@K, MRR@K, mean retrieval latency, retrieval mode, and retrieved IDs per query. With `OPENAI_EMBEDDING_MODEL` configured, passages that have vectors use hybrid lexical+dense RRF; passages without vectors fall back to lexical retrieval. Compare retrieval versions using the same corpus and queries. Avoid tuning on the evaluation set; disclose when that is unavoidable.

## Interpretation and limits

- **Recall@K** measures how many annotated relevant passages appear in the first K results.
- **MRR@K** rewards placing the first relevant passage near the top.
- **Latency** is local retrieval time. It excludes ingestion, hosted model calls, and browser rendering.
- Citation IDs are validated against retrieved passages. Citation entailment, answer correctness, abstention quality, and human usefulness need separate annotated review.
- Report evaluation set size and corpus limits; a small local benchmark does not establish broad research performance.
