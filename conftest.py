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
from config.shards import DEFAULT_PROFILE, PROFILE_ENV, SHARDS, ShardConfigError, active_profile, shard_credentials
from flows.auth_flow import authorize, logout, Session
from utils import trace

load_dotenv()  # .env dan TELEGRAM_*, HEADLESS va h.k. o'qiladi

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
    parser.addoption(
        "--profile",
        action="store",
        default=None,
        choices=sorted(SHARDS),
        help=f"Shard profili (config/shards.py): xtrade user + filial. Default {DEFAULT_PROFILE} "
             f"(yoki env {PROFILE_ENV}) — hozirgi xatti-harakat.",
    )


def pytest_configure(config):
    # Shard profili: --profile env'ga yoziladi — resolve_server("xtrade") hamma joyda shu profilni oladi.
    profile = config.getoption("--profile")
    if profile:
        os.environ[PROFILE_ENV] = profile
    try:
        shard_credentials()     # noma'lum profil / .env da login-parol yo'q → shu yerda aniq xato
    except ShardConfigError as e:
        raise pytest.UsageError(str(e)) from e
    config._qa_profile = active_profile()
    # pytest-playwright har sessiya boshida --output papkasini TOZALAYDI; default `test-results` bo'lsa
    # test-results/runs (scripts/run.sh natijalari) ham o'chardi → plugin artefaktlari alohida papkaga.
    if getattr(config.option, "output", None) == "test-results":
        config.option.output = os.path.join("test-results", "pw")


def pytest_report_header(config):
    return f"shard profili: {getattr(config, '_qa_profile', DEFAULT_PROFILE)}"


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
    """
    outcome = yield
    report = outcome.get_result()
    if report.failed and report.when in ("setup", "call"):
        item._qa_failed = True      # utils/trace.py: shu testning trace'i saqlanadi
    if report.when == "call" and report.failed:
        page = item.funcargs.get("page")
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
def auth(page: Page, server: dict) -> Generator[Session, Any, None]:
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
    session = Session(page, server)
    yield session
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
