#!/usr/bin/env python3
"""
Test runner (CODE-026) — scripts/run.sh shu faylni `caffeinate -i` ichida chaqiradi.

  run.sh --suite <kz|kz_server|kz_bug|kz_cash|xs|cb|all> --branch <b> --profile <s0|s1|…> [--no-wait] [--affected [--base <ref>]] [-- pytest args]

  --affected (CODE-027): suite ichidan faqat o'zgarish ta'sir qiladigan testlar (scripts/affected.py, sababi bilan);
             --base — solishtirish asosi (default HEAD~1, ya'ni branch uchidagi oxirgi commit); --head — o'zgarish
             oxiri (default branch uchi; berilsa ham testlar branch uchida yuradi). Tanlov izohi
             summary.md boshida. Ta'sirlangan test bo'lmasa pytest yurmaydi (natija «NO TESTS», kod 0).

1. Qulf  <asosiy>/.locks/<profile>.lock (pid): bir user'da bir vaqtda bitta run. Band → kutadi (--no-wait: chiqadi, kod 3).
   Eskirgan qulf (pid tirik emas) olinadi.
2. Worktree ../Smartup_Avto_run (s0; boshqa profil: ../Smartup_Avto_run_<profile>) — branch uchi `--detach` bilan
   olinadi; asosiy papkada branch almashtirilmaydi. .venv va .env — asosiy papkadan (nusxalanmaydi).
3. pytest → <asosiy>/test-results/runs/<YYYYMMDD-HHMM>_<suite>_<profile>/:
   junit.xml, allure-results/, traces/ (faqat yiqilganlar), pytest.log, summary.json, summary.md.
4. Telegram: scripts/tg_notify.py bilan qisqa xabar.
Chiqish kodi = pytest kodi (qulf band + --no-wait: 3; tayyorlash xatosi: 2).
Parallel (CODE-053): `-- -n N` (pytest-xdist) — worker'lar pool user'lari bilan (config/shards.py WORKER_POOLS:
   s1 → s1, s1b, s1c); har worker profili qulflanadi va .env da tekshiriladi; --dist berilmasa loadgroup (conftest.py).
Uyqu: `caffeinate -i -w <pid>` — faqat shu jarayon tirikligida Mac uxlamaydi.
To'xtatish (SIGTERM/SIGINT, masalan localagent «⏹»): pytest'ga SIGINT beriladi, summary «STOPPED» bilan yoziladi.
"""
import argparse
import datetime
import html
import json
import os
import re
import signal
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
import zaxira  # noqa: E402  (scripts/ — sys.path[0])
from config.shards import (DEFAULT_PROFILE, SHARDS, ShardConfigError, shard, shard_credentials,  # noqa: E402
                           worker_profile)

SUITES = {
    "kz":  ["tests/xtrade/kadry_zarplata"],
    # CODE-092: Кадры ikki to'plam — bir xil yo'l, marker bo'yicha ajratiladi (SUITE_PYTEST_ARGS)
    "kz_server": ["tests/xtrade/kadry_zarplata"],     # known_bug ham, cash_blocked ham YO'Q: toza smoke, e2e, unit
    "kz_bug":    ["tests/xtrade/kadry_zarplata"],     # known_bug markerli hammasi (bugs/ + smoke'dagi xfail'lar)
    "kz_cash":   ["tests/xtrade/kadry_zarplata"],     # CODE-096: cash_blocked (TASK-2101) — tuzalgach alohida run
    "xs":  ["tests/xtrade/e2e_xarid_sotuv"],
    "cb":  ["tests/xtrade/client_bugs"],
    "all": ["tests/xtrade"],
}
SUITE_PYTEST_ARGS = {"kz_server": ["-m", "not known_bug and not cash_blocked"], "kz_bug": ["-m", "known_bug"],
                     "kz_cash": ["-m", "cash_blocked"]}
LOCK_POLL_S = 15
STOP_GRACE_S = 60            # to'xtatishda pytest yakunlashiga (teardown, junit) beriladigan vaqt

_child: subprocess.Popen | None = None      # pytest jarayoni (alohida sessiyada)
_stop_at: float | None = None               # to'xtatish so'ralgan vaqt


