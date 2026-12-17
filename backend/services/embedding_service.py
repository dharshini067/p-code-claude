import os
from functools import lru_cache

from llama_index.core.base.embeddings.base import BaseEmbedding


@lru_cache(maxsize=1)
def get_embedding_model() -> BaseEmbedding:
    from llama_index.embeddings.huggingface import HuggingFaceEmbedding

    model_name = os.getenv(
        "EMBEDDING_MODEL",
        "BAAI/bge-small-en-v1.5",
    )
    return HuggingFaceEmbedding(model_name=model_name)
