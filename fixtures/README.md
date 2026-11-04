# Merchant lifecycle contract fixtures

`merchant-lifecycle.json` version 1 contains the eleven frozen merchant operations, standard success/error envelopes, UTF-8 idempotency headers, escaped path/query values, a zero-decimal JPY withdrawal (gross 100, fee 2, net 98), review/uncertain states and structured rejection/fee-conflict details.

Each SDK keeps a snapshot so its CI works independently. SDK tests compare against this canonical file whenever the sibling repository is present; `TINKER_LIFECYCLE_FIXTURE` can point at a separate checkout. Update this source first, then every snapshot.

`checkout-cancellation-webhook.json`, `refund-webhook.json` and `withdrawal-webhook.json` are signed with Go's `encoding/json` server-compatible envelope and HMAC-SHA256 using the dummy test secret `webhook-secret`. Their types are `checkout.cancellation.updated.v1`, `refund.updated.v1` and `withdrawal.updated.v1`, respectively; the source is `payment`, and the payload contains `data.resource`. Regenerate from the repository root with `go run scripts/sign_lifecycle_fixtures.go`. SDKs must verify the signature, preserve the unknown cancellation outcome, reject tampering and return no payment transaction.

Fixtures validate wire behavior; they do not establish deployment parity, financial execution or live provider evidence. Unsupported/lifecycle cancellation replays retain the original 422/409 error with safe request ID/status. Cancellation history contains the newest 100 records and `has_more`; reads by known request ID remain available.

The `gateway` block adds four cases in the same row shape: capabilities (including `unavailable` modes and an unknown future provider id `futurepay` with a new feature id), initiate refused with 422 `FEATURE_NOT_SUPPORTED`, initiate and query on `futurepay`, and a query returning the late-reversal status `reversed`. Clients must accept unknown gateway and feature ids. The signed `payment-reversed-webhook.json` covers the `payment.reversed` event.
