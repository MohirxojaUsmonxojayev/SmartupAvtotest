"""
TC-CB-8997 — «Оплата от клиента» «Провести взаимозачёт» bilan xatosiz o'tadi va mijoz balansida aks etadi.

Jira: DEV-8997 (Customer Care, yaratilgan 25.06.2026, CLOSED) — mijozda «Провести» bosilganda modal xato
`PLS-00201: identifier 'BLX_WATCHER.ON_OPERATION_POST' must be declared`, hujjat o'tmagan, balans o'zgarmagan.
TC: SmartUp_QA/Regression/Test_caselar/08_Финансы/11_Оплаты от клиентов/test_cases.md (COWORK-016, 16.11 Pass).
Yozuvlar: 2 ta «Оплата от клиента» `<cb_prefix><DDMM>-8997-1/-2` (QA mijoz, 1 000 so'm, Наличные деньги, проведено;
2-si «С учётом консигнации»). Mijoz balansi har biriga +1 000.
"""
import datetime
import re

import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs.pages.cb_order import _ROW_JS, num
from tests.xtrade.e2e_xarid_sotuv.pages.client_payment_page import ClientPaymentPage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Оплаты от клиентов")]

OFFSET_FLAGS = ("С учётом консигнации", "По договору", "По типу оплаты", "По проекту")


def _balance(cp: ClientPaymentPage) -> float:
    inp = cp.page.locator("smt-control").filter(has_text="Баланс").first.locator("input").first
    expect(inp).not_to_have_value("", timeout=10_000)
    return num(inp.input_value())


def _flag(cp: ClientPaymentPage, text: str):
    return cp.page.locator("main label").filter(has_text=re.compile(rf"^\s*{re.escape(text)}\s*$")).first.get_by_role(
        "checkbox")


def _post(cp: ClientPaymentPage, number: str, *, consignment: bool) -> float:
    """Forma → Номер, Клиент (Баланс o'qiladi), Сумма 1 000, Наличные деньги + Касса, «Провести взаимозачёт» ✓
    (consignment — «С учётом консигнации» ✓) → «Провести» → «Да». Qaytaradi: mijoz tanlangandagi Баланс."""
    cp.open_create()
    cp.b.input(label="Номер оплаты", value=number, expect_value=number)
    cp._pick_client(D.CLIENT_A)
    bal = _balance(cp)
    cp.b.input(label="Сумма", value="1000")
    cp._pick("Тип оплаты", D.PAYMENT_CASH, exact=True)
    cp._pick("Касса", D.KASSA, exact=False)
    cp.b.checkbox("Провести взаимозачёт", True, exact=False)
    cp.page.wait_for_timeout(1_000)
    states = {f: _flag(cp, f).get_attribute("aria-checked") for f in OFFSET_FLAGS}
    allure.attach(str(states), name=f"{number}: взаимозачёт belgilari")
    assert states == {"С учётом консигнации": "false", "По договору": "true", "По типу оплаты": "true",
                      "По проекту": "true"}, f"«Провести взаимозачёт» belgilari: {states}"
    if consignment:
        _flag(cp, "С учётом консигнации").click()
        expect(_flag(cp, "С учётом консигнации")).to_have_attribute("aria-checked", "true")
    cp.page.get_by_role("button", name="Провести", exact=True).first.click()
    cp.b.confirm_yes_if_any(timeout=10_000)
    cp.page.wait_for_timeout(3_000)
    errs = [t for t in cp.page.locator("[role=dialog]:visible").all_inner_texts()
            if "Ошибка" in t or "PLS-" in t or "ORA-" in t]
    assert not errs, f"«{number}» o'tkazilmadi — xato oynasi: {errs}"
    return bal


def _list_row(cp: ClientPaymentPage, number: str) -> dict:
    cp.b.open_list_page(cp.base_url + cp.LIST_PATH)
    cell = cp.b.search_list_row(number)
    return cell.locator("xpath=ancestor-or-self::*[contains(@class,'smt-data-row')][1]").evaluate(_ROW_JS)


@qase.id(186)  # TC-CB-8997
@title("TC-CB-8997 (DEV-8997): «Оплата от клиента» — «Провести взаимозачёт» xatosiz, balans +1 000")
def test_cb_8997_client_payment_offset(auth, page: Page, server: dict, cb_prefix: str):
    cp = ClientPaymentPage(page, server["base_url"])
    base = f"{cb_prefix}{datetime.datetime.now():%d%m}-8997-{datetime.datetime.now():%H%M%S}"
    n1, n2 = f"{base}-1", f"{base}-2"
    auth.switch_filial(server["default_filial"])

    with step(f"1-5 - «{n1}»: QA mijoz, 1 000, Наличные деньги / {D.KASSA}, «Провести взаимозачёт» → «Провести»"):
        b0 = _post(cp, n1, consignment=False)
        allure.attach(str(b0), name="B0")

    with step(f"6 - «{n2}»: «С учётом консигнации» ✓ → «Провести»; mijoz tanlanganda Баланс = B0 + 1 000"):
        b1 = _post(cp, n2, consignment=True)
        assert b1 == b0 + 1000, f"1-to'lovdan keyin Баланс {b1} ≠ B0 + 1 000 ({b0 + 1000})"

    with step("7 - Yangi formada shu mijoz → Баланс = B0 + 2 000"):
        cp.open_create()
        cp._pick_client(D.CLIENT_A)
        b2 = _balance(cp)
        assert b2 == b0 + 2000, f"2-to'lovdan keyin Баланс {b2} ≠ B0 + 2 000 ({b0 + 2000})"
        cp.page.get_by_role("button", name="Закрыть", exact=True).first.click()
        cp.b.confirm_yes_if_any(timeout=3_000)

    with step("8 - «Оплаты от клиентов» ro'yxati: ikkala to'lov — 1 000, QA mijoz, проведено"):
        for n in (n1, n2):
            r = _list_row(cp, n)
            allure.attach(str(r), name=n)
            text = " ".join(r.values())
            assert D.CLIENT_A in text and "1 000" in text.replace(" ", " "), f"{n}: {r}"
            assert "Да" in r.values() or any(v == "Проведен" or v.startswith("Провед") for v in r.values()), \
                f"{n}: «Проведено» belgisi yo'q: {r}"
