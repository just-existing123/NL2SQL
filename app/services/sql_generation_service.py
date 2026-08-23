from __future__ import annotations

from typing import Any, Dict, Optional

from app.agents.langchain_sql_generation_agent import SQLGenerationLLM
from app.models.llm_contracts import SqlGenerationLLMOutput
from app.services.llm_output_validator import LLMOutputValidator


class SQLGenerationService:
    """Business-layer wrapper for SQL generation."""

    def __init__(self, llm: Optional[SQLGenerationLLM] = None, validator: Optional[LLMOutputValidator] = None) -> None:
        self.llm = llm or SQLGenerationLLM()
        self.validator = validator or LLMOutputValidator()

    def generate_sql(self, question: str, enriched_schema: Dict[str, Any]) -> Dict[str, Any]:
        result = self.llm.generate(question, enriched_schema)
        if not self.validator.validate_sql(result, enriched_schema):
            return {
                "success": False,
                "sql": None,
                "error": "Structured SQL output failed validation.",
                "warnings": result.warnings,
            }
        return {
            "success": True,
            "sql": result.sql,
            "confidence": result.confidence,
            "warnings": result.warnings,
            "reasoning_summary": result.reasoning_summary,
        }
