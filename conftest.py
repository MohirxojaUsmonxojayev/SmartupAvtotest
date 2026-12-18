"""
Root conftest — browser/context/page fixture'lari, server tanlash va `auth` fixture.

Server tanlash:
  - tests/online/ va tests/xtrade/ papkalaridagi conftest `server` fixture'ni majburlaydi.
  - Aks holda `--server=online|xtrade` CLI opsiyasi ishlatiladi (default: online).
"""
import json
import os
import random
import sys
from typing import Any, Generator

import allure
import pytest
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, Browser, BrowserContext, Page, Playwright
from playwright.sync_api import Error as PlaywrightError

from config.servers import resolve_server
from config.shards import (DEFAULT_PROFILE, PROFILE_ENV, ShardConfigError, active_profile, shard_credentials,
                           worker_profile)
from flows.auth_flow import LoginBlocked, authorize, logout, Session
from utils import session_guard, trace

load_dotenv()  # .env dan TELEGRAM_*, HEADLESS va h.k. o'qiladi

# CODE-053: pytest-xdist worker'ida (gwN) profil — pool'dagi N-user (config/shards.py WORKER_POOLS). Modul darajasida:
# papka conftest'lari (masalan kadry_zarplata/data.py) pytest_configure dan OLDIN import qilinadi va profilni o'qiydi.
# --profile ni config/pytest_profile.py conftest'lardan oldin env'ga yozadi (worker'lar ham shu env bilan ochiladi)
# → _BASE_PROFILE = run profili (s1).
_XDIST_WORKER = os.getenv("PYTEST_XDIST_WORKER")
_BASE_PROFILE = active_profile()
if _XDIST_WORKER:
    os.environ[PROFILE_ENV] = worker_profile(_BASE_PROFILE, _XDIST_WORKER)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")



def _is_headless() -> bool:
    """CI'da HEADLESS=1 (ko'rinmas), lokalda 0 (ko'rinadigan)."""
    return os.getenv("HEADLESS", "0").strip().lower() in {"1", "true", "yes", "on"}


# ======================================================================================================================
# SERVER TANLASH
# ======================================================================================================================

def pytest_addoption(parser):
    parser.addoption(
        "--server",
        action="store",
        default="online",
        choices=["online", "xtrade"],
        help="Qaysi serverda ishlash: 'online' yoki 'xtrade' (tests/online, tests/xtrade papkalari buni majburlaydi).",
    )
    parser.addoption(
        "--email",
        action="store",
        default=None,
        help="Default login'ni almashtirish (masalan noto'g'ri data bilan test uchun).",
    )
    parser.addoption(
        "--password",
        action="store",
        default=None,
        help="Default parolni almashtirish (masalan noto'g'ri data bilan test uchun).",
    )
    # --profile — config/pytest_profile.py (-p plugin, CODE-062): papka conftest'laridan oldin env'ga yoziladi.

def pytest_configure(config):
    # Shard profili: --profile env'ga yoziladi — resolve_server("xtrade") hamma joyda shu profilni oladi.
    # CODE-053: xdist worker'ida — pool'dagi o'z user'i (gw0 → base, gw1 → s1b …).
    profile = config.getoption("--profile") or _BASE_PROFILE
    workers = getattr(config.option, "numprocesses", None) if not _XDIST_WORKER else None
    try:
        os.environ[PROFILE_ENV] = worker_profile(profile, _XDIST_WORKER)
        shard_credentials()     # noma'lum profil / .env da login-parol yo'q → shu yerda aniq xato
        if workers:             # controller (-n N): har worker user'i bor va .env da — aks holda run boshlanmaydi
            for wid in range(workers):
                shard_credentials(worker_profile(profile, f"gw{wid}"))
    except ShardConfigError as e:
        raise pytest.UsageError(str(e)) from e
    if workers and config.option.dist == "load":
        # -n berilib --dist berilmasa: guruhlar (@xdist_group — bitta zanjir/umumiy sozlama) bitta worker'da qolsin
        config.option.dist = "loadgroup"
    # CODE-067: worker config'i buyruq qatoridan qayta yig'iladi (xdist remote.setup_config: loadgroup = dist ==
    # "loadgroup") — yuqoridagi almashtirish worker'ga yetmaydi, guruh suffiksi (@group) qo'yilmaydi va scheduler
    # guruhlarni ko'rmaydi (20261122-1100_kz_s1: e2e_oylik zanjiri gw0/gw1 ga bo'lindi). Controller qarori
    # workerinput orqali beriladi (pytest_configure_node), worker shu yerda yoqadi.
    workerinput = getattr(config, "workerinput", None)
    if workerinput is not None and workerinput.get("qa_dist") == "loadgroup":
        config.option.loadgroup = True
    if workers:
        config._qa_workers = ", ".join(f"gw{i}={worker_profile(profile, f'gw{i}')}" for i in range(workers))
    config._qa_profile = active_profile()
    # pytest-playwright har sessiya boshida --output papkasini TOZALAYDI; default `test-results` bo'lsa
    # test-results/runs (scripts/run.sh natijalari) ham o'chardi → plugin artefaktlari alohida papkaga.
    if getattr(config.option, "output", None) == "test-results":
        config.option.output = os.path.join("test-results", "pw")


@pytest.hookimpl(optionalhook=True)
def pytest_configure_node(node):
    """xdist controller → worker (CODE-067): yakuniy --dist (pytest_configure'da loadgroup bo'lgan bo'lishi mumkin)."""
    node.workerinput["qa_dist"] = node.config.option.dist


def pytest_report_header(config):
    head = f"shard profili: {getattr(config, '_qa_profile', DEFAULT_PROFILE)}"
    workers = getattr(config, "_qa_workers", "")
    return head + (f" | xdist worker'lari: {workers} (--dist {config.option.dist})" if workers else "")


@pytest.fixture
def server(request) -> dict:
    """Server config. tests/online va tests/xtrade conftest'lari buni override qiladi."""
    name = request.config.getoption("--server")
    cfg = resolve_server(
        name,
        request.config.getoption("--email"),
        request.config.getoption("--password"),
    )
    print(f"\n[CONFIG] Server: {name} | {cfg['base_url']}")
    return cfg


# ======================================================================================================================
# BROWSER / CONTEXT / PAGE
# ======================================================================================================================

@pytest.fixture(scope="session")
def playwright() -> Generator[Playwright, Any, None]:
    """Butun pytest sessiyasi uchun YAGONA Playwright instance.

    Sync API bir jarayonda ikkinchi `sync_playwright()` ni birinchisi ochiq turganda ocholmaydi
    ("Sync API inside the asyncio loop" xatosi). Shu sabab barcha brauzerlar (shu jumladan
    E2E'ning `e2e_page`) shu fixture orqali ishga tushiriladi. pytest-playwright plugin'ining
    xuddi shu nomli fixture'ini ham almashtiradi — plugin ham shu instance'ni ishlatadi.
    """
    with sync_playwright() as p:
        yield p


@pytest.fixture(scope="session")
def browser(playwright: Playwright) -> Generator[Browser, Any, None]:
    headless = _is_headless()
    args = [] if headless else ["--start-maximized"]
    browser_obj = playwright.chromium.launch(headless=headless, args=args)
    yield browser_obj
    browser_obj.close()


@pytest.fixture
def context(browser: Browser, request) -> Generator[BrowserContext, Any, None]:
    # Headless'da keng viewport majburiy — aks holda Smartup responsive header
    # desktop elementlarni (org-switcher) yashiradi va mobil hamburger chiqadi.
    # Headed'da esa --start-maximized bilan no_viewport ishlatamiz.
    if _is_headless():
        ctx = browser.new_context(viewport={"width": 1920, "height": 1080})
    else:
        ctx = browser.new_context(no_viewport=True)
    trace.begin(ctx)

    yield ctx

    trace.finish(ctx, request.node)   # trace faqat yiqilgan/error testda saqlanadi (CODE-026)
    ctx.close()


@pytest.fixture(autouse=True)
def _trace_chunks(request):
    """Sessiya-scoped kontekstlar (kz_page, e2e_page): har testga alohida trace chunk, faqat yiqilgani saqlanadi."""
    request.node._qa_failed = False     # rerun (pytest-rerunfailures): oldingi urinish belgisi qolmasin
    trace.chunks_start()
    yield
    trace.chunks_finish(request.node)


# CODE-060: session-scoped sahifalar — test boshida/oxirida sessiya tekshiruvi (utils/session_guard.py)
_SESSION_PAGES = ("kz_page", "e2e_page")


