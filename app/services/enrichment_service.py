from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional


logger = logging.getLogger(__name__)


class SchemaEnrichmentService:
    """Pass through validated metadata until enrichment is explicitly available."""

    def __init__(self, documentation_provider: Optional[Any] = None) -> None:
        self.documentation_provider = documentation_provider

    def enrich(self, validated_schema: Dict[str, Any], documentation: Optional[str] = None) -> Dict[str, Any]:
        return validated_schema

    def serialize(self, enriched_schema: Dict[str, Any]) -> str:
        return json.dumps(enriched_schema, indent=2)

    def save(self, enriched_schema: Dict[str, Any], output_path: str | Path) -> Path:
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(self.serialize(enriched_schema), encoding="utf-8")
        return output
