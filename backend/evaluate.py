"""Evaluate passage retrieval against a hand-curated JSONL evidence set."""

from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path

from backend.app.database import initialize_database
from backend.app.main import retrieve


def score_query(expected: set[str], actual: list[dict], k: int) -> tuple[float, float]:
    if not expected:
        return 0.0, 0.0
    ranked_ids = [item["id"] for item in actual[:k]]
    recall = len(expected.intersection(ranked_ids)) / len(expected)
    reciprocal_rank = next((1.0 / (index + 1) for index, item_id in enumerate(ranked_ids) if item_id in expected), 0.0)
    return recall, reciprocal_rank


def evaluate(dataset_path: Path, k: int) -> dict:
    initialize_database()
    rows = [json.loads(line) for line in dataset_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    results = []
    for row in rows:
        started = time.perf_counter()
        retrieved = retrieve(row["question"], row["paper_ids"], limit=k)
        latency_ms = (time.perf_counter() - started) * 1000
        recall, reciprocal_rank = score_query(set(row["relevant_passage_ids"]), retrieved, k)
        results.append({
            "question": row["question"],
            "recall_at_k": recall,
            "reciprocal_rank": reciprocal_rank,
            "latency_ms": round(latency_ms, 2),
            "retrieval_method": retrieved[0]["retrieval_method"] if retrieved else "no evidence",
            "retrieved_passage_ids": [item["id"] for item in retrieved],
        })
    count = len(results)
    return {
        "retrieval_methods": sorted({item["retrieval_method"] for item in results}),
        "k": k,
        "query_count": count,
        "recall_at_k": round(statistics.mean(item["recall_at_k"] for item in results), 4) if count else 0.0,
        "mrr_at_k": round(statistics.mean(item["reciprocal_rank"] for item in results), 4) if count else 0.0,
        "mean_latency_ms": round(statistics.mean(item["latency_ms"] for item in results), 2) if count else 0.0,
        "queries": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="JSONL file with question, paper_ids, relevant_passage_ids")
    parser.add_argument("--k", type=int, default=8, help="Number of passages to retrieve (default: 8)")
    parser.add_argument("--output", type=Path, help="Optional path for the JSON results")
    args = parser.parse_args()
    report = evaluate(args.dataset, args.k)
    encoded = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        args.output.write_text(encoded + "\n", encoding="utf-8")
    print(encoded)


if __name__ == "__main__":
    main()
