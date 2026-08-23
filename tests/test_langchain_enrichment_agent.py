import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agents.langchain_enrichment_agent import SchemaEnrichmentLLM


def test_langchain_enrichment_falls_back_without_api_key():
    agent = SchemaEnrichmentLLM(llm=None)
    validated_schema = {
        "source": "metadata-extractor",
        "connection": {"database_name": "sales_db"},
        "tables": [
            {
                "name": "orders",
                "description": "Customer orders",
                "columns": [{"name": "id", "data_type": "BIGINT", "is_nullable": False, "is_primary_key": True, "is_foreign_key": False, "default_value": "", "ordinal_position": 1}],
                "primary_key": ["id"],
                "foreign_keys": [],
            }
        ],
        "relationships": [],
    }

    result = agent.enrich(validated_schema)

    assert result.summary is not None
    assert result.confidence >= 0.0
    assert isinstance(result.warnings, list)
    assert any("No API key for enrichment" in warning for warning in result.warnings)
