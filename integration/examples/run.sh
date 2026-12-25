#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
sdks="${TINKER_SDK_ROOT:-$(cd "$here/../../.." && pwd)}"
work="$(mktemp -d "${TMPDIR:-/tmp}/tinker-examples.XXXXXX")"
python3 "$here/serve.py" "$work/port" &
server=$!
trap 'kill "$server" 2>/dev/null || true; rm -rf "$work"' EXIT
while [ ! -s "$work/port" ]; do sleep 0.1; done
export TINKER_BASE_URL="http://127.0.0.1:$(cat "$work/port")" TINKER_PUBLIC_KEY=public TINKER_SECRET_KEY=secret

run() {
  case "$1" in
    go) (cd "$sdks/tinker-payments-go-sdk" && go run "$here/go/main.go") ;;
    node) NODE_PATH="$sdks" node "$here/node.cjs" ;;
    python) PYTHONPATH="$sdks/tinker-payments-py-sdk" "${TP_SDK_PYTHON:-python3}" "$here/python.py" ;;
    php) php -d auto_prepend_file="$sdks/tinker-pay-php-sdk/vendor/autoload.php" "$here/php.php" ;;
    ruby) ruby -I "$sdks/tinker-pay-ruby-sdk/lib" "$here/ruby.rb" ;;
    java)
      (cd "$sdks/tinker-pay-java-sdk" && mvn -q -DskipTests package dependency:build-classpath -Dmdep.outputFile="$work/classpath") >&2
      classpath="$sdks/tinker-pay-java-sdk/target/classes:$(cat "$work/classpath")"
      javac --release 11 -cp "$classpath" -d "$work/java" "$here/java/Example.java"
      java -cp "$work/java:$classpath" Example ;;
    kotlin)
      export TINKER_KOTLIN_RUNNER_SOURCE="$here/kotlin/Example.kt" TINKER_KOTLIN_RUNNER_OUTPUT="$work/kotlin"
      (cd "$sdks/tinker-pay-kotlin-sdk" && gradle -q --no-daemon -Pkotlin.compiler.execution.strategy=in-process -I "$here/../runners/kotlin/runner.gradle" compileLifecycleRunner) >&2
      "${JAVA_HOME:+$JAVA_HOME/bin/}java" -cp "$work/kotlin:$(cat "$work/kotlin/classpath")" ExampleKt ;;
    rust)
      mkdir -p "$work/rust/src" && cp "$here/rust/main.rs" "$work/rust/src/main.rs"
      printf '[package]\nname = "example"\nedition = "2021"\n[dependencies]\ntinker-payments = { path = "%s" }\ntokio = { version = "1", features = ["macros", "rt"] }\n' "$sdks/tinker-payments-rust-sdk" > "$work/rust/Cargo.toml"
      CARGO_TARGET_DIR="$sdks/tinker-payments-rust-sdk/target" cargo run -q --manifest-path "$work/rust/Cargo.toml" ;;
    *) echo "Unsupported language: $1" >&2; return 2 ;;
  esac
}

for lang in "${@:-go node python php ruby java kotlin rust}"; do
  for l in $lang; do
    run "$l" | diff - "$here/expected.txt" && echo "$l ok"
  done
done
