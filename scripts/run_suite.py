#!/usr/bin/env python3
"""
Test runner (CODE-026) — scripts/run.sh shu faylni `caffeinate -i` ichida chaqiradi.

  run.sh --suite <kz|xs|cb|all> --branch <b> --profile <s0|s1|…> [--no-wait] [-- pytest args]

1. Qulf  <asosiy>/.locks/<profile>.lock (pid): bir user'da bir vaqtda bitta run. Band → kutadi (--no-wait: chiqadi, kod 3).
   Eskirgan qulf (pid tirik emas) olinadi.
2. Worktree ../Smartup_Avto_run (s0; boshqa profil: ../Smartup_Avto_run_<profile>) — branch uchi `--detach` bilan
   olinadi; asosiy papkada branch almashtirilmaydi. .venv va .env — asosiy papkadan (nusxalanmaydi).
3. pytest → <asosiy>/test-results/runs/<YYYYMMDD-HHMM>_<suite>_<profile>/:
   junit.xml, allure-results/, traces/ (faqat yiqilganlar), pytest.log, summary.json, summary.md.
4. Telegram: scripts/tg_notify.py bilan qisqa xabar.
Chiqish kodi = pytest kodi (qulf band + --no-wait: 3; tayyorlash xatosi: 2).
"""
import argparse
import datetime
import html
import json
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))


def _git(cwd: str, *args: str) -> str:
    r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} ({cwd}): {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout.strip()


MAIN = os.path.dirname(_git(HERE, "rev-parse", "--path-format=absolute", "--git-common-dir"))
sys.path.insert(0, MAIN)
from config.shards import DEFAULT_PROFILE, SHARDS, shard  # noqa: E402

SUITES = {
    "kz":  ["tests/xtrade/kadry_zarplata"],
    "xs":  ["tests/xtrade/e2e_xarid_sotuv"],
    "cb":  ["tests/xtrade/client_bugs"],
    "all": ["tests/xtrade"],
}
LOCK_POLL_S = 15


def log(msg: str) -> None:
    print(f"[run {datetime.datetime.now():%H:%M:%S}] {msg}", flush=True)


# ---------------------------------------------------------------------------------------------------------------------
# QULF
# ---------------------------------------------------------------------------------------------------------------------
def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _lock_owner(path: str) -> tuple[int | None, str]:
    """(pid, tavsif) — fayl yo'q/o'qilmasa (None, '')."""
    try:
        with open(path, encoding="utf-8") as f:
            info = json.load(f)
        return int(info["pid"]), f"pid {info['pid']}, {info.get('suite')}/{info.get('branch')}, {info.get('started')}"
    except FileNotFoundError:
        return None, ""
    except (ValueError, KeyError, TypeError):
        return None, "buzilgan qulf fayli"


def acquire_lock(profile: str, wait: bool, meta: dict) -> str | None:
    """Qulfni oladi va yo'lini qaytaradi; band va wait=False bo'lsa None."""
    os.makedirs(os.path.join(MAIN, ".locks"), exist_ok=True)
    path = os.path.join(MAIN, ".locks", f"{profile}.lock")
    told = False
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            pid, desc = _lock_owner(path)
            if pid is None or not _pid_alive(pid):
                log(f"eskirgan qulf olinadi ({desc or 'bo`sh'}): {path}")
                try:
                    os.remove(path)
                except FileNotFoundError:
                    pass
                continue
            if not wait:
                log(f"RAD ETILDI: profil «{profile}» band ({desc}) — --no-wait, run boshlanmadi")
                return None
            if not told:
                log(f"profil «{profile}» band ({desc}) — bo'shashini kutaman (har {LOCK_POLL_S} s tekshiriladi)")
                told = True
            time.sleep(LOCK_POLL_S)
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"pid": os.getpid(), **meta}, f)
        return path


def release_lock(path: str) -> None:
    pid, _ = _lock_owner(path)
    if pid == os.getpid():
        os.remove(path)


