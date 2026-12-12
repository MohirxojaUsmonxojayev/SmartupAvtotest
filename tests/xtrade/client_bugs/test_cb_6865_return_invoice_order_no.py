"""
TC-CB-6865 — Vozvratning Easy Report nakladnoyida («Общая сумма возврата») TMC'lar zakaz nakladnoyidagidek
(«Порядковый номер» bo'yicha) tartibda chiqadi.

Jira: DEV-6865 (Customer Care, yaratilgan 23.12.2025, CLOSED) — vozvrat Easy Report shablonida tartib yo'q,
Заказы/Инвентаризация'da to'g'ri.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/14_Возвраты/test_cases.md (COWORK-030, 17.11 Pass qisman — 2+ TMC li
vozvrat yo'q edi). Shablon joyi (Cowork 17.11): «Заказы» ro'yxati → qator → «Накладные» → «Общая сумма возврата».
Yozuv: zakaz (QA mijoz, TMS-1 × 1 + TMS litr × 3, Rozrichnaya), ТТН `<cb_prefix>6865-<HHMMSS>` → Отгружен → Доставлен
→ отказ: ikkala TMC «Возврат» 1 («Обмен»).
TMC qo'shilish tartibi (TMS-1, keyin TMS litr) «Порядковый номер» tartibiga teskari: zakaz nakladnoyida («Накладная
№7», TC-CB-9722 jonli) TMS litr → TMS-1. TMC «Порядковый номер» qiymati o'zgartirilmaydi (umumiy TMC) — 3-qadam
(zakaz nakladnoyi bilan bir xil tartib) asosiy tekshiruv.
"""
import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import start_order, ttn as make_ttn
from tests.xtrade.client_bugs.pages.cb_order import CbOrder, num, print_rows
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Возвраты")]

RETURN_FORM = "Общая сумма возврата"
ORDER_FORM = "Накладная №7"
PRODUCTS = (D.TMS1, D.TMS_LITR)


def _names(o: CbOrder, deal: str, form: str, ready: str = "Итого") -> list[str]:
    rep = o.print_form(deal, D.CLIENT_A, form, ready)
    try:
        allure.attach(rep.locator("body").inner_text(), name=form)
        rows = print_rows(rep)
    finally:
        rep.close()
    names = [next((c for c in r if c in PRODUCTS), None) for r in rows]
    names = [n for n in names if n]
    allure.attach("\n".join(map(str, rows)), name=f"{form} — qatorlar")
    assert sorted(names) == sorted(PRODUCTS), f"«{form}» da TMC qatorlari {names} (kutilgan {PRODUCTS}): {rows}"
    return names


@qase.id(131)  # TC-CB-6865
@title("TC-CB-6865 (DEV-6865): vozvrat nakladnoyi «Общая сумма возврата» — TMC tartibi zakaz nakladnoyidagidek")
def test_cb_6865_return_invoice_order_no(auth, page: Page, server: dict, cb_prefix: str):
    o = CbOrder(page, server["base_url"])
    ttn = make_ttn(cb_prefix, "6865")
    main = page.locator("main")
    auth.switch_filial(server["default_filial"])
    before = o.top_deal_id()

    with step(f"0 - Old shart: zakaz TMS-1 × 1 + TMS litr × 3 (ТТН {ttn}) → Отгружен → Доставлен"):
        start_order(o, 1)
        o.add(D.SKLAD, D.PRICE_TYPE, D.TMS_LITR, 3)
        o.to_finish()
        o.save(D.PAYMENT_CASH, ttn)
        row = o.new_order(before, D.CLIENT_A_FULL)
        deal = row["deal_id"]
        allure.attach(str(row), name="zakaz")
        assert row["delivery_number"] == ttn and num(row["total_amount"]) == 410, row
        o.set_status(deal, D.CLIENT_A, "Отгружен")
        o.set_status(deal, D.CLIENT_A, "Доставлен")

    with step("0 - Отказ: TMS-1 va TMS litr «Возврат» 1 → «Обмен» → «Сохранить» (2 TMC li vozvrat)"):
        o.so.open_return(deal)
        for product in PRODUCTS:
            inp = main.locator(".smt-data-row").filter(has_text=f"{product} /").first.locator(
                "[data-smt-col-key=return] input").first
            inp.click(); inp.press("ControlOrMeta+A"); inp.press("Backspace"); inp.fill("1"); inp.press("Tab")
            page.wait_for_timeout(1_500)
        assert num(o.so._order_sum()) == 410 - 110 - D.TMS_LITR_PRICE, f"Сумма заказа: {o.so._order_sum()}"
        o.so._pick("Причина возврата", "Обмен", exact=True)
        o.b.save()
        o.b.confirm_yes_if_any(timeout=10_000)
        page.wait_for_timeout(2_500)
        errs = [t for t in page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t]
        assert not errs, f"отказ saqlanmadi: {errs}"

    with step(f"1 - «Заказы» → qator → «Накладные» → «{RETURN_FORM}»: 2 TMC qatori"):
        ret = _names(o, deal, RETURN_FORM, D.TMS1)

    with step(f"2-3 - «{ORDER_FORM}» (shu zakaz) bilan solishtirish: vozvrat tartibi = zakaz tartibi"):
        order = _names(o, deal, ORDER_FORM)
        assert ret == order, f"«{RETURN_FORM}» tartibi {ret} ≠ «{ORDER_FORM}» tartibi {order} («Порядковый номер»)"
        if order == list(PRODUCTS):
            raise RuntimeError(f"Old shart (muhit): zakaz nakladnoyida ham qo'shilish tartibi {order} — "
                               "«Порядковый номер» farqi yo'q, tartibni tekshirib bo'lmaydi")
