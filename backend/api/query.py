import inspect
import re
from pathlib import Path

from anthropic import BadRequestError
from fastapi import APIRouter, HTTPException

from services.claude_service import (
    ANSWER_SOURCE,
    evaluate_answer_grounding,
    generate_answer,
)
from services.query_models import QueryRequest, QueryResponse, RetrievedChunk
from services.rerank_service import rerank
from services.retrieval_service import (
    ARTIFACT_DIR,
    resolve_artifact_name,
    retrieve_chunks,
)
from services.sql_metadata_parser import extract_sql_metadata

router = APIRouter()
MIN_QUERY_RELEVANCE_SCORE = 0.85
MIN_RERANKED_SCORE = 0.85
RETRIEVAL_TOP_K = 10
RERANK_TOP_K = 3
MIN_RELEVANCE_PERCENT = round(MIN_QUERY_RELEVANCE_SCORE * 100, 1)
NO_QUALIFYING_EVIDENCE_ANSWER = (
    f"No answer was generated because none of the retrieved chunks met the "
    f"{MIN_RELEVANCE_PERCENT:.0f}% similarity threshold. Weak matches were excluded from Claude's context."
)
SQL_CONDITION_QUESTION = re.compile(
    r"\b(?:check\s+constraints?|sql\s+conditions?)\b",
    re.IGNORECASE,
)


def _is_insufficient_claude_credits_error(error: BadRequestError) -> bool:
    message = (error.api_message or str(error)).casefold()
    return "credit balance is too low" in message


def _call_retrieve_chunks(question: str, artifact_name: str | None) -> list[RetrievedChunk]:
    sig = inspect.signature(retrieve_chunks)
    if artifact_name and "artifact_name" in sig.parameters:
        return retrieve_chunks(question, artifact_name=artifact_name)
    return retrieve_chunks(question)


def _answer_sql_condition_question(
    question: str,
    artifact_name: str,
) -> QueryResponse | None:
    source = (ARTIFACT_DIR / Path(artifact_name).name).read_text(
        encoding="utf-8",
        errors="ignore",
    )
    metadata = extract_sql_metadata(source, artifact_name)
    check_conditions = [
        rule for rule in metadata.business_rules if "CHECK (" in rule.upper()
    ]
    if not check_conditions:
        return None

    answer = "CHECK conditions found:\n" + "\n".join(
        f"- {condition}" for condition in check_conditions
    )
    warning = (
        "Conditions were extracted from SQL CHECK constraints using static "
        "analysis; no vector evidence or Claude answer was used."
    )

    return QueryResponse(
        question=question,
        answer=answer,
        answer_source="SQL parser",
        evidence_match_percent=None,
        minimum_relevance_percent=MIN_RELEVANCE_PERCENT,
        retrieval_top_k=RETRIEVAL_TOP_K,
        rerank_top_k=RERANK_TOP_K,
        evidence_confidence=None,
        support_warning=warning,
        evidence=[],
    )


def _average_relevance_percent(chunks: list[RetrievedChunk]) -> float | None:
    scores = [
        min(1.0, max(0.0, chunk.relevance_score))
        for chunk in chunks
        if chunk.relevance_score is not None
    ]
    if not scores:
        return None

    sorted_scores = sorted(scores, reverse=True)
    weights = [1.0 / (idx + 1) for idx in range(len(sorted_scores))]
    weighted_score = sum(s * w for s, w in zip(sorted_scores, weights)) / sum(weights)
    return round(min(1.0, weighted_score) * 100, 1)


def _support_warning(relevance_percent: float | None) -> str | None:
    if relevance_percent is None:
        return (
            "Retrieval similarity is unavailable. Verify generated claims "
            "against the source artifacts."
        )

    if relevance_percent < 75:
        return (
            f"Moderate semantic similarity ({relevance_percent:.0f}%). "
            "Answer quality should be validated using grounding and cited evidence."
        )

    return None


def _evidence_confidence(
    relevance_percent: float | None,
) -> str | None:
    if relevance_percent is None:
        return None

    if relevance_percent >= 85:
        return "High"

    if relevance_percent >= 68:
        return "Medium"

    return "Low"


