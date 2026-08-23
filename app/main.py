from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import FastAPI
from pydantic import BaseModel, Field

from app.config import load_environment
from app.services.pipeline_service import NL2SQLPipelineService
from app.services.schema_compiler import compile_schema_from_ddl


load_environment()

app = FastAPI(title="NL2SQL Agent Service", version="1.0.0")
pipeline = NL2SQLPipelineService()


class GenerateSQLRequest(BaseModel):
    question: str = Field(min_length=1)
    ddl_schema: str = Field(min_length=1)
    documentation: Optional[str] = None


@app.post("/generate-sql")
def generate_sql(request: GenerateSQLRequest) -> Dict[str, Any]:
    validated_schema = compile_schema_from_ddl(request.ddl_schema)
    return pipeline.run_pipeline(
        question=request.question,
        validated_schema=validated_schema,
        documentation=request.documentation,
    )