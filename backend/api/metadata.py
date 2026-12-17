from fastapi import APIRouter

from services.metadata_service import generate_metadata
from services.query_models import MetadataRequest, MetadataResponse

router = APIRouter()


@router.post("/metadata", response_model=MetadataResponse)
def create_metadata(request: MetadataRequest) -> MetadataResponse:
    return generate_metadata(
        request.question,
        artifact_name=request.artifact_name,
    )
