import unittest
from unittest.mock import patch

from llama_index.core.schema import NodeWithScore, TextNode

from rag.retriever import retrieve_hybrid


class _StaticVectorRetriever:
    def __init__(self, results):
        self.results = results

    def retrieve(self, _query):
        return self.results


class _StaticBM25Retriever:
    def __init__(self, results):
        self.results = results

    def retrieve_with_scores(self, _query, top_k):
        return self.results[:top_k]


class HybridRetrieverTests(unittest.TestCase):
    def test_fuses_vector_and_bm25_results_without_duplicates(self):
        shared = TextNode(id_="shared", text="Shared result")
        vector_only = TextNode(id_="vector", text="Vector-only result")
        lexical_only = TextNode(id_="lexical", text="BM25-only result")
        vector_retriever = _StaticVectorRetriever(
            [
                NodeWithScore(node=shared, score=0.9),
                NodeWithScore(node=vector_only, score=0.8),
            ]
        )
        bm25_retriever = _StaticBM25Retriever(
            [(lexical_only, 1.0), (shared, 0.7)]
        )

        with (
            patch("rag.retriever.get_retriever", return_value=vector_retriever),
            patch("rag.retriever._bm25_retriever", return_value=bm25_retriever),
        ):
            results = retrieve_hybrid("shared query", top_k=3)

        result_ids = [result.node.node_id for result in results]
        self.assertEqual(result_ids[0], "shared")
        self.assertEqual(set(result_ids), {"shared", "vector", "lexical"})
        self.assertEqual(len(result_ids), len(set(result_ids)))

    def test_returns_no_results_for_blank_query(self):
        with patch("rag.retriever.get_retriever") as get_retriever:
            results = retrieve_hybrid("  ")

        self.assertEqual(results, [])
        get_retriever.assert_not_called()


if __name__ == "__main__":
    unittest.main()