# ---------------------------------------------------------------------------------------------------------------------
# WORKTREE
# ---------------------------------------------------------------------------------------------------------------------
def prepare_worktree(profile: str, branch: str) -> tuple[str, str]:
    """Worktree'ni `branch` uchiga detach qiladi. Qaytaradi: (yo'l, commit)."""
    wt = os.path.join(os.path.dirname(MAIN), "Smartup_Avto_run" + ("" if profile == DEFAULT_PROFILE else f"_{profile}"))
    sha = _git(MAIN, "rev-parse", "--verify", f"{branch}^{{commit}}")
    if not os.path.isdir(wt):
        _git(MAIN, "worktree", "add", "--detach", wt, sha)
    else:
        if os.path.realpath(_git(wt, "rev-parse", "--path-format=absolute", "--git-common-dir")) != \
                os.path.realpath(os.path.join(MAIN, ".git")):
            raise RuntimeError(f"{wt} bu repo worktree'i emas")
        _git(wt, "checkout", "--detach", "--force", sha)
        _git(wt, "clean", "-fd")          # faqat kuzatilmaydigan (ignore qilinmagan) qoldiqlar; test-results qoladi
    return wt, sha


# ---------------------------------------------------------------------------------------------------------------------
# ENV (.env asosiy papkadan o'qiladi — nusxalanmaydi; qiymatlar hech qayerga yozilmaydi)
# ---------------------------------------------------------------------------------------------------------------------
def build_env(profile: str, run_dir: str) -> dict:
    from dotenv import dotenv_values
    env = dict(os.environ)
    for k, v in dotenv_values(os.path.join(MAIN, ".env")).items():
        if v is not None and k not in env:
            env[k] = v
    env["QA_PROFILE"] = profile
    env["QA_TRACE_DIR"] = os.path.join(run_dir, "traces")
    env["HEADLESS"] = "1"                 # fon run'i — doim ko'rinmas
    if not env.get("TG_CHAT") and env.get("TELEGRAM_CHAT_ID"):
        env["TG_CHAT"] = env["TELEGRAM_CHAT_ID"]
    env["PYTHONUNBUFFERED"] = "1"
    return env


# ---------------------------------------------------------------------------------------------------------------------
# NATIJA
# ---------------------------------------------------------------------------------------------------------------------
COUNT_KEYS = ("passed", "failed", "xfailed", "xpassed", "skipped", "error")


