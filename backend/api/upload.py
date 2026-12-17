import json
import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from rag.build_index import build_index
from services.parser_service import UnsupportedArtifactFormatError

logger = logging.getLogger(__name__)
router = APIRouter()

BACKEND_DIR = Path(__file__).resolve().parents[1]
ARTIFACT_DIR = BACKEND_DIR / "storage" / "artifacts"
METADATA_DIR = BACKEND_DIR / "storage" / "metadata"
REGISTRY_PATH = METADATA_DIR / "artifacts.json"

ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
METADATA_DIR.mkdir(parents=True, exist_ok=True)


def _rollback_upload(
    uploaded: list[Path],
    previous_registry_bytes: bytes | None,
) -> None:
    for destination in uploaded:
        destination.unlink(missing_ok=True)
    if previous_registry_bytes is None:
        REGISTRY_PATH.unlink(missing_ok=True)
    else:
        REGISTRY_PATH.write_bytes(previous_registry_bytes)


@router.get("/artifacts")
def list_artifacts():
    try:
        paths = sorted(
            (path for path in ARTIFACT_DIR.iterdir() if path.is_file()),
            key=lambda path: path.name.casefold(),
        )
    except OSError as error:
        raise HTTPException(
            status_code=500,
            detail="Unable to list stored artifacts.",
        ) from error

    return {
        "artifacts": [
            {
                "artifact_name": path.name,
                "artifact_type": path.suffix.lstrip(".").upper() or "UNKNOWN",
            }
            for path in paths
        ]
    }


@router.post("/upload")
async def upload_files(files: List[UploadFile] = File(...)):
    if not files:
        raise HTTPException(status_code=400, detail="At least one file is required.")

    filenames: list[str] = []
    for file in files:
        filename = Path(file.filename or "").name
        if not filename or filename in {".", ".."}:
            raise HTTPException(
                status_code=400,
                detail="Each file must have a valid filename.",
            )
        filenames.append(filename)

    try:
        if REGISTRY_PATH.exists():
            raw_registry = REGISTRY_PATH.read_text(encoding="utf-8")
            registry = json.loads(raw_registry) if raw_registry.strip() else []
        else:
            registry = []
    except (OSError, json.JSONDecodeError) as error:
        raise HTTPException(
            status_code=500,
            detail="Unable to read the artifact registry.",
        ) from error

    if not isinstance(registry, list) or any(
        not isinstance(item, dict) for item in registry
    ):
        raise HTTPException(
            status_code=500,
            detail="The artifact registry is invalid.",
        )

    stored_names = {
        path.name.casefold()
        for path in ARTIFACT_DIR.iterdir()
        if path.is_file()
    }
    clean_registry = [
        item
        for item in registry
        if isinstance(item.get("artifact_name"), str)
        and Path(item["artifact_name"]).name.casefold() in stored_names
    ]
    if clean_registry != registry:
        temporary_registry = REGISTRY_PATH.with_suffix(".json.tmp")
        temporary_registry.write_text(
            json.dumps(clean_registry, indent=2),
            encoding="utf-8",
        )
        temporary_registry.replace(REGISTRY_PATH)
        registry = clean_registry

    existing_names = stored_names

    requested_names = [filename.casefold() for filename in filenames]
    if len(set(requested_names)) != len(requested_names):
        raise HTTPException(
            status_code=409,
            detail="The upload contains duplicate artifact names.",
        )
    duplicates = sorted(set(requested_names).intersection(existing_names))
    if duplicates:
        raise HTTPException(
            status_code=409,
            detail=f"Artifact names already exist: {', '.join(duplicates)}",
        )

    uploaded: list[Path] = []
    new_entries: list[dict[str, object]] = []
    previous_registry_bytes = (
        REGISTRY_PATH.read_bytes() if REGISTRY_PATH.exists() else None
    )

    try:
        for file, filename in zip(files, filenames):
            destination = ARTIFACT_DIR / filename
            with destination.open("wb") as buffer:
                shutil.copyfileobj(file.file, buffer)

            uploaded.append(destination)
            new_entries.append(
                {
                    "artifact_name": filename,
                    "artifact_type": (
                        file.content_type
                        or destination.suffix.lstrip(".")
                        or "unknown"
                    ),
                    "upload_date": datetime.now(timezone.utc).isoformat(),
                    "size": destination.stat().st_size,
                }
            )

        temporary_registry = REGISTRY_PATH.with_suffix(".json.tmp")
        temporary_registry.write_text(
            json.dumps(registry + new_entries, indent=2),
            encoding="utf-8",
        )
        temporary_registry.replace(REGISTRY_PATH)

        chunks = await run_in_threadpool(build_index)
    except UnsupportedArtifactFormatError as error:
        logger.warning("Upload rejected because of unsupported artifact format: %s", error)
        _rollback_upload(uploaded, previous_registry_bytes)
        raise HTTPException(status_code=400, detail=str(error)) from error
    except HTTPException:
        raise
    except Exception as error:
        logger.exception("Upload or index build failed; rolling back new files.")
        _rollback_upload(uploaded, previous_registry_bytes)
        raise HTTPException(
            status_code=500,
            detail=f"Unable to store and index uploaded artifacts: {error}",
        ) from error

    return {
        "uploaded": filenames,
        "chunks": chunks,
    }