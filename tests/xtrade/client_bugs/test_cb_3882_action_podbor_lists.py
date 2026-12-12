"""
TC-CB-3882 — Aksiya yaratishda «Акция (подбор)» oynasida «Доступные» va «Выбранные» TMC ro'yxatlari ko'rinadi.

Jira: DEV-3882 (Customer Care, yaratilgan 26.11.2024, CLOSED) — mijozda aksiya TMC tanlashda mavjud va tanlangan TMC
ro'yxatlari bo'sh/ko'rinmagan.
TC: SmartUp_QA/Regression/Test_caselar/04_Справочники/22_Акции/test_cases.md (COWORK-031, 17.11 Pass).
Aksiya SAQLANMAYDI (forma «Закрыть» bilan yopiladi) — yozuv yaratilmaydi.
"""
import datetime

import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs.pages.cb_action import BONUS, COND, CbAction
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Акции")]


@qase.id(170)  # TC-CB-3882
@title("TC-CB-3882 (DEV-3882): «Акция (подбор)» — Доступные / Выбранные ko'rinadi, tanlov ishlaydi")
def test_cb_3882_action_podbor_lists(auth, page: Page, server: dict, cb_prefix: str):
    act = CbAction(page, server["base_url"])
    auth.switch_filial(server["default_filial"])

    with step("1 - «Главное» to'ldiriladi → «Далее»: «Условие 1» (ТМЦ / Сет ТМЦ), «Бонус 1»"):
        act.open_create()
        act.fill_main(f"{cb_prefix}{datetime.date.today():%d%m}-3882", D.ZONA, D.SKLAD, mandatory=False)
        act.to_conditions()
        main = page.locator("main")
        for t in ("Условие 1", "Бонус 1", "Сет ТМЦ"):
            expect(main).to_contain_text(t)

    with step("2 - «Бонус 1» qidiruvi: TMC ro'yxati (Название, Тип ТМЦ, Код) va «Показать все»"):
        opts = act.search_options(BONUS, "")
        assert opts and all(o["name"] for o in opts), f"qidiruv ro'yxati bo'sh: {opts}"
        pane = page.locator(".cdk-overlay-pane").last
        for h in ("Название", "Тип ТМЦ", "Код", "Показать все"):
            expect(pane).to_contain_text(h)
        page.keyboard.press("Escape")

    with step("3 - «Показать все» → «Акция (подбор)»: «Доступные» da TMC'lar"):
        dlg = act.open_podbor(BONUS)
        total = act.podbor_total()
        rows = act.podbor_rows()
        allure.attach(f"jami {total}, sahifada {len(rows)}", name="Доступные")
        assert total > 0 and rows, "«Доступные» bo'sh"
        for h in ("Код", "Название", "Производитель", "Тип ТМЦ"):
            expect(dlg).to_contain_text(h)

    with step("4 - TMS-1 «+» → «Выбранные» da TMS-1 (1000, TMS maker, Товар)"):
        act.podbor_page_size(500)
        act.podbor_add(D.TMS1)
        act.podbor_tab("Выбранные")
        sel = act.podbor_rows()
        assert [(r["code"], r["name"], r["producer"], r["kind"]) for r in sel] == \
               [(D.TMS1_CODE, D.TMS1, D.SUPPLIER, "Товар")], f"«Выбранные»: {sel}"

    with step("5 - «Закрыть»; «Условие 1» uchun ham «Показать все» → TMS-1 «+» → ikkala jadvalda TMS-1"):
        act.podbor_close()
        assert act.table_names("value") == [D.TMS1], act.table_names("value")
        act.open_podbor(COND)
        act.podbor_page_size(500)
        act.podbor_add(D.TMS1)
        act.podbor_close()
        assert act.table_names("main_value") == [D.TMS1], act.table_names("main_value")
        act.close_without_save()
