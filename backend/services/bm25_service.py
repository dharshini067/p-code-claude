import math
import re
from collections import Counter
from typing import Iterable, Sequence


def _tokenize(text: str) -> list[str]:
    if not text:
        return []
    return [tok.lower() for tok in re.findall(r"[A-Za-z0-9_-]{2,}", text)]


def _node_text(node: object) -> str:
    text = getattr(node, "text", None)
    if isinstance(text, str) and text:
        return text
    if hasattr(node, "get_content"):
        content = node.get_content()
        if isinstance(content, str):
            return content
    return ""


class BM25Retriever:
    """BM25 lexical retriever returning normalized [0.0, 1.0] scores."""

    def __init__(
        self,
        nodes: Iterable[object],
        *,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self.k1 = k1
        self.b = b
        self.nodes: list[object] = [n for n in nodes if _node_text(n).strip()]

        self._doc_tokens: list[list[str]] = [_tokenize(_node_text(n)) for n in self.nodes]
        self._doc_tfs: list[Counter[str]] = [Counter(toks) for toks in self._doc_tokens]
        self._doc_lens: list[int] = [len(toks) for toks in self._doc_tokens]

        num_docs = len(self.nodes)
        self._avgdl: float = (
            sum(self._doc_lens) / num_docs if num_docs > 0 else 1.0
        )

        df: Counter[str] = Counter()
        for toks in self._doc_tokens:
            df.update(set(toks))

        self._idf: dict[str, float] = {}
        for term, freq in df.items():
            idf_val = math.log((num_docs - freq + 0.5) / (freq + 0.5) + 1.0)
            self._idf[term] = max(0.0, idf_val)

    def _raw_score(self, query_tokens: Sequence[str], doc_idx: int) -> float:
        tf_map = self._doc_tfs[doc_idx]
        doc_len = self._doc_lens[doc_idx]
        if doc_len == 0 or not tf_map:
            return 0.0

        norm_factor = self.k1 * (1.0 - self.b + self.b * (doc_len / max(self._avgdl, 1e-6)))
        score = 0.0
        for term in query_tokens:
            tf = tf_map.get(term, 0)
            if tf <= 0:
                continue
            idf = self._idf.get(term, 0.0)
            score += idf * ((tf * (self.k1 + 1.0)) / (tf + norm_factor))
        return score

    def retrieve_with_scores(
        self,
        query: str,
        top_k: int = 25,
    ) -> list[tuple[object, float]]:
        if not self.nodes or not query or not query.strip():
            return []

        query_tokens = _tokenize(query)
        if not query_tokens:
            return []

        scored: list[tuple[object, float]] = []
        for idx, node in enumerate(self.nodes):
            raw = self._raw_score(query_tokens, idx)
            if raw > 0.0:
                scored.append((node, raw))

        if not scored:
            return []

        scored.sort(key=lambda pair: pair[1], reverse=True)
        top_scored = scored[:top_k]
        max_raw = top_scored[0][1]

        return [
            (node, round(min(1.0, raw / max_raw), 4))
            for node, raw in top_scored
        ]