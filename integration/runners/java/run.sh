#!/usr/bin/env bash
set -euo pipefail
runner_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
sdk_dir="$(cd "$runner_dir/../../../../tinker-pay-java-sdk" && pwd)"
runner_output="$(mktemp -d "${TMPDIR:-/tmp}/tinker-java-lifecycle.XXXXXX")"
trap 'rm -rf "$runner_output"' EXIT
: "${TINKER_LOCAL_FIXTURE:?Set TINKER_LOCAL_FIXTURE to the disposable local backend fixture}"
(cd "$sdk_dir" && mvn -q -DskipTests package dependency:build-classpath -Dmdep.outputFile="$runner_output/classpath") >&2
runner_classpath="$sdk_dir/target/classes:$(cat "$runner_output/classpath")"
javac --release 11 -cp "$runner_classpath" -d "$runner_output" "$runner_dir/JavaLifecycleRunner.java"
java -cp "$runner_output:$runner_classpath" JavaLifecycleRunner
