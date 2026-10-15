#!/usr/bin/env bash
set -euo pipefail

# Pin the validator so bundling is reproducible in local and CI workflows.
cd "$(dirname "$0")"
npx --yes @redocly/cli@2.64.0 bundle src/openapi.yaml -o openapi.yaml
