#!/usr/bin/env bash
set -euo pipefail
runner_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
sdk_dir="$(cd "$runner_dir/../../../../tinker-pay-kotlin-sdk" && pwd)"
runner_output="$(mktemp -d "${TMPDIR:-/tmp}/tinker-kotlin-lifecycle.XXXXXX")"
trap 'rm -rf "$runner_output"' EXIT
: "${TINKER_LOCAL_FIXTURE:?Set TINKER_LOCAL_FIXTURE to the disposable local backend fixture}"
if [[ -z "${JAVA_HOME:-}" && -d /opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home ]]; then
  export JAVA_HOME=/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home
fi
export TINKER_KOTLIN_RUNNER_SOURCE="$runner_dir/KotlinLifecycleRunner.kt"
export TINKER_KOTLIN_RUNNER_OUTPUT="$runner_output"
(cd "$sdk_dir" && gradle -q --no-daemon -Pkotlin.compiler.execution.strategy=in-process -I "$runner_dir/runner.gradle" compileLifecycleRunner) >&2
"${JAVA_HOME:+$JAVA_HOME/bin/}java" -cp "$runner_output:$(cat "$runner_output/classpath")" KotlinLifecycleRunnerKt
