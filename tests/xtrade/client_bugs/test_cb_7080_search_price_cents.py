"""
TC-CB-7080 — Zakaz TMC qidiruvida ko'rinadigan kasr (sent) narx «Подбор» dagi narx bilan bir xil.

Jira: DEV-7080 (Customer Care, yaratilgan 22.01.2026, CLOSED) — mijozda qidiruvda narx sentlar bilan noto'g'ri
yaxlitlangan, «Подбор» (склад + тип цены) da to'g'ri.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/11_Заказы/test_cases.md (COWORK-032, 17.11 Pass, 2-tekshiruv bilan).
Old shart: Cowork QA TMC `QA-CB-1711-7080` (Sotish dollar 1.25, WH-Yashnobod qoldig'i ≥ 3) va TMS-2 (Sotish dollar 1.5).
Zakaz SAQLANMAYDI.
"""
import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from config.shards import active_profile
from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs.pages.cb_order import _ROW_JS, CbOrder, num, require_option
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Заказы")]


def _search(o: CbOrder, text: str) -> list[str]:
    """Bo'sh qator «Товар» qidiruvi → variantlar («nom | ombor | narx turi | narx | qoldiq»)."""
    inp = o.page.locator("main .smt-data-row [data-smt-col-key=product_name] input").last
    inp.click(); inp.fill(""); inp.press_sequentially(text, delay=60)
    pane = o.page.locator(".cdk-overlay-pane").last
    expect(pane.locator("li").first).to_be_visible(timeout=15_000)
    o.page.wait_for_timeout(1_500)
    return pane.locator("li").evaluate_all("ls=>ls.map(l=>l.innerText.split('\\n').map(x=>x.trim()).join(' | '))")


def _price_in(options: list[str], name: str, price_type: str) -> float:
    hit = [x for x in options if x.startswith(name) and f"| {D.SKLAD} | {price_type} |" in x]
    assert hit, f"qidiruvda «{name}» / {D.SKLAD} / {price_type} yo'q: {options}"
    return num(hit[0].split(f"| {price_type} |")[1].split("|")[0])


@qase.id(119)  # TC-CB-7080
@title("TC-CB-7080 (DEV-7080): qidiruv va «Подбор» da sentli narx bir xil (1.5 / 1.25)")
def test_cb_7080_search_price_cents(auth, page: Page, server: dict):
    o = CbOrder(page, server["base_url"])
    auth.switch_filial(server["default_filial"])
    o.open_create()
    require_option(o.b, "Рабочая зона", D.ZONA, active_profile())
    o.step1(D.ZONA, D.SHTAT, D.CLIENT_A)

    with step("1 - «Подбор»: WH-Yashnobod, Sotish dollar → TMS litr 1, TMS-1 1, TMS-2 1.5"):
        page.get_by_role("button", name="Подбор", exact=False).first.click()
        page.wait_for_timeout(3_000)
        o.so._dpick("Склад", D.SKLAD)
        o.so._dpick("Тип цены", D.PRICE_TYPE_USD)
        pane = page.locator(".cdk-overlay-pane").filter(has_text="Заказ (подбор)").last
        expect(pane.locator(".smt-data-row").first).to_be_visible(timeout=30_000)
        page.wait_for_timeout(2_000)
        avail = {r["code"]: r for r in (x.evaluate(_ROW_JS) for x in pane.locator(".smt-data-row").all())}
        allure.attach("\n".join(map(str, avail.values())), name="Подбор — Доступные")
        assert num(avail["2003"]["price"]) == 1.5, f"TMS-2 Подбор narxi: {avail.get('2003')}"
        podbor_tms2 = num(avail["2003"]["price"])
        pane.get_by_role("button", name="Закрыть", exact=True).click()   # tanlovsiz yopish
        page.wait_for_timeout(1_500)

    with step("2 - «Товар» qidiruvi «TMS-2 / TMS» → Sotish dollar «Цена» 1.5 (Подбор bilan bir xil)"):
        opts = _search(o, "TMS-2 / TMS")
        allure.attach("\n".join(opts), name="qidiruv TMS-2")
        assert _price_in(opts, D.TMS2, D.PRICE_TYPE_USD) == podbor_tms2
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)

    with step(f"2b - 2 xonali sent: qidiruv «{D.QA_TMC_7080}» → 1.25; tanlab «Кол-во» 3 → Цена 1.25, Сумма 3.75"):
        opts = _search(o, D.QA_TMC_7080)
        allure.attach("\n".join(opts), name=f"qidiruv {D.QA_TMC_7080}")
        assert _price_in(opts, D.QA_TMC_7080, D.PRICE_TYPE_USD) == 1.25
        page.locator(".cdk-overlay-pane").last.locator("li").filter(has_text=D.PRICE_TYPE_USD).first.click()
        page.wait_for_timeout(2_500)
        row = page.locator("main .smt-data-row").filter(
            has=page.locator("[data-smt-col-key=product_name] input")).first
        q = row.locator("[data-smt-col-key=quantity] input").first
        q.click(); q.fill("3"); q.press("Tab")
        page.wait_for_timeout(2_000)
        r = row.evaluate(_ROW_JS)
        assert r["product_name"] == D.QA_TMC_7080 and num(r["price"]) == 1.25 and num(r["amount"]) == 3.75, r

    with step("3 - «Подбор» (Sotish dollar) → «Выбранные»: QA TMC 1.25 × 3 = 3.75"):
        page.get_by_role("button", name="Подбор", exact=False).first.click()
        page.wait_for_timeout(3_000)
        o.so._dpick("Склад", D.SKLAD)
        o.so._dpick("Тип цены", D.PRICE_TYPE_USD)
        pane = page.locator(".cdk-overlay-pane").filter(has_text="Заказ (подбор)").last
        pane.get_by_role("tab", name="Выбранные").click()
        page.wait_for_timeout(2_000)
        chosen = [x.evaluate(_ROW_JS) for x in pane.locator(".smt-data-row").all()]
        allure.attach("\n".join(map(str, chosen)), name="Подбор — Выбранные")
        mine = [c for c in chosen if c.get("code") == D.QA_TMC_7080_CODE]
        assert mine and num(mine[0]["price"]) == 1.25 and num(mine[0]["amount"]) == 3.75, chosen
        pane.get_by_role("button", name="Закрыть", exact=True).click()
        page.wait_for_timeout(1_000)

    with step("4 - Zakaz saqlanmaydi («Закрыть» → «Да»)"):
        o.close_without_save()
