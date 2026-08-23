from __future__ import annotations

import json
import os
import logging
from typing import Any, Dict, Optional

from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from langchain_openai import ChatOpenAI
# Prefer Google GenAI client when GEMINI_API_KEY is provided
try:
    from langchain_google_genai import ChatGoogleGenerativeAI
except Exception:
    ChatGoogleGenerativeAI = None

from app.models.llm_contracts import SqlGenerationLLMOutput


class SQLGenerationLLM:
    """LLM wrapper responsible for structured SQL generation."""

    def __init__(self, llm: Optional[Any] = None) -> None:
        self.llm = llm or self._build_llm()
        self.chain = self._build_chain()

    def _build_llm(self) -> Any:
        # Prefer Google Gemini/API key via GEMINI_API_KEY and langchain-google-genai when available
        gemini_key = os.getenv("GEMINI_API_KEY")
        gemini_model = os.getenv("GEMINI_MODEL") or ""
        if gemini_key and ChatGoogleGenerativeAI is not None:
            model_name = gemini_model.strip()
            try:
                if not model_name or model_name.lower().startswith("your_") or "your" in model_name.lower():
                    model_name = "gemini-3.5-flash"
                return ChatGoogleGenerativeAI(api_key=gemini_key, model=model_name)
            except Exception as e:
                logging.exception(f"Failed to initialize Gemini LLM: {e}")
                pass

        api_key = os.getenv("SQL_OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY")
        model_name = os.getenv("SQL_OPENAI_MODEL") or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        if not api_key:
            return None
        return ChatOpenAI(model=model_name, api_key=api_key)

    def _build_chain(self) -> Any:
        parser = PydanticOutputParser(pydantic_object=SqlGenerationLLMOutput)
        prompt = PromptTemplate(
            input_variables=["schema_json", "question", "error_trace", "format_instructions"],
            template=(
                "You are a SQL generation assistant. Use only the supplied schema. "
                "Never invent tables, columns, or relationships. "
                "If the question asks for data that is clearly not present in the schema, return an empty string for the SQL. "
                "Otherwise, generate exactly one SELECT statement. "
                "Avoid destructive SQL. "
                "If a previous error is provided, fix your query based on this error: {error_trace} "
                "Return valid structured output.\n\n"
                "Schema JSON:\n{schema_json}\n\n"
                "Question:\n{question}\n\n"
                "{format_instructions}"
            ),
        )
        return prompt | self.llm | parser if self.llm is not None else None

    def generate(self, question: str, enriched_schema: Dict[str, Any], error_trace: Optional[str] = None) -> SqlGenerationLLMOutput:
        if self.llm is None:
            return self._fallback_output(enriched_schema)

        chain = self.chain
        if chain is None:
            return self._fallback_output(enriched_schema)

        parser = PydanticOutputParser(pydantic_object=SqlGenerationLLMOutput)
        try:
            return chain.invoke({
                "schema_json": self._serialize_schema(enriched_schema),
                "question": question,
                "error_trace": error_trace or "No previous error.",
                "format_instructions": parser.get_format_instructions(),
            })
        except Exception as exc:
            if "429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc):
                raise exc
            logging.exception("SQL generation LLM failed; returning deterministic fallback: %s", exc)
            return self._fallback_output(enriched_schema)

    def _serialize_schema(self, enriched_schema: Dict[str, Any]) -> str:
        return json.dumps(enriched_schema, indent=2)

    def _fallback_output(self, enriched_schema: Dict[str, Any]) -> SqlGenerationLLMOutput:
        return SqlGenerationLLMOutput(
            sql="",
            confidence=0.0,
            warnings=["LLM unavailable; returning empty string to trigger failure."],
            reasoning_summary="Fallback SQL generated because no LLM backend is available.",
        )