def _on_stop(signum, _frame) -> None:
    """SIGTERM/SIGINT: pytest yurayotgan bo'lsa — unga SIGINT (yumshoq), aks holda darhol chiqish (qulf finally'da)."""
    global _stop_at
    if _child is not None and _child.poll() is None:
        if _stop_at is None:
            _stop_at = time.time()
            log(f"to'xtatish so'raldi (signal {signum}) — pytest'ga SIGINT")
            _child.send_signal(signal.SIGINT)     # faqat pytest'ga: guruhga berilsa Playwright drayveri ham o'ladi
        return
    raise SystemExit(128 + signum)


def run_pytest(cmd: list[str], cwd: str, env: dict, lf) -> int:
    """pytest alohida sessiyada (to'xtatish signali unga faqat _on_stop orqali boradi)."""
    global _child
    _child = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=lf, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        while True:
            try:
                return _child.wait(timeout=1)
            except subprocess.TimeoutExpired:
                if _stop_at is not None and time.time() - _stop_at > STOP_GRACE_S:
                    log(f"pytest {STOP_GRACE_S} s da to'xtamadi — majburan o'chiriladi")
                    os.killpg(_child.pid, signal.SIGKILL)
                    return _child.wait()
    finally:
        if _child.poll() is None:            # kutilmagan chiqish — pytest yetim qolmasin
            os.killpg(_child.pid, signal.SIGKILL)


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
def xdist_workers(extra: list[str]) -> int:
    """`-- -n N` / `-nN` / `--numprocesses N|=N` dan worker soni (0 — xdist yo'q). «auto/logical» qabul qilinmaydi:
    har worker'ga alohida user kerak (CODE-053)."""
    n = None
    for i, x in enumerate(extra):
        if x in ("-n", "--numprocesses"):
            n = extra[i + 1] if i + 1 < len(extra) else ""
        elif x.startswith("--numprocesses="):
            n = x.split("=", 1)[1]
        elif re.fullmatch(r"-n\d+", x):
            n = x[2:]
    if n is None:
        return 0
    if not n.isdigit():
        raise ShardConfigError(f"-n «{n}»: worker soni aniq son bo'lsin (har worker — alohida user, CODE-053)")
    return int(n)


def worker_profiles(profile: str, workers: int) -> list[str]:
    """Run ishlatadigan profillar: xdist'siz — [profile]; -n N — pool'dan N ta (yetmasa ShardConfigError)."""
    return [worker_profile(profile, f"gw{i}") for i in range(workers)] if workers else [profile]


def load_env(profile: str, profiles: list[str] | None = None) -> dict:
    """Jarayon env'i + asosiy papkadagi .env. Profil (va -n bo'lsa har worker profili) login/paroli yo'q bo'lsa —
    ShardConfigError (run boshlanmaydi)."""
    from dotenv import dotenv_values
    env = dict(os.environ)
    for k, v in dotenv_values(os.path.join(MAIN, ".env")).items():
        if v is not None and k not in env:
            env[k] = v
    env["QA_PROFILE"] = profile
    saved = dict(os.environ)
    os.environ.update(env)
    try:
        for p in profiles or [profile]:
            shard_credentials(p)
    finally:
        os.environ.clear()
        os.environ.update(saved)
    return env


def build_env(env: dict, run_dir: str) -> dict:
    env = dict(env)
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


_STOP_RE = re.compile(r"^!+ (?:[\w.]+\.)?(?:Interrupted|Exit): (.*?) !+$")


