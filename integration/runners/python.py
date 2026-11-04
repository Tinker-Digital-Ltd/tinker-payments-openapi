"""Execute the actual Python SDK against the local backend acceptance fixture."""

import json
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tinker-payments-py-sdk"))
from tinker import TinkerClient
from tinker.exceptions import ApiError

f = json.loads(Path(os.environ["TINKER_LOCAL_FIXTURE"]).read_text())
assert urlsplit(f["url"]).hostname in {"127.0.0.1", "localhost"}
client = TinkerClient("public", "secret", base_url=f["url"])
tx, payouts = client.transactions(), client.payouts()
if os.environ.get("TINKER_LOCAL_STAGE") == "verify":
    assert payouts.get(f["payout_id"])["status"] == "paid"
    assert payouts.get(f["rejected_payout_id"])["status"] == "rejected"
    print("{}")
    sys.exit()
body = {"amount": 100, "reason": "requested_by_customer"}
refund = tx.refund(f["paid_payment_id"], body, "refund")
assert refund["refund"]["status"] == "pending_review"
assert tx.refund(f["paid_payment_id"], body, "refund")["replayed"]
assert tx.refunds(f["paid_payment_id"])["refunds"][0]["id"] == refund["refund"]["id"]
assert (
    tx.get_refund(f["paid_payment_id"], refund["refund"]["id"])["id"]
    == refund["refund"]["id"]
)
assert any(
    m["id"] == f["payout_method_id"]
    and m["is_verified"]
    and m["masked_destination"] == "****7890"
    for m in payouts.methods()
)
quote = payouts.quote(
    {"payout_method_id": f["payout_method_id"], "amount": 100, "currency": "JPY"}
)
assert quote["fee_amount"] == 2 and quote["net_amount"] == 98
body = {
    "payout_method_id": f["payout_method_id"],
    "amount": 100,
    "currency": "JPY",
    "expected_fee_amount": quote["fee_amount"],
}
payout = payouts.request_payout(body, "payout")
replay = payouts.request_payout(body, "payout")
assert replay["replayed"] and replay["withdrawal"]["id"] == payout["withdrawal"]["id"]
reject = payouts.request_payout(body, "reject")
assert (
    payouts.list({"status": "pending_approval", "currency": "JPY", "per_page": 10})[
        "pagination"
    ]["total"]
    == 2
)
assert payouts.get(payout["withdrawal"]["id"])["status"] == "pending_approval"
cancellation = tx.cancel_checkout(
    f["unpaid_payment_id"], {"reason": "Customer left checkout"}, "cancel"
)
assert cancellation["cancellation"]["status"] == "cancelled"
assert (
    tx.cancellations(f["unpaid_payment_id"])["cancellations"][0]["id"]
    == cancellation["cancellation"]["id"]
)
assert (
    tx.get_cancellation(f["unpaid_payment_id"], cancellation["cancellation"]["id"])[
        "status"
    ]
    == "cancelled"
)
try:
    tx.cancel_checkout(
        f["unsupported_payment_id"], {"reason": "Customer left checkout"}, "unsupported"
    )
except ApiError as error:
    assert (
        error.http_status == 422
        and error.error_code == "FEATURE_NOT_SUPPORTED"
    )
    assert (
        error.details["error"]["details"]["gateway"] == "paystack"
        and error.details["error"]["details"]["feature"] == "checkout_cancellation"
    )
else:
    raise AssertionError("Unsupported provider accepted")
assert (
    tx.cancel_checkout(
        f["unknown_payment_id"], {"reason": "Customer left checkout"}, "unknown"
    )["cancellation"]["status"]
    == "outcome_unknown"
)
futurepay = next(
    p for p in tx.capabilities()["providers"] if p["gateway"] == "futurepay"
)
assert (
    futurepay["capabilities"]["pay_checkout"] == "native"
    and futurepay["capabilities"]["checkout_cancellation"] == "unavailable"
)
initiated = tx.initiate(
    {
        "amount": 100,
        "currency": "KES",
        "gateway": "futurepay",
        "merchantReference": "local-futurepay",
        "returnUrl": "https://example.com/return",
    }
)
assert initiated.initiation_data["paymentReference"] == "fp-1"
assert tx.query({"reference": "fp-1", "gateway": "futurepay"}).status == "success"
print(
    json.dumps(
        {
            "refund_id": refund["refund"]["id"],
            "payout_id": payout["withdrawal"]["id"],
            "rejected_payout_id": reject["withdrawal"]["id"],
        }
    )
)
