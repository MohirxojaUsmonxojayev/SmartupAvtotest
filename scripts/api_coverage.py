"""API qamrovi (CODE-046): 63 endpoint × testlar → test-results/api_qamrov.json (+ run papkasiga nusxa).
Chaqiruv: scripts/run_api.sh ichidan — `python scripts/api_coverage.py <run_dir> [--partial] [--base FILE] [--no-run-copy]`.
  --partial (CODE-058-fix): run `-k`/fayl bilan yurgan — faqat shu run'da testi bo'lgan endpointlar yangilanadi, qolganlari
    oldingi holatda (--base yoki test-results/api_qamrov.json dan) manba run'i bilan saqlanadi; o'zgarishlar summary'ga chiqadi.
    To'liq run (--partial yo'q) — fayl to'liq qayta quriladi.
  --no-run-copy — run papkasidagi api_qamrov.json nusxasi yozilmaydi (eski run'dan qayta tiklashda artefaktni buzmaslik uchun).
  Har qatorda manba_run (holat qaysi run'dan olingan).
Manba: tests/xtrade/api_tests/spec/endpoints_spec.json (63 endpoint), test-results/api_calls.json (coverage_rec: test → chaqirilgan
path'lar, solishtirilgan maydonlar, UI darajasi), <run_dir>/junit.xml (natija).

Qoidalar:
  - resurs = path'ning `$` gacha qismi (masalan /b/anor/mxsx/mkw/movement). Import/change_status/export bir resursga tegishli.
  - endpoint'ning ASOSIY testlari: shu resursning importi yoki change_status'ini chaqirgan testlar; export uchun qo'shimcha —
    export'ni o'zi chaqirgan testlar (kontrakt, yordamchi). Smoke (401/404) testlari hisoblanmaydi.
    Skip bo'lgan (so'rov yubormagan) test — nodeid'da endpoint nomi yoki test nomida qamrov xaritasi (SKIP_MAP) bo'yicha.
  - TO'LIQ ZANJIR (CODE-048-fix): bitta test faylidagi passed, negativ bo'lmagan testlar (fixture chaqiruvlari birinchi testga
    yoziladi — shuning uchun fayl bo'yicha birlashtiriladi) birgalikda resursning importi + export'i + change_status'i (resursda
    bo'lsa) va UI (ro'yxat yoki forma) ni qamraydi. Export-only resurs: export + UI. Boshqa (attach_*, marking): o'zi + export + UI.
  - holat: failed/error → failed; to'liq zanjir bor → passed; faqat negativ/limit/kontrakt/qisman zanjir passed → qisman
    (sabab: yetishmagan qism + skip/xfail sabablari); passed yo'q, xfail bor → xfail; aks holda skip / yo'q.
  - negativ_soni: asosiy testlardan test_api_ref_negative.py dagilar va nomida rejected/empty/_400 borlar.
  - maydonlar_soni: asosiy testlarning refs.assert_fields orqali solishtirgan maydonlari (maksimal).
  - ui: asosiy testlardagi eng yuqori UI darajasi (forma > ro'yxat > yo'q)."""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SPEC = Path("tests/xtrade/api_tests/spec/endpoints_spec.json")
CALLS = Path("test-results/api_calls.json")
OUT = Path("test-results/api_qamrov.json")
EXCLUDE = ("test_api_smoke_auth.py",)     # 401/404 smoke — barcha path'larni chaqiradi, qamrov emas
NEGATIVE_HINTS = ("test_api_ref_negative.py", "rejected", "_empty", "_400")
NOT_CHAIN_HINTS = NEGATIVE_HINTS + ("_limits", "_unknown_id", "test_api_export_contract.py")   # zanjir emas
# so'rov yubormasdan skip bo'ladigan testlar → endpoint nomi
SKIP_MAP: dict[str, list[str]] = {
    "Attach cash register to van": ["test_api_505_attach_cash_register"],       # API-S-19
    "Order Attach Marking Codes": ["test_api_506_order_marking_codes"],          # API-S-20
    # CODE-078: ko'chirish (test_api_609) endi so'rov yuboradi — API-S-25 yopildi, Movement 3 endpoint SKIP_MAP dan olindi
}
UI_RANK = {"yo'q": 0, "ro'yxat": 1, "forma": 2}
# ui ≠ «forma» bo'lgan, lekin holati passed bo'lishi mumkin endpointlar — nega forma emas (CODE-049)
UI_REASON = {
    "Equipment Balance / Export": "UI «Остатки по рекламному оборудованию» — faqat ro'yxat, qator kartasi (Просмотр) yo'q; "
                                  "6 yozuvning nomi, seriyasi, ombor/mijozi solishtiriladi",
    # CODE-083: Persons group — o'z guruhimiz QA-API-PRG (UI'da tayyorlangan) bilan forma darajasi (test_api_116)
}


