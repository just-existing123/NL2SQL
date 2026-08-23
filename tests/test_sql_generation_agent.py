import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agents.langchain_sql_generation_agent import SQLGenerationLLM


def test_sql_generation_uses_schema_context():
    agent = SQLGenerationLLM()
    enriched_schema = {
        "database_name": "sales_db",
        "tables": [
            {
                "name": "orders",
                "columns": [{"name": "id"}, {"name": "customer_id"}, {"name": "total_amount"}],
            }
        ],
        "relationships": [{"source_table": "orders", "target_table": "customers"}],
    }

    result = agent.generate("Show me all orders", enriched_schema)

    assert result.sql.strip().upper().startswith("SELECT")
    assert "orders" in result.sql.lower()
