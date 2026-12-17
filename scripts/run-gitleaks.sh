#!/usr/bin/env bash
set -euo pipefail
config="$(cd "$(dirname "$0")/.." && pwd)/.gitleaks.toml"
root="$(git rev-parse --show-toplevel)"
cd "$root"
if ! command -v gitleaks >/dev/null 2>&1; then
  echo 'run-gitleaks: gitleaks binary is missing' >&2
  exit 1
fi
case "${1:-}" in
  staged) [ "$#" -eq 1 ] || exit 2; exec gitleaks git . --staged --config "$config" --redact ;;
  tree) [ "$#" -eq 1 ] || exit 2; exec gitleaks dir . --config "$config" --redact ;;
  range) [ "$#" -eq 2 ] || exit 2; exec gitleaks git . --log-opts="-m $2" --config "$config" --redact ;;
  *) echo 'usage: run-gitleaks.sh staged | tree | range revision-range' >&2; exit 2 ;;
esac
