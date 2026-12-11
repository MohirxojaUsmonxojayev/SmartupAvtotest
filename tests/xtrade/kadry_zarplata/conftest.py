"""
T18 «Кадры и зарплата» — umumiy fixture'lar va known-bug mexanizmi.

- `kz` markeri papkadagi barcha testlarga avtomatik qo'yiladi (tests/xtrade/conftest.py `xtrade` ni qo'yadi).
- `kz_page`: bitta login + profil filiali (s0 — Toshkent; `--profile`, config/shards.py) (session-scoped), barcha kz testlar birga ishlatadi.
  Login/parol faqat .env dan (config.credentials → resolve_server).
- `kz_net`: joriy test davomida /xtrade/b/ so'rovlaridagi 4xx/5xx javoblar ro'yxati.
- `kz_data`: QA-KZ-<DDMM><HHMM>-… nomlar, spravochnik ИД'lari, summalar (data.py).
- `kz_employee`: har test uchun YANGI xodim (Физ. лицо — API, CODE-054; Сотрудник — UI sessiyasi orqali ichki
  employee+add:save so'rovi, CODE-069; xato → aniq xabar va UI formasi), nomi qaytadi.
- `kz_api`: API tayyorlov klienti (api_setup.py; admin@xan, profil filiali) — xato bo'lsa RuntimeError, UI fallback yo'q.
- `kz_employees`: bir nechta yangi xodim (make("A", "B", …)) — CODE-013.
- Reruns: faqat smoke/test_kz_smoke_00_pages_open.py da qoladi (faqat o'qiydi); qolgan kz testlarida
  flaky(reruns=0) — qayta urinish ikkinchi marta yozuv yaratmasin (CODE-008 smoke'lari ham yozuv yaratadi).
- known-bug: @known_bug("QAERR-T18-NNN") → known_bugs.json bo'yicha strict xfail (known_bug.py).
Tozalash qoidasi — README.md.
"""
import datetime
import os
import re

import allure
import pytest
from playwright.sync_api import Playwright

from config.servers import resolve_server
from flows.auth_flow import login, kill_active_session, dashboard_opened, switch_filial
from utils import session_guard, trace

from . import data
from .api_setup import ApiSetup
from .employee_setup import EmployeeRequestSetup, EmployeeSetupError, remember_headers
from .known_bug import load_known_bugs
from .pages.employee_page import EmployeePage
from .pages.kz_base_page import BACKEND

KZ_DIR = os.path.dirname(__file__)


def _headless() -> bool:
    return os.getenv("HEADLESS", "0").strip().lower() in {"1", "true", "yes", "on"}


# ТП shtat (AT, qa_kz_at@xan — Toshkent) / КПЭ / Настройка бонуса kerak bo'lgan testlar — S1 da skip (CODE-055)
_BONUS_DIRS = (os.path.join(KZ_DIR, "e2e", "bonus"),)
_BONUS_TESTS = ("test_qaerr_t18_011_kpe_cel_mingliklar", "test_qaerr_t18_026_bonus_50foiz", "test_kz_smoke_bon_005")


def _needs_bonus(item) -> bool:
    return str(item.fspath).startswith(_BONUS_DIRS) or item.originalname in _BONUS_TESTS


def _in_kz(item) -> bool:
    return str(item.fspath).startswith(KZ_DIR)


def _xdist_group(item) -> str | None:
    """CODE-053: `-n N --dist loadgroup` da bitta worker'da (ketma-ket) qoladigan guruh; None — erkin taqsimlanadi.
    - kz_bonus: E2E-A + BON smoke + 011/026 — AT shtat (QA-KZ-AT-Shtat), КПЭ / Настройка бонуса oyiga bitta, K-3 qulfi.
    - kz_e2e_oylik: E2E-B zanjiri — `chain` holati va `_FAILED` jarayon xotirasida, qadamlar tartibi shart.
    - kz_smoke_<fayl>: smoke fayli — ichida qadamlar fayl tartibida yozilgan (CRUD, ro'yxat → forma), birga qoladi.
    - bugs/*: har test o'z xodimi/hujjati bilan — erkin (kassa sarfi KassaBudget umumiy hisobida)."""
    rel = os.path.relpath(str(item.fspath), KZ_DIR).split(os.sep)
    if _needs_bonus(item) or rel[-1] == "test_kz_smoke_bon.py":
        return "kz_bonus"
    if rel[0] == "e2e" and len(rel) > 2:
        return f"kz_e2e_{rel[1]}"
    if rel[0] == "smoke" and not rel[-1].startswith("test_kz_unit_"):     # unit (brauzersiz) — erkin
        return "kz_smoke_" + rel[-1].removesuffix(".py").removeprefix("test_kz_smoke_")
    return None


