#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
if ! command -v gitleaks >/dev/null 2>&1; then
  echo 'run-gitleaks: gitleaks binary is missing' >&2
  exit 1
fi
case "${1:-}" in
  staged) [ "$#" -eq 1 ] || exit 2; exec gitleaks git . --staged --config "$root/.gitleaks.toml" --redact ;;
  tree) [ "$#" -eq 1 ] || exit 2; exec gitleaks dir . --config "$root/.gitleaks.toml" --redact ;;
  range) [ "$#" -eq 2 ] || exit 2; exec gitleaks git . --log-opts="$2" --config "$root/.gitleaks.toml" --redact ;;
  *) echo 'usage: run-gitleaks.sh staged | tree | range revision-range' >&2; exit 2 ;;
esac
