from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    question: str = Field(min_length=1)
    artifact_name: str | None = None


class DocumentationRequest(BaseModel):
    document_type: str = Field(min_length=1)
    artifact_name: str = Field(min_length=1)


class MetadataRequest(BaseModel):
    question: str = Field(min_length=1)
    artifact_name: str = Field(min_length=1)


class RetrievedChunk(BaseModel):
    chunk_id: str
    artifact: str
    text: str
    relevance_score: float | None = None
    used_for_answer: bool = False


class QueryResponse(BaseModel):
    question: str
    answer: str
    answer_source: str = "Claude LLM"
    evidence_match_percent: float | None = None
    grounding_percent: float | None = None
    grounding_supported_claims: int | None = None
    grounding_total_claims: int | None = None
    answer_quality_percent: float | None = None
    minimum_relevance_percent: float | None = None
    retrieval_top_k: int | None = None
    rerank_top_k: int | None = None
    evidence_confidence: str | None = None
    support_warning: str | None = None
    evidence: list[RetrievedChunk] = Field(default_factory=list)


class SQLMetadata(BaseModel):
    tables: list[str] = Field(default_factory=list)
    views: list[str] = Field(default_factory=list)
    indexes: list[str] = Field(default_factory=list)
    primary_keys: list[str] = Field(default_factory=list)
    foreign_keys: list[str] = Field(default_factory=list)
    business_rules: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)


class MetadataAnalysis(SQLMetadata):
    module_name: str
    purpose: str


class MetadataResponse(MetadataAnalysis):
    artifact_name: str
    artifact_type: str
