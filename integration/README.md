# Local SDK acceptance against the canonical backend

The backend test `TestSDKClientsAgainstLocalMerchantHandlers` starts the actual merchant handlers, refund/cancellation/withdrawal application services, PostgreSQL repositories and wallet/accounting code. All seven runners import their real SDK client and use its ordinary HTTP/auth transport against the loopback test server. This is independent of the static HTTP fixture tests.

Each language exercises all fourteen public operations, refund/withdrawal replay, masked destinations, a JPY 100 quote with fee 2/net 98, review statuses, provider-confirmed simulated cancellation, a `FEATURE_NOT_SUPPORTED` refusal for an unsupported cancellation (gateway and feature, no stored request), the capabilities list, initiate and query on a fake provider `futurepay` registered only in the backend test, and unknown provider outcome. The backend then uses its existing operator withdrawal services to mark one simulated transfer paid and reject the other. SDK polling must observe `paid` and `rejected`; the wallet must reserve 200 exactly once and finish with balance 900, pending 0 and total withdrawn 100 from its initial 1000. Every actual merchant response is validated against the bundled OpenAPI contract: 21 responses per SDK, 147 for all seven.

The test creates/drops a unique schema for each language in an explicitly configured disposable database. Before its first schema/fixture write, it invokes `database.VerifyLocalSeedDatabase`, requiring database `tinker_lifecycle_test` and the dedicated local cluster identity supplied on PostgreSQL's command line. It never seeds a deployed database. The default backend test suite explicitly skips this acceptance test unless `TP_RUN_SDK_ACCEPTANCE=1`.

Authentication is an explicit local token seam and checkout provider evidence is explicitly simulated. No payment provider or payout rail is contacted. These checks establish local SDK/handler/service compatibility and financial request behavior. Production JWT middleware, live Stripe evidence, deployment, rate/entitlement middleware and deployed sandbox parity remain separate release gates.

## Run

Check out the canonical backend and all seven SDKs beside this OpenAPI repository. Install each SDK's declared dependencies; Node must have a current `dist` build, PHP its Composer autoloader, and Ruby its ordinary library dependencies. Go, Node, Python, PHP, Ruby, Maven, Gradle and a compatible JDK must be installed. The JVM runners build the actual SDK and compile temporary runner classes; generated files remain in normal build folders or temporary directories.

Install the schema validator dependencies with `python3 -m pip install -r requirements-dev.txt` and install the Python SDK/its `requests` dependency in the interpreter used by the Python runner. Bundle the current spec with `./merge-openapi.sh`.

Create a new disposable database container, independently of any existing local PostgreSQL:

```sh
docker run --detach --rm --name tinker-lifecycle-sdk-tests \
  -p 127.0.0.1:55488:5432 \
  -e POSTGRES_USER=tinker_test -e POSTGRES_PASSWORD=tinker_test_local \
  -e POSTGRES_DB=tinker_lifecycle_test \
  postgres:16-alpine postgres -c cluster_name=tinker-payments-local-development
```

From the backend repository, run:

```sh
TP_RUN_SDK_ACCEPTANCE=1 \
TEST_DATABASE_URL='postgres://tinker_test:tinker_test_local@127.0.0.1:55488/tinker_lifecycle_test?sslmode=disable' \
go test ./internal/payment/infrastructure/repository \
  -run '^TestSDKClientsAgainstLocalMerchantHandlers$' -count=1 -v
```

`TP_SDK_PYTHON` selects the Python SDK interpreter; `TP_SDK_SCHEMA_PYTHON` selects the schema validator interpreter. Both default to `python3`. `TP_SDK_ACCEPTANCE_LANGUAGES` can select a comma-separated subset during diagnosis; the default requires all seven and fails if a dependency is unavailable. Do not report a subset run as all-SDK acceptance.

Afterward, remove only the container created for this test:

```sh
docker stop tinker-lifecycle-sdk-tests
```

All seven languages passed against local real handlers on 2026-11-04. This run exposed an investigation reason-width/constraint mismatch that fixture-only SDK checks and AutoMigrate-only service tests had missed; the backend now has migration-backed regression coverage.
