"""
TC-CB-6913 — Arxiv zakaz bo'yicha vozvratda «Частичный возврат» belgilansa, «ТМЦ» qadamida «Подбор» qaytariladigan
SKU'larni ko'rsatadi va tanlanadi.

Jira: DEV-6913 (Customer Care, yaratilgan 30.12.2025, CLOSED) — mijozda «Частичный возврат» bilan ТМЦ moduli bo'sh,
«Полный возврат» da SKU'lar ko'ringan.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/14_Возвраты/test_cases.md (COWORK-030, 16–17.11 Pass).
Old shart (avtotest o'zi yaratadi): arxivlangan QA zakaz TMS-1 × 3 (Sotish sum). Vozvrat SAQLANMAYDI.
Jonli (s0, 24.11.2026): «Возврат (подбор)» — Доступные / Выбранные tablari; qatorda «Количество» yozilib «Действия»
tugmasi bilan «Выбранные» ga o'tadi; «Закрыть» tanlovni hujjatga qo'llaydi.
"""
import allure
import pytest
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import ttn as make_ttn
from tests.xtrade.client_bugs._return_flow import archived_order
from tests.xtrade.client_bugs.pages.cb_order import _ROW_JS, CbOrder, num
from tests.xtrade.client_bugs.pages.cb_return import CbReturn
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Возвраты")]


@qase.id(130)  # TC-CB-6913
# faqat SessionLost (sessiya uzilishi, run #21 CODE-147) uchun 1 marta qayta; boshqa xatolar rerun qilinmaydi
@pytest.mark.flaky(reruns=1, reruns_delay=3, only_rerun=["SessionLost"])
@title("TC-CB-6913 (DEV-6913): «Частичный возврат» — «Подбор» da zakaz SKU'lari ko'rinadi va tanlanadi")
def test_cb_6913_partial_return_podbor(auth, page: Page, server: dict, cb_prefix: str):
    o, rt = CbOrder(page, server["base_url"]), CbReturn(page, server["base_url"])
    ttn = make_ttn(cb_prefix, "6913")
    main = page.locator("main")
    auth.switch_filial(server["default_filial"])

    with step(f"0 - Old shart: QA zakaz TMS-1 × 3, ТТН {ttn} → Доставлен → Архив"):
        deal = archived_order(o, ttn, qty=3)["deal_id"]

    with step("1 - «ИД заказа» = arxiv zakaz, «Склад» WH-Yashnobod → Клиент / zona / штат / valyuta to'ladi; "
              "«Частичный возврат» ko'rinadi"):
        rt.open_create()
        rt.pick_order(deal)
        for label in ("Рабочая зона", "Штат", "Клиент", "Валюта"):
            assert rt.value(label), f"«{label}» avtomatik to'lmadi"
        expect(main.get_by_text("Частичный возврат", exact=True)).to_be_visible(timeout=10_000)
        rt.fill_main(D.SKLAD, partial=True)

    with step("2 - «Частичный возврат» ✓ → «Далее» → «ТМЦ» qadami (qatorlar bo'sh, «Подбор» bor)"):
        rt.next()
        expect(main.get_by_role("button", name="Подбор")).to_be_visible(timeout=15_000)

    with step("3 - «Подбор» → «Доступные» da zakaz SKU'si: TMS-1, «Кол-во заказа» 3"):
        main.get_by_role("button", name="Подбор").first.click()
        pane = page.locator(".cdk-overlay-pane").filter(has_text="Возврат (подбор)").last
        rows = pane.locator(".smt-data-row")
        expect(rows.first).to_be_visible(timeout=30_000)
        page.wait_for_timeout(1_500)
        avail = [r.evaluate(_ROW_JS) for r in rows.all()]
        allure.attach("\n".join(map(str, avail)), name="Подбор — Доступные")
        tms1 = [r for r in avail if r.get("product_name", "").startswith(f"{D.TMS1} /")]
        assert tms1, f"«Частичный возврат» «Подбор» da zakaz SKU'si yo'q (bo'sh modul): {avail}"
        assert num(tms1[0]["order_quantity"]) == 3, tms1[0]

    with step("4 - «Количество» 1 → «Действия» → «Выбранные» da TMS-1 × 1 → «Закрыть» → hujjatda qator"):
        row = rows.filter(has_text=D.TMS1_FULL).first
        inp = row.locator("[data-smt-col-key=quantity] input").first
        inp.click(); inp.fill("1"); inp.press("Tab")
        page.wait_for_timeout(1_500)
        row.get_by_role("button", name="Действия").click()
        page.wait_for_timeout(1_500)
        pane.get_by_role("tab", name="Выбранные").click()
        page.wait_for_timeout(2_000)
        chosen = [r.evaluate(_ROW_JS) for r in pane.locator(".smt-data-row").all()]
        assert [(c["product_name"], num(c["quantity"])) for c in chosen] == [(D.TMS1_FULL, 1)], chosen
        pane.get_by_role("button", name="Закрыть", exact=True).click()
        page.wait_for_timeout(2_000)
        r = rt.row(D.TMS1)
        assert num(r["quantity"]) == 1 and num(r["order_quantity"]) == 3, r

    with step("5 - Vozvrat saqlanmaydi: «Закрыть» → «Да»"):
        rt.page.get_by_role("button", name="← Назад").first.click()
        page.wait_for_timeout(1_000)
        main.get_by_role("button", name="Закрыть", exact=True).first.click()
        rt.b.confirm_yes_if_any(timeout=5_000)