def stop_reason(log_path: str) -> str:
    """pytest erta to'xtagan bo'lsa sababi (session.shouldstop / pytest.exit — «!!! Interrupted: … !!!»), aks holda ''.
    CODE-060: sessiya 2-marta uzilsa sabab «server/sessiya: …»; CODE-066: «login to'xtatdi …»."""
    with open(log_path, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = _STOP_RE.match(line.strip())
            if m:
                return m.group(1)
    return ""


def parse_junit(path: str) -> tuple[dict, list[dict], dict, dict]:
    """junit.xml → (sonlar, yiqilganlar [{nodeid, kind, message}], {fayl: soniya}, {fayl: «8 passed, 1 failed»}).
    xpassed bu yerda ajratilmaydi (log'dan olinadi). Fayl bo'yicha vaqt/natija — affected.py bahosi uchun."""
    counts, failures = dict.fromkeys(COUNT_KEYS, 0), []
    f_dur: dict[str, float] = {}
    f_res: dict[str, dict] = {}

    def _file(path_: str, key: str, sec: float) -> None:
        f_dur[path_] = f_dur.get(path_, 0.0) + sec
        f_res.setdefault(path_, {})[key] = f_res.get(path_, {}).get(key, 0) + 1

    for tc in ET.parse(path).getroot().iter("testcase"):
        cls, name = tc.get("classname", ""), tc.get("name", "")
        nodeid = f"{cls.replace('.', '/')}.py::{name}" if cls else name
        fpath = f"{cls.replace('.', '/')}.py" if cls else name
        try:
            sec = float(tc.get("time") or 0)
        except ValueError:
            sec = 0.0
        bad = [(k, el) for k in ("failure", "error") for el in tc.findall(k)]
        skipped = tc.find("skipped")
        if bad:
            kind, el = bad[0]
            counts["failed" if kind == "failure" else "error"] += 1
            _file(fpath, "failed" if kind == "failure" else "error", sec)
            text = (el.get("message") or "").strip() or (el.text or "").strip()
            first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
            failures.append({"nodeid": nodeid, "kind": kind, "message": first[:300]})
        elif skipped is not None:
            key = "xfailed" if skipped.get("type") == "pytest.xfail" else "skipped"
            counts[key] += 1
            _file(fpath, key, sec)
        else:
            counts["passed"] += 1
            _file(fpath, "passed", sec)
    results = {f: ", ".join(f"{n} {k}" for k, n in r.items()) for f, r in f_res.items()}
    return counts, failures, {f: round(v, 1) for f, v in f_dur.items()}, results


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
        *([s["selection"]["markdown"]] if s.get("selection") else []),
        "## Natija",
        "",
        f"- **Suite / yo'llar:** {s['suite']} — `{' '.join(s['pytest_args'])}`",
        f"- **Branch / commit:** {s['branch']} @ `{s['commit'][:7]}`",
        f"- **Profil:** {s['profile']['name']} ({s['profile']['title']}: {s['profile']['user']} / filial {s['profile']['filial']})",
        *([f"- **xdist worker'lari:** {', '.join(s['workers'])}"] if s.get("workers") else []),
        f"- **Boshlanish / tugash:** {s['started']} → {s['finished']} (**{s['duration']}**)",
        f"- **Natija:** {c['passed']} passed / {c['failed']} failed / {c['xfailed']} xfailed / {c['xpassed']} xpassed / "
        f"{c['skipped']} skipped / {c['error']} error (pytest kodi {s['exit_code']}; sonlar manbai: {s['counts_source']})",
        f"- **Trace (faqat yiqilganlar):** {len(s['traces'])} ta" + (f" — `{s['run_dir']}/traces/`" if s["traces"] else ""),
        f"- **Telegram:** {s['telegram']}",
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
    icon = "⏹" if s["result"] == "STOPPED" else "✅" if s["exit_code"] == 0 else "❌"
    lines = [
        f"{icon} <b>Run {html.escape(s['suite'])}</b>{' — TO`XTATILDI' if s['result'] == 'STOPPED' else ''} · {html.escape(s['branch'])}@{s['commit'][:7]} · profil {s['profile']['name']}",
        f"✅ {c['passed']}  ❌ {c['failed'] + c['error']}  ⚠️ xfail {c['xfailed']}  xpass {c['xpassed']}  skip {c['skipped']}",
        f"⏱ {s['duration']} · yiqilganlar: {len(s['failures'])}",
    ]
    if s.get("selection"):
        sel = s["selection"]
        lines.insert(1, f"🎯 affected: {len(sel['selected'])}/{sel['total_tests']} fayl" + (" (to'liq)" if sel["full"] else ""))
    lines += [f"• {html.escape(x['nodeid'].split('/')[-1])}" for x in s["failures"][:10]]
    lines.append(f"<code>{html.escape(s['run'])}/summary.md</code>")
    r = subprocess.run([sys.executable, os.path.join(HERE, "tg_notify.py"), "send"], input="\n".join(lines).encode(),
                       capture_output=True, env=env, timeout=60)
    msg_id = r.stdout.decode().strip()
    return f"yuborildi (message_id {msg_id})" if msg_id else "yuborilmadi (tg_notify javob bermadi)"


def select_affected(wt: str, base: str, scope: list[str], head: str | None = None) -> dict:
    """scripts/affected.py ni worktree holatida (branch uchi) ishga tushiradi. Xato → RuntimeError (run boshlanmaydi)."""
    cmd = [sys.executable, os.path.join(HERE, "affected.py"), "--base", base, "--scope", *scope, "--json"]
    if head:
        cmd += ["--head", head]
    r = subprocess.run(cmd, cwd=wt, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"affected.py: {(r.stderr or r.stdout).strip()[:500]}")
    return json.loads(r.stdout)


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
    ap.add_argument("--affected", action="store_true", help="faqat o'zgarish ta'sir qiladigan testlar (affected.py)")
    ap.add_argument("--base", default="HEAD~1", help="--affected uchun solishtirish asosi (default HEAD~1)")
    ap.add_argument("--head", default=None, help="--affected: o'zgarish oxiri (default — branch uchi). Berilsa tanlov "
                    "<base>..<head> bo'yicha, testlar esa baribir branch uchida yuradi (eski commit ta'sirini tekshirish)")
    a = ap.parse_args(argv)
    if a.affected and any(x.startswith("tests/") for x in extra):
        ap.error("--affected bilan test yo'li berilmaydi (tanlovni skript qiladi)")

    try:
        profiles = worker_profiles(a.profile, xdist_workers(extra))
        base_env = load_env(a.profile, profiles)
    except ShardConfigError as e:
        log(f"XATO (run boshlanmadi): {e}")
        return 2
    signal.signal(signal.SIGTERM, _on_stop)
    signal.signal(signal.SIGINT, _on_stop)
    # Run (va qulf kutish) vaqtida Mac uxlamaydi; jarayon tugashi bilan caffeinate o'zi chiqadi.
    try:
        subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e:
        log(f"caffeinate ishga tushmadi ({e}) — run davom etadi, Mac uxlab qolishi mumkin")
    started = datetime.datetime.now()
    locks = []                                     # -n N: har worker user'i qulflanadi (1 user = 1 sessiya)
    for p in profiles:
        lock = acquire_lock(p, not a.no_wait,
                            {"suite": a.suite, "branch": a.branch, "started": f"{started:%Y-%m-%d %H:%M:%S}",
                             **({"run_profile": a.profile} if p != a.profile else {})})
        if lock is None:
            for held in locks:
                release_lock(held)
            return 3
        locks.append(lock)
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
        env = build_env(base_env, run_dir)

        # `--` dan keyin test yo'li berilsa — suite yo'llari o'rniga shular yuradi
        paths = [] if any(x.startswith("tests/") for x in extra) else SUITES[a.suite]
        selection = None
        if a.affected:
            selection = select_affected(wt, a.base, SUITES[a.suite], a.head)
            paths = [x for x in selection["args"] if os.path.exists(os.path.join(wt, x))]
            if len(paths) != len(selection["args"]):
                gone = sorted(set(selection["args"]) - set(paths))
                log(f"--affected: branch uchida yo'q yo'llar tashlab ketildi: {gone}")
            log(f"--affected ({a.base}..{a.head or sha[:7]}): {len(selection['selected'])}/{selection['total_tests']} test fayl"
                + (" — TO'LIQ RUN" if selection["full"] else ""))
        pytest_args = [*paths, *SUITE_PYTEST_ARGS.get(a.suite, []), *extra]
        cmd = [os.path.join(MAIN, ".venv", "bin", "python"), "-m", "pytest", *pytest_args,
               "--profile", a.profile, f"--junitxml={os.path.join(run_dir, 'junit.xml')}",
               f"--alluredir={os.path.join(run_dir, 'allure-results')}",
               f"--output={os.path.join(run_dir, 'pw-output')}", "--durations=30", "-rA"]
        log(f"run {run}: {a.branch}@{sha[:7]}, profil {a.profile}, worktree {wt}")
        log(f"pytest {' '.join(pytest_args)}  → {run_dir}/pytest.log")
        log_path = os.path.join(run_dir, "pytest.log")
        with open(log_path, "w", encoding="utf-8") as lf:
            if a.affected and not paths:
                lf.write("--affected: ta'sirlangan test yo'q — pytest yurgizilmadi\n")
                code = 0
            else:
                code = run_pytest(cmd, wt, env, lf)
        finished = datetime.datetime.now()

        log_counts, durations = parse_log(log_path)
        junit = os.path.join(run_dir, "junit.xml")
        failures, note, file_durations, file_results = [], "", {}, {}
        no_tests = a.affected and not paths
        if os.path.exists(junit):
            junit_counts, failures, file_durations, file_results = parse_junit(junit)
        elif no_tests:
            junit_counts, note = dict.fromkeys(COUNT_KEYS, 0), "--affected: ta'sirlangan test yo'q — pytest yurgizilmadi"
        else:
            junit_counts, note = None, "junit.xml yozilmadi — pytest boshlanmagan (pytest.log ga qarang)"
        counts = log_counts or junit_counts or dict.fromkeys(COUNT_KEYS, 0)
        if log_counts is None and not no_tests:
            with open(log_path, encoding="utf-8", errors="replace") as lf:
                err = next((ln.strip() for ln in lf if ln.startswith(("ERROR", "E  "))), "")
            note = (note + "; " if note else "") + "pytest yakuniy qatori topilmadi" + (f": {err[:300]}" if err else "")
        stop = stop_reason(log_path)
        if stop:
            note = (note + "; " if note else "") + f"pytest to'xtadi: {stop}"
        if _stop_at is not None:
            note = (note + "; " if note else "") + "run to'xtatildi (SIGTERM/SIGINT) — natija to'liq emas"
        tdir = os.path.join(run_dir, "traces")
        sh = shard(a.profile)
        s = {
            "run": run, "run_dir": os.path.relpath(run_dir, MAIN), "suite": a.suite, "pytest_args": pytest_args,
            "branch": a.branch, "commit": sha,
            "profile": {k: sh[k] for k in ("name", "title", "user", "filial")},
            "workers": [f"gw{i}={p} ({shard(p)['user']})" for i, p in enumerate(profiles)] if len(profiles) > 1
                       or xdist_workers(extra) else [],
            "started": f"{started:%Y-%m-%d %H:%M:%S}", "finished": f"{finished:%Y-%m-%d %H:%M:%S}",
            "duration": fmt_dur((finished - started).total_seconds()),
            "duration_s": round((finished - started).total_seconds()),
            "exit_code": code, "result": "NO TESTS" if no_tests else "STOPPED" if _stop_at else "PASSED" if code == 0 else "FAILED",
            "counts": counts, "counts_source": "pytest.log" if log_counts else "junit.xml" if junit_counts else "yo'q",
            "failures": failures, "durations": durations,
            "traces": sorted(os.listdir(tdir)) if os.path.isdir(tdir) else [], "note": note,
            "file_durations": file_durations, "file_results": file_results,
            "selection": selection,
        }
        s["telegram"] = notify(s, env)
        write_summary(run_dir, s)
        try:    # CODE-121: kichik natija fayllari test-results/ dan tashqariga (zaxira.py)
            copied = zaxira.backup_run(run_dir) + zaxira.backup_api()
            log(f"zaxira: {len(copied)} fayl → {zaxira.DEST}")
        except OSError as e:    # zaxira xatosi run natijasini o'zgartirmaydi, lekin yashirilmaydi
            log(f"DIQQAT: zaxira olinmadi: {e}")
        c = counts
        log(f"tugadi ({s['duration']}): {c['passed']} passed / {c['failed']} failed / {c['xfailed']} xfailed / "
            f"{c['xpassed']} xpassed / {c['skipped']} skipped / {c['error']} error; telegram: {s['telegram']}")
        log(f"natija: {run_dir}/summary.md")
        return code
    except RuntimeError as e:
        log(f"XATO (run tayyorlanmadi): {e}")
        return 2
    finally:
        for held in locks:
            release_lock(held)


if __name__ == "__main__":
    sys.exit(main())
