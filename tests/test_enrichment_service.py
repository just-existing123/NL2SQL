import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agents.schema_enrichment_agent import SchemaEnrichmentAgent


def test_enrichment_without_documentation():
    agent = SchemaEnrichmentAgent()
    validated_schema = {
        "source": "metadata-extractor",
        "connection": {"database_name": "sales_db"},
        "tables": [
            {
                "name": "orders",
                "description": "Customer orders",
                "columns": [
                    {"name": "id", "data_type": "BIGINT", "is_nullable": False, "is_primary_key": True, "is_foreign_key": False, "default_value": "", "ordinal_position": 1},
                    {"name": "customer_id", "data_type": "BIGINT", "is_nullable": False, "is_primary_key": False, "is_foreign_key": True, "default_value": "", "ordinal_position": 2},
                ],
                "primary_key": ["id"],
                "foreign_keys": ["customer_id"],
            }
        ],
        "relationships": [{"source_table": "orders", "source_column": "customer_id", "target_table": "customers", "target_column": "id", "relationship_type": "many_to_one"}],
    }

    enriched = agent.enrich(validated_schema)

    assert enriched is validated_schema
    assert enriched == validated_schema
    assert enriched["tables"][0]["columns"][0]["data_type"] == "BIGINT"
    assert enriched["tables"][0]["primary_key"] == ["id"]


def test_enrichment_with_documentation():
    agent = SchemaEnrichmentAgent()
    validated_schema = {
        "source": "metadata-extractor",
        "connection": {"database_name": "sales_db"},
        "tables": [],
        "relationships": [],
    }

    enriched = agent.enrich(validated_schema, documentation="This database stores retail orders and customers.")

    assert enriched is validated_schema
    assert enriched == validated_schema
