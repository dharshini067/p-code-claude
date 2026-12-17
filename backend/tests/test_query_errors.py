import unittest
from unittest.mock import patch

from anthropic import BadRequestError
from fastapi import HTTPException

from api.query import query_documents
from services.query_models import QueryRequest, RetrievedChunk


class _AnthropicBadRequestError(BadRequestError):
    def __init__(self, message: str):
        Exception.__init__(self, message)
        self.api_message = message


class QueryErrorTests(unittest.TestCase):
    def _query_with_answer_error(self, error: BadRequestError):
        chunk = RetrievedChunk(
            chunk_id="chunk-1",
            artifact="fixture.cbl",
            text="Relevant PeopleCode evidence.",
            relevance_score=0.95,
        )
        patches = (
            patch("api.query.resolve_artifact_name", return_value="fixture.cbl"),
            patch("api.query._call_retrieve_chunks", return_value=[chunk]),
            patch("api.query.rerank", return_value=[chunk]),
            patch("api.query.generate_answer", side_effect=error),
        )
        with patches[0], patches[1], patches[2], patches[3]:
            return query_documents(
                QueryRequest(
                    question="Explain the process.",
                    artifact_name="fixture.cbl",
                )
            )

    def test_insufficient_claude_credits_are_returned_as_payment_required(self):
        error = _AnthropicBadRequestError(
            "Your credit balance is too low to access the Anthropic API."
        )

        with self.assertRaises(HTTPException) as raised:
            self._query_with_answer_error(error)

        self.assertEqual(raised.exception.status_code, 402)
        self.assertIn("insufficient credits", raised.exception.detail)

    def test_other_anthropic_bad_requests_are_not_rewritten(self):
        error = _AnthropicBadRequestError("The requested model is unavailable.")

        with self.assertRaises(_AnthropicBadRequestError):
            self._query_with_answer_error(error)


if __name__ == "__main__":
    unittest.main()
