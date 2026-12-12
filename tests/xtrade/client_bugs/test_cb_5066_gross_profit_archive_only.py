"""
TC-CB-5066 — «Валовая прибыль (убыток)»: «Доставлен»/«Отгружен» holatidagi zakaz hisobotga kirmaydi, faqat «Архив».

Jira: DEV-5066 (Customer Care, yaratilgan 26.06.2025, CLOSED) — arxivlanmagan (Shipped) zakazlar ham hisoblangan,
valovaya pribyl manfiy chiqqan. DoD: 2 zakaz (1 Архив, 1 Отгружен) — faqat 1 tasi hisobotda.
TC: SmartUp_QA/Regression/Test_caselar/08_Финансы/21_Валовая прибыль/test_cases.md (COWORK-035, 22.11 Pass).
Old shart (Cowork QA ma'lumoti, o'tgan davr): QA-C040-TMC — 18–22.11.2026 da Архив zakaz 2 000 va «Доставлен» zakaz
921144 (5 000). Avtotest 921144 hali «Доставлен» ekanini tekshiradi (aks holda muhit xatosi). Faqat o'qish:
3-qadam (Доставлен → Архив, ixtiyoriy) bajarilmaydi — old shartni buzadi.
Hisobot — eski UI (`#/!<sessiya>/trade/rep/gross_profit`), global qidiruv «Валовая прибыль» orqali ochiladi;
«HTML» yangi oynada (`/b/trade/rep/gross_profit:run`).
"""
import re

import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs.pages.cb_order import CbOrder, num
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Валовая прибыль")]

COLUMNS = ("ТМЦ", "Производитель", "Выручка от продаж", "Сумма себестоимости", "Валовая прибыль", "Рентабельность (%)")


def _open_report(page: Page):
    page.get_by_role("button", name="Поиск").first.click()
    page.wait_for_timeout(1_000)
    page.keyboard.type("Валовая прибыль", delay=50)
    hit = page.locator(".cdk-overlay-container").get_by_text("Валовая прибыль (убыток)", exact=True).first
    expect(hit).to_be_visible(timeout=15_000)
    page.keyboard.press("Enter")
    expect(page).to_have_url(re.compile(r"/trade/rep/gross_profit"), timeout=30_000)
    expect(page.locator("input[ng-model='d.begin_date']")).to_be_visible(timeout=30_000)


def _date(page: Page, model: str, value: str):
    el = page.locator(f"input[ng-model='{model}']")
    el.click(); el.fill(value); el.press("Enter")
    page.wait_for_timeout(400)
    expect(el).to_have_value(value)


@qase.id(190)  # TC-CB-5066
@title("TC-CB-5066 (DEV-5066): Валовая прибыль — «Доставлен» zakaz kirmaydi, faqat «Архив»")
def test_cb_5066_gross_profit_archive_only(auth, page: Page, server: dict):
    o = CbOrder(page, server["base_url"])
    auth.switch_filial(server["default_filial"])

    with step(f"0 - Old shart: zakaz {D.GP_DELIVERED_DEAL} ({D.GP_TMC}, {D.GP_DELIVERED_REVENUE}) hali «Доставлен»"):
        try:
            row = o.list_row(D.GP_DELIVERED_DEAL, D.CLIENT_B5980)
        except AssertionError as e:   # profil user'i zonani ko'rmaydi (S3) yoki zakaz yo'q
            raise RuntimeError(f"Old shart (muhit): zakaz {D.GP_DELIVERED_DEAL} ro'yxatda ko'rinmadi: {e}") from e
        allure.attach(str(row), name=f"zakaz {D.GP_DELIVERED_DEAL}")
        if row.get("status_name") != "Доставлен" or num(row.get("total_amount")) != D.GP_DELIVERED_REVENUE:
            raise RuntimeError(f"Old shart buzilgan (muhit): zakaz {D.GP_DELIVERED_DEAL} = {row}")

    with step(f"1 - «Параметры»: {D.GP_PERIOD[0]}–{D.GP_PERIOD[1]}, Характеристика «Группа», Подтипы «Все», "
              f"«Разделить по ТМЦ» ✓ → «HTML»: ustunlar"):
        _open_report(page)
        _date(page, "d.begin_date", D.GP_PERIOD[0])
        _date(page, "d.end_date", D.GP_PERIOD[1])
        grp = page.locator("input[ng-model='d.product_group_name']")
        if grp.input_value() != "Группа":   # parametrlar sessiyada eslab qolinadi
            grp.click(); grp.fill(""); grp.press_sequentially("Груп", delay=100)
            page.locator(".hint-item:visible").filter(has_text="Группа").first.click()
        expect(grp).to_have_value("Группа")
        assert page.locator("input[ng-model='q.is_all_product_types']").is_checked(), "«Подтипы» = Все emas"
        split = page.locator("input[ng-model='d.split_by_products']")
        if not split.is_checked():
            split.check(force=True)
        with page.context.expect_page(timeout=60_000) as info:
            page.get_by_role("button", name="HTML", exact=True).click()
        rep = info.value
        rep.wait_for_load_state("load", timeout=90_000)
        expect(rep.locator("body")).to_contain_text("Итого", timeout=90_000)
        rows = rep.locator("tr").evaluate_all("rs=>rs.map(r=>[...r.cells].map(c=>c.innerText.trim()))")
        rep.close()
        header = next((r for r in rows if r and r[0] == "ТМЦ"), None)
        assert header and tuple(header[:6]) == COLUMNS, f"hisobot ustunlari: {header}"

    with step(f"2 - {D.GP_TMC}: «Выручка от продаж» = {D.GP_ARCHIVE_REVENUE} (faqat Архив), "
              f"Доставлен zakaz ({D.GP_DELIVERED_REVENUE}) qo'shilmagan"):
        mine = [r for r in rows if r and r[0] == D.GP_TMC]
        allure.attach("\n".join("\t".join(r) for r in rows), name="Валовая прибыль")
        assert len(mine) == 1, f"hisobotda «{D.GP_TMC}» qatori 1 ta emas: {mine}"
        revenue = num(mine[0][2])
        assert revenue == D.GP_ARCHIVE_REVENUE, \
            f"«Выручка от продаж» {revenue} ≠ {D.GP_ARCHIVE_REVENUE} (Доставлен zakaz hisoblangan bo'lsa " \
            f"{D.GP_ARCHIVE_REVENUE + D.GP_DELIVERED_REVENUE})"
