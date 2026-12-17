import re
from pathlib import Path

from fastapi import HTTPException

from services.cobol_metadata_parser import extract_cobol_metadata
from services.query_models import MetadataResponse, SQLMetadata
from services.retrieval_service import ARTIFACT_DIR, resolve_artifact_name
from services.sql_metadata_parser import extract_sql_metadata


def _basic_metadata(source: str, artifact_name: str) -> SQLMetadata:
    tables = list(
        dict.fromkeys(
            name.upper()
            for name in re.findall(
                r"\b(?:FROM|JOIN|INTO|UPDATE)\s+([A-Za-z_][\w.$#]*)",
                source,
                re.IGNORECASE,
            )
        )
    )
    return SQLMetadata(tables=tables)


def generate_metadata(
    question: str,
    *,
    artifact_name: str,
) -> MetadataResponse:
    del question  # Metadata extraction is deterministic and does not need an LLM.
    selected_name = resolve_artifact_name(artifact_name)
    path = ARTIFACT_DIR / selected_name
    try:
        source = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError as error:
        raise HTTPException(
            status_code=500,
            detail=f"Unable to read artifact {selected_name}.",
        ) from error

    suffix = path.suffix.casefold()
    if suffix == ".sql":
        extracted = extract_sql_metadata(source, selected_name)
        module_name = path.stem
        purpose = f"SQL artifact containing {len(extracted.tables)} table reference(s)."
    elif suffix in {".cbl", ".cob", ".cpy"}:
        extracted = extract_cobol_metadata(source, selected_name)
        module_name = extracted.module_name
        purpose = extracted.purpose
    else:
        extracted = _basic_metadata(source, selected_name)
        module_name = path.stem
        purpose = f"Static metadata extracted from {suffix.lstrip('.').upper() or 'unknown'} artifact."

    return MetadataResponse(
        artifact_name=selected_name,
        artifact_type=suffix.lstrip(".").upper() or "UNKNOWN",
        module_name=module_name,
        purpose=purpose,
        **extracted.model_dump(exclude={"module_name", "purpose"}),
    )
