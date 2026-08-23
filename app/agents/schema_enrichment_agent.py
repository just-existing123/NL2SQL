from __future__ import annotations

from typing import Any, Dict, Optional

from app.services.enrichment_service import SchemaEnrichmentService

class SchemaEnrichmentAgent:
    """Compatibility wrapper for the pass-through enrichment service."""

    def __init__(self, service: Optional[SchemaEnrichmentService] = None) -> None:
        self.service = service or SchemaEnrichmentService()

    def enrich(self, validated_schema: Dict[str, Any], documentation: Optional[str] = None) -> Dict[str, Any]:
        return self.service.enrich(validated_schema, documentation=documentation)
