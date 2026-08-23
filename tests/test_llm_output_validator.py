import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.models.llm_contracts import SqlGenerationLLMOutput
from app.services.llm_output_validator import LLMOutputValidator


SCHEMA = {
    "tables": [
        {
            "name": "orders",
            "columns": [{"name": "id"}, {"name": "total_amount"}],
        },
        {
            "name": "customers",
            "columns": [{"name": "id"}, {"name": "name"}],
        },
    ]
}


def output(sql: str) -> SqlGenerationLLMOutput:
    return SqlGenerationLLMOutput(sql=sql, confidence=0.8)


def test_validator_accepts_schema_bound_select():
    assert LLMOutputValidator().validate_sql(output("SELECT id, total_amount FROM orders;"), SCHEMA)


def test_validator_accepts_declared_join():
    sql = "SELECT orders.id, customers.name FROM orders JOIN customers ON orders.id = customers.id;"
    assert LLMOutputValidator().validate_sql(output(sql), SCHEMA)


def test_validator_rejects_unknown_table():
    assert not LLMOutputValidator().validate_sql(output("SELECT id FROM invoices;"), SCHEMA)


def test_validator_rejects_unknown_column():
    assert not LLMOutputValidator().validate_sql(output("SELECT secret FROM orders;"), SCHEMA)


def test_validator_rejects_destructive_sql():
    assert not LLMOutputValidator().validate_sql(output("DELETE FROM orders;"), SCHEMA)


def test_validator_rejects_multiple_statements():
    assert not LLMOutputValidator().validate_sql(output("SELECT id FROM orders; DROP TABLE orders;"), SCHEMA)