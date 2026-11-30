from __future__ import annotations

import math
import re
from collections import Counter


STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "between", "by", "can",
    "do", "does", "for", "from", "how", "i", "in", "into", "is", "it", "of", "on",
    "or", "our", "paper", "that", "the", "their", "this", "to", "using", "was", "we",
    "were", "what", "when", "where", "which", "with",
}
WORD_RE = re.compile(r"[\w-]+", re.UNICODE)


def tokenize(text: str) -> list[str]:
    return [word for word in WORD_RE.findall(text.lower()) if len(word) > 1 and word not in STOP_WORDS]


def split_page(text: str, max_words: int = 180, overlap: int = 30) -> list[str]:
    words = text.split()
    if not words:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = min(start + max_words, len(words))
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = end - overlap
    return chunks


def rank_passages(query: str, passages: list[dict], limit: int = 8) -> list[dict]:
    terms = tokenize(query)
    if not terms or not passages:
        return []
    document_frequency: Counter[str] = Counter()
    tokenized: list[list[str]] = []
    for passage in passages:
        tokens = tokenize(passage["text"])
        tokenized.append(tokens)
        document_frequency.update(set(tokens))

    scored: list[dict] = []
    total = len(passages)
    for passage, tokens in zip(passages, tokenized):
        counts = Counter(tokens)
        length_norm = 0.65 + 0.35 * (len(tokens) / max(1, sum(len(row) for row in tokenized) / total))
        score = 0.0
        for term in set(terms):
            frequency = counts[term]
            if frequency:
                inverse_frequency = math.log(1 + (total - document_frequency[term] + 0.5) / (document_frequency[term] + 0.5))
                score += inverse_frequency * (frequency * 2.2) / (frequency + 1.2 * length_norm)
        if score:
            scored.append({**passage, "score": round(score, 4)})
    scored.sort(key=lambda item: (-item["score"], item["page_number"], item["id"]))
    return scored[:limit]


def rank_dense(query_vector: list[float], passages: list[dict], vector_by_id: dict[str, list[float]], limit: int = 30) -> list[dict]:
    query_norm = math.sqrt(sum(value * value for value in query_vector))
    if not query_norm:
        return []
    scored = []
    for passage in passages:
        vector = vector_by_id.get(passage["id"])
        if not vector or len(vector) != len(query_vector):
            continue
        vector_norm = math.sqrt(sum(value * value for value in vector))
        if not vector_norm:
            continue
        similarity = sum(left * right for left, right in zip(query_vector, vector)) / (query_norm * vector_norm)
        scored.append({**passage, "similarity": round(similarity, 6), "score": round(similarity, 6)})
    scored.sort(key=lambda item: (-item["score"], item["page_number"], item["id"]))
    return scored[:limit]


def reciprocal_rank_fusion(*rankings: list[dict], limit: int = 8, constant: int = 60) -> list[dict]:
    merged: dict[str, dict] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            record = merged.setdefault(item["id"], {**item, "score": 0.0, "signals": {}})
            record["score"] += 1.0 / (constant + rank)
            record["signals"]["dense" if "similarity" in item else "lexical"] = item.get("score")
    result = list(merged.values())
    result.sort(key=lambda item: (-item["score"], item["page_number"], item["id"]))
    return result[:limit]


def extractive_claims(query: str, evidence: list[dict], limit: int = 4) -> list[dict]:
    terms = set(tokenize(query))
    candidates: list[tuple[int, dict]] = []
    for item in evidence:
        sentences = re.split(r"(?<=[.!?])\s+", item["text"])
        for sentence in sentences:
            sentence = sentence.strip()
            words = set(tokenize(sentence))
            overlap = len(terms & words)
            if overlap and len(sentence) >= 45:
                candidates.append((overlap, {"text": sentence, "evidence_ids": [item["id"]]}))
    candidates.sort(key=lambda pair: (-pair[0], len(pair[1]["text"])))
    claims: list[dict] = []
    seen: set[str] = set()
    for _, claim in candidates:
        normalized = claim["text"].lower()
        if normalized not in seen:
            claims.append(claim)
            seen.add(normalized)
        if len(claims) >= limit:
            break
    return claims
