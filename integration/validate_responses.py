"""Validate actual local backend responses with the canonical OpenAPI schema."""

import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
from validate_contract import schema_json, spec, validate

rows = json.loads(Path(sys.argv[1]).read_text())
assert len(rows) >= 18, "Acceptance runner did not exercise the operation set"
seen = set()
for row in rows:
    path = urlsplit(row["path"]).path.removeprefix("/v1")
    matches = [
        (pattern, item)
        for pattern, item in spec["paths"].items()
        if re.fullmatch(re.sub(r"\{[^}]+\}", "[^/]+", pattern), path)
    ]
    assert matches, f"No public contract for {path}"
    pattern, item = min(matches, key=lambda match: match[0].count("{"))
    operation = item[row["method"].lower()]
    response_schema = operation["responses"][str(row["status"])]["content"][
        "application/json"
    ]["schema"]
    validate(row["response"], schema_json(response_schema))
    seen.add(operation["operationId"])
assert len(seen) == 14, f"Not all fourteen operation contracts were exercised: {seen}"
print(f"Validated {len(rows)} actual backend responses across {len(seen)} operations")
