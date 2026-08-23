from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict

from app.services.ddl_parser import save_raw_extracted_schema


def compile_schema_from_ddl(ddl_text: str) -> Dict[str, Any]:
    temp_dir = Path(tempfile.mkdtemp(prefix="nl2sql_ddl_"))
    temp_file = temp_dir / "raw_extracted_schema.json"
    temp_file = save_raw_extracted_schema(ddl_text, temp_file)

    project_root = Path(__file__).resolve().parents[3]
    binary_name = "metadata_cli.exe" if os.name == "nt" else "metadata_cli"
    binary_path = project_root / "metadata-service" / "build" / binary_name

    try:
        completed = subprocess.run(
            [str(binary_path), str(temp_file)],
            capture_output=True,
            text=True,
            check=True,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            f"Metadata CLI binary not found at {binary_path}. Compile metadata-service first."
        ) from exc
    except subprocess.CalledProcessError as exc:
        error_text = exc.stderr.strip() or exc.stdout.strip() or "Metadata schema compilation failed."
        raise RuntimeError(error_text) from exc
    finally:
        if temp_file.exists():
            temp_file.unlink(missing_ok=True)

    stdout = completed.stdout.strip()
    if not stdout:
        raise RuntimeError("Metadata CLI produced no validated schema JSON.")

    try:
        return json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Metadata CLI returned invalid JSON: {exc}") from exc
