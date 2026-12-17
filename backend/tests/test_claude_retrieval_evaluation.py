import unittest
from types import SimpleNamespace
from unittest.mock import patch

from services.claude_service import evaluate_retrieval_contexts


class ClaudeRetrievalEvaluationTests(unittest.TestCase):
    def test_calculates_ranked_precision_and_claim_recall(self):
        response = SimpleNamespace(
            content=[
                SimpleNamespace(
                    type="tool_use",
                    name="report_retrieval_quality",
                    input={
                        "contexts": [
                            {"index": 0, "relevant": True, "reason": "Direct match."},
                            {"index": 1, "relevant": False, "reason": "Unrelated."},
                            {"index": 2, "relevant": True, "reason": "Supports another detail."},
                        ],
                        "claims": [
                            {
                                "claim": "PS_EMPLOYEE stores EMPLID.",
                                "supported": True,
                                "evidence": "Context 0.",
                            },
                            {
                                "claim": "EMPLID is unique.",
                                "supported": False,
                                "evidence": "Not stated.",
                            },
                        ],
                    },
                )
            ]
        )
        client = SimpleNamespace(
            messages=SimpleNamespace(create=lambda **_kwargs: response)
        )

        with patch("services.claude_service._get_client", return_value=client):
            result = evaluate_retrieval_contexts(
                "Which record stores EMPLID?",
                "PS_EMPLOYEE stores EMPLID and it is unique.",
                ["context 0", "context 1", "context 2"],
            )

        self.assertAlmostEqual(result.context_precision, 5 / 6)
        self.assertEqual(result.context_recall, 0.5)
        self.assertEqual(result.relevant_contexts, [True, False, True])
        self.assertEqual(result.supported_claims, [True, False])


if __name__ == "__main__":
    unittest.main()
