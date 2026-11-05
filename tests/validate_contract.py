"""Validate shared request/response fixtures against the bundled OpenAPI schemas."""

import copy
import hashlib
import hmac
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import jsonschema
import yaml

ROOT = Path(__file__).resolve().parents[1]
spec = yaml.safe_load((ROOT / "openapi.yaml").read_text())
fixture = json.loads((ROOT / "fixtures/merchant-lifecycle.json").read_text())


def schema_json(value):
    """Translate OpenAPI 3 nullable into JSON Schema for fixture validation."""
    if isinstance(value, list):
        return [schema_json(item) for item in value]
    if not isinstance(value, dict):
        return value
    converted = {
        key: schema_json(item) for key, item in value.items() if key != "nullable"
    }
    if value.get("nullable"):
        return {"anyOf": [converted, {"type": "null"}]}
    return converted


schema = schema_json(copy.deepcopy(spec))


def validate(value, definition):
    root = dict(schema, **definition)
    jsonschema.Draft4Validator(root).validate(value)


for row in fixture["cases"] + fixture["gateway"]["cases"]:
    url = urlsplit("/" + row["path"])
    matches = [
        (path, item)
        for path, item in spec["paths"].items()
        if re.fullmatch(re.sub(r"\{[^}]+\}", "[^/]+", path), url.path)
    ]
    assert matches, row["path"]
    path, item = min(matches, key=lambda match: match[0].count("{"))
    operation = item[row["method"].lower()]
    query = parse_qs(url.query)
    for parameter in operation.get("parameters", []):
        name = parameter["name"]
        if parameter["in"] == "header":
            value = row["headers"].get(name)
        elif parameter["in"] == "query":
            value = query.get(name, [None])[0]
            parameter_schema = parameter["schema"]
            while "$ref" in parameter_schema:
                reference = parameter_schema["$ref"]
                parameter_schema = spec
                for part in reference.split("/")[1:]:
                    parameter_schema = parameter_schema[part]
            if value is not None and parameter_schema.get("type") in (
                "number",
                "integer",
            ):
                value = (
                    float(value) if parameter_schema["type"] == "number" else int(value)
                )
        else:
            continue
        if value is not None:
            validate(value, schema_json(parameter["schema"]))
        elif parameter.get("required"):
            raise AssertionError("Missing required " + name)
    if row["body"] is not None:
        validate(
            row["body"],
            schema_json(
                operation["requestBody"]["content"]["application/json"]["schema"]
            ),
        )
    validate(
        row["response"],
        schema_json(
            operation["responses"][str(row["status"])]["content"]["application/json"][
                "schema"
            ]
        ),
    )

for row in fixture["errors"]:
    validate(row["response"], {"$ref": "#/components/schemas/StructuredError"})

for name, payload in [
    ("CancellationRequest", {"reason": ""}),
    ("RefundRequest", {"reason": "invented"}),
    ("PayoutRequest", {"payout_method_id": "method", "amount": 100, "currency": "JPY"}),
]:
    try:
        validate(payload, {"$ref": "#/components/schemas/" + name})
    except jsonschema.ValidationError:
        pass
    else:
        raise AssertionError("Accepted malformed " + name)

print(
    f"Validated {len(fixture['cases']) + len(fixture['gateway']['cases'])} operations and {len(fixture['errors'])} structured errors"
)


def sort_maps(value):
    if isinstance(value, dict):
        return {key: sort_maps(value[key]) for key in sorted(value)}
    if isinstance(value, list):
        return [sort_maps(item) for item in value]
    return value


for name, model in [
    ("refund", "Refund"),
    ("withdrawal", "Payout"),
    ("checkout-cancellation", "Cancellation"),
]:
    event = json.loads((ROOT / f"fixtures/{name}-webhook.json").read_text())
    assert event["source"] == "payment"
    validate(event["data"]["resource"], {"$ref": "#/components/schemas/" + model})
    unsigned = {
        key: sort_maps(event[key])
        for key in ["id", "type", "source", "timestamp", "data", "meta"]
    }
    encoded = json.dumps(unsigned, separators=(",", ":"), ensure_ascii=False)
    for char in ("<", ">", "&", "\u2028", "\u2029"):
        encoded = encoded.replace(char, f"\\u{ord(char):04x}")
    signature = (
        "sha256="
        + hmac.new(b"webhook-secret", encoded.encode(), hashlib.sha256).hexdigest()
    )
    assert hmac.compare_digest(signature, event["security"]["signature"]), (
        "Invalid Go-signed fixture"
    )
print("Validated three Go-signed lifecycle events")

reversed_event = json.loads((ROOT / "fixtures/payment-reversed-webhook.json").read_text())
validate(reversed_event, {"$ref": "#/components/schemas/PaymentEvent"})
assert reversed_event["type"] == "payment.reversed" and reversed_event["data"]["status"] == "reversed"
for status in ("partially_refunded", "reversed"):
    for model in ("InitiatePaymentResponse", "QueryPaymentResponse"):
        assert status in spec["components"]["schemas"][model]["properties"]["status"]["enum"]
print("Validated payment.reversed event and payment statuses")

SENT_STATUSES = {
    "pending", "authorised", "success", "completed", "failed", "blocked", "refunded",
    "partially_refunded", "cancelled", "expired", "reversed",
}
for model in ("InitiatePaymentResponse", "QueryPaymentResponse"):
    enum = set(spec["components"]["schemas"][model]["properties"]["status"]["enum"])
    assert enum == SENT_STATUSES, f"{model} status enum differs: {sorted(enum ^ SENT_STATUSES)}"
print("Validated payment status enums against the statuses the API sends")
