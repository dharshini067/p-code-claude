import logging
from pathlib import Path

from llama_index.core import (
    Settings,
    StorageContext,
    VectorStoreIndex,
)

from rag.vector_store import (
    get_indexed_artifact_names,
    get_vector_store,
)
from services.chunk_service import build_nodes_from_documents, get_chunker
from services.embedding_service import get_embedding_model
from services.parser_service import load_documents

logger = logging.getLogger(__name__)

ARTIFACT_DIR = Path(__file__).resolve().parents[1] / "storage" / "artifacts"


def _normalize_node_metadata(nodes, fallback_filename: str | None = None):
    valid_nodes = []
    for node in nodes:
        text = getattr(node, "text", None)
        if not text or not text.strip():
            continue

        metadata = dict(getattr(node, "metadata", None) or {})
        raw_name = (
            metadata.get("file_name")
            or metadata.get("artifact_name")
            or metadata.get("source_file")
            or metadata.get("file_path")
            or fallback_filename
        )
        if raw_name:
            clean_name = Path(str(raw_name)).name
            metadata.setdefault("file_name", clean_name)
            metadata.setdefault("artifact_name", clean_name)

        node.metadata = metadata
        valid_nodes.append(node)
    return valid_nodes


def build_index(*, recreate: bool = False) -> int:
    if not ARTIFACT_DIR.is_dir():
        logger.warning("Artifact directory does not exist: %s", ARTIFACT_DIR)
        return 0

    available_names = {
        path.name for path in ARTIFACT_DIR.iterdir() if path.is_file()
    }
    if not available_names:
        return 0

    if recreate:
        target_names = available_names
    else:
        indexed_names = set(get_indexed_artifact_names() or ())
        indexed_folded = {name.casefold() for name in indexed_names}
        target_names = {
            name for name in available_names if name.casefold() not in indexed_folded
        }
        if not target_names:
            return 0

    documents = load_documents(str(ARTIFACT_DIR), target_names)
    if not documents:
        raise RuntimeError("No readable artifacts were available to index.")

    embedding_model = get_embedding_model()
    Settings.embed_model = embedding_model

    if callable(build_nodes_from_documents):
        nodes = build_nodes_from_documents(documents)
    else:
        chunker = get_chunker()
        nodes = chunker.get_nodes_from_documents(documents)

    nodes = _normalize_node_metadata(nodes)
    if not nodes:
        raise RuntimeError("No non-empty chunks were created from the target artifacts.")

    vector_store = get_vector_store(recreate=recreate)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    VectorStoreIndex(
        nodes,
        storage_context=storage_context,
        embed_model=embedding_model,
    )
    from rag.retriever import invalidate_bm25_cache

    invalidate_bm25_cache()

    return len(nodes)