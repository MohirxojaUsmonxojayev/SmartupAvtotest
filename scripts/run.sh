#!/bin/bash
# Test runner (CODE-026, macOS): run alohida worktree'da yuradi — asosiy papkada branch almashtirilmaydi.
#   scripts/run.sh --suite <kz|xs|cb|all> --branch <b> --profile <s0|s1|…> [--no-wait] [-- pytest args]
# caffeinate -i: run paytida Mac uxlamaydi. Natija: test-results/runs/<vaqt>_<suite>_<profile>/summary.md
set -u
SELF="$(cd "$(dirname "$0")" && pwd)"
# Asosiy papka (worktree'dan chaqirilsa ham): umumiy .git ning otasi
MAIN="$(cd "$(git -C "$SELF" rev-parse --path-format=absolute --git-common-dir)/.." && pwd)"
exec caffeinate -i "$MAIN/.venv/bin/python" "$SELF/run_suite.py" "$@"
