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


def signature_of(event):
    unsigned = {
        key: sort_maps(event[key])
        for key in ["id", "type", "source", "timestamp", "data", "meta"]
    }
    encoded = json.dumps(unsigned, separators=(",", ":"), ensure_ascii=False)
    for char in ("<", ">", "&", "\u2028", "\u2029"):
        encoded = encoded.replace(char, f"\\u{ord(char):04x}")
    return (
        "sha256="
        + hmac.new(b"webhook-secret", encoded.encode(), hashlib.sha256).hexdigest()
    )


def check_signed(event):
    validate(event["security"], {"$ref": "#/components/schemas/WebhookSecurity"})
    assert hmac.compare_digest(signature_of(event), event["security"]["signature"]), (
        "Invalid Go-signed fixture"
    )


def undocumented(value, definition):
    if not isinstance(value, dict) or "properties" not in definition:
        return []
    found = [key for key in value if key not in definition["properties"]]
    for key, item in value.items():
        if key in definition["properties"]:
            found += undocumented(item, definition["properties"][key])
    return found


for name, model in [
    ("refund", "Refund"),
    ("withdrawal", "Payout"),
    ("checkout-cancellation", "Cancellation"),
]:
    event = json.loads((ROOT / f"fixtures/{name}-webhook.json").read_text())
    validate(event, {"$ref": "#/components/schemas/LifecycleEvent"})
    validate(event["data"]["resource"], {"$ref": "#/components/schemas/" + model})
    check_signed(event)
print("Validated three Go-signed lifecycle events")

payment_events = json.loads((ROOT / "fixtures/payment-events.json").read_text())
payment_event = spec["components"]["schemas"]["PaymentEvent"]
sent = set(payment_event["properties"]["type"]["enum"])
assert set(payment_events) == sent, sorted(set(payment_events) ^ sent)
for event_type, event in payment_events.items():
    assert event["type"] == event_type
    validate(event, {"$ref": "#/components/schemas/PaymentEvent"})
    check_signed(event)
    assert not undocumented(event, payment_event), (event_type, undocumented(event, payment_event))
assert payment_events["payment.reversed"]["data"]["status"] == "reversed"
for mutate in (
    lambda e: e.update(type="payment.unknown"),
    lambda e: e["data"].pop("reference"),
    lambda e: e.pop("security"),
):
    drifted = copy.deepcopy(payment_events["payment.completed"])
    mutate(drifted)
    try:
        validate(drifted, {"$ref": "#/components/schemas/PaymentEvent"})
    except jsonschema.ValidationError:
        pass
    else:
        raise AssertionError("Accepted drifted PaymentEvent")
extra = copy.deepcopy(payment_events["payment.completed"])
extra["data"]["invented"] = 1
assert undocumented(extra, payment_event) == ["invented"]
merchant_events = json.loads((ROOT / "fixtures/merchant-events.json").read_text())
event_schemas = {}
for name in ("SubscriptionEvent", "InvoiceEvent", "ManagedPaymentEvent", "DisputeEvent"):
    definition = spec["components"]["schemas"][name]
    for event_type in definition["properties"]["type"]["enum"]:
        event_schemas[event_type] = (name, definition)
assert set(merchant_events) == set(event_schemas), sorted(set(merchant_events) ^ set(event_schemas))
for event_type, event in merchant_events.items():
    name, definition = event_schemas[event_type]
    assert event["type"] == event_type
    validate(event, {"$ref": "#/components/schemas/" + name})
    check_signed(event)
    assert not undocumented(event, definition), (event_type, undocumented(event, definition))
drifted = copy.deepcopy(merchant_events["dispute.won"])
drifted["data"].pop("dispute_case_id")
try:
    validate(drifted, {"$ref": "#/components/schemas/DisputeEvent"})
except jsonschema.ValidationError:
    pass
else:
    raise AssertionError("Accepted drifted DisputeEvent")
leaky = copy.deepcopy(merchant_events["dispute.won"])
leaky["data"]["provider_dispute_id"] = "dp_1"
try:
    validate(leaky, {"$ref": "#/components/schemas/DisputeEvent"})
except jsonschema.ValidationError:
    pass
else:
    raise AssertionError("Accepted provider field in DisputeEvent data")
print(f"Validated {len(merchant_events)} signed subscription, invoice, payment and dispute events")
for status in ("partially_refunded", "reversed"):
    for model in ("InitiatePaymentResponse", "QueryPaymentResponse"):
        assert status in spec["components"]["schemas"][model]["properties"]["status"]["enum"]
print(f"Validated {len(payment_events)} signed payment events and payment statuses")

SENT_STATUSES = {
    "pending", "authorised", "success", "completed", "failed", "blocked", "refunded",
    "partially_refunded", "cancelled", "expired", "reversed",
}
for model in ("InitiatePaymentResponse", "QueryPaymentResponse"):
    enum = set(spec["components"]["schemas"][model]["properties"]["status"]["enum"])
    assert enum == SENT_STATUSES, f"{model} status enum differs: {sorted(enum ^ SENT_STATUSES)}"
print("Validated payment status enums against the statuses the API sends")
