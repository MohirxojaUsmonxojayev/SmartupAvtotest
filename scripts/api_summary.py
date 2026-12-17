"""API run xulosasi (CODE-040): junit.xml → summary.md. Chaqiruv: scripts/run_api.sh ichidan.
A (smoke/auth) va B (kontrakt) natijalari alohida sanaladi — fayl nomi bo'yicha (test_api_smoke_* / test_api_export_*)."""
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

KEYS = ("passed", "failed", "skipped", "xfailed", "error")
GROUPS = (("A — smoke (auth)", "test_api_smoke"), ("B — kontrakt ($export)", "test_api_export"),
          ("C — round-trip + UI", "test_api_ref_roundtrip"), ("D — negativ", "test_api_ref_negative"),
          ("E — hujjat zanjiri + UI", "test_api_doc_chain"), ("F — ombor hujjatlari + UI forma", "test_api_warehouse"),
          ("G — moliya, logistika, vizit + UI forma", "test_api_finance"),
          ("H — jihozlar va qolgan export'lar", "test_api_equipment"))


def _outcome(case: ET.Element) -> tuple[str, str]:
    if case.find("failure") is not None:
        return "failed", case.find("failure").get("message") or ""
    if case.find("error") is not None:
        return "error", case.find("error").get("message") or ""
    skipped = case.find("skipped")
    if skipped is not None:
        return ("xfailed" if skipped.get("type") == "pytest.xfail" else "skipped"), skipped.get("message") or ""
    return "passed", ""


def main(run_dir: str, exit_code: str, started: str) -> None:
    run = Path(run_dir)
    junit = run / "junit.xml"
    total = dict.fromkeys(KEYS, 0)
    groups = {title: dict.fromkeys(KEYS, 0) for title, _ in GROUPS}
    notes = {"failed": [], "error": [], "skipped": []}
    seconds = 0.0
    if junit.exists():
        for case in ET.parse(junit).getroot().iter("testcase"):
            outcome, message = _outcome(case)
            total[outcome] += 1
            seconds += float(case.get("time") or 0)
            for title, marker in GROUPS:
                if marker in (case.get("classname") or ""):
                    groups[title][outcome] += 1
            if outcome in notes:
                notes[outcome].append(f"- `{case.get('name')}` — {message.splitlines()[0][:300] if message else ''}")
    git = lambda *a: subprocess.run(("git", *a), capture_output=True, text=True).stdout.strip()   # noqa: E731
    fmt = lambda c: " / ".join(f"{c[k]} {k}" for k in KEYS)                                      # noqa: E731
    status = "PASSED" if exit_code == "0" else "FAILED" if junit.exists() else "BOSHLANMADI"
    lines = [
        f"# API run {run.name} — {status}", "",
        f"- **Buyruq:** `.venv/bin/python -m pytest tests/xtrade/api_tests -m api` (pytest kodi {exit_code})",
        f"- **Branch / commit:** {git('branch', '--show-current')} @ `{git('rev-parse', '--short', 'HEAD')}`"
        + (" (+ commit qilinmagan o'zgarishlar)" if git("status", "--porcelain", "--untracked-files=no") else ""),
        f"- **Boshlanish / tugash:** {started} → {datetime.now():%Y-%m-%d %H:%M:%S} (testlar: {seconds:.1f}s)",
        f"- **Jami:** {fmt(total)}",
    ]
    lines += [f"- **{title}:** {fmt(c)}" for title, c in groups.items()]
    lines += [f"- **Fayllar:** `{run}/` → junit.xml, pytest.log, allure-results/, api_contract_diff.json", ""]
    for key, title in (("failed", "Yiqilganlar"), ("error", "Error"), ("skipped", "Skip (sababi)")):
        lines += [f"## {title} ({len(notes[key])})", *(notes[key] or ["yo'q"]), ""]
    if not junit.exists():
        lines += ["junit.xml yozilmadi — pytest boshlanmagan, `pytest.log` ga qarang.", ""]
    (run / "summary.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:4])