@router.post("/query")
def query_documents(request: QueryRequest) -> QueryResponse:
    selected_artifact = (
        resolve_artifact_name(request.artifact_name)
        if request.artifact_name
        else None
    )
    if (
        selected_artifact
        and Path(selected_artifact).suffix.casefold() == ".sql"
        and SQL_CONDITION_QUESTION.search(request.question)
    ):
        static_response = _answer_sql_condition_question(
            request.question,
            selected_artifact,
        )
        if static_response is not None:
            return static_response

    retrieval_question = request.question
    if selected_artifact:
        retrieval_question = f"{request.question} {Path(selected_artifact).name}"

    retrieved_chunks = _call_retrieve_chunks(retrieval_question, selected_artifact)
    if selected_artifact:
        target_name = Path(selected_artifact).name.casefold()
        retrieved_chunks = [
            chunk
            for chunk in retrieved_chunks
            if Path(chunk.artifact).name.casefold() == target_name
        ]

    if not retrieved_chunks:
        return QueryResponse(
            question=request.question,
            answer="No relevant evidence was retrieved. Try rephrasing the question or uploading more artifacts.",
            answer_source="No evidence",
            evidence_match_percent=None,
            minimum_relevance_percent=MIN_RELEVANCE_PERCENT,
            retrieval_top_k=RETRIEVAL_TOP_K,
            rerank_top_k=RERANK_TOP_K,
            evidence_confidence=None,
            support_warning="No source chunks were retrieved, so no grounded answer could be generated.",
            evidence=[],
        )

    eligible_chunks = [
        chunk
        for chunk in retrieved_chunks
        if chunk.relevance_score is not None
        and chunk.relevance_score >= MIN_QUERY_RELEVANCE_SCORE
    ]
    if not eligible_chunks:
        relevance_percent = _average_relevance_percent(retrieved_chunks)
        evidence = [
            chunk.model_copy(update={"used_for_answer": False})
            for chunk in retrieved_chunks
        ]
        return QueryResponse(
            question=request.question,
            answer=NO_QUALIFYING_EVIDENCE_ANSWER,
            answer_source="No evidence",
            evidence_match_percent=relevance_percent,
            minimum_relevance_percent=MIN_RELEVANCE_PERCENT,
            retrieval_top_k=RETRIEVAL_TOP_K,
            rerank_top_k=RERANK_TOP_K,
            evidence_confidence=_evidence_confidence(relevance_percent),
            support_warning=(
                f"No chunks met the {MIN_RELEVANCE_PERCENT:.0f}% minimum similarity threshold. "
                "Weak matches were excluded before reranking."
            ),
            evidence=evidence,
        )

    reranked_chunks = rerank(
        request.question,
        eligible_chunks,
        top_k=RERANK_TOP_K,
    )
    strong_chunks = [
        chunk
        for chunk in reranked_chunks
        if chunk.relevance_score is not None
        and chunk.relevance_score >= MIN_RERANKED_SCORE
    ]
    answer_chunks = strong_chunks if strong_chunks else reranked_chunks[:2]

    answer_chunk_ids = {chunk.chunk_id for chunk in answer_chunks}
    evidence = [
        chunk.model_copy(
            update={"used_for_answer": chunk.chunk_id in answer_chunk_ids}
        )
        for chunk in retrieved_chunks
    ]

    if not answer_chunks:
        relevance_percent = _average_relevance_percent(eligible_chunks)
        return QueryResponse(
            question=request.question,
            answer="Could not identify sufficiently relevant evidence to answer this question.",
            evidence_match_percent=relevance_percent,
            minimum_relevance_percent=MIN_RELEVANCE_PERCENT,
            retrieval_top_k=RETRIEVAL_TOP_K,
            rerank_top_k=RERANK_TOP_K,
            evidence_confidence=_evidence_confidence(relevance_percent),
            support_warning=(
                "No retrieved chunks passed CrossEncoder evidence selection. "
                "Try rephrasing the question or adding relevant artifacts."
            ),
            evidence=evidence,
        )

    context = "\n\n".join(
        (
            f"Source artifact: {chunk.artifact}\n"
            f"Retrieved chunk: {chunk.chunk_id}\n"
            f"{chunk.text}"
        )
        for chunk in answer_chunks
    )
    try:
        answer = generate_answer(request.question, context)
        evidence_match_percent = _average_relevance_percent(answer_chunks)
        grounding = evaluate_answer_grounding(
            request.question,
            context,
            answer,
        )
    except BadRequestError as error:
        if not _is_insufficient_claude_credits_error(error):
            raise
        raise HTTPException(
            status_code=402,
            detail=(
                "Claude API has insufficient credits. Add credits to your "
                "Anthropic account to generate answers."
            ),
        ) from error

    grounding_total_claims = len(grounding.claims)
    grounding_supported_claims = sum(
        claim.supported for claim in grounding.claims
    )
    grounding_percent = (
        round(grounding_supported_claims / grounding_total_claims * 100, 1)
        if grounding_total_claims
        else None
    )
    answer_quality_percent = (
        round(
            0.4 * evidence_match_percent + 0.6 * grounding_percent,
            1,
        )
        if evidence_match_percent is not None and grounding_percent is not None
        else None
    )

    return QueryResponse(
        question=request.question,
        answer=answer,
        answer_source=ANSWER_SOURCE,
        evidence_match_percent=evidence_match_percent,
        grounding_percent=grounding_percent,
        grounding_supported_claims=grounding_supported_claims,
        grounding_total_claims=grounding_total_claims,
        answer_quality_percent=answer_quality_percent,
        minimum_relevance_percent=MIN_RELEVANCE_PERCENT,
        retrieval_top_k=RETRIEVAL_TOP_K,
        rerank_top_k=RERANK_TOP_K,
        evidence_confidence=_evidence_confidence(evidence_match_percent),
        support_warning=_support_warning(evidence_match_percent),
        evidence=evidence,
    )