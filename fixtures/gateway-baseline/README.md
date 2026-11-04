# Gateway contract baseline

Recorded merchant responses for Stripe, Paystack, Pesapal and M-Pesa as they behave on 2026-11-04 (GW-008), before the gateway standard changes anything. One file per gateway: merchant requests and responses for initiate, query, refund and cancellation, plus the merchant webhooks queued in the outbox. Provider calls are simulated over HTTP; UUIDs, timestamps and signatures are replaced by placeholders.

Recorded by `TestGatewayContractBaseline` in `tinker-payments-backend/internal/payment/infrastructure/repository/gateway_baseline_test.go`. Run it with `TEST_DATABASE_URL` set and `GW_BASELINE_DIR` pointing here. Add `GW_BASELINE_RECORD=1` to rewrite the files; without it the test fails if behaviour differs.

The fixtures record today's behaviour, including known mismatches with the OpenAPI spec. They are not the target contract.
