import os

from tinker import FeatureNotSupportedError, TinkerClient

client = TinkerClient(os.environ["TINKER_PUBLIC_KEY"], os.environ["TINKER_SECRET_KEY"], base_url=os.environ.get("TINKER_BASE_URL"))
tx = client.transactions()

for p in tx.capabilities("KES", "KE")["providers"]:
    if p["gateway"] == "futurepay":
        print("capabilities", p["gateway"], "refund=" + p["capabilities"]["refund"])

started = tx.initiate({"amount": 100, "currency": "KES", "gateway": "futurepay", "merchantReference": "ORDER-2", "returnUrl": "https://example.com/return"})
print("initiated", started.initiation_data["paymentReference"], started.status)

for reference in ["PAY-future1", "PAY-done", "PAY-new"]:
    found = tx.query({"reference": reference, "gateway": "futurepay"})
    settled = found.status in ("success", "reversed", "failed", "cancelled")
    print(reference, found.status + ("" if settled else " keep waiting"))

try:
    tx.initiate({"amount": 100, "currency": "KES", "gateway": "mpesa", "merchantReference": "ORDER-1", "returnUrl": "https://example.com/return", "customerPhone": "+254712345678", "paymentMethod": "apple_pay"})
except FeatureNotSupportedError as error:
    print("unsupported", error.gateway, error.feature, ",".join(error.alternatives))