# ======================================================================================================================
# MARKER + KNOWN-BUG
# ======================================================================================================================

def pytest_collection_modifyitems(config, items):
    kz_items = [it for it in items if _in_kz(it)]
    if not kz_items:
        return
    bugs = None
    # Reruns faqat 8 forma ochilish smoke'ida qoladi (faqat o'qiydi); CODE-008 smoke'lari yozuv yaratadi → reruns=0.
    readonly_smoke = os.path.join(KZ_DIR, "smoke", "test_kz_smoke_00_pages_open.py")
    for item in kz_items:
        item.add_marker(pytest.mark.kz)
        group = _xdist_group(item)
        if group:
            item.add_marker(pytest.mark.xdist_group(group))
        if str(item.fspath) != readonly_smoke:
            item.add_marker(pytest.mark.flaky(reruns=0))
        mark = item.get_closest_marker("known_bug")
        if not data.PROFILE_KZ["bonus"] and _needs_bonus(item):
            item.add_marker(pytest.mark.skip(reason=data.NO_BONUS_REASON))
        if mark is None:
            continue
        if not mark.args:
            raise pytest.UsageError(f"{item.nodeid}: @known_bug(...) QAERR-ID siz qo'yilgan")
        if bugs is None:
            bugs = load_known_bugs()
        qid = mark.args[0]
        if qid not in bugs:
            raise pytest.UsageError(f"{item.nodeid}: {qid} known_bugs.json da yo'q")
        rec = bugs[qid]
        item.add_marker(allure.label("known_bug", qid))
        if rec.get("bug"):
            item.add_marker(allure.label("bug", rec["bug"]))
        if rec["holat"] == "fixed":
            # CODE-098: tuzalgan bug — odatiy test: known_bug markeri olinadi (kz_bug dan chiqib kz_server ga o'tadi);
            # allure label'lar yuqorida qo'yilgan, xfail qo'yilmaydi.
            item.own_markers = [m for m in item.own_markers if m.name != "known_bug"]
        if rec["holat"] == "open":
            reason = f"{qid} {rec.get('bug', '')} {rec.get('jira', '')}: {rec.get('sabab', '')}".strip()
            # raises=AssertionError: faqat assert (kutilgan natija) yiqilishi XFAIL bo'ladi; Timeout/locator xatosi
            # (sahifa ochilmadi, element topilmadi) FAILED bo'lib qoladi — bug orqasiga yashirinmaydi.
            item.add_marker(pytest.mark.xfail(strict=True, raises=AssertionError, reason=reason))


# ======================================================================================================================
# SESSIYA / SAHIFA
# ======================================================================================================================

@pytest.fixture(scope="session")
def kz_server() -> dict:
    return resolve_server("xtrade")


@pytest.fixture(scope="session")
def kz_page(playwright: Playwright, kz_server):
    """Bitta brauzer: login → active-session kill → dashboard → profil filiali (s0: «Toshkent»; config/shards.py)."""
    headless = _headless()
    browser = playwright.chromium.launch(headless=headless, args=[] if headless else ["--start-maximized"])
    ctx = (browser.new_context(viewport={"width": 1920, "height": 1080}) if headless
           else browser.new_context(no_viewport=True))
    trace.begin(ctx, session=True)   # har test — alohida chunk, faqat yiqilgani saqlanadi (CODE-026)
    page = ctx.new_page()
    remember_headers(page)      # CODE-069: Сотрудник so'rovi uchun UI sessiya header'lari (company_id, user_id …)

    login(page, kz_server)
    kill_active_session(page, kz_server)
    dashboard_opened(page, kz_server)
    switch_filial(page, kz_server, kz_server["default_filial"])

    if data.PROFILE != "s0":
        # CODE-055: shard kassasi (s1: Buxoro «Основная касса» 2003) qoldig'i — kassa sarflaydigan testlar yetmasa to'xtaydi
        from .pages.cash_doc_page import CashDocPage
        from .pages.kz_base_page import KassaBudget
        balance, note = CashDocPage(page, kz_server["base_url"]).balance(data.PROFILE_KZ["kassa_id"])
        note = KassaBudget.start(f"{data.PROFILE.upper()} kassa {data.PROFILE_KZ['kassa_id']} («{data.ENV['kassa']}»)",
                                 data.PROFILE_KZ["kassa_id"], balance, note)
        print(f"\n[kz] profil {data.PROFILE}: filial {kz_server['default_filial']}, prefiks {data.PREFIX}, "
              f"{KassaBudget.kassa} qoldig'i: {note}")

    # Brauzer alert/confirm/beforeunload: bosilmaydi (dismiss), yozib olinadi → kz_browser_dialogs testni to'xtatadi.
    page._kz_dialogs = []
    page.on("dialog", lambda d: (page._kz_dialogs.append(f"{d.type}: {d.message}"), d.dismiss()))
    # CODE-060: 401 / login sahifasi → 1 marta qayta kirish (profil user'i + filial), 5 daqiqada 2-marta → run to'xtaydi
    session_guard.SessionGuard(page, kz_server,
                               session_guard.make_relogin(page, kz_server, kz_server["default_filial"]), label="kz_page")

    yield page

    trace.end(ctx)
    ctx.close()
    browser.close()