def parse_log(log_path: str) -> tuple[dict | None, list[str]]:
    """pytest yakuniy qatoridan sonlar (None — qator yo'q) va `--durations` ro'yxati."""
    counts, durations, in_dur = None, [], False
    with open(log_path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.rstrip("\n")
            if re.match(r"=+ slowest .*durations =+", line):
                in_dur = True
                continue
            if in_dur:
                if re.match(r"\s*\d+\.\d+s\s+(call|setup|teardown)\s", line):
                    durations.append(line.strip())
                    continue
                if line.startswith("=") or line.startswith("("):
                    in_dur = line.startswith("(")
            m = re.match(r"=+ (.*) in [\d.]+s.*=+$", line)
            if m and re.search(r"\d+ (passed|failed|error|errors|skipped|xfailed|xpassed|deselected|warnings?)", m.group(1)):
                counts = dict.fromkeys(COUNT_KEYS, 0)
                for n, word in re.findall(r"(\d+) ([a-z]+)", m.group(1)):
                    word = "error" if word == "errors" else word
                    if word in counts:
                        counts[word] = int(n)
            elif re.match(r"=+ no tests ran in ", line):
                counts = dict.fromkeys(COUNT_KEYS, 0)
    return counts, durations


def parse_junit(path: str) -> tuple[dict, list[dict]]:
    """junit.xml → (sonlar, yiqilganlar [{nodeid, kind, message}]). xpassed bu yerda ajratilmaydi (log'dan olinadi)."""
    counts, failures = dict.fromkeys(COUNT_KEYS, 0), []
    for tc in ET.parse(path).getroot().iter("testcase"):
        cls, name = tc.get("classname", ""), tc.get("name", "")
        nodeid = f"{cls.replace('.', '/')}.py::{name}" if cls else name
        bad = [(k, el) for k in ("failure", "error") for el in tc.findall(k)]
        skipped = tc.find("skipped")
        if bad:
            kind, el = bad[0]
            counts["failed" if kind == "failure" else "error"] += 1
            text = (el.get("message") or "").strip() or (el.text or "").strip()
            first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
            failures.append({"nodeid": nodeid, "kind": kind, "message": first[:300]})
        elif skipped is not None:
            counts["xfailed" if skipped.get("type") == "pytest.xfail" else "skipped"] += 1
        else:
            counts["passed"] += 1
    return counts, failures


def fmt_dur(sec: float) -> str:
    sec = int(round(sec))
    h, m, s = sec // 3600, sec % 3600 // 60, sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def write_summary(run_dir: str, s: dict) -> None:
    with open(os.path.join(run_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=2)
    c = s["counts"]
    md = [
        f"# Run {s['run']} — {s['result']}",
        "",
        f"- **Suite / yo'llar:** {s['suite']} — `{' '.join(s['pytest_args'])}`",
        f"- **Branch / commit:** {s['branch']} @ `{s['commit'][:7]}`",
        f"- **Profil:** {s['profile']['name']} ({s['profile']['title']}: {s['profile']['user']} / filial {s['profile']['filial']})",
        f"- **Boshlanish / tugash:** {s['started']} → {s['finished']} (**{s['duration']}**)",
        f"- **Natija:** {c['passed']} passed / {c['failed']} failed / {c['xfailed']} xfailed / {c['xpassed']} xpassed / "
        f"{c['skipped']} skipped / {c['error']} error (pytest kodi {s['exit_code']}; sonlar manbai: {s['counts_source']})",
        f"- **Trace (faqat yiqilganlar):** {len(s['traces'])} ta" + (f" — `{s['run_dir']}/traces/`" if s["traces"] else ""),
        f"- **Fayllar:** `{s['run_dir']}/` → junit.xml, allure-results/, pytest.log, summary.json",
        "",
        f"## Yiqilganlar ({len(s['failures'])})",
    ]
    md += [f"- `{x['nodeid']}` ({x['kind']}) — {x['message']}" for x in s["failures"]] or ["yo'q"]
    md += ["", f"## Eng sekin {len(s['durations'])} ta (--durations=30)"]
    md += ["```", *s["durations"], "```"] if s["durations"] else ["yo'q"]
    if s.get("note"):
        md += ["", f"**Eslatma:** {s['note']}"]
    with open(os.path.join(run_dir, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")


def notify(s: dict, env: dict) -> str:
    """Telegram xabari (tg_notify.py). Qaytaradi: holat matni."""
    if not env.get("TELEGRAM_BOT_TOKEN") or not env.get("TG_CHAT"):
        return "yuborilmadi (.env da TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID yo'q)"
    c = s["counts"]
    icon = "✅" if s["exit_code"] == 0 else "❌"
    lines = [
        f"{icon} <b>Run {html.escape(s['suite'])}</b> · {html.escape(s['branch'])}@{s['commit'][:7]} · profil {s['profile']['name']}",
        f"✅ {c['passed']}  ❌ {c['failed'] + c['error']}  ⚠️ xfail {c['xfailed']}  xpass {c['xpassed']}  skip {c['skipped']}",
        f"⏱ {s['duration']} · yiqilganlar: {len(s['failures'])}",
    ]
    lines += [f"• {html.escape(x['nodeid'].split('/')[-1])}" for x in s["failures"][:10]]
    lines.append(f"<code>{html.escape(s['run'])}/summary.md</code>")
    r = subprocess.run([sys.executable, os.path.join(HERE, "tg_notify.py"), "send"], input="\n".join(lines).encode(),
                       capture_output=True, env=env, timeout=60)
    msg_id = r.stdout.decode().strip()
    return f"yuborildi (message_id {msg_id})" if msg_id else "yuborilmadi (tg_notify javob bermadi)"


# ---------------------------------------------------------------------------------------------------------------------
def main() -> int:
    argv = sys.argv[1:]
    extra = []
    if "--" in argv:
        i = argv.index("--")
        argv, extra = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser(prog="run.sh", description="Test run alohida worktree'da (CODE-026)")
    ap.add_argument("--suite", required=True, choices=sorted(SUITES))
    ap.add_argument("--branch", required=True)
    ap.add_argument("--profile", default=DEFAULT_PROFILE, choices=sorted(SHARDS))
    ap.add_argument("--no-wait", action="store_true", help="profil band bo'lsa kutmasdan chiqadi (kod 3)")
    a = ap.parse_args(argv)

    started = datetime.datetime.now()
    lock = acquire_lock(a.profile, not a.no_wait,
                        {"suite": a.suite, "branch": a.branch, "started": f"{started:%Y-%m-%d %H:%M:%S}"})
    if lock is None:
        return 3
    try:
        started = datetime.datetime.now()          # kutishdan keyin
        run = f"{started:%Y%m%d-%H%M}_{a.suite}_{a.profile}"
        run_dir = os.path.join(MAIN, "test-results", "runs", run)
        n = 1
        while os.path.exists(run_dir):             # bir daqiqada ikki run
            n += 1
            run_dir = os.path.join(MAIN, "test-results", "runs", f"{run}-{n}")
        run = os.path.basename(run_dir)
        os.makedirs(run_dir)
        wt, sha = prepare_worktree(a.profile, a.branch)
        env = build_env(a.profile, run_dir)

        # `--` dan keyin test yo'li berilsa — suite yo'llari o'rniga shular yuradi
        paths = [] if any(x.startswith("tests/") for x in extra) else SUITES[a.suite]
        pytest_args = [*paths, *extra]
        cmd = [os.path.join(MAIN, ".venv", "bin", "python"), "-m", "pytest", *pytest_args,
               "--profile", a.profile, f"--junitxml={os.path.join(run_dir, 'junit.xml')}",
               f"--alluredir={os.path.join(run_dir, 'allure-results')}",
               f"--output={os.path.join(run_dir, 'pw-output')}", "--durations=30", "-rA"]
        log(f"run {run}: {a.branch}@{sha[:7]}, profil {a.profile}, worktree {wt}")
        log(f"pytest {' '.join(pytest_args)}  → {run_dir}/pytest.log")
        log_path = os.path.join(run_dir, "pytest.log")
        with open(log_path, "w", encoding="utf-8") as lf:
            code = subprocess.run(cmd, cwd=wt, env=env, stdout=lf, stderr=subprocess.STDOUT).returncode
        finished = datetime.datetime.now()

        log_counts, durations = parse_log(log_path)
        junit = os.path.join(run_dir, "junit.xml")
        failures, note = [], ""
        if os.path.exists(junit):
            junit_counts, failures = parse_junit(junit)
        else:
            junit_counts, note = None, "junit.xml yozilmadi — pytest boshlanmagan (pytest.log ga qarang)"
        counts = log_counts or junit_counts or dict.fromkeys(COUNT_KEYS, 0)
        if log_counts is None:
            note = (note + "; " if note else "") + "pytest yakuniy qatori topilmadi"
        tdir = os.path.join(run_dir, "traces")
        sh = shard(a.profile)
        s = {
            "run": run, "run_dir": os.path.relpath(run_dir, MAIN), "suite": a.suite, "pytest_args": pytest_args,
            "branch": a.branch, "commit": sha,
            "profile": {k: sh[k] for k in ("name", "title", "user", "filial")},
            "started": f"{started:%Y-%m-%d %H:%M:%S}", "finished": f"{finished:%Y-%m-%d %H:%M:%S}",
            "duration": fmt_dur((finished - started).total_seconds()),
            "duration_s": round((finished - started).total_seconds()),
            "exit_code": code, "result": "PASSED" if code == 0 else "FAILED",
            "counts": counts, "counts_source": "pytest.log" if log_counts else "junit.xml" if junit_counts else "yo'q",
            "failures": failures, "durations": durations,
            "traces": sorted(os.listdir(tdir)) if os.path.isdir(tdir) else [], "note": note,
        }
        s["telegram"] = notify(s, env)
        write_summary(run_dir, s)
        c = counts
        log(f"tugadi ({s['duration']}): {c['passed']} passed / {c['failed']} failed / {c['xfailed']} xfailed / "
            f"{c['xpassed']} xpassed / {c['skipped']} skipped / {c['error']} error; telegram: {s['telegram']}")
        log(f"natija: {run_dir}/summary.md")
        return code
    except RuntimeError as e:
        log(f"XATO (run tayyorlanmadi): {e}")
        return 2
    finally:
        release_lock(lock)


if __name__ == "__main__":
    sys.exit(main())
