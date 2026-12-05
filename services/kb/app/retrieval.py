from __future__ import annotations

import hashlib
import math
import re
from collections import Counter


STOP_WORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in", "is",
    "of", "on", "or", "the", "to", "with", "need", "needs", "tools", "tool",
    "problems", "problem", "struggle", "struggles", "about", "how", "their",
})


TOKEN_PATTERN = re.compile(r"[a-z0-9][a-z0-9+#.-]{1,}", re.IGNORECASE)
EMBEDDING_DIMENSIONS = 128


def tokenize(text: str) -> list[str]:
    return [match.group(0).lower() for match in TOKEN_PATTERN.finditer(text)]


def token_counts(text: str) -> dict[str, int]:
    return dict(Counter(tokenize(text)))


def lexical_token(token: str) -> str:
    """Normalize common inflections without changing stored chunk IDs."""
    if len(token) > 5 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 5 and token.endswith("ing"):
        stem = token[:-3]
        return stem[:-1] if len(stem) > 3 and stem[-1] == stem[-2] else stem
    if len(token) > 4 and token.endswith("es") and token[-3] in "sxzo":
        return token[:-2]
    if len(token) > 4 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def lexical_counts(text: str) -> Counter[str]:
    return Counter(lexical_token(token) for token in tokenize(text) if token not in STOP_WORDS)


def query_terms(query: str) -> list[str]:
    terms = [lexical_token(token) for token in tokenize(query) if token not in STOP_WORDS]
    return list(dict.fromkeys(terms))


def bm25_score(
    terms: list[str], counts: Counter[str], document_frequency: Counter[str],
    document_count: int, average_length: float,
) -> float:
    length = sum(counts.values())
    if not length or not terms:
        return 0.0
    score = 0.0
    for term in terms:
        frequency = counts.get(term, 0)
        if not frequency:
            continue
        idf = math.log(1 + (document_count - document_frequency[term] + 0.5) /
                       (document_frequency[term] + 0.5))
        score += idf * frequency * 2.2 / (
            frequency + 1.2 * (0.25 + 0.75 * length / max(average_length, 1))
        )
    return score


def hash_embedding(text: str, dimensions: int = EMBEDDING_DIMENSIONS) -> list[float]:
    vector = [0.0] * dimensions
    for token, count in Counter(tokenize(text)).items():
        digest = hashlib.blake2b(token.encode(), digest_size=8).digest()
        bucket = int.from_bytes(digest[:4], "big") % dimensions
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vector[bucket] += sign * (1.0 + math.log(count))
    magnitude = math.sqrt(sum(value * value for value in vector))
    return [value / magnitude for value in vector] if magnitude else vector


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right):
        raise ValueError("embedding dimensions differ")
    raw = sum(a * b for a, b in zip(left, right, strict=True))
    return max(0.0, min(1.0, (raw + 1.0) / 2.0))


def keyword_similarity(query: str, counts: dict[str, int], chunk_text: str) -> float:
    query_tokens = tokenize(query)
    if not query_tokens:
        return 0.0
    matched = sum(1 for token in set(query_tokens) if counts.get(token, 0) > 0)
    coverage = matched / len(set(query_tokens))
    phrase_bonus = 0.2 if query.lower() in chunk_text.lower() else 0.0
    frequency_bonus = min(
        0.15, sum(counts.get(token, 0) for token in query_tokens) * 0.02
    )
    return min(1.0, coverage * 0.65 + phrase_bonus + frequency_bonus)


def chunk_text(text: str, size: int = 80, overlap: int = 15) -> list[str]:
    words = text.split()
    if not words:
        return []
    if overlap >= size:
        raise ValueError("overlap must be smaller than chunk size")
    chunks: list[str] = []
    start = 0
    while start < len(words):
        chunks.append(" ".join(words[start : start + size]))
        if start + size >= len(words):
            break
        start += size - overlap
    return chunks


def content_hash(*parts: str) -> str:
    normalized = "\n".join(" ".join(part.lower().split()) for part in parts)
    return hashlib.sha256(normalized.encode()).hexdigest()