@pytest.fixture(autouse=True)
def kz_browser_dialogs(request):
    """kz_page ishlatadigan testda brauzer alert/confirm chiqsa — test ERROR (RuntimeError), jim o'tmaydi."""
    if "kz_page" not in request.fixturenames:
        yield
        return
    page = request.getfixturevalue("kz_page")
    page._kz_dialogs.clear()
    yield
    if page._kz_dialogs:
        raise RuntimeError(f"Brauzer dialog oynasi chiqdi (bosilmadi): {page._kz_dialogs}")


@pytest.fixture
def kz_net(kz_page):
    """Test davomida backend (/xtrade/b/, /xtrade/ka/b/ — CODE-080) ga ketgan so'rovlardan 4xx/5xx javoblar: [(status, url), ...]."""
    errors: list[tuple[int, str]] = []

    def _on_response(resp):
        if BACKEND.search(resp.url) and resp.status >= 400:
            errors.append((resp.status, resp.url))

    kz_page.on("response", _on_response)
    yield errors
    kz_page.remove_listener("response", _on_response)


@pytest.fixture
def kz_i18n(kz_page):
    """Test davomida yuklangan i18n fayllari: [(status, path), ...] (KDR-004: …/assets/i18n/…/<forma>+add….json)."""
    seen: list[tuple[int, str]] = []

    def _on_response(resp):
        if "/assets/i18n/" in resp.url:
            seen.append((resp.status, resp.url.split("/xtrade")[-1].split("?")[0]))

    kz_page.on("response", _on_response)
    yield seen
    kz_page.remove_listener("response", _on_response)


# ======================================================================================================================
# TEST MA'LUMOTLARI
# ======================================================================================================================

@pytest.fixture(scope="session")
def kz_date() -> str:
    """Run belgisi <DDMM><HHMM> — session boshida bir marta (QA-KZ-<DDMM><HHMM>-<tur>).
    CODE-056: S0 dan boshqa profilda oxiriga shard raqami (s1 → «…1»): Виды kodlari/nomlari kompaniya bo'yicha umumiy —
    bir daqiqada boshlangan S0 va S1 run'lari «QAACC9<d>» kabi kodda to'qnashardi (A02-11-025, 18.11.2026 14:41).
    CODE-053: xdist pool worker'lari (s1b, s1c) base profil raqamini oladi — bitta run ichida har test o'z `tag` i bilan
    yozuv yaratadi (test ikki worker'da yurmaydi), kodlar uzaymaydi."""
    d = datetime.datetime.now().strftime("%d%m%H%M")
    return d if data.BASE_PROFILE == "s0" else d + data.BASE_PROFILE.removeprefix("s")


@pytest.fixture(scope="session")
def kz_data(kz_date) -> dict:
    return {
        "d":     kz_date,
        "names": data.names(kz_date),
        "spr":   data.SPR,
        "env":   data.ENV,
        "sum":   data.SUM,
    }


def _tag(request) -> str:
    """Test belgisi nom uchun: test_qaerr_t18_004_… → «004», boshqalar → funksiya nomi qisqartmasi."""
    m = re.search(r"qaerr_t18_(\d{3})", request.node.name)
    tag = m.group(1) if m else request.node.originalname[-6:]
    callspec = getattr(request.node, "callspec", None)   # parametrize: har parametr o'z xodimi
    return tag + (callspec.id[:1].upper() if callspec else "")


@pytest.fixture(scope="session")
def kz_api() -> ApiSetup:
    """CODE-054: API tayyorlov klienti (admin@xan, profil filiali). Sozlama yo'q bo'lsa — ApiSetupError (fallback yo'q)."""
    return ApiSetup(data.PROFILE_KZ.get("api_filial_id", ""))