@pytest.fixture(autouse=True)
def _session_guard(request):
    """Sessiya uzilgan bo'lsa (401 / login sahifasi): 1 marta qayta kirish + joriy test SessionLost (muhit);
    5 daqiqa ichida 2-marta — run to'xtaydi. Test boshida aniqlansa — setup ERROR, oxirida — teardown ERROR
    (test tanasi shu sabab yiqilgan bo'lsa — pytest_runtest_call allaqachon SessionLost bergan, takrorlanmaydi)."""
    guards = [session_guard.of(request.getfixturevalue(n)) for n in _SESSION_PAGES if n in request.fixturenames]
    guards = [g for g in guards if g is not None]
    for g in guards:
        reason = g.reason()
        if reason:
            raise g.recover(reason, request.session)
    yield
    for g in guards:
        reason = g.reason()
        if reason:
            exc = g.recover(reason, request.session)
            if not getattr(request.node, "_qa_session_lost", False):
                raise exc
            print(f"[sessiya] {exc}")


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    """Test tanasi yiqilganda sessiya uzilgan bo'lsa — xato SessionLost (RuntimeError) ga aylanadi: known-bug
    xfail(raises=AssertionError) uni bug deb hisoblamaydi, sabab aniq ko'rinadi (asl xato — __cause__)."""
    try:
        return (yield)
    except Exception as e:
        g = session_guard.for_item(item)
        reason = g.reason() if g is not None else None
        if not reason:
            raise
        item._qa_session_lost = True
        if g._relogin is None:          # auth (function-scoped): qayta login shart emas, faqat hisob
            raise g.recover(reason, item.session) from e
        raise session_guard.SessionLost(f"sessiya test davomida uzildi ({reason}): {type(e).__name__}: "
                                        f"{str(e).splitlines()[0][:200] if str(e) else ''}") from e


@pytest.fixture
def page(context: BrowserContext) -> Generator[Page, Any, None]:
    pg = context.new_page()
    yield pg
    pg.close()


# ======================================================================================================================
# YIQILGANDA ALLURE'GA SCREENSHOT + URL + HTML BIRIKTIRISH
# ======================================================================================================================

@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """
    Test yiqilsa — joriy sahifa screenshot'i, URL va HTML'ini Allure'ga biriktiradi.
    Shunda Allure hisobotida muammo aynan nimada ekani ko'rinadi.
    Setup'da LoginBlocked (CODE-066) — run to'xtatiladi.
    """
    outcome = yield
    report = outcome.get_result()
    if report.failed and report.when in ("setup", "call"):
        item._qa_failed = True      # utils/trace.py: shu testning trace'i saqlanadi
    if report.when == "setup" and call.excinfo is not None and call.excinfo.errisinstance(LoginBlocked):
        # CODE-066: fixture'dagi login o'tmadi (vaqtinchalik / noto'g'ri parol) — qolgan testlar ham shu user bilan
        # yiqiladi (session fixture xatosi keshlanadi) → run to'xtaydi. xdist'da worker shouldstop → controller
        # hamma worker'ni to'xtatadi (buzuq worker navbatni «yutmaydi»).
        worker = f" [{_XDIST_WORKER}: {active_profile()}]" if _XDIST_WORKER else ""
        item.session.shouldstop = f"login to'xtatdi{worker}: {call.excinfo.value}"
    if report.when == "call" and report.failed:
        page = item.funcargs.get("page") or getattr(item.funcargs.get("ui"), "page", None)   # api_tests: `ui` fixture (CODE-148)
        if page is not None:
            try:
                allure.attach(
                    page.screenshot(full_page=True),
                    name="screenshot_yiqilganda",
                    attachment_type=allure.attachment_type.PNG,
                )
                allure.attach(page.url, name="URL", attachment_type=allure.attachment_type.TEXT)
                allure.attach(
                    page.content(),
                    name="page_html",
                    attachment_type=allure.attachment_type.HTML,
                )
            except PlaywrightError as e:
                # sahifa yopilgan/crash — biriktirish imkoni yo'q; test natijasi o'zgarmaydi
                print(f"[conftest] yiqilgan test uchun screenshot/HTML olinmadi: {e}")


# ======================================================================================================================
# AUTH FIXTURE — boshqa testlar login/logout ICHIDA yoziladi
# ======================================================================================================================

