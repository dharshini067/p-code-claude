import os

os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.documentation import router as documentation_router
from api.metadata import router as metadata_router
from api.query import router as query_router
from api.upload import router as upload_router

app = FastAPI(
    title="PeopleSoft RAG Platform"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:1575",
        "http://127.0.0.1:1575",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload_router)
app.include_router(query_router)
app.include_router(metadata_router)
app.include_router(documentation_router)

@app.get("/")
def root():
    return {
        "message": "PeopleSoft RAG Running"
    }