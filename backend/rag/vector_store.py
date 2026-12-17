from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings
from llama_index.core.schema import TextNode
from llama_index.vector_stores.chroma import ChromaVectorStore

INDEX_DIR = Path(__file__).resolve().parents[1] / "storage" / "indexes" / "chroma"
COLLECTION_NAME = "artifact_chunks"


def _get_collection(*, recreate: bool = False):
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(
        path=str(INDEX_DIR),
        settings=ChromaSettings(anonymized_telemetry=False),
    )

    if recreate:
        collection_names = {
            getattr(collection, "name", collection)
            for collection in client.list_collections()
        }
        if COLLECTION_NAME in collection_names:
            client.delete_collection(name=COLLECTION_NAME)

    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def get_vector_store(*, recreate: bool = False) -> ChromaVectorStore:
    return ChromaVectorStore(chroma_collection=_get_collection(recreate=recreate))


def get_indexed_artifact_names() -> set[str]:
    collection = _get_collection()
    payload = collection.get(include=["metadatas"]) or {}
    metadatas = payload.get("metadatas") or []
    names: set[str] = set()
    for item in metadatas:
        if isinstance(item, dict) and isinstance(item.get("file_name"), str):
            clean_name = Path(item["file_name"]).name.strip()
            if clean_name:
                names.add(clean_name)
    return names


def get_indexed_nodes() -> list[TextNode]:
    collection = _get_collection()
    payload = collection.get(include=["documents", "metadatas"]) or {}
    ids = payload.get("ids") or []
    documents = payload.get("documents") or []
    metadatas = payload.get("metadatas") or []

    nodes = []
    for node_id, text, metadata in zip(ids, documents, metadatas):
        if not isinstance(text, str) or not text.strip():
            continue
        nodes.append(
            TextNode(
                id_=node_id,
                text=text,
                metadata=metadata if isinstance(metadata, dict) else {},
            )
        )
    return nodes
