from fastapi import APIRouter
from fastapi.responses import PlainTextResponse

from services.documentation_service import generate_documentation
from services.query_models import DocumentationRequest

router = APIRouter()


@router.post("/documentation", response_class=PlainTextResponse)
def create_documentation(request: DocumentationRequest) -> str:
    return generate_documentation(
        request.document_type,
        artifact_name=request.artifact_name,
    )