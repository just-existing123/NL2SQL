from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

import sqlglot
from sqlglot import exp

from app.models.llm_contracts import EnrichmentLLMOutput, SqlGenerationLLMOutput


class LLMOutputValidator:
    def validate_enrichment(self, output: EnrichmentLLMOutput, validated_schema: Dict[str, Any]) -> bool:
        if not output.summary.strip():
            return False
        if not isinstance(output.table_updates, list):
            return False
        if not isinstance(output.warnings, list):
            return False
        if output.confidence < 0 or output.confidence > 1:
            return False
        for table in validated_schema.get("tables", []):
            if not isinstance(table, dict):
                continue
            for column in table.get("columns", []):
                if isinstance(column, dict) and column.get("name") and output.summary and column["name"] not in output.summary:
                    continue
        return True

    def validate_sql(self, output: SqlGenerationLLMOutput, enriched_schema: Dict[str, Any]) -> bool:
        is_valid, _ = self.validate_sql_result(output, enriched_schema)
        return is_valid

    def validate_sql_result(self, output: SqlGenerationLLMOutput, enriched_schema: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        sql = output.sql or ""
        if not sql.strip():
            return False, "Invalid SQL syntax: generated SQL is empty."

        parse_error = self._parse_sql_error(sql)
        if parse_error is not None:
            return False, parse_error

        if not self._is_single_read_query(sql):
            return False, "Multiple SELECT statements detected or query is not a single read operation."

        if not self._references_only_existing_schema(sql, enriched_schema):
            details = self._detect_schema_reference_error(sql, enriched_schema)
            return False, details or "Query references tables or columns not present in the schema."

        return True, None

    def _parse_sql_error(self, sql: str) -> Optional[str]:
        try:
            sqlglot.parse(sql)
        except sqlglot.errors.ParseError as exc:
            return f"Invalid SQL syntax: {exc}"
        return None

    def _is_single_read_query(self, sql: str) -> bool:
        try:
            statements = sqlglot.parse(sql)
        except sqlglot.errors.ParseError:
            return False
        if len(statements) != 1:
            return False
        return isinstance(statements[0], exp.Select)

    def _references_only_existing_schema(self, sql: str, enriched_schema: Dict[str, Any]) -> bool:
        try:
            statement = sqlglot.parse_one(sql)
        except sqlglot.errors.ParseError:
            return False

        tables = {table.get("name", "").lower() for table in enriched_schema.get("tables", []) if isinstance(table, dict)}
        columns_by_table = {
            table.get("name", "").lower(): {column.get("name", "").lower() for column in table.get("columns", []) if isinstance(column, dict)}
            for table in enriched_schema.get("tables", [])
            if isinstance(table, dict)
        }

        referenced_tables = list(statement.find_all(exp.Table))
        referenced_names = {table.name.lower() for table in referenced_tables}
        if not referenced_names or not referenced_names.issubset(tables):
            missing_tables = sorted(referenced_names - tables)
            if missing_tables:
                return False
            return False

        aliases = {table.alias_or_name.lower(): table.name.lower() for table in referenced_tables}
        for column in statement.find_all(exp.Column):
            if column.name == "*":
                continue
            column_name = column.name.lower()
            table_name = column.table.lower() if column.table else None
            if table_name:
                source_table = aliases.get(table_name, table_name)
                if source_table not in columns_by_table or column_name not in columns_by_table[source_table]:
                    return False
            elif not any(column_name in columns_by_table[name] for name in referenced_names):
                return False
        return True

    def _detect_schema_reference_error(self, sql: str, enriched_schema: Dict[str, Any]) -> Optional[str]:
        try:
            statement = sqlglot.parse_one(sql)
        except sqlglot.errors.ParseError:
            return "Invalid SQL syntax."

        tables = {table.get("name", "").lower() for table in enriched_schema.get("tables", []) if isinstance(table, dict)}
        columns_by_table = {
            table.get("name", "").lower(): {column.get("name", "").lower() for column in table.get("columns", []) if isinstance(column, dict)}
            for table in enriched_schema.get("tables", [])
            if isinstance(table, dict)
        }

        referenced_tables = list(statement.find_all(exp.Table))
        referenced_names = {table.name.lower() for table in referenced_tables}
        missing_tables = sorted(referenced_names - tables)
        if missing_tables:
            return f"Table(s) not found in schema: {', '.join(missing_tables)}"

        aliases = {table.alias_or_name.lower(): table.name.lower() for table in referenced_tables}
        for column in statement.find_all(exp.Column):
            if column.name == "*":
                continue
            column_name = column.name.lower()
            table_name = column.table.lower() if column.table else None
            if table_name:
                source_table = aliases.get(table_name, table_name)
                if source_table not in columns_by_table or column_name not in columns_by_table[source_table]:
                    return f"Column '{column_name}' not found in table '{source_table}' in schema."
            else:
                if not any(column_name in columns_by_table[name] for name in referenced_names):
                    return f"Column '{column_name}' not found in referenced schema tables."

        return None
