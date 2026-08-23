from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, Field


class ColumnEnrichment(BaseModel):
    name: str = Field(..., description="Column name")
    business_definition: Optional[str] = Field(default=None)
    examples: Optional[List[str]] = Field(default=None)
    notes: Optional[str] = Field(default=None)


class TableEnrichment(BaseModel):
    name: str = Field(..., description="Table name")
    business_description: Optional[str] = Field(default=None)
    business_rules: Optional[List[str]] = Field(default=None)
    columns: List[ColumnEnrichment] = Field(default_factory=list)


class EnrichedSchema(BaseModel):
    schema_version: str = Field(default="1.0.0")
    source_schema: str = Field(..., description="Source schema identifier")
    generated_at: str
    database_name: str
    documentation_provided: bool = Field(default=False)
    documentation_summary: Optional[str] = Field(default=None)
    tables: List[TableEnrichment] = Field(default_factory=list)
    relationships: List[dict] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
