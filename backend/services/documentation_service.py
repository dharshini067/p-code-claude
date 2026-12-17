from pathlib import Path

from fastapi import HTTPException

from services.claude_service import generate_answer
from services.citation_service import build_cited_context
from services.query_models import RetrievedChunk
from services.retrieval_service import resolve_artifact_name, retrieve_chunks

DOCUMENT_GUIDANCE = {
    "BRD": (
        "Create a Business Requirements Document with business purpose, "
        "stakeholders, objectives, business requirements, assumptions, and "
        "open questions."
    ),
    "FRD": (
        "Create a Functional Requirements Document with actors, inputs, "
        "processing steps, business rules, outputs, exceptions, and "
        "traceability to the supplied evidence."
    ),
    "PTM": (
        "Create a traceability matrix mapping each requirement or behavior "
        "to its source artifact and retrieved chunk."
    ),
    "TECHNICAL SPECIFICATION": (
        "Create a Technical Specification describing components, data flow, "
        "tables, SQL behavior, program logic, dependencies, and risks."
    ),
}


def generate_documentation(
    document_type: str,
    *,
    artifact_name: str,
) -> str:
    selected_name = resolve_artifact_name(artifact_name)
    normalized_type = document_type.strip().upper()
    guidance = DOCUMENT_GUIDANCE.get(normalized_type)
    if guidance is None:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported document type: {document_type}",
        )

    chunks = retrieve_chunks(
        f"{guidance} {Path(selected_name).stem}",
        artifact_name=selected_name,
        top_k=10,
    )
    if not chunks:
        raise HTTPException(
            status_code=409,
            detail=(
                f"No indexed evidence is available for {selected_name}. "
                "Upload or re-index the artifact before generating documentation."
            ),
        )

    context = build_cited_context(chunks)
    return generate_answer(
        f"Generate a {normalized_type} for artifact {selected_name}. {guidance}",
        context,
    )
