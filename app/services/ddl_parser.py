from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List

from sqlglot import exp
from sqlglot import parse


def _column_name(node: Any) -> str:
    if hasattr(node, "name"):
        return str(node.name)
    if hasattr(node, "this") and hasattr(node.this, "name"):
        return str(node.this.name)
    return str(node)


def _expression_names(expressions: Iterable[Any]) -> List[str]:
    names: List[str] = []
    for expression in expressions:
        if isinstance(expression, exp.Identifier):
            names.append(expression.name)
        elif isinstance(expression, exp.Column):
            names.append(expression.name)
        elif hasattr(expression, "name"):
            names.append(str(expression.name))
        elif isinstance(expression, str):
            names.append(expression)
    return names


def _extract_default_value(constraint: Any) -> str:
    expression = getattr(constraint, "expression", None)
    if expression is None:
        return ""
    return expression.sql() if hasattr(expression, "sql") else str(expression)


def _parse_column_definition(column_def: exp.ColumnDef) -> Dict[str, Any]:
    column_name = _column_name(column_def.this)
    data_type = column_def.kind.sql() if getattr(column_def, "kind", None) is not None else ""

    is_nullable = True
    is_primary_key = False
    is_foreign_key = False
    default_value = ""

    for constraint in getattr(column_def, "constraints", []) or []:
        constraint_kind = getattr(constraint, "kind", None)
        class_name = constraint_kind.__class__.__name__ if constraint_kind is not None else ""

        if isinstance(constraint, exp.PrimaryKey) or "PrimaryKey" in class_name:
            is_primary_key = True
            is_nullable = False
        elif isinstance(constraint, exp.ForeignKey) or "ForeignKey" in class_name:
            is_foreign_key = True
        elif isinstance(constraint, exp.NotNullColumnConstraint) or "NotNull" in class_name:
            is_nullable = False
        elif isinstance(constraint, exp.DefaultColumnConstraint) or "Default" in class_name:
            default_value = _extract_default_value(constraint)

    return {
        "name": column_name,
        "data_type": data_type,
        "is_nullable": is_nullable,
        "is_primary_key": is_primary_key,
        "is_foreign_key": is_foreign_key,
        "default_value": default_value,
    }


def _parse_table_constraints(table_name: str, create_expr: exp.Create) -> Dict[str, Any]:
    primary_key: List[str] = []
    foreign_keys: List[str] = []
    relationships: List[Dict[str, str]] = []

    for node in create_expr.this.expressions:
        if isinstance(node, exp.Constraint):
            for item in getattr(node, "expressions", []) or []:
                if isinstance(item, exp.ForeignKey):
                    source_columns = _expression_names(getattr(item, "expressions", []) or [])
                    reference = item.args.get("reference")
                    if reference is None:
                        continue
                    target_table = reference.this.this.name if hasattr(reference.this, "this") else ""
                    target_columns = _expression_names(getattr(reference.this, "expressions", []) or [])
                    foreign_keys.extend(source_columns)
                    for source_column, target_column in zip(source_columns, target_columns):
                        relationships.append(
                            {
                                "source_table": table_name,
                                "source_column": source_column,
                                "target_table": target_table,
                                "target_column": target_column,
                                "relationship_type": "many_to_one",
                            }
                        )

        elif isinstance(node, exp.PrimaryKey):
            primary_key.extend(_expression_names(getattr(node, "expressions", []) or []))

    return {
        "primary_key": primary_key,
        "foreign_keys": foreign_keys,
        "relationships": relationships,
    }


def parse_ddl_to_raw_schema(ddl_text: str) -> Dict[str, Any]:
    if not ddl_text or not ddl_text.strip():
        raise ValueError("DDL text is empty.")

    try:
        statements = parse(ddl_text)
    except Exception as exc:  # pragma: no cover - sqlglot raises a parser error
        raise ValueError(f"Invalid DDL input: {exc}") from exc

    tables: List[Dict[str, Any]] = []
    relationships: List[Dict[str, str]] = []

    for statement in statements:
        if not isinstance(statement, exp.Create):
            continue
        schema_target = statement.this
        if not isinstance(schema_target, exp.Schema):
            continue

        table_name = schema_target.this.name if hasattr(schema_target.this, "name") else ""
        if not table_name:
            continue

        columns: List[Dict[str, Any]] = []
        for node in schema_target.expressions:
            if isinstance(node, exp.ColumnDef):
                column = _parse_column_definition(node)
                columns.append(column)

        table_constraints = _parse_table_constraints(table_name, statement)
        for column in columns:
            if column["is_primary_key"] and not table_constraints["primary_key"]:
                table_constraints["primary_key"].append(column["name"])
            if column["is_foreign_key"]:
                table_constraints["foreign_keys"].append(column["name"])

        tables.append(
            {
                "name": table_name,
                "description": f"Table generated from DDL: {table_name}",
                "columns": [
                    {
                        **column,
                        "ordinal_position": index + 1,
                    }
                    for index, column in enumerate(columns)
                ],
                "primary_key": table_constraints["primary_key"],
                "foreign_keys": table_constraints["foreign_keys"],
            }
        )
        relationships.extend(table_constraints["relationships"])

    if not tables:
        raise ValueError("No CREATE TABLE statements were found in the DDL input.")

    return {
        "connection": {
            "host": "localhost",
            "database_name": "generated_from_ddl",
            "username": "app_user",
            "password": "secret",
            "port": 3306,
            "engine": "mysql",
        },
        "tables": tables,
        "relationships": relationships,
    }


def save_raw_extracted_schema(ddl_text: str, output_path: str | Path | None = None) -> Path:
    raw_schema = parse_ddl_to_raw_schema(ddl_text)
    target = output_path or Path(tempfile.mkdtemp()) / "raw_extracted_schema.json"
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(raw_schema, indent=2), encoding="utf-8")
    return target
