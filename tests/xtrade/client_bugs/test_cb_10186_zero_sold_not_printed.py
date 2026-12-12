"""
TC-CB-10186 — «Количество продажи» = 0 bo'lgan TMC bosma shakllarda («Накладные», «Счёт-фактуры») chiqmaydi.

Jira: DEV-10186 (Customer Care, yaratilgan 05.10.2026, CLOSED) — mijozda so'ralgan miqdori bor, lekin «Количество
продажи» 0 bo'lgan TMC накладная va счёт-фактурада 0 / 0 qator bo'lib chiqqan.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/11_Заказы/test_cases.md (COWORK-018, 16.11 **Fail** → BUG-216).
BUG-216 (hali bor: Накладная №7 / № 4 (2012) da «TMS-1 — 0 — 0» qatori, all_type_order_template da «Кол-во SKU : 2») —
test yiqilgan holda qoladi: xfail(strict=True). Bug tuzatilsa XPASS → strict FAILED (xfail olib tashlanadi).
a2 zakaz formasi «Кол-во» = 0 ni qabul qilmaydi (H02-ANOR279-005) — 0 holati Доставлен zakazdan TMS-1 to'liq
«Возврат» (отказ, `order/return?deal_id=`) orqali yaratiladi (TC kabi).
Yozuv: zakaz QA mijoz (QA-E2E Mijoz3010), TMS litr × 2 (100) + TMS-1 × 1 (110), Rozrichnaya, «Наличные деньги»,
ТТН `<cb_prefix>10186-<HHMMSS>` → «Доставлен» → TMS-1 отказ 1 (Итого 200).
7-qadam («Счёт-фактуры» → all_type_order_template) avtomatlashtirilmadi: shakl xlsx sifatida ONLYOFFICE ko'rgichida
(iframe, canvas) ochiladi — matni DOM'da yo'q (25.11 jonli); qo'lda tekshiriladi (TC).
UI qadamlaridagi Playwright expect xatosi RuntimeError ga aylantiriladi — soxta XFAIL bo'lmasin.
"""
import re

import allure
import pytest
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import start_order_with, ttn as make_ttn
from tests.xtrade.client_bugs.pages.cb_order import CbOrder, num, print_rows
from tests.xtrade.e2e_xarid_sotuv.pages._grid import click_row_button
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Заказы")]

REASON = "Обмен"


def _refuse_tms1(o: CbOrder, deal: str) -> None:
    """3-qadam: «Возврат» formasi — TMS-1 qatorida «Возврат» = 1 → «Причина возврата» → «Сохранить» → «Да»."""
    o.so.open_return(deal)
    row = o.page.locator("main .smt-data-row").filter(
        has=o.page.locator("[data-smt-col-key=name]", has_text=f"{D.TMS1} /"))
    expect(row).to_have_count(1, timeout=15_000)
    inp = row.locator("[data-smt-col-key=return] input").first
    inp.click(); inp.press("ControlOrMeta+A"); inp.press("Backspace"); inp.fill("1"); inp.press("Tab")
    o.page.wait_for_timeout(1_500)
    o.so._pick("Причина возврата", REASON, exact=True)
    o.b.save()
    o.page.wait_for_timeout(1_000)
    o.so._confirm_yes_if_any()
    o.page.wait_for_timeout(2_500)
    errs = [t for t in o.page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t]
    if errs:
        raise RuntimeError(f"zakaz {deal}: TMS-1 отказ saqlanmadi: {errs}")


def _print_text(o: CbOrder, deal: str, menu: list[str]) -> str:
    """Ro'yxat qatori → «Накладные» → menyu yo'li (`menu`, oxirgisi — shakl nomi) → yangi oyna matni."""
    o.so._find_row(D.CLIENT_A, str(deal))
    click_row_button(o.b, str(deal), "Накладные", exact=True)
    for sub in menu[:-1]:
        o.page.locator(".cdk-overlay-pane").last.get_by_text(sub, exact=True).first.click()
        o.page.wait_for_timeout(1_000)
    with o.page.context.expect_page(timeout=60_000) as info:
        o.page.locator(".cdk-overlay-pane").last.get_by_text(menu[-1], exact=True).first.click()
    rep = info.value
    try:
        rep.wait_for_load_state("load", timeout=60_000)
        expect(rep.locator("body")).to_contain_text(D.TMS_LITR, timeout=60_000)
        text = rep.locator("body").inner_text()
        rows = print_rows(rep)
    finally:
        rep.close()
    allure.attach(text, name=" → ".join(menu))
    allure.attach(str(rows), name=f"{menu[-1]} — qatorlar")
    return text


def _tms1_lines(text: str) -> list[str]:
    """Shakl matnidagi TMS-1 bor qatorlar (mahsulot nomi «TMS-1», «TMS-10…» emas)."""
    return [ln for ln in text.splitlines() if re.search(rf"(?<![\w-]){re.escape(D.TMS1)}(?![\w\d])", ln)]


@pytest.mark.cb_bug
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="BUG-216 / DEV-10186: «Количество продажи» = 0 bo'lgan TMC bosma shakllarda 0 / 0 qator bo'lib chiqadi")
@qase.id(103)  # TC-CB-10186
@title("TC-CB-10186 (DEV-10186): «Количество продажи» = 0 TMC — Накладная №7 / № 4 (2012) da yo'q")
def test_cb_10186_zero_sold_not_printed(auth, page: Page, server: dict, cb_prefix: str):
    o = CbOrder(page, server["base_url"])
    ttn = make_ttn(cb_prefix, "10186")
    auth.switch_filial(server["default_filial"])
    forms: dict[str, str] = {}
    try:
        with step(f"1 - Zakaz: TMS litr × 2 + TMS-1 × 1, «Наличные деньги», ТТН {ttn} → Сумма 310"):
            before = o.top_deal_id()
            start_order_with(o, D.TMS_LITR, 2)
            o.add(D.SKLAD, D.PRICE_TYPE, D.TMS1, 1)
            f = o.footer()
            if f["ИТОГО"] != 310:
                raise RuntimeError(f"Old shart: ИТОГО 310 emas (narxlar o'zgargan?): {f}")
            o.to_finish()
            o.save(D.PAYMENT_CASH, ttn)
            row = o.new_order(before, D.CLIENT_A_FULL)
            deal = row["deal_id"]
            allure.attach(str(row), name="zakaz")
            if row["delivery_number"] != ttn or num(row["total_amount"]) != 310:
                raise RuntimeError(f"zakaz {deal} ro'yxatda kutilgandek emas: {row}")

        with step("2 - «Изменить статус» → «Доставлен»"):
            o.set_status(deal, D.CLIENT_A, "Доставлен")

        with step("3 - «Возврат» (отказ): TMS-1 «Возврат» = 1 → «Сохранить» → «Да»"):
            _refuse_tms1(o, deal)

        with step("4 - Заказ / Просмотр: TMS-1 «Количество продажи» 0, pastda «Итого: 200»"):
            o.open_view(deal)
            vf = o.view_footer()
            allure.attach(str(vf), name="Просмотр — jami")
            if vf["Итого"] != 200:
                raise RuntimeError(f"zakaz {deal}: отказдан keyin «Итого» 200 emas: {vf}")

        with step("5 - «Накладные» → «Накладная №7»"):
            forms["Накладная №7"] = _print_text(o, deal, ["Накладная №7"])
        with step("6 - «Накладные» → «Накладная № 4 (2012)»"):
            forms["Накладная № 4 (2012)"] = _print_text(o, deal, ["Накладная № 4 (2012)"])
    except AssertionError as e:
        raise RuntimeError(f"UI/tayyorlash xatosi (BUG-216 assert'i emas): {e}") from e

    with step("Natija: TMS-1 («Количество продажи» 0) Накладная №7 va № 4 (2012) da yo'q"):
        found = {name: _tms1_lines(text) for name, text in forms.items()}
        found = {k: v for k, v in found.items() if v}
        assert not found, f"zakaz {deal}: «Количество продажи» 0 bo'lgan TMS-1 bosma shakllarda bor (BUG-216): {found}"
