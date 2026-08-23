from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, Field


class EnrichmentLLMOutput(BaseModel):
    summary: str = Field(..., description="Short summary of the enrichment")
    table_updates: List[dict] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0)


class SqlGenerationLLMOutput(BaseModel):
    sql: str = Field(..., description="Generated SQL query")
    confidence: float = Field(default=0.0)
    warnings: List[str] = Field(default_factory=list)
    reasoning_summary: Optional[str] = Field(default=None)
