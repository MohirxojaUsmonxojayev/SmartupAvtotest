"""
TC-CB-6560 — Zakaz tahririda TMC tanlashda faqat mijozning «Продуктовая корзина» dagi «Типы цен» ko'rinadi.

Jira: DEV-6560 (Customer Care, yaratilgan 25.11.2025, CLOSED) — mijozda zakaz yaratishda faqat biriktirilgan тип цены
chiqqan, tahrirlashda esa biriktirilmagan turlar ham chiqqan.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/11_Заказы/test_cases.md (COWORK-018, 16.11 Pass).
Mijoz TC'dagidan farqli: QA-E2E Mijoz3010 boshqa testlarda Sotish sum / Sotish dollar bilan ishlatiladi, Cowork
mijoziga (QA-CB-1811-5980 Mijoz) tegilmaydi (CODE-075-fix) — testning o'z QA mijozi `<cb_prefix>6560 Mijoz`
(Room - Yashnobod; yo'q bo'lsa test yaratadi, keyin saqlanib qoladi). «Типы цен» faqat shu mijozga biriktiriladi va
test oxirida (yiqilsa ham) olib tashlanadi.
Yozuvlar: QA mijoz (bir marta), zakaz (TMS litr × 1, Rozrichnaya) ТТН `<cb_prefix>6560-<HHMMSS>` («Новый», tahrir saqlanmaydi).
Jonli (s0, 24.11.2026): «Типы цен» — smt-multi-data-select (yozib filtrlanadi); chip o'chirish — chip ichidagi
«Remove this tag» (maydonning o'zidagi birinchi shunday tugma emas).
"""
import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import ttn as make_ttn
from tests.xtrade.client_bugs._client import ensure_client, qa_client_name
from tests.xtrade.client_bugs.pages.cb_order import _ROW_JS, CbOrder
from tests.xtrade.client_bugs.test_cb_7080_search_price_cents import _search
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Заказы")]

LIST_PATH = "/a2/anor/mrf/client_product_set_list"
ATTACH = "Прикрепить продуктовые корзины к клиенту(-ам) 1"


def _row(b: BasePage, base_url: str, client: str) -> dict:
    b.goto_retry(base_url + LIST_PATH)
    b.page.locator("main smt-data-table .smt-data-row").first.wait_for(timeout=30_000)
    cell = b.search_list_row(client)
    return cell.locator("xpath=ancestor-or-self::*[contains(@class,'smt-data-row')][1]").evaluate(_ROW_JS)


def _open_attach(b: BasePage, base_url: str, client: str):
    _row(b, base_url, client)
    b.page.locator("main smt-data-table .smt-data-row").filter(has_text=client).first.get_by_role(
        "checkbox").first.click()
    b.page.get_by_role("button", name=ATTACH).click()
    expect(b.page.locator("main")).to_contain_text("Прикрепление продуктовой корзины", timeout=30_000)
    b.page.wait_for_timeout(1_500)
    return b.control("Типы цен")


def _save(b: BasePage):
    b.save()
    b.confirm_yes_if_any(timeout=5_000)
    expect(b.page.locator("main")).not_to_contain_text("Прикрепление продуктовой корзины", timeout=30_000)
    errs = [t for t in b.page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t]
    assert not errs, f"«Прикрепление продуктовой корзины» saqlanmadi: {errs}"


def _set_price_type(b: BasePage, base_url: str, client: str, price_type: str | None):
    ctl = _open_attach(b, base_url, client)
    chips = ctl.locator("[smtchip] button[aria-label='Remove this tag']")
    while chips.count():
        chips.first.click()
        b.page.wait_for_timeout(800)
    if price_type:
        ctl.locator("smt-select-trigger").click()
        ctl.locator("input:not([type=checkbox])").first.fill(price_type[:7])
        opt = b.page.locator(".cdk-overlay-container").get_by_text(price_type, exact=True).first
        expect(opt).to_be_visible(timeout=15_000)
        opt.click()
        b.page.keyboard.press("Escape")
        expect(ctl.locator("[smtchip]")).to_have_count(1, timeout=5_000)
    _save(b)


def _price_types(options: list[str]) -> set[str]:
    return {x.split(" | ")[2] for x in options if x.startswith(f"{D.TMS_LITR} /") and x.count(" | ") >= 3}


@qase.id(110)  # TC-CB-6560
@title("TC-CB-6560 (DEV-6560): zakaz tahririda faqat «Продуктовая корзина» «Типы цен»")
def test_cb_6560_edit_order_basket_price_types(auth, page: Page, server: dict, cb_prefix: str):
    o = CbOrder(page, server["base_url"])
    b = o.b
    ttn = make_ttn(cb_prefix, "6560")
    client = qa_client_name(cb_prefix, "6560")
    auth.switch_filial(server["default_filial"])

    with step(f"0 - QA mijoz «{client}» ({D.ZONA}): bo'lsa qayta ishlatiladi, yo'q bo'lsa yaratiladi"):
        ensure_client(b, server["base_url"], client)

    with step("0 - Old shart: biriktirishsiz «TMS litr» qidiruvida bir nechta narx turi; zakaz TMS litr × 1 «Новый»"):
        assert _row(b, server["base_url"], client)["price_type_names"] == "", "Old shart: QA mijozda «Типы цен» bo'sh emas"
        before = o.top_deal_id()
        o.open_create()
        o.step1(D.ZONA, D.SHTAT, client)
        free = _price_types(_search(o, D.TMS_LITR))
        allure.attach(str(sorted(free)), name="narx turlari (biriktirishsiz)")
        assert len(free) > 1 and D.PRICE_TYPE in free, f"biriktirishsiz narx turlari: {free}"
        page.keyboard.press("Escape")
        o.add(D.SKLAD, D.PRICE_TYPE, D.TMS_LITR, 1)
        o.to_finish()
        o.save(D.PAYMENT_CASH, ttn)
        deal = o.new_order(before, client)["deal_id"]

    try:
        with step("1 - «Продуктовые корзины по клиентам» → QA mijoz → «Прикрепить…» → «Типы цен» = Rozrichnaya"):
            _set_price_type(b, server["base_url"], client, D.PRICE_TYPE)
            assert _row(b, server["base_url"], client)["price_type_names"] == D.PRICE_TYPE

        with step("2-3 - Zakaz → «Редактировать» → «Далее» → yangi qatorda «TMS litr» → faqat Rozrichnaya"):
            o.open_edit(deal, client)
            opts = _search(o, D.TMS_LITR)
            allure.attach("\n".join(opts), name="tahrir: TMS litr qidiruvi")
            got = _price_types(opts)
            assert got == {D.PRICE_TYPE}, f"tahrirda biriktirilmagan narx turlari ham chiqdi: {got}"
            page.keyboard.press("Escape")

        with step("4 - Saqlamay chiqish"):
            o.close_without_save()
    finally:
        with step("4 - Tozalash: «Типы цен» bo'shatiladi → ro'yxatda bo'sh"):
            _set_price_type(b, server["base_url"], client, None)
            assert _row(b, server["base_url"], client)["price_type_names"] == "", "tozalashdan keyin «Типы цен» bo'sh emas"
