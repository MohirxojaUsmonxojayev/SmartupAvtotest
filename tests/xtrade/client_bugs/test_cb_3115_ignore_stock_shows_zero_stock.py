"""
TC-CB-3115 — zakaz 2-qadamida «Игнорировать остатки» yoqilganda TMC tanlovida qoldig'i 0 bo'lgan TMC ham chiqadi.

Jira: DEV-3115 (Customer Care, yaratilgan 13.08.2024, CLOSED) — mijozda «quti» tugmasi bosilganda qoldig'i yo'q TMC
tanlovda chiqmagan.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/11_Заказы/test_cases.md (COWORK-027, 16.11 **Fail** → BUG-218).
BUG-218 (hali bor, 25.11 jonli: tugma yoqilgach ham «Ничего не найдено») — test yiqilgan holda qoladi:
xfail(strict=True). Bug tuzatilsa XPASS → strict FAILED (xfail olib tashlanadi).
Old shart: Cowork QA TMC `QA-CB-1611-3115` (Код QA-CB-3115, Rozrichnaya 50, WH-Yashnobod qoldig'i 0; COWORK-027) —
FAQAT O'QISH: «ТМЦ» ro'yxatida borligi tekshiriladi va zakaz tanlovida qidiriladi; zakaz saqlanmaydi (yozuv yo'q).
Qidiruv «3115» bilan (TMC qidiruvida defis bo'shliqqa aylanadi — BUG-183). Nazorat: «TMS-1» qidiruvi bo'sh emas (defis tufayli QA-E2E-TMS-… ham chiqadi).
UI qadamlaridagi Playwright expect xatosi RuntimeError ga aylantiriladi — soxta XFAIL bo'lmasin.
"""
import allure
import pytest
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs.pages.cb_order import CbOrder
from tests.xtrade.e2e_xarid_sotuv.pages.tmc_page import TmcPage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Заказы")]

QA_TMC = "QA-CB-1611-3115"        # Cowork (COWORK-027) — faqat o'qiladi
QUERY = "3115"
NOT_FOUND = "Ничего не найдено"
TOGGLE = "Игнорировать остатки"


def _search(o: CbOrder, query: str) -> str:
    """2-qadam «Товар» tabi TMC tanlovi («Выберите...») ga `query` → natija paneli matni (Escape bilan yopiladi)."""
    inp = o.page.locator("main input[placeholder='Выберите...']").first
    inp.click(); inp.press("ControlOrMeta+A"); inp.press("Backspace"); inp.press_sequentially(query, delay=80)
    pane = o.page.locator(".cdk-overlay-pane").last
    expect(pane).to_contain_text("Остаток", timeout=15_000)
    o.page.wait_for_timeout(3_000)
    text = pane.inner_text()
    o.page.keyboard.press("Escape")
    o.page.wait_for_timeout(500)
    return text


@pytest.mark.cb_bug
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="BUG-218 / DEV-3115: «Игнорировать остатки» yoqilganda ham qoldig'i 0 TMC tanlovda chiqmaydi")
@qase.id(113)  # TC-CB-3115
@title("TC-CB-3115 (DEV-3115): «Игнорировать остатки» — qoldig'i 0 bo'lgan TMC tanlovda chiqadi")
def test_cb_3115_ignore_stock_shows_zero_stock(auth, page: Page, server: dict):
    o = CbOrder(page, server["base_url"])
    auth.switch_filial(server["default_filial"])
    try:
        with step(f"0 - Old shart: «ТМЦ» ro'yxatida QA TMC «{QA_TMC}» bor (faqat o'qish)"):
            o.b.goto_retry(server["base_url"] + TmcPage.LIST_PATH)
            o.page.get_by_role("button", name="Создать", exact=True).first.wait_for(state="visible", timeout=30_000)
            o.b.search_list_row(QA_TMC)

        with step("1 - Zakaz 1-qadam: Room - Yashnobod, Main Manager, QA mijoz → «Далее» («ТМЦ» qadami)"):
            o.open_create()
            o.step1(D.ZONA, D.SHTAT, D.CLIENT_A)
            toggle = o.page.get_by_role("button", name=TOGGLE, exact=True)
            expect(toggle).to_be_visible(timeout=15_000)
            if "bg-brand-600" in (toggle.get_attribute("class") or ""):
                raise RuntimeError(f"Old shart: «{TOGGLE}» oldindan yoqilgan")
            ctrl = _search(o, D.TMS1)
            if NOT_FOUND in ctrl or " / " not in ctrl:
                raise RuntimeError(f"Nazorat: «{D.TMS1}» qidiruvi natija bermadi — tanlov ishlamayapti: {ctrl[:300]!r}")

        with step(f"2 - «{TOGGLE}» o'chiq: «{QUERY}» qidiruvi → «{NOT_FOUND}»"):
            off = _search(o, QUERY)
            allure.attach(off, name="qidiruv (tugma o'chiq)")
            if NOT_FOUND not in off:
                raise RuntimeError(f"Old shart: tugma o'chiq holda QA TMC topildi (qoldig'i 0 emas?): {off[:300]!r}")

        with step(f"3 - «{TOGGLE}» bosiladi (faol) → yana «{QUERY}»"):
            toggle.click()
            o.page.wait_for_timeout(1_500)
            if "bg-brand-600" not in (toggle.get_attribute("class") or ""):
                raise RuntimeError(f"«{TOGGLE}» bosilgach faol bo'lmadi")
            on = _search(o, QUERY)
            allure.attach(on, name="qidiruv (tugma yoqilgan)")

        with step("4 - «Закрыть» → «Да» (zakaz saqlanmaydi)"):
            o.close_without_save()
    except AssertionError as e:
        raise RuntimeError(f"UI/tayyorlash xatosi (BUG-218 assert'i emas): {e}") from e

    with step(f"Natija: tugma yoqilganda «{QA_TMC}» tanlovda chiqadi"):
        assert QA_TMC in on, f"«{TOGGLE}» yoqilganda qoldig'i 0 bo'lgan «{QA_TMC}» tanlovda yo'q (BUG-218): {on[:300]!r}"
