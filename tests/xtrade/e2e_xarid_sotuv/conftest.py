"""
E2E ssenariy uchun umumiy sessiya + holat.
Barcha test_NN fayllari bitta brauzer sessiyasini va `e2e` holatini birga ishlatadi (tartibli).
"""
import datetime
import json
import os
import re

import pytest
from playwright.sync_api import Playwright

from config.servers import resolve_server
from config.shards import DEFAULT_PROFILE
from flows.auth_flow import login, kill_active_session, dashboard_opened, switch_filial
from utils import session_guard, trace

from .data import PROFILE

# DIQQAT: test-results/ ni pytest-playwright plugin'i har session boshida TOZALAYDI,
# shuning uchun resume holati (session oxirida yozilib, keyingi session boshida o'qiladi)
# shu papkadan TASHQARIDA saqlanishi SHART — aks holda har run'da yo'qoladi.
STATE_PATH = ".e2e-state/e2e_state.json"


def _headless() -> bool:
    return os.getenv("HEADLESS", "0").strip().lower() in {"1", "true", "yes", "on"}


RESUME_ENV = "E2E_RESUME"


@pytest.fixture(scope="session")
def rdate() -> str:
    """Yugurish belgisi <DDMMHHMM> — har run UNIQUE (kod/nom to'qnashmasligi uchun).
    Davom ettirish (resume): `E2E_RESUME=<DDMMHHMM>` — o'sha run belgisi qayta ishlatiladi (CODE-015)."""
    resume = os.getenv(RESUME_ENV, "").strip()
    if resume:
        if not re.fullmatch(r"\d{8}", resume):
            raise pytest.UsageError(f"{RESUME_ENV}={resume!r} — <DDMMHHMM> (8 raqam) bo'lishi kerak")
        return resume
    d = datetime.datetime.now().strftime("%d%m%H%M")
    # CODE-051: s0 dan boshqa shard — oy birinchi raqami +2×N (s2: 0/1 → 4/5). Kod/ИНН/telefon kompaniya bo'yicha unikal,
    # parallel S0/S2 run'lari bir daqiqada boshlansa to'qnashmasin; uzunlik (ИНН/telefon/hisob raqami) o'zgarmaydi.
    if PROFILE != DEFAULT_PROFILE:
        d = d[:2] + str(int(d[2]) + 2 * int(PROFILE.removeprefix("s"))) + d[3:]
    return d


def _read_state() -> dict | None:
    """Holat fayli {"rdate": ..., "data": {...}} yoki None (fayl yo'q). Buzilgan JSON — json.JSONDecodeError."""
    if not os.path.exists(STATE_PATH):
        return None
    with open(STATE_PATH, encoding="utf-8") as f:
        raw = f.read()
    return json.loads(raw) if raw.strip() else None


@pytest.fixture(scope="session")
def e2e(rdate) -> dict:
    """Yaratilgan ID/raqamlar — testlar orasida umumiy; session oxirida {"rdate", "data"} bo'lib JSON ga yoziladi.

    CODE-015: holat run belgisiga bog'langan.
      - Oddiy run: har doim YANGI (bo'sh) holat; eski fayl e'tiborsiz qoldiriladi (konsolga yoziladi) va
        session oxirida ustiga yoziladi — boshqa run'ning ID'lari bilan davom etilmaydi.
      - `E2E_RESUME=<rdate>`: faqat fayldagi rdate aynan shu bo'lsa davom etadi; fayl yo'q/buzilgan/boshqa rdate
        (yoki eski format) — pytest.UsageError (aniq xato, jim yangi holat emas)."""
    resume = os.getenv(RESUME_ENV, "").strip()
    data: dict = {}
    if resume:
        try:
            state = _read_state()
        except json.JSONDecodeError as e:
            raise pytest.UsageError(f"{RESUME_ENV}={resume}: {STATE_PATH} buzilgan JSON ({e})") from e
        if not state or "rdate" not in state or "data" not in state:
            raise pytest.UsageError(f"{RESUME_ENV}={resume}: {STATE_PATH} yo'q yoki eski formatda (rdate siz) — "
                                    f"davom ettirib bo'lmaydi, {RESUME_ENV} siz yangi run qiling")
        if state["rdate"] != resume:
            raise pytest.UsageError(f"{RESUME_ENV}={resume}: holat fayli boshqa run'niki (rdate={state['rdate']}) — "
                                    "davom ettirilmaydi")
        data = state["data"]
        print(f"[e2e] holat davom ettirilmoqda: rdate={resume}, kalitlar={sorted(data)}")
    else:
        try:
            old = _read_state()
        except json.JSONDecodeError as e:
            old = None
            print(f"[e2e] eski holat fayli buzilgan ({e}) — e'tiborsiz, yangi holat")
        if old is not None:
            print(f"[e2e] eski holat (rdate={old.get('rdate', 'eski format')}) e'tiborsiz — yangi run rdate={rdate}")
    yield data
    os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump({"rdate": rdate, "data": data}, f, ensure_ascii=False, indent=2)


@pytest.fixture(scope="session")
def e2e_page(playwright: Playwright):
    """Bitta brauzer sessiyasi: login + operatsion filial. Barcha E2E testlar birga ishlatadi.

    Brauzer root conftest'dagi yagona `playwright` instance'dan ochiladi — o'zining
    `sync_playwright()` i login testlari bilan bitta run'da to'qnashardi.
    """
    server = resolve_server("xtrade")
    headless = _headless()
    browser = playwright.chromium.launch(headless=headless, args=[] if headless else ["--start-maximized"])
    if headless:
        ctx = browser.new_context(viewport={"width": 1920, "height": 1080})
    else:
        ctx = browser.new_context(no_viewport=True)
    trace.begin(ctx, session=True)   # har test — alohida chunk, faqat yiqilgani saqlanadi (CODE-026)
    page = ctx.new_page()

    login(page, server)
    kill_active_session(page, server)
    dashboard_opened(page, server)
    switch_filial(page, server, server["default_filial"])
    # CODE-060: 401 / login sahifasi → 1 marta qayta kirish, 5 daqiqada 2-marta → run to'xtaydi (root conftest)
    session_guard.SessionGuard(page, server, session_guard.make_relogin(page, server, server["default_filial"]),
                               label="e2e_page")

    yield page

    trace.end(ctx)
    ctx.close()
    browser.close()
