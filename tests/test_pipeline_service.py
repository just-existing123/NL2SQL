import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.models.llm_contracts import SqlGenerationLLMOutput
from app.services.pipeline_service import NL2SQLPipelineService


VALIDATED_SCHEMA = {
    "schema_version": "1.0.0",
    "source": "metadata-extractor",
    "connection": {"database_name": "sales_db"},
    "tables": [{"name": "orders", "columns": [{"name": "id"}, {"name": "total_amount"}]}],
    "relationships": [],
}


def test_pipeline_preserves_schema_and_generates_fallback_sql(monkeypatch):
    monkeypatch.delenv("SQL_OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    result = NL2SQLPipelineService().generate_sql("Show all orders", VALIDATED_SCHEMA)

    assert result["schema"] is VALIDATED_SCHEMA
    assert result["success"] is True
    assert result["sql"] == "SELECT * FROM orders;"


def test_happy_path():
    mock_llm = MagicMock()
    mock_llm.generate.return_value = SqlGenerationLLMOutput(
        sql="SELECT id, total_amount FROM orders;",
        confidence=0.95,
        warnings=[],
        reasoning_summary="Valid query.",
    )

    service = NL2SQLPipelineService(sql_agent=mock_llm)
    state = service.run_pipeline("Show all orders", VALIDATED_SCHEMA)

    assert state["success"] is True
    assert state["sql"] == "SELECT id, total_amount FROM orders;"
    assert state["retry_count"] == 0
    assert state["error"] is None


def test_self_correction_loop():
    mock_llm = MagicMock()
    mock_llm.generate.side_effect = [
        SqlGenerationLLMOutput(
            sql="SELECT * FROM missing_table;",
            confidence=0.1,
            warnings=[],
            reasoning_summary="Bad attempt.",
        ),
        SqlGenerationLLMOutput(
            sql="SELECT id, total_amount FROM orders;",
            confidence=0.96,
            warnings=[],
            reasoning_summary="Fixed on retry.",
        ),
    ]

    service = NL2SQLPipelineService(sql_agent=mock_llm)
    state = service.run_pipeline("Show all orders", VALIDATED_SCHEMA)

    assert state["success"] is True
    assert state["sql"] == "SELECT id, total_amount FROM orders;"
    assert state["retry_count"] == 1
    assert state["error"] is None
    assert mock_llm.generate.call_count == 2


def test_max_retries_exhausted():
    mock_llm = MagicMock()
    mock_llm.generate.return_value = SqlGenerationLLMOutput(
        sql="SELECT * FROM missing_table;",
        confidence=0.1,
        warnings=[],
        reasoning_summary="Always invalid.",
    )

    service = NL2SQLPipelineService(sql_agent=mock_llm)
    state = service.run_pipeline("Show all orders", VALIDATED_SCHEMA)

    assert state["success"] is False
    assert state["sql"] == "SELECT * FROM missing_table;"
    assert state["retry_count"] == 3
    assert state["error"] is not None
    assert mock_llm.generate.call_count == 3