def _resource(path: str) -> str:
    return path.split("$")[0]


def _kind(path: str) -> str:
    tail = path.split("$")[-1]
    return {"import": "import", "export": "export", "export_data": "export", "change_status": "status"}.get(tail, tail)


def _outcomes(run_dir: Path) -> dict[str, tuple[str, str]]:
    junit = run_dir / "junit.xml"
    res = {}
    if not junit.exists():
        return res
    for case in ET.parse(junit).getroot().iter("testcase"):
        cls, name = case.get("classname") or "", case.get("name") or ""
        nodeid = cls.replace(".", "/") + ".py::" + name          # tests/xtrade/api_tests/x.py::test[param]
        if case.find("failure") is not None or case.find("error") is not None:
            el = case.find("failure") if case.find("failure") is not None else case.find("error")
            res[nodeid] = ("failed", (el.get("message") or "")[:200])
        elif case.find("skipped") is not None:
            sk = case.find("skipped")
            res[nodeid] = ("xfail" if sk.get("type") == "pytest.xfail" else "skip", (sk.get("message") or "")[:200])
        else:
            res[nodeid] = ("passed", "")
    return res


def build(run_dir: Path) -> list[dict]:
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    calls_file = run_dir / CALLS.name if (run_dir / CALLS.name).exists() else CALLS     # run nusxasi bo'lsa — o'sha
    calls = json.loads(calls_file.read_text(encoding="utf-8")) if calls_file.exists() else {}
    outcomes = _outcomes(run_dir)
    # junit nodeid'lari ↔ coverage nodeid'lari (pytest nodeid) bir xil formatda
    by_resource_import: dict[str, set] = {}
    by_path: dict[str, set] = {}
    for nodeid, rec in calls.items():
        if any(x in nodeid for x in EXCLUDE):
            continue
        for p in rec["paths"]:
            by_path.setdefault(p, set()).add(nodeid)
            if _kind(p) in ("import", "status"):
                by_resource_import.setdefault(_resource(p), set()).add(nodeid)
    spec_kinds: dict[str, set] = {}
    for e in spec:
        spec_kinds.setdefault(_resource(e["path"]), set()).add(_kind(e["path"]))
    chain_tests = {n for n, o in outcomes.items() if o[0] == "passed" and n in calls
                   and not any(h in n for h in NOT_CHAIN_HINTS + EXCLUDE)}
    by_file: dict[str, dict] = {}
    for n in chain_tests:
        f = by_file.setdefault(n.split("::")[0], {"paths": set(), "ui": "yo'q"})
        f["paths"] |= set(calls[n]["paths"])
        f["ui"] = max(f["ui"], calls[n].get("ui") or "yo'q", key=UI_RANK.get)

    def chain_gap(path: str) -> list[str] | None:
        """To'liq zanjir uchun yetishmagan qismlar (eng yaxshi fayl bo'yicha); [] — to'liq."""
        res, kind = _resource(path), _kind(path)
        kinds = spec_kinds[res]
        need = {"import", "export", "status"} & kinds if "import" in kinds else {"export"}
        if kind not in ("import", "export", "status"):
            need = {kind, "export"}
        best = None
        for f in by_file.values():
            got = {_kind(p) for p in f["paths"] if _resource(p) == res} | \
                  ({"export"} if any(_kind(p) == "export" for p in f["paths"]) and kind not in ("import", "export", "status") else set())
            if not got & ({kind} | need):
                continue
            gap = sorted(need - got) + (["UI"] if f["ui"] == "yo'q" else [])
            if best is None or len(gap) < len(best):
                best = gap
        return best

    rows = []
    for ep in spec:
        path, name = ep["path"], ep["name"]
        res = _resource(path)
        kind = _kind(path)
        main = set(by_resource_import.get(res, set())) if kind in ("import", "export", "status") else set()
        if kind != "import" and kind != "status":
            main |= by_path.get(path, set())
        main |= {n for n in outcomes if not any(x in n for x in EXCLUDE)
                 and (f"[{name}]" in n or any(n.endswith("::" + t) for t in SKIP_MAP.get(name, [])))}
        states = [outcomes.get(n, ("?", ""))[0] for n in main]
        # sabab: avval skip sabablari (API-S…, muhit), keyin xfail (buglar); har biri bir marta
        sabab = sorted({outcomes[n][1] for n in main if n in outcomes and outcomes[n][0] == "skip" and outcomes[n][1]}) + \
            sorted({outcomes[n][1].split(":")[0] for n in main if n in outcomes and outcomes[n][0] == "xfail" and outcomes[n][1]})
        gap = chain_gap(path)
        if "failed" in states:
            holat = "failed"
        elif gap == [] and "passed" in states:
            holat = "passed"
        elif "passed" in states:
            holat = "qisman"
            sabab = [f"to'liq zanjir yo'q (yetishmaydi: {', '.join(gap) if gap else 'import/export zanjiri'})"] + sabab
        else:
            holat = "xfail" if "xfail" in states else "skip" if main else "yo'q"
        paths_called = {p for n in main for p in calls.get(n, {}).get("paths", [])}
        res_paths = {e["path"] for e in spec if _resource(e["path"]) == res}
        rows.append({
            "endpoint": name, "path": path, "tur": _kind(path),
            "testlar": sorted(n.split("/")[-1] for n in main),
            "import": any(_kind(p) == "import" and p in paths_called for p in res_paths),
            "export": any(_kind(p) == "export" and p in paths_called for p in res_paths),
            "status": any(_kind(p) == "status" and p in paths_called for p in res_paths),
            "negativ_soni": sum(1 for n in main if any(h in n for h in NEGATIVE_HINTS)),
            "maydonlar_soni": max([calls.get(n, {}).get("fields", 0) for n in main] or [0]),
            "ui": max([calls.get(n, {}).get("ui") or "yo'q" for n in main] or ["yo'q"], key=UI_RANK.get),
            "holat": holat, "sabab": "; ".join(sabab)[:400], "manba_run": run_dir.name,
        })
        rows[-1]["_touched"] = bool(main)          # shu run'da endpointga tegishli test bo'lganmi (--partial uchun)
        ui_now = rows[-1]["ui"]
        if ui_now != "forma":
            rows[-1]["ui_sabab"] = UI_REASON.get(name) or (rows[-1]["sabab"] if holat != "passed" and rows[-1]["sabab"] else "SABABSIZ")
    return rows


