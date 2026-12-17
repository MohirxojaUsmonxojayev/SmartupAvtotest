"""tests/xtrade/api_tests — Smartup API testlari (CODE-040). Brauzer ochilmaydi; marker `api`."""
import json
from datetime import datetime
from pathlib import Path

import allure
import pytest

from config.servers import resolve_server
from tests.xtrade.api_tests.api_client import THROTTLE_STATS, ApiClient, api_password, api_settings, api_ui_password
from tests.xtrade.api_tests import coverage_rec
from tests.xtrade.api_tests.known_bug import load_known_bugs

CONTRACT_DIFF_FILE = Path("test-results") / "api_contract_diff.json"
THROTTLE_FILE = Path("test-results") / "api_throttle.json"     # CODE-058: mqpf so'rovlari / 429 kutishlari


def pytest_collection_modifyitems(items):
    """Shu papkadagi barcha testlarga `api` markerini qo'yadi."""
    bugs = None
    for item in items:
        if "api_tests" not in Path(str(item.fspath)).parts:
            continue
        item.add_marker(pytest.mark.api)
        mark = item.get_closest_marker("known_bug")
        if mark is None:
            continue
        if bugs is None:
            bugs = load_known_bugs()
        bug_id = mark.args[0] if mark.args else None
        if bug_id not in bugs:
            raise pytest.UsageError(f"{item.nodeid}: known_bug({bug_id!r}) known_bugs.json da yo'q")
        item.add_marker(allure.label("bug", bug_id))
        if bugs[bug_id]["holat"] == "open":
            # raises=AssertionError: faqat kutilgan natija asserti XFAIL; tarmoq/UI xatosi FAILED bo'lib qoladi
            item.add_marker(pytest.mark.xfail(strict=True, raises=AssertionError,
                                              reason=f"{bug_id}: {bugs[bug_id]['sabab']}"))


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item):
    """Qamrov (CODE-046; CODE-048-fix): joriy test nodeid — API chaqiruvlari, solishtirilgan maydonlar va UI darajasi shu testga
    yoziladi. Hook fixture'lardan OLDIN ishlaydi — module-scope fixture (masalan buyurtma importi) chaqiruvlari ham shu testga
    tushadi (avval autouse fixture'da edi va ular oldingi testga yozilardi)."""
    coverage_rec.start(item.nodeid)


def pytest_sessionfinish(session):
    coverage_rec.dump()
    if THROTTLE_STATS["requests"]:
        THROTTLE_FILE.parent.mkdir(parents=True, exist_ok=True)
        THROTTLE_FILE.write_text(json.dumps(THROTTLE_STATS), encoding="utf-8")


@pytest.fixture(scope="session")
def api_cfg() -> dict:
    """API sozlamalari (parolsiz): base_url, login, project_code, filial_id, filial_code."""
    return api_settings()


@pytest.fixture(scope="session")
def api_anon(api_cfg) -> ApiClient:
    """Credentials'siz klient (401 testlari) — parol kerak emas."""
    return ApiClient(api_cfg["base_url"], project_code=api_cfg["project_code"], filial_id=api_cfg["filial_id"])


@pytest.fixture(scope="session")
def api(api_cfg) -> ApiClient:
    """Basic Auth klienti. Parol `.env` da yo'q bo'lsa — test skip (sabab bilan)."""
    password = api_password()
    if not password:
        pytest.skip("API paroli yo'q: .env da API_PASSWORD (CHANGE_ME emas) yoki XTRADE_PASSWORD kerak")
    return ApiClient(api_cfg["base_url"], api_cfg["login"], password, api_cfg["project_code"], api_cfg["filial_id"])


@pytest.fixture(scope="session")
def contract_diff():
    """Hujjat ↔ haqiqiy javob kalit farqlari yig'iladi va sessiya oxirida `test-results/api_contract_diff.json`
    ga yoziladi (endpoint → yetishmayotgan/ortiqcha kalitlar). Bu — hujjat nomuvofiqligi (D-API), test yiqilmaydi.
    Faqat shu sessiyada tekshirilgan endpointlar yangilanadi; qolganlari fayldagi holicha qoladi."""
    collected: dict = {}
    yield collected
    if not collected:
        return
    data = json.loads(CONTRACT_DIFF_FILE.read_text(encoding="utf-8")) if CONTRACT_DIFF_FILE.exists() else {}
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    for name, diff in collected.items():
        data[name] = {**diff, "sana": stamp}
    CONTRACT_DIFF_FILE.parent.mkdir(parents=True, exist_ok=True)
    CONTRACT_DIFF_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


@pytest.fixture(scope="module")
def ui(browser, api_cfg):
    """UI tekshiruvchi: modulga BITTA login (admin@xan, Toshkent), modul oxirida logout.
    Jonli kuzatuv (17.11.2026): UI ochiq paytda Basic API so'rovlari sessiyani uzmaydi — API va UI navbatma-navbat yuradi."""
    from tests.xtrade.api_tests.ui_check import RefListUi

    password = api_ui_password()
    if not password:
        pytest.skip("UI paroli yo'q: .env da API_UI_PASSWORD (CHANGE_ME emas) yoki XTRADE_PASSWORD kerak")
    context = browser.new_context(viewport={"width": 1700, "height": 1000})
    page = context.new_page()
    try:
        checker = RefListUi(page, resolve_server("xtrade"), api_cfg["ui_login"], password, api_cfg["filial_id"])
        yield checker
        checker.close()
    finally:
        context.close()
