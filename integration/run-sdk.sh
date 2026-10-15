#!/usr/bin/env bash
set -euo pipefail
integration_root="$(cd "$(dirname "$0")" && pwd)"
sdk_root="$(cd "$integration_root/../.." && pwd)"
case "$1" in
  go) cd "$sdk_root/tinker-payments-go-sdk"; exec go run "$integration_root/runners/go/main.go" ;;
  node) exec node "$integration_root/runners/node.cjs" ;;
  python) exec "${TP_SDK_PYTHON:-python3}" "$integration_root/runners/python.py" ;;
  php) exec php "$integration_root/runners/php.php" ;;
  ruby) exec ruby "$integration_root/runners/ruby.rb" ;;
  java|kotlin) exec bash "$integration_root/runners/$1/run.sh" ;;
  *) echo "Unsupported SDK language: $1" >&2; exit 2 ;;
esac
