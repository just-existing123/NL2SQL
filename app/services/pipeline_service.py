from __future__ import annotations

import logging
from typing import Any, Dict, Optional, TypedDict

from langgraph.constants import END
from langgraph.graph import StateGraph

from app.agents.langchain_sql_generation_agent import SQLGenerationLLM
from app.agents.schema_enrichment_agent import SchemaEnrichmentAgent
from app.services.llm_output_validator import LLMOutputValidator

logger = logging.getLogger(__name__)


class GraphState(TypedDict):
    question: str
    schema: Dict[str, Any]
    generated_sql: str
    error_trace: Optional[str]
    retry_count: int


class NL2SQLPipelineService:
    """LangGraph-based actor-evaluator pipeline with bounded retry loops."""

    def __init__(
        self,
        enrichment_agent: Optional[SchemaEnrichmentAgent] = None,
        sql_agent: Optional[SQLGenerationLLM] = None,
        validator: Optional[LLMOutputValidator] = None,
    ) -> None:
        self.enrichment_agent = enrichment_agent or SchemaEnrichmentAgent()
        self.sql_agent = sql_agent or SQLGenerationLLM()
        self.validator = validator or LLMOutputValidator()
        self.graph = self._build_graph()

    def _build_graph(self):
        builder = StateGraph(GraphState)
        builder.add_node("enrich_node", self.enrich_node)
        builder.add_node("generate_node", self.generate_node)
        builder.add_node("validate_node", self.validate_node)

        builder.set_entry_point("enrich_node")
        builder.add_edge("enrich_node", "generate_node")
        builder.add_edge("generate_node", "validate_node")
        builder.add_conditional_edges(
            "validate_node",
            self.route_after_validation,
            {
                "generate_node": "generate_node",
                END: END,
            },
        )
        return builder.compile()

    def enrich_node(self, state: GraphState) -> Dict[str, Any]:
        updated_schema = self.enrichment_agent.enrich(state["schema"])
        logger.info("Schema enrichment completed.")
        return {"schema": updated_schema}

    def generate_node(self, state: GraphState) -> Dict[str, Any]:
        generated = self.sql_agent.generate(
            state["question"],
            state["schema"],
            error_trace=state.get("error_trace"),
        )
        generated_sql = generated.sql if generated and generated.sql else ""
        logger.info("SQL generation node produced output.")
        return {"generated_sql": generated_sql}

    def validate_node(self, state: GraphState) -> Dict[str, Any]:
        generated_sql = state.get("generated_sql", "")
        current_retry = state.get("retry_count", 0)
        
        if not generated_sql.strip():
            logger.warning("No SQL generated in validation node.")
            return {"error_trace": "No SQL was generated.", "retry_count": min(current_retry + 1, 3)}

        sql_payload = type("GeneratedSQL", (), {"sql": generated_sql})()
        is_valid, error_message = self.validator.validate_sql_result(sql_payload, state["schema"])

        if is_valid:
            logger.info("SQL validation succeeded.")
            return {"error_trace": None, "retry_count": current_retry}

        logger.warning("SQL validation failed: %s", error_message)
        return {"error_trace": error_message, "retry_count": min(current_retry + 1, 3)}

    def route_after_validation(self, state: GraphState) -> str:
        if state.get("error_trace") is None:
            return END

        current_retry = state.get("retry_count", 0)
        if current_retry >= 3:
            logger.warning("Max SQL retries reached.")
            return END

        return "generate_node"

    def run_pipeline(
        self,
        question: str,
        validated_schema: Dict[str, Any],
        documentation: Optional[str] = None,
    ) -> Dict[str, Any]:
        initial_state: GraphState = {
            "question": question,
            "schema": self.enrichment_agent.enrich(validated_schema, documentation=documentation),
            "generated_sql": "",
            "error_trace": None,
            "retry_count": 0,
        }

        final_state = self.graph.invoke(initial_state)
        return {
            "success": final_state.get("error_trace") is None,
            "sql": final_state.get("generated_sql", ""),
            "error": final_state.get("error_trace"),
            "schema": final_state.get("schema", validated_schema),
            "retry_count": final_state.get("retry_count", 0),
        }

    def generate_sql(
        self,
        question: str,
        validated_schema: Dict[str, Any],
        documentation: Optional[str] = None,
    ) -> Dict[str, Any]:
        return self.run_pipeline(question, validated_schema, documentation=documentation)