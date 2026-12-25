# Tinker Payments OpenAPI Specification

This repository contains the OpenAPI 3.0 specification for the Tinker Payments API. The specification is organized in a modular structure for better maintainability.

## Structure

```
tinker-payments-openapi/
├── openapi.yaml              # Bundled OpenAPI file (generated)
├── src/
│   ├── openapi.yaml          # Main file referencing all modules
│   ├── paths/                # API endpoint definitions
│   ├── schemas/              # Request/response schemas
│   └── components/           # Reusable components (errors, security)
├── merge-openapi.sh          # Script to bundle into single file
├── fixtures/                 # Contract fixtures shared with the SDKs
├── integration/              # SDK runners and examples
└── tests/                    # Contract validation
```

## Quick Start

### Prerequisites

- Node.js (for linting and bundling the OpenAPI spec)
- Python 3 (for contract validation)
- Docker with [OpenAPI Generator](https://openapi-generator.tech/) (for SDK generation)

### Building the OpenAPI Specification

To bundle the modular OpenAPI files into a single `openapi.yaml` file:

```bash
./merge-openapi.sh
```

This will create `openapi.yaml` in the root directory, which can be used for SDK generation or API documentation.

## Generating SDKs

The OpenAPI Generator supports [100+ languages and frameworks](https://openapi-generator.tech/docs/generators). Below are examples for common languages.

### Using Docker (Recommended)

The easiest way to generate SDKs is using the OpenAPI Generator Docker image:

```bash
docker run --rm -v "${PWD}:/local" openapitools/openapi-generator-cli:latest-release generate \
    -i /local/openapi.yaml \
    -g <language> \
    -o /local/<output-directory>
```

### PHP

```bash
docker run --rm -v "${PWD}:/local" openapitools/openapi-generator-cli:latest-release generate \
    -i /local/openapi.yaml \
    -g php \
    -o /local/php-client \
    --additional-properties=invokerPackage=Tinker\\Payments\\Client,composerPackageName=tinker/payments-client
```

### Python

```bash
docker run --rm -v "${PWD}:/local" openapitools/openapi-generator-cli:latest-release generate \
    -i /local/openapi.yaml \
    -g python \
    -o /local/python-client \
    --additional-properties=packageName=tinker_payments,packageVersion=1.0.0
```

### JavaScript/TypeScript

```bash
docker run --rm -v "${PWD}:/local" openapitools/openapi-generator-cli:latest-release generate \
    -i /local/openapi.yaml \
    -g typescript-axios \
    -o /local/typescript-client \
    --additional-properties=npmName=@tinker/payments-client,npmVersion=1.0.0
```

### Go

```bash
docker run --rm -v "${PWD}:/local" openapitools/openapi-generator-cli:latest-release generate \
    -i /local/openapi.yaml \
    -g go \
    -o /local/go-client \
    --additional-properties=packageName=tinkerpayments,packageVersion=1.0.0
```

### Java

```bash
docker run --rm -v "${PWD}:/local" openapitools/openapi-generator-cli:latest-release generate \
    -i /local/openapi.yaml \
    -g java \
    -o /local/java-client \
    --additional-properties=groupId=com.tinker,artifactId=payments-client,library=okhttp-gson
```

### Ruby

```bash
docker run --rm -v "${PWD}:/local" openapitools/openapi-generator-cli:latest-release generate \
    -i /local/openapi.yaml \
    -g ruby \
    -o /local/ruby-client \
    --additional-properties=gemName=tinker_payments,gemVersion=1.0.0
```

## Customization

### Generator Options

Each language generator supports various options. Check the [generator documentation](https://openapi-generator.tech/docs/generators) for available options.

Common options:
- `packageName` / `invokerPackage`: Package/namespace name
- `packageVersion`: Version number
- `library`: HTTP client library (varies by language)

### Example with Custom Options

```bash
docker run --rm -v "${PWD}:/local" openapitools/openapi-generator-cli:latest-release generate \
    -i /local/openapi.yaml \
    -g typescript-axios \
    -o /local/typescript-client \
    --additional-properties= \
        npmName=@tinker/payments-client,\
        npmVersion=1.0.0,\
        withInterfaces=true,\
        supportsES6=true
```

## API Documentation

### Authentication

1. **Obtain JWT Token**
   ```bash
   curl -X POST https://api.tinkerpayments.com/v1/auth/token \
     -d "credentials=base64_encoded_public_key:secret_key"
   ```

2. **Use Token in API Requests**
   ```bash
   curl -X POST https://api.tinkerpayments.com/v1/merchant/payment/initiate \
     -H "Authorization: Bearer YOUR_JWT_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{
       "amount": 100.50,
       "currency": "KES",
       "gateway": "mpesa",
       "merchantReference": "ORDER-12345",
       "returnUrl": "https://example.com/return",
       "customerPhone": "+254712345678"
     }'
   ```

### Endpoints

- `POST /auth/token` - Authenticate and get JWT token
- `POST /merchant/payment/initiate` - Initiate a payment
- `POST /merchant/payment/query` - Query payment status

See `src/openapi.yaml` for the full list.

## Validation

### Linting the OpenAPI Specification

You can validate the OpenAPI specification using tools like:

- [Spectral](https://stoplight.io/open-source/spectral)
- [Swagger Editor](https://editor.swagger.io/)
- [Redocly CLI](https://redocly.com/docs/cli/)

Example with Redocly CLI:

```bash
docker run --rm -v "$PWD:/spec" redocly/cli:latest lint src/openapi.yaml
```

## License

This OpenAPI specification is part of the Tinker Payments project.

## Contributing

When updating the API specification:

1. Modify the appropriate files in `src/` directory
2. Run `./merge-openapi.sh` to regenerate `openapi.yaml`
3. Run the contract validation below
4. Commit the source files; the bundled `openapi.yaml` is generated and not committed

## Resources

- [OpenAPI Specification](https://swagger.io/specification/)
- [OpenAPI Generator](https://openapi-generator.tech/)
- [OpenAPI Generator Documentation](https://openapi-generator.tech/docs)
- [Redocly CLI](https://redocly.com/docs/cli/)


## Merchant lifecycle contract

The SDK base URL includes `/v1`; merchant routes use `/merchant/payment/...` and `/merchant/payouts`. Production is `https://api.tinkerpayments.com/v1`, sandbox is `https://sandbox-api.tinkerpayments.com/v1`. Authentication remains `/auth/token` under the same versioned base. Initiation uses `returnUrl` and returns `paymentReference`/`authorizationUrl`; query accepts `reference`. Success responses use `{success,data,meta?}`.

Refund requests reuse review and manual/provider execution. Payouts are withdrawals to the merchant's own verified methods, reserving the gross amount and paying gross minus fee. An owner must grant app withdrawal permission. A quote and `expected_fee_amount` are required; a fee change conflicts before reservation. App clients receive masked destinations and no banking evidence.

Refund, payout and cancellation creation require a caller-supplied `Idempotency-Key`, trimmed to 1–255 UTF-8 bytes. Reuse the same key/payload after uncertain transport failures. Changed payloads conflict; withdrawal replay preserves the original fee snapshot. Creation returns 201, cancellation processing/unknown returns 202 and completed reads/replays return 200. Persisted unsupported/lifecycle cancellation rejections retain 422/409 on replay and include safe request ID/status in `error.details`.

Cancellation targets an unpaid payment ID and exposes `requested`, `processing`, `cancelled`, `rejected` or `outcome_unknown`. Only provider-confirmed cancellation reports `cancelled`; payment completion can require a refund. History is bounded to the newest 100 records with `has_more`. Read any older known request by ID. Refund capability and cancellation capability explain availability; request acceptance never means a financial effect occurred.

The implemented signed events are `refund.updated.v1`, `withdrawal.updated.v1` and `checkout.cancellation.updated.v1` (`source: payment`, `data.resource`). Payment events (`payment.completed`, `payment.refunded`, `payment.partially_refunded`, `payment.reversed`) use the same envelope, with the payment in `data` (`PaymentEvent`). `payment.reversed` is sent once when collected funds are taken back after success; payment `status` is then `reversed`. Verify signatures and deduplicate event IDs. The cancellation event is not a payment transaction. Continue polling resources when delivery is delayed.

Run contract validation after bundling:

```sh
npx --yes @redocly/cli@2.64.0 lint src/openapi.yaml
npx --yes @redocly/cli@2.64.0 bundle src/openapi.yaml -o openapi.yaml
python3 -m pip install -r requirements-dev.txt
ruff check .
python3 tests/validate_contract.py
```

The shared fixture suite in `fixtures/` is consumed by all seven SDKs. Existing source documents were initially untracked; this change establishes them as the modular spec baseline because lifecycle references depend on the existing auth/payment definitions. Generated SDK examples remain separate. Backend deployment, sandbox parity and financial recovery validation remain release gates before package publication.
