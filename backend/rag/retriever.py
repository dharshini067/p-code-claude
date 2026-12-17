from collections import defaultdict
from pathlib import Path
from threading import RLock

from llama_index.core import VectorStoreIndex
from llama_index.core.schema import NodeWithScore
from llama_index.core.vector_stores import FilterOperator, MetadataFilter, MetadataFilters

from rag.vector_store import (
    get_indexed_artifact_names,
    get_indexed_nodes,
    get_vector_store,
)
from services.bm25_service import BM25Retriever

_bm25_cache: dict[str, BM25Retriever] = {}
_bm25_cache_lock = RLock()


def _build_artifact_filters(artifact_name: str) -> MetadataFilters:
    clean_name = Path(artifact_name).name
    return MetadataFilters(
        filters=[
            MetadataFilter(
                key="file_name",
                value=clean_name,
                operator=FilterOperator.EQ,
            )
        ]
    )


def _node_matches_artifact(node: object, artifact_name: str) -> bool:
    target = Path(artifact_name).name.casefold()
    metadata = getattr(node, "metadata", None)
    if not isinstance(metadata, dict):
        return False

    for key in ("file_name", "artifact_name"):
        val = metadata.get(key)
        if isinstance(val, str) and Path(val).name.casefold() == target:
            return True
    return False


def is_artifact_indexed(artifact_name: str) -> bool:
    target = Path(artifact_name).name.casefold()
    return any(name.casefold() == target for name in get_indexed_artifact_names())


def get_retriever(similarity_top_k: int = 20, *, recreate: bool = False):
    from services.embedding_service import get_embedding_model

    embedding_model = get_embedding_model()
    index = VectorStoreIndex.from_vector_store(
        get_vector_store(recreate=recreate),
        embed_model=embedding_model,
    )
    return index.as_retriever(
        similarity_top_k=similarity_top_k,
    )


def get_artifact_retriever(
    artifact_name: str,
    similarity_top_k: int = 10,
    *,
    recreate: bool = False,
):
    from services.embedding_service import get_embedding_model

    embedding_model = get_embedding_model()
    index = VectorStoreIndex.from_vector_store(
        get_vector_store(recreate=recreate),
        embed_model=embedding_model,
    )
    base_retriever = index.as_retriever(
        similarity_top_k=similarity_top_k,
        filters=_build_artifact_filters(artifact_name),
    )
    fallback_retriever = index.as_retriever(
        similarity_top_k=max(similarity_top_k * 2, 20),
    )

    class _ResilientArtifactRetriever:
        def retrieve(self, str_or_query_bundle):
            nodes = base_retriever.retrieve(str_or_query_bundle)
            if nodes:
                return nodes

            broad_nodes = fallback_retriever.retrieve(str_or_query_bundle)
            return [
                n for n in broad_nodes if _node_matches_artifact(n, artifact_name)
            ]

    return _ResilientArtifactRetriever()


def _bm25_retriever(artifact_name: str | None) -> BM25Retriever:
    cache_key = Path(artifact_name).name.casefold() if artifact_name else "*"
    with _bm25_cache_lock:
        retriever = _bm25_cache.get(cache_key)
        if retriever is None:
            nodes = get_indexed_nodes()
            if artifact_name:
                target = Path(artifact_name).name.casefold()
                nodes = [
                    node
                    for node in nodes
                    if _node_matches_artifact(node, target)
                ]
            retriever = BM25Retriever(nodes)
            _bm25_cache[cache_key] = retriever
        return retriever


def invalidate_bm25_cache() -> None:
    with _bm25_cache_lock:
        _bm25_cache.clear()


def retrieve_hybrid(
    query: str,
    *,
    artifact_name: str | None = None,
    top_k: int = 10,
) -> list[NodeWithScore]:
    if not query or not query.strip() or top_k <= 0:
        return []

    vector_retriever = (
        get_artifact_retriever(artifact_name, similarity_top_k=top_k)
        if artifact_name
        else get_retriever(similarity_top_k=top_k)
    )
    vector_results = vector_retriever.retrieve(query)
    lexical_results = _bm25_retriever(artifact_name).retrieve_with_scores(
        query,
        top_k=top_k,
    )

    fused_scores: dict[str, float] = defaultdict(float)
    nodes: dict[str, object] = {}
    relevance_scores: dict[str, float] = {}

    for results in (vector_results, lexical_results):
        for rank, result in enumerate(results, start=1):
            if isinstance(result, tuple):
                node, relevance_score = result
            else:
                node = result.node
                relevance_score = result.score
            node_id = getattr(node, "node_id", None) or str(id(node))
            fused_scores[node_id] += 1.0 / (60 + rank)
            nodes[node_id] = node
            if relevance_score is not None:
                relevance_scores[node_id] = max(
                    relevance_scores.get(node_id, 0.0),
                    float(relevance_score),
                )

    ranked_ids = sorted(
        fused_scores,
        key=lambda node_id: (-fused_scores[node_id], -relevance_scores.get(node_id, 0.0)),
    )
    return [
        NodeWithScore(
            node=nodes[node_id],
            score=relevance_scores.get(node_id),
        )
        for node_id in ranked_ids[:top_k]
    ]