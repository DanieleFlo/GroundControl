"""Hybrid lexical and semantic RAG retrieval with local or Google Gemini embeddings."""

from groundcontrol.retrieval.provider import EmbeddingProvider, cosine_similarity, l2_normalize
from groundcontrol.retrieval.semantic import (
    GoogleEmbeddingProvider,
    RAGService,
    VectorStore,
    chunk_text,
)

__all__ = [
    "EmbeddingProvider",
    "GoogleEmbeddingProvider",
    "RAGService",
    "VectorStore",
    "chunk_text",
    "cosine_similarity",
    "l2_normalize",
]
