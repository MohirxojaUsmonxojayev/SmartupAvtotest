#!/bin/bash
# API testlar runner'i (CODE-040) — shu worktree'da (Smartup_Avto_api, branch api-tests), brauzersiz.
#   scripts/run_api.sh [pytest args]
# Umumiy runner (scripts/run.sh, ../Smartup_Avto_run) ISHLATILMAYDI. Telegram xabari yo'q.
# Natija: test-results/runs/<YYYYMMDD_HHMM>_api/summary.md (+ junit.xml, pytest.log, allure-results/, api_contract_diff.json)
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 2
RUN="test-results/runs/$(date +%Y%m%d_%H%M)_api"
mkdir -p "$RUN"
export HEADLESS=1     # round-trip testlaridagi UI tekshiruvi ko'rinmas brauzerda
START="$(date '+%Y-%m-%d %H:%M:%S')"
.venv/bin/python -m pytest tests/xtrade/api_tests -m api \
    --junitxml="$RUN/junit.xml" --alluredir="$RUN/allure-results" -o addopts="-v -p config.pytest_profile" -rfEsxX "$@" > "$RUN/pytest.log" 2>&1
CODE=$?
[ -f test-results/api_contract_diff.json ] && cp test-results/api_contract_diff.json "$RUN/"
.venv/bin/python scripts/api_summary.py "$RUN" "$CODE" "$START"
[ -f test-results/api_calls.json ] && cp test-results/api_calls.json "$RUN/"
[ -f test-results/api_throttle.json ] && mv test-results/api_throttle.json "$RUN/"   # CODE-058: mqpf so'rovlari soni
if [ -f "$RUN/api_throttle.json" ]; then   # CODE-058-fix: throttle soni summary'da
    echo "- **Throttle (mqpf):** $(.venv/bin/python -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["requests"], "so‘rov, 429 kutish", d["waits_429"])' "$RUN/api_throttle.json")" >> "$RUN/summary.md"
else
    echo "- **Throttle (mqpf):** so'rov yo'q" >> "$RUN/summary.md"
fi
PARTIAL=""; [ $# -gt 0 ] && PARTIAL="--partial"   # CODE-058-fix: -k/fayl bilan run → run'ga kirmagan endpointlar saqlanadi
.venv/bin/python scripts/api_coverage.py "$RUN" $PARTIAL >> "$RUN/summary.md"   # CODE-046: test-results/api_qamrov.json
cat "$RUN/summary.md"
exit $CODE
