#!/bin/bash
# Test runner (CODE-026, macOS): run alohida worktree'da yuradi — asosiy papkada branch almashtirilmaydi.
#   scripts/run.sh --suite <kz|kz_server|kz_bug|kz_cash|xs|cb|all> --branch <b> --profile <s0|s1|…> [--no-wait] [--affected [--base <ref>]] [-- pytest args]
# Run paytida Mac uxlamaydi (run_suite.py o'zi `caffeinate -i -w <pid>` ochadi; run tugashi bilan odatiy holat).
# Natija: test-results/runs/<vaqt>_<suite>_<profile>/summary.md
set -u
SELF="$(cd "$(dirname "$0")" && pwd)"
# Asosiy papka (worktree'dan chaqirilsa ham): umumiy .git ning otasi
MAIN="$(cd "$(git -C "$SELF" rev-parse --path-format=absolute --git-common-dir)/.." && pwd)"
exec "$MAIN/.venv/bin/python" "$SELF/run_suite.py" "$@"