def merge(rows: list[dict], prev: list[dict]) -> tuple[list[dict], list[str], int]:
    """--partial: run'ga kirmagan endpointlar — oldingi qator; (natija, o'zgarishlar, saqlanganlar soni)."""
    old = {r["path"]: r for r in prev}
    out, changes, kept = [], [], 0
    for r in rows:
        o = old.get(r["path"])
        if not r["_touched"] and o is not None:
            out.append(o)
            kept += 1
            continue
        if o is None:
            changes.append(f"- {r['endpoint']}: (yangi) → {r['holat']}")
        elif o["holat"] != r["holat"]:
            changes.append(f"- {r['endpoint']}: {o['holat']} ({o.get('manba_run', '?')}) → {r['holat']}")
        out.append(r)
    return out, changes, kept


def main(argv: list[str]) -> None:
    run_dir = Path(argv[0])
    partial = "--partial" in argv
    base = Path(argv[argv.index("--base") + 1]) if "--base" in argv else OUT
    rows = build(run_dir)
    touched = sum(r["_touched"] for r in rows)
    changes, kept = [], 0
    if partial:
        if not base.exists():
            sys.exit(f"api_coverage --partial: oldingi qamrov fayli yo'q ({base}) — avval to'liq run kerak")
        rows, changes, kept = merge(rows, json.loads(base.read_text(encoding="utf-8")))
    for r in rows:
        r.pop("_touched", None)
    text = json.dumps(rows, ensure_ascii=False, indent=1)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    if "--no-run-copy" not in argv:
        (run_dir / OUT.name).write_text(text, encoding="utf-8")
    from collections import Counter
    c = Counter(r["holat"] for r in rows)
    ui = Counter(r["ui"] for r in rows)
    print(f"api_qamrov: {len(rows)} endpoint — " + ", ".join(f"{k} {v}" for k, v in sorted(c.items()))
          + " | UI: " + ", ".join(f"{k} {v}" for k, v in sorted(ui.items()))
          + f" | UI sababsiz: {sum(1 for r in rows if r.get('ui_sabab') == 'SABABSIZ')}")
    if partial:
        sources = Counter(r.get("manba_run", "?") for r in rows)
        print(f"\n## Qamrov o'zgarishi (qisman run, CODE-058-fix)\n- Shu run'da yangilangan: {touched} endpoint; "
              f"oldingi holatda saqlangan: {kept} (asos: `{base}`)\n- Manba run'lar: "
              + ", ".join(f"{k} — {v}" for k, v in sorted(sources.items())))
        print("- Holati o'zgargan:" + ("" if changes else " yo'q"))
        print("\n".join(changes))


if __name__ == "__main__":
    main(sys.argv[1:])
