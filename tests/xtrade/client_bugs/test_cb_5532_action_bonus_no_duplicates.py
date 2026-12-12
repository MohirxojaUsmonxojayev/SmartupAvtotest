"""
TC-CB-5532 — Aksiya «Бонус» TMC tanlovida har bir TMC bir marta ko'rinadi, dublikat yo'q.

Jira: DEV-5532 (Customer Care, yaratilgan 02.09.2025, CLOSED) — mijozda bitta TMC bonuslar bo'limida takror chiqqan.
TC: SmartUp_QA/Regression/Test_caselar/04_Справочники/22_Акции/test_cases.md (COWORK-031, 17.11 Pass).
Avtotestda «nomi yagona TMC» — TMS-1 (kod 1000) qidiruvi; «Доступные» to'liq (500 qator/sahifa) — (Код, Название)
juftligi takrorlanmaydi. Aksiya saqlanmaydi.
"""
import datetime
from collections import Counter

import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs.pages.cb_action import BONUS, CbAction
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Акции")]


@qase.id(171)  # TC-CB-5532
@title("TC-CB-5532 (DEV-5532): «Бонус 1» TMC tanlovida dublikat yo'q")
def test_cb_5532_action_bonus_no_duplicates(auth, page: Page, server: dict, cb_prefix: str):
    act = CbAction(page, server["base_url"])
    auth.switch_filial(server["default_filial"])

    with step("0 - «Акции» → «Создать» → «Главное» → «Далее» («Условия»)"):
        act.open_create()
        act.fill_main(f"{cb_prefix}{datetime.date.today():%d%m}-5532", D.ZONA, D.SKLAD, mandatory=False)
        act.to_conditions()

    with step("1 - «Бонус 1» qidiruvi kod «1000» — TMS-1 bitta qator"):
        opts = act.search_options(BONUS, D.TMS1_CODE)
        allure.attach(str(opts), name="qidiruv")
        hits = [o for o in opts if o["name"] == D.TMS1]
        assert len(hits) == 1, f"qidiruvda TMS-1 {len(hits)} marta: {opts}"
        page.keyboard.press("Escape")

    with step("2 - «Показать все» → «Доступные» (barcha sahifa): har TMC bir marta"):
        act.open_podbor(BONUS)
        total = act.podbor_total()
        assert total <= 500, f"TMC {total} ta — 500 dan ko'p, sahifalash kerak"
        act.podbor_page_size(500)
        rows = act.podbor_rows()
        assert len(rows) == total, f"sahifada {len(rows)} qator, jami {total}"
        dup = [k for k, n in Counter((r["code"], r["name"]) for r in rows).items() if n > 1]
        assert not dup, f"«Доступные» da takrorlangan TMC: {dup}"

    with step("3 - TMS-1 «+» → «Выбранные»: TMS-1 bitta qator"):
        act.podbor_add(D.TMS1)
        act.podbor_tab("Выбранные")
        sel = [r["name"] for r in act.podbor_rows()]
        assert sel == [D.TMS1], f"«Выбранные»: {sel}"
        act.podbor_close()
        assert act.table_names("value") == [D.TMS1], act.table_names("value")
        act.close_without_save()
