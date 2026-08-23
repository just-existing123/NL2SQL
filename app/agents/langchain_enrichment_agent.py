from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, Optional

from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from langchain_openai import ChatOpenAI
# Prefer Google GenAI client when GEMINI_API_KEY is provided
try:
    from langchain_google_genai import ChatGoogleGenerativeAI
except Exception:
    ChatGoogleGenerativeAI = None

from app.models.llm_contracts import EnrichmentLLMOutput


logger = logging.getLogger(__name__)


class SchemaEnrichmentLLM:
    """LLM wrapper responsible for structured schema enrichment output."""

    def __init__(self, llm: Optional[Any] = None) -> None:
        self.llm = llm or self._build_llm()
        self.chain = self._build_chain()

    def _build_llm(self) -> Any:
        # Prefer Google Gemini/API key via GEMINI_API_KEY and langchain-google-genai when available
        gemini_key = os.getenv("GEMINI_API_KEY")
        gemini_model = os.getenv("GEMINI_MODEL") or ""
        if gemini_key and ChatGoogleGenerativeAI is not None:
            # Avoid passing obvious placeholder values that will cause a 404.
            model_name = gemini_model.strip()
            try:
                if not model_name or model_name.lower().startswith("your_") or "your" in model_name.lower():
                    model_name = "gemini-3.5-flash"
                return ChatGoogleGenerativeAI(api_key=gemini_key, model=model_name)
            except Exception as e:
                logger.exception(f"Failed to initialize Gemini LLM: {e}")
                pass

        api_key = os.getenv("ENRICHMENT_OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY")
        model_name = os.getenv("ENRICHMENT_OPENAI_MODEL") or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        if not api_key:
            return None
        return ChatOpenAI(model=model_name, api_key=api_key)

    def _build_chain(self) -> Any:
        parser = PydanticOutputParser(pydantic_object=EnrichmentLLMOutput)
        prompt = PromptTemplate(
            input_variables=["schema_json", "documentation", "format_instructions"],
            template=(
                "You are a schema enrichment assistant. Preserve all existing schema fields. "
                "Do not rename tables or columns. Do not invent foreign keys or relationships. "
                "Enrich only when the documentation supports the enrichment. "
                "Leave unknown descriptions empty rather than guessing. "
                "Return valid structured output.\n\n"
                "Schema JSON:\n{schema_json}\n\n"
                "Documentation:\n{documentation}\n\n"
                "{format_instructions}"
            ),
        )
        return prompt | self.llm | parser if self.llm is not None else None

    def enrich(self, validated_schema: Dict[str, Any], documentation: Optional[str] = None) -> EnrichmentLLMOutput:
        schema_json = self._serialize_schema(validated_schema)
        documentation_text = documentation or "No documentation provided."

        if self.llm is None:
            return self._fallback_output(validated_schema, documentation_text)

        chain = self.chain
        if chain is None:
            return self._fallback_output(validated_schema, documentation_text)

        parser = PydanticOutputParser(pydantic_object=EnrichmentLLMOutput)
        try:
            return chain.invoke({
                "schema_json": schema_json,
                "documentation": documentation_text,
                "format_instructions": parser.get_format_instructions(),
            })
        except Exception as exc:
            logger.exception("Enrichment LLM call failed; falling back to deterministic enrichment: %s", exc)
            return self._fallback_output(validated_schema, documentation_text)

    def _serialize_schema(self, validated_schema: Dict[str, Any]) -> str:
        return json.dumps(validated_schema, indent=2)

    def _fallback_output(self, validated_schema: Dict[str, Any], documentation_text: str) -> EnrichmentLLMOutput:
        warnings: list[str] = ["No API key for enrichment"]
        if documentation_text == "No documentation provided.":
            warnings.append("No DB Doc provided for enrichment")

        return EnrichmentLLMOutput(
            summary="Enrichment skipped; validated schema passed through unchanged.",
            table_updates=[],
            warnings=warnings,
            confidence=0.0,
        )