def _make_employee(kz_api: ApiSetup, page: EmployeePage, name: str) -> None:
    """Физ. лицо — API (CODE-054); Сотрудник — UI sessiyasi orqali `employee+add:save` (CODE-069), ro'yxat so'rovida
    Отдел/Должность/Статус tasdiqlanadi. So'rov xato bersa — aniq xabar (print + Allure) va UI formasi (fallback);
    save o'tib faqat tasdiq yiqilsa — RuntimeError (yozuv bor, qayta yaratilmaydi)."""
    with allure.step(f"Tayyorlash (API): Физ. лицо «{name}»"):
        person_id = kz_api.natural_person(name)
        allure.attach(person_id, name="person_id", attachment_type=allure.attachment_type.TEXT)
    with allure.step(f"Tayyorlash (so'rov): Сотрудник «{name}»"):
        req = EmployeeRequestSetup(page.page, page.base_url, data.PROFILE_KZ["api_filial_id"])
        try:
            req.create(person_id, name, data.SPR["otdel"], data.SPR["lavozim"])
            return
        except EmployeeSetupError as e:
            if e.saved:
                raise RuntimeError(f"Tayyorlash: {e}") from e
            msg = f"Сотрудник so'rovi o'tmadi — UI formasi orqali yaratiladi: {e}"
            print(f"\n[kz] {msg}")
            allure.attach(msg, name="Сотрудник so'rovi → UI fallback", attachment_type=allure.attachment_type.TEXT)
    with allure.step(f"Tayyorlash (UI fallback): xodim «{name}» yaratish"):
        page.create(name, data.SPR["otdel"]["name"], data.SPR["lavozim"]["name"], person_exists=True)


@pytest.fixture
def kz_employee(kz_page, kz_server, kz_data, kz_api, request) -> str:
    """Yangi xodim: Физ. лицо (API, CODE-054) + Сотрудник (so'rov, CODE-069), Табельный = nom, Отдел QA_T18_Otdel,
    Должность QA_T18_Lavozim. Test oxirida o'chirilmaydi (tahlil uchun qoladi).
    Xodim yaratishni o'zi tekshiradigan testlar (EMP smoke, E2E-B 01) bu fixture'ni ishlatmaydi — UI inline."""
    name = data.names(kz_data["d"], _tag(request))["xodim"]
    _make_employee(kz_api, EmployeePage(kz_page, kz_server["base_url"]), name)
    return name


@pytest.fixture
def kz_employees(kz_page, kz_server, kz_data, kz_api, request):
    """Bir nechta YANGI xodim (CODE-013: BOK-007 — 3, PAY-007 — 2): make("A", "B") → [nom, nom].
    Nom: QA-KZ-<d>-Xodim<tag><harf>; kz_employee bilan bir xil yaratiladi (Физ. лицо — API), o'chirilmaydi."""
    page = EmployeePage(kz_page, kz_server["base_url"])

    def make(*letters: str) -> list[str]:
        out = []
        for letter in letters:
            name = data.names(kz_data["d"], _tag(request) + letter)["xodim"]
            _make_employee(kz_api, page, name)
            out.append(name)
        return out

    return make


# ======================================================================================================================
# KNOWN-BUG HIMOYASI: Playwright expect() xatosi bug assert'i deb hisoblanmaydi
# ======================================================================================================================
# Playwright `expect()` ham AssertionError beradi — xfail(raises=AssertionError) uni bug deb XFAIL qilardi
# (CODE-006: КПЭ tahririda tasdiq oynasi chiqmagani 011 da soxta XFAIL bo'ldi). Shunday xato RuntimeError ga
# aylantiriladi → test FAILED (tayyorlash/UI xatosi). Testning o'z `assert`'lari o'zgarmaydi.
_PW_EXPECT = re.compile(r"^(Locator|Page|APIResponse) expected")


def _guard_expect(item):
    try:
        return (yield)
    except AssertionError as e:
        if _in_kz(item) and item.get_closest_marker("known_bug") and _PW_EXPECT.match(str(e)):
            raise RuntimeError(f"Playwright expect xatosi (UI/tayyorlash, bug assert'i emas): {e}") from e
        raise


@pytest.hookimpl(wrapper=True)
def pytest_runtest_setup(item):     # fixture'lar (kz_employee) ham
    return (yield from _guard_expect(item))


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    return (yield from _guard_expect(item))


# ======================================================================================================================
# YIQILGANDA ALLURE'GA SCREENSHOT + URL (kz_page uchun; root hook faqat `page` fixture'ni ko'radi)
# ======================================================================================================================

@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when != "call" or not report.failed or not _in_kz(item):
        return
    page = item.funcargs.get("kz_page")
    if page is None or page.is_closed():
        return
    allure.attach(page.screenshot(full_page=True), name="screenshot_yiqilganda",
                  attachment_type=allure.attachment_type.PNG)
    allure.attach(page.url, name="URL", attachment_type=allure.attachment_type.TEXT)
