# Gateway standard (unreleased)

Nothing here is published. Versions are the numbers in each SDK's source.

## Contract

- `gateway` is any provider id. `GET /v1/merchant/payment/capabilities?currency=&country=` lists connected providers and a mode per feature: `native`, `emulated`, `manual` or `unavailable`. Accept feature ids you don't know.
- An `unavailable` feature returns 422 `FEATURE_NOT_SUPPORTED`. `details` has `gateway`, `feature` and `alternatives`. It has no `request_id` and no `status`, and nothing is stored. Unsupported cancellation used to return `CHECKOUT_CANCELLATION_UNSUPPORTED`. It now appears only when Stripe can't cancel that checkout (for example a non-Checkout reference); `details` has the stored `request_id` and `status`.
- `completed` is a legacy alias of `success`; only `completed` is mapped by the SDKs. `succeeded`, `captured` and `abandoned` were removed from the status enum: the API never sends them. `authorised`, `blocked` and `expired` are sent but not mapped by the SDKs; they stay readable as sent. Treat unknown statuses as in progress.
- M-Pesa result `1037` (prompt timed out) now reads `expired` and sends `payment.failed` (was `failed`). A verified late success still completes the payment, once, and sends `payment.completed`.
- `settlement.processed`, `payment.blocked` and `payment.created` were never sent and are gone from the docs. Nothing changes on the wire. Each SDK keeps an unused settlement webhook data type until a later release.
- An unknown `gateway` on initiate returns 400 `INVALID_GATEWAY`, message `Invalid gateway` (was `VALIDATION_ERROR`), as query does. SDKs need no change.
- Dispute evidence for Paystack adds the types `customer_name` (required) and `customer_phone` (needed only when the payment has no phone). Dispute endpoints are not in this spec. A missing value is a validation error naming the field; nothing is sent to Paystack.
- Initiate success is documented as 200, not 201. The server already sent 200.
- `emulated_expiry` (cancellation `reason_code`): the provider can't withdraw the checkout, so Tinker declared it expired. The customer can still pay. Don't release goods or re-sell until the payment is terminal.

## Breaking changes

Minor bumps on 0.x, no compatibility layer.

- **Go:** `err.(*ApiException)` no longer matches `FEATURE_NOT_SUPPORTED`. Use `errors.As`.
- **Java, Kotlin:** a `switch` or `when` expression over `PaymentStatus` no longer compiles without `REVERSED` and `UNKNOWN`.
- **Java, Kotlin, Go, Ruby:** `expired`, `authorised`, `blocked`, `refunded`, `partially_refunded` and `reversed` were read as pending. They now read as `UNKNOWN` (Java, Kotlin) or are kept as sent (Go, Ruby), so the pending check is false for them.
- **Kotlin:** request DTO `copy(gateway=)` no longer compiles, `componentN()` returns the `String` id, and `.gateway` is `Gateway?`, so `dto.gateway.value` no longer compiles.

- **API:** `/v1/paystack/plans`, `/v1/paystack/plans/{code}`, `/v1/paystack/subscriptions`, `/v1/paystack/subscriptions/{code}` and its `enable` and `disable` actions are removed (404). They were never in the spec and no SDK called them. Tinker plans: `/v1/merchant/subscriptions/plans`. Edit Paystack plans and enable or disable Paystack subscriptions in the Paystack dashboard. Paystack webhooks are unchanged.
- **Dispute webhooks:** `data` carries only `dispute_case_id`, `normalized_case_status`, `occurred_at`, `deadline_at`, `amount_minor`, `currency` and, on submission events, `submission_id`, `submission_type`, `submission_status`. Removed: `provider`, `provider_dispute_id`, `provider_event_code`, `provider_event_id`, `event_id`, `event_type`, `event_source`, `idempotency_key`, `execution_status`, `execution_message`, and `meta.provider`.

## SDKs

Guide: `/docs/sdk-upgrade` in the front.

- **Go** 0.4.0 to 0.10.0 (the file was stale; notes were at 0.9.0). `Transactions().Capabilities`, `types.PESAPAL`. `*errors.FeatureNotSupportedException` embeds `*ApiException`: `errors.As` works for both; `err.(*ApiException)` no longer matches. `ParsePaymentStatus`: `completed` is `success`; an unknown status is kept as sent (was `pending`).
- **Node** 0.6.0 to 0.7.0. `Gateways`, `capabilities()`, `errors.FeatureNotSupportedError extends ApiError`. `completed` is `success`. Unknown statuses were already kept.
- **Python** 0.6.0 to 0.7.0. `Gateways`, `capabilities()`, `FeatureNotSupportedError(ApiError)`. `completed` is `success`. Unknown statuses were already kept.
- **PHP** no bump (no version file; latest tag v0.4.0). `Gateway::PESAPAL`, `capabilities()`, `FeatureNotSupportedException extends ApiException`. `status` is `PaymentStatus|string`: `completed` is `SUCCESS`, `reversed` is the new `REVERSED`, an unknown status stays a string. These used to throw `ValueError`. `$t->status->value` fails on a string; use `PaymentStatus::text()`.
- **Ruby** 0.5.0 to 0.6.0. `Gateway::PESAPAL`, `capabilities(currency:, country:)`, `FeatureNotSupportedException < ApiException`. `completed` is `success`, `reversed` is new, an unknown status is kept as sent (was `pending`, so `pending?` is now false for it).
- **Java** 0.5.0 to 0.6.0. `Gateway.PESAPAL`, `Gateway.fromValue`, `capabilities()`, string-gateway constructors; a bare `null` gateway argument is now ambiguous. `getGateway()` is null for unknown ids; use `getGatewayId()`. `FeatureNotSupportedException extends ApiException`. `PaymentStatus` adds `REVERSED` and `UNKNOWN`; `completed` is `SUCCESS`; an unknown status is `UNKNOWN` (was `PENDING`); `getStatusValue()` is the raw value. Exhaustive switches need two new cases.
- **Kotlin** 0.4.0 to 0.5.0. `Gateway.PESAPAL`, `capabilities()`. Request DTOs hold `gatewayId: String`; `.gateway` is `Gateway?` (null for unknown ids); `copy(gateway=)` and `componentN()` change. `FeatureNotSupportedException` added; `ApiException` is now `open`. `PaymentStatus` adds `REVERSED` and `UNKNOWN`; `completed` is `SUCCESS`; an unknown status is `UNKNOWN` (was `PENDING`); `rawStatus` is the raw value. Exhaustive `when` needs two new branches.

## Examples

`integration/examples/` has one example per SDK. `integration/examples/run.sh [go node python php ruby java kotlin]` serves the `gateway.cases` rows of `fixtures/merchant-lifecycle.json` on loopback and runs each example through the real SDK. Output must match `expected.txt`. `PAY-done` and `PAY-new` are the fixture's query row with status `completed` and `brand_new`. Set `TINKER_SDK_ROOT` to the folder holding the seven SDK checkouts; Kotlin needs JDK 17.

# Merchant lifecycle contract (unreleased)

Added all eleven refund, merchant withdrawal and checkout cancellation operations, typed request/resource/capability/error/pagination schemas, and shared HTTP/signature fixtures for all seven SDKs. Reconciled versioned base URLs and existing initiation/query field names and success envelopes with runtime handlers.

The specification preserves request acceptance, review and unknown outcomes independently of financial completion. App withdrawal grants default off; banking evidence stays private. SDK packages must follow backend deployment and verified sandbox parity. No deployment or publication is implied by contract fixture checks.
