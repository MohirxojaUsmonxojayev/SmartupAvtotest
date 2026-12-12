"""
TC-CB-6979 — To'lov turi sharti bor aksiya: bonus faqat «Перечисление» zakazida, zakazda «Тип оплаты» to'g'ri.

Jira: DEV-6979 (Customer Care, yaratilgan 07.01.2026, CLOSED) — mijozda aksiya naqd va terminal zakazlarida ham
qo'llangan, zakazga to'lov turi tortilmagan.
TC: SmartUp_QA/Regression/Test_caselar/04_Справочники/22_Акции/test_cases.md (COWORK-017, 16.11 Pass).
Yozuvlar: aksiya `<cb_prefix><DDMM>-6979-<HHMMSS>` (Room - Yashnobod, Перечисление, TMS litr ≥ 7 → TMS litr 1;
oxirida «Неактивный»), 3 ta zakaz (TMS litr × 7): ТТН `…6979-N/-T/-P-<HHMMSS>`.
Jonli (s0, 24.11.2026): tasdiq matni «…не совпадают. Хотите убрать акцию…» (TC'da «!» bilan).
"""
import datetime

import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import (action_name, choose_payment, create_litr_bonus_action,
                                                   litr_order_with_bonus, view_has_promo_tab)
from tests.xtrade.client_bugs.pages.cb_action import CbAction
from tests.xtrade.client_bugs.pages.cb_order import CbOrder, num
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Акции")]

MISMATCH = "Типы оплат акции и тип оплаты заказа не совпадают"


def _ttn(cb_prefix: str, kind: str) -> str:
    return f"{cb_prefix}6979{kind}{datetime.datetime.now():%H%M%S}"[:20]


def _dialog(o: CbOrder):
    dlg = o.page.locator("[role=dialog]:visible").last
    expect(dlg).to_contain_text(MISMATCH, timeout=10_000)
    expect(dlg).to_contain_text("Хотите убрать акцию из заказа")
    return dlg


def _view(o: CbOrder, ttn: str) -> tuple[dict, dict]:
    row = o.find_by_ttn(ttn)
    o.open_view(row["deal_id"])
    return row, o.view_footer()


@qase.id(167)  # TC-CB-6979
@title("TC-CB-6979 (DEV-6979): to'lov turi sharti — bonus faqat «Перечисление» zakazida")
def test_cb_6979_action_payment_type(auth, page: Page, server: dict, cb_prefix: str, cb_action_cleanup: list):
    act, o = CbAction(page, server["base_url"]), CbOrder(page, server["base_url"])
    name = action_name(cb_prefix, "6979")
    main = page.locator("main")
    auth.switch_filial(server["default_filial"])

    with step(f"1-2 - Aksiya «{name}»: Типы оплат Перечисление, TMS litr ≥ 7 → TMS litr 1 → «Активный»"):
        create_litr_bonus_action(act, name, cleanup=cb_action_cleanup)
        assert "Активный" in act.list_row(name)

    with step("3 - Zakaz 1: TMS litr × 7 → «Акции»: Типы оплат Перечисление, bonus → «Получить»; 3-qadamda Тип оплаты bo'sh"):
        litr_order_with_bonus(o, name)
        expect(main).to_contain_text(name)
        expect(main).to_contain_text("Типы оплат: Перечисление")
        o.to_finish()
        assert o.finish_value("Тип оплаты") == "", f"«Тип оплаты» oldindan to'ldirilgan: {o.finish_value('Тип оплаты')}"

    ttn_n = _ttn(cb_prefix, "-N")
    with step(f"4-5 - «Наличные деньги» → tasdiq → «Да» (aksiya olib tashlanadi) → ТТН {ttn_n} → «Сохранить»"):
        choose_payment(o, D.PAYMENT_CASH)
        _dialog(o).get_by_role("button", name="Да", exact=True).click()
        page.wait_for_timeout(2_000)
        assert o.finish_value("Тип оплаты") == D.PAYMENT_CASH, o.finish_value("Тип оплаты")
        o.save(None, ttn_n)
        row, f = _view(o, ttn_n)
        allure.attach(f"{row}\n{f}", name="zakaz N")
        assert o.view_field("Тип оплаты") == D.PAYMENT_CASH, o.view_field("Тип оплаты")
        assert f["Общее количество"] == 7 and f["Итого"] == 700, f
        assert not view_has_promo_tab(o), "Наличные деньги zakazida «Акция» (bonus) tabi bor"

    ttn_t = _ttn(cb_prefix, "-T")
    with step("6 - Zakaz 2: «Терминал» → tasdiqda «Нет» → Тип оплаты tozalanadi, aksiya qoladi"):
        litr_order_with_bonus(o, name)
        o.to_finish()
        choose_payment(o, "Терминал")
        _dialog(o).get_by_role("button", name="Нет", exact=True).click()
        page.wait_for_timeout(2_000)
        assert o.finish_value("Тип оплаты") == "", f"«Нет» dan keyin Тип оплаты: {o.finish_value('Тип оплаты')}"

    with step(f"7 - «Терминал» qayta → «Да» → ТТН {ttn_t} → «Сохранить» → Терминал, 700, «Акция» yo'q, kol-vo 7"):
        choose_payment(o, "Терминал")
        _dialog(o).get_by_role("button", name="Да", exact=True).click()
        page.wait_for_timeout(2_000)
        o.save(None, ttn_t)
        row, f = _view(o, ttn_t)
        allure.attach(f"{row}\n{f}", name="zakaz T")
        assert o.view_field("Тип оплаты") == "Терминал", o.view_field("Тип оплаты")
        assert num(row["total_amount"]) == 700 and f["Общее количество"] == 7, (row, f)
        assert not view_has_promo_tab(o), "Терминал zakazida «Акция» (bonus) tabi bor"

    ttn_p = _ttn(cb_prefix, "-P")
    with step(f"8 - Zakaz 3: «Перечисление» → tasdiq oynasi yo'q → ТТН {ttn_p} → «Акция» tabida TMS litr 1, aksiya"):
        litr_order_with_bonus(o, name)
        o.to_finish()
        choose_payment(o, D.PAYMENT_TRANSFER)
        dialogs = [t for t in page.locator("[role=dialog]:visible").all_inner_texts() if MISMATCH in t]
        assert not dialogs, f"Перечисление tanlanganda tasdiq oynasi chiqdi: {dialogs}"
        assert o.finish_value("Тип оплаты") == D.PAYMENT_TRANSFER, o.finish_value("Тип оплаты")
        o.save(None, ttn_p)
        row, f = _view(o, ttn_p)
        assert o.view_field("Тип оплаты") == D.PAYMENT_TRANSFER, o.view_field("Тип оплаты")
        assert num(row["total_amount"]) == 700, row
        assert view_has_promo_tab(o), "Перечисление zakazida «Акция» (bonus) tabi yo'q"
        main.locator("button").filter(has_text="Акция").last.click()
        page.wait_for_timeout(2_500)
        text = main.inner_text()
        tail = text[text.find("Код ТМЦ"):]
        allure.attach(tail[:1500], name="«Акция» tabi")
        assert D.TMS_LITR in tail and name in tail, f"«Акция» tabida bonus/aksiya yo'q:\n{tail[:800]}"
        assert o.view_footer()["Общее количество"] == 1, f"«Акция» tabi: bonus TMS litr 1 — {o.view_footer()}"

    with step("9 - Tozalash: aksiya «Неактивный»"):
        act.deactivate(name)
