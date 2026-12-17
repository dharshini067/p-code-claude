from pathlib import Path

from fastapi import HTTPException
from llama_index.core.schema import NodeWithScore

from rag.retriever import is_artifact_indexed, retrieve_hybrid
from services.query_models import RetrievedChunk

ARTIFACT_DIR = Path(__file__).resolve().parents[1] / "storage" / "artifacts"


def resolve_artifact_name(artifact_name: str) -> str:
    clean_name = Path(artifact_name).name
    if not clean_name or clean_name in {".", ".."}:
        raise HTTPException(status_code=400, detail="Invalid artifact name.")

    path = ARTIFACT_DIR / clean_name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Artifact not found.")
    return clean_name


def retrieve_chunks(
    question: str,
    *,
    artifact_name: str | None = None,
    top_k: int = 10,
) -> list[RetrievedChunk]:
    selected_name = (
        resolve_artifact_name(artifact_name) if artifact_name else None
    )
    if selected_name and not is_artifact_indexed(selected_name):
        return []

    results = retrieve_hybrid(
        question,
        artifact_name=selected_name,
        top_k=top_k,
    )
    chunks: list[RetrievedChunk] = []
    for result in results:
        if not isinstance(result, NodeWithScore):
            continue
        node = result.node
        metadata = node.metadata or {}
        artifact = (
            metadata.get("file_name")
            or metadata.get("artifact_name")
            or metadata.get("file_path")
            or "unknown artifact"
        )
        chunks.append(
            RetrievedChunk(
                chunk_id=node.node_id,
                artifact=Path(str(artifact)).name,
                text=node.get_content(),
                relevance_score=result.score,
            )
        )
    return chunks