@pytest.fixture
def auth(page: Page, server: dict, request) -> Generator[Session, Any, None]:
    """
    Testdan oldin login qiladi (default login/parol), test tugagach logout.
    Qaytaradi: Session — test ichida .switch_filial(...) va .relogin(...) mavjud.

    Ishlatilishi:
        def test_x(auth):
            auth.switch_filial("...")      # istalgancha
            auth.relogin(email=..., password=...)
            ...                            # test tanasi
        # test tugagach avtomatik logout
    """
    authorize(page, server)
    guard = session_guard.SessionGuard(page, server, relogin=None, label="auth")   # CODE-060
    session = Session(page, server)
    yield session
    reason = guard.reason()
    guard.detach()
    if reason:          # sessiya uzilgan — logout ma'nosiz; test tanasi shu sabab yiqilgan bo'lsa hisob qilingan
        if not getattr(request.node, "_qa_session_lost", False):
            raise guard.recover(reason, request.session)
        return
    try:
        logout(page, server)
    except PlaywrightError as e:
        print(f"[conftest] test oxirida logout bajarilmadi: {e}")


# ======================================================================================================================
# SOFT ASSERT — bitta testda ko'p tekshiruv (har xatoga screenshot), oxirida assert
# ======================================================================================================================

@pytest.fixture
def soft(page: Page):
    from utils.soft_assert import SoftAssert
    sa = SoftAssert(page)
    yield sa
    sa.assert_all()


# ======================================================================================================================
# TEST MA'LUMOTLARI — tasodifiy generator + JSON store (testlar orasida ma'lumot almashish)
# ======================================================================================================================

DATA_DIR = "test-results/data"


@pytest.fixture
def random_code() -> str:
    """Har test uchun tasodifiy 4 xonali kod (yaratiladigan entity'lar unikal bo'lsin)."""
    return str(random.randint(1000, 9999))


@pytest.fixture
def save_data(request):
    """JSON faylga ma'lumot saqlash. Fayl nomi serverga qarab ajratiladi."""
    os.makedirs(DATA_DIR, exist_ok=True)
    server = request.config.getoption("--server")

    def _save(key, value, file_name=None):
        path = os.path.join(DATA_DIR, f"{file_name or f'data_store_{server}'}.json")
        data = {}
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                try:
                    data = json.load(f)
                except json.JSONDecodeError as e:
                    print(f"[save_data] {path} buzilgan JSON ({e}) — yangidan yoziladi")
                    data = {}
        data[key] = value
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)

    return _save


@pytest.fixture
def load_data(request):
    """JSON fayldan ma'lumot o'qish. Fayl nomi serverga qarab ajratiladi."""
    server = request.config.getoption("--server")

    def _load(key, file_name=None):
        path = os.path.join(DATA_DIR, f"{file_name or f'data_store_{server}'}.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                try:
                    return json.load(f).get(key)
                except json.JSONDecodeError as e:
                    print(f"[load_data] {path} buzilgan JSON ({e}) — «{key}» yo'q deb qaytariladi")
                    return None
        return None

    return _load


@pytest.fixture
def test_data(random_code) -> dict:
    """Dinamik test ma'lumotlari — har test boshida tasodifiy kod bilan shakllanadi."""
    cod = random_code
    data = {
        # Filial
        "filial_name":            f"Filial_{cod}",
        "filial_legal_full_name": f"Filial_legal_name_{cod}",
        "filial_code":            f"Code_{cod}",
        "filial_telephone":       f"99890{cod}",
        "filial_email":           f"filial_{cod}@smartup.test",
        "filial_address":         f"Filial_address_{cod}",
        "filial_tin":             f"1{cod}",
        "filial_currency":        "Узбекский сум",
        "filial_timezone":        "(+05:00) Ташкент",
        # Jismoniy shaxs
        "natural_person_surname": f"NP_Surname_{cod}",
        "natural_person_name":    f"NP_Name_{cod}",
        "natural_person_code":    f"NP_code_{cod}",
        "natural_person_tin":     f"2{cod}",
        "natural_person_email":   f"np_{cod}@smartup.test",
        # User
        "user_login":    f"user_login_{cod}",
        "user_password": f"User_password_{cod}",
        "user_code":     f"User_code_{cod}",
        # Room / robot
        "room_code": f"Room_code_{cod}",
        "room_name": f"Room_name_{cod}",
        "robot_code": f"Robot_code_{cod}",
        "robot_name": f"Robot_name_{cod}",
        # Yuridik shaxs guruhi / restriction
        "legal_person_group_name": f"legal_group_{cod}",
        "restriction_name":        f"restriction_{cod}",
    }
    return {"data": data, "code": cod}
