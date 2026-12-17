import re
from typing import Iterable

from services.query_models import RetrievedChunk

_CHUNK_ID_RE = re.compile(r"\b[A-Za-z0-9_.:-]{4,}\b")


def format_chunk_citation(chunk: RetrievedChunk) -> str:
    score_pct = (
        f"{round(max(0.0, min(1.0, chunk.relevance_score)) * 100, 1)}%"
        if chunk.relevance_score is not None
        else "N/A"
    )
    chunk_label = chunk.chunk_id or "unidentified-chunk"
    return f"[{chunk.artifact} | {chunk_label} | match: {score_pct}]"


def build_cited_context(chunks: Iterable[RetrievedChunk]) -> str:
    blocks: list[str] = []
    for idx, chunk in enumerate(chunks, start=1):
        blocks.append(
            "\n".join(
                [
                    f"Source [{idx}]: {format_chunk_citation(chunk)}",
                    f"Artifact: {chunk.artifact}",
                    f"Chunk ID: {chunk.chunk_id}",
                    "Content:",
                    chunk.text,
                ]
            )
        )
    return "\n\n---\n\n".join(blocks)


def extract_cited_chunks(
    answer: str,
    chunks: Iterable[RetrievedChunk],
) -> list[RetrievedChunk]:
    chunk_list = list(chunks)
    if not answer or not chunk_list:
        return []

    answer_lower = answer.lower()
    matched: list[RetrievedChunk] = []
    seen_ids: set[str] = set()

    for chunk in chunk_list:
        key = chunk.chunk_id or f"{chunk.artifact}:{id(chunk)}"
        if key in seen_ids:
            continue

        id_hit = bool(chunk.chunk_id and chunk.chunk_id.lower() in answer_lower)
        artifact_hit = bool(chunk.artifact and chunk.artifact.lower() in answer_lower)
        if id_hit or artifact_hit:
            seen_ids.add(key)
            matched.append(chunk)

    return matched


def format_sources_appendix(chunks: Iterable[RetrievedChunk]) -> str:
    chunk_list = list(chunks)
    if not chunk_list:
        return ""

    lines = ["Sources used:"]
    for chunk in chunk_list:
        excerpt = " ".join(chunk.text.split())[:140]
        lines.append(f"- {format_chunk_citation(chunk)}: {excerpt}")
    return "\n".join(lines)