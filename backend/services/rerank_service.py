import re
from collections import Counter

from services.query_models import RetrievedChunk


def _tokens(text: str) -> Counter[str]:
    return Counter(
        token.casefold()
        for token in re.findall(r"[A-Za-z0-9_$#-]{2,}", text)
    )


def rerank(
    question: str,
    chunks: list[RetrievedChunk],
    *,
    top_k: int = 3,
) -> list[RetrievedChunk]:
    if top_k <= 0 or not chunks:
        return []

    query_tokens = _tokens(question)

    def rank_key(chunk: RetrievedChunk) -> tuple[float, float]:
        chunk_tokens = _tokens(chunk.text)
        overlap = sum(
            min(count, chunk_tokens.get(token, 0))
            for token, count in query_tokens.items()
        )
        lexical_score = overlap / max(sum(query_tokens.values()), 1)
        retrieval_score = chunk.relevance_score or 0.0
        return lexical_score, retrieval_score

    return sorted(chunks, key=rank_key, reverse=True)[:top_k]
