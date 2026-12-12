"""
TC-CB-4961 — Zakaz yaratishda «Клиент» almashtirilsa tasdiq so'raladi va tovarlar faqat «Да» bilan tozalanadi.

Jira: DEV-4961 (Customer Care, yaratilgan 09.06.2025, CLOSED) — mijozda zakaz formasida mijoz so'rovsiz almashgan,
oldingi mijoz uchun qo'shilgan tovarlar qolgan (validatsiyalarni chetlab o'tish mumkin bo'lgan).
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/11_Заказы/test_cases.md (COWORK-017, 16.11 Pass).
Zakaz SAQLANMAYDI (forma «Закрыть» → «Да») — yozuv yaratilmaydi.
"""
import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from config.shards import active_profile
from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs.pages.cb_order import CbOrder, require_option
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Заказы")]

CONFIRM_TEXT = "При изменении Клиента все данные очистятся, Продолжить?"


def _client(o: CbOrder) -> str:
    return o.b.control("Клиент").locator("input").first.input_value().strip()


def _choose_client(o: CbOrder, name: str):
    """«Назад» → 1-qadam → «Клиент» da `name` tanlanadi (tasdiq oynasi ochiq qoladi)."""
    o.page.get_by_role("button", name="Назад", exact=True).first.click()
    expect(o.b.control("Клиент")).to_be_visible(timeout=15_000)
    o.page.wait_for_timeout(1_000)
    o.b._open_select("Клиент")
    o.page.wait_for_timeout(800)
    o.b.filter_dropdown(o.b.control("Клиент"), name, wait_ms=1_800)
    o.b.click_option(o.page.locator(".cdk-overlay-pane").last.get_by_text(name).first)


def _answer(o: CbOrder, button: str):
    dlg = o.page.locator("[role=dialog]:visible").last
    expect(dlg).to_contain_text(CONFIRM_TEXT, timeout=10_000)
    expect(dlg.get_by_role("button", name="Да", exact=True)).to_be_visible()
    expect(dlg.get_by_role("button", name="Нет", exact=True)).to_be_visible()
    assert _client(o).startswith(D.CLIENT_A), f"tasdiqdan oldin mijoz almashdi: {_client(o)!r}"
    o.b.confirm(button, exact=True)
    o.page.wait_for_timeout(1_500)
    o.page.keyboard.press("Escape")
    o.page.wait_for_timeout(500)


@qase.id(102)  # TC-CB-4961
@title("TC-CB-4961 (DEV-4961): «Клиент» almashtirish — tasdiq; «Нет» saqlaydi, «Да» tozalaydi")
def test_cb_4961_order_client_change_confirm(auth, page: Page, server: dict):
    o = CbOrder(page, server["base_url"])
    auth.switch_filial(server["default_filial"])

    with step(f"1 - «Заказ (создание)»: {D.ZONA}, {D.SHTAT}, Клиент A = {D.CLIENT_A_FULL} → «Далее»"):
        o.open_create()
        require_option(o.b, "Рабочая зона", D.ZONA, active_profile())
        o.step1(D.ZONA, D.SHTAT, D.CLIENT_A)

    with step("2 - TMS-2 va TMS-1 (har biri 1) → SKU 2, ИТОГО > 0"):
        o.add(D.SKLAD, D.PRICE_TYPE, D.TMS2, 1)
        o.add(D.SKLAD, D.PRICE_TYPE, D.TMS1, 1)
        before = o.footer()
        allure.attach(str(before), name="A — tovarlar")
        assert before["SKU"] == 2 and before["ИТОГО"] > 0, before

    with step(f"3 - «Назад» → Клиент B = {D.CLIENT_B}: «Подтверждение» (Да / Нет), mijoz hali A"):
        _choose_client(o, D.CLIENT_B)

    with step("4 - «Нет» → «Далее»: Клиент A, TMS-2 va TMS-1, SKU 2, ИТОГО o'zgarmagan"):
        _answer(o, "Нет")
        assert _client(o).startswith(D.CLIENT_A), f"«Нет» dan keyin mijoz: {_client(o)!r}"
        o.so._next()
        assert o.footer() == before, f"«Нет» dan keyin tovarlar o'zgardi: {o.footer()} (avval {before})"
        o.row(D.TMS2), o.row(D.TMS1)

    with step("5 - «Назад» → Клиент B → «Да» → «Далее»: Клиент B, tovar yo'q, SKU 0, ИТОГО 0"):
        _choose_client(o, D.CLIENT_B)
        _answer(o, "Да")
        assert _client(o).startswith(D.CLIENT_B), f"«Да» dan keyin mijoz: {_client(o)!r}"
        o.so._next()
        after = o.footer()
        assert after["SKU"] == 0 and after["ИТОГО"] == 0, f"«Да» dan keyin tovarlar qoldi: {after}, {o.rows()}"
        assert not [r for r in o.rows() if r.get("product_name")], o.rows()

    with step("6 - «Закрыть» → «Все не сохраненные данные будут потеряны…» → «Да»: forma yopiladi"):
        o.close_without_save()
        expect(page.get_by_role("button", name="Далее", exact=True)).to_have_count(0, timeout=15_000)
