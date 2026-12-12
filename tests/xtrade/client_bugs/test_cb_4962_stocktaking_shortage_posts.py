"""
TC-CB-4962 — «Разрешить проводку» belgilangan inventarizatsiya (kamomad, qoldiq yetarli) xatosiz «Проведена» bo'ladi —
«лимит счёта … превышен» chiqmaydi.

Jira: DEV-4962 (Customer Care, 09.06.2025, CLOSED) — «Allow Posting» bilan inventarizatsiyada «Account 10710 limit
exceeded», qoldiq yetarli bo'lsa ham.
TC: SmartUp_QA/Regression/Test_caselar/01_Склад/09_Инвентаризации/test_cases.md (COWORK-038, 22.11 Pass).
Ma'lumot TC'dagidan farqli (mantiq bir xil): QA TMC o'rniga TMS-1 ning o'z kartasi — old shart (qoldiq 1) test o'zi
yaratadi: `<cb_prefix><DDMM>-4962-<HHMMSS>` karta bo'yicha ortiqcha +1 (hujjat «…-P», проведено), so'ng shu karta
fakt 0 → kamomad −1 (hujjat «…-M»). Umumiy TMS-1 qoldig'iga ta'siri 0. Import usuli — TC-CB-5887 (`_stocktaking.py`).
4-qadam (TMC kartasi «Корректировки») — TC-CB-3479 testida; 5-qadam («Проводки счетов») avtotestda yo'q (Cowork ham
tekshirmagan; schyot sozlamasi umumiy).
"""
import datetime

import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import _stocktaking as S
from tests.xtrade.client_bugs.pages.cb_order import num
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Инвентаризации")]


@qase.id(87)  # TC-CB-4962
@title("TC-CB-4962 (DEV-4962): «Разрешить проводку» bilan kamomadli inventarizatsiya xatosiz «Проведена»")
def test_cb_4962_stocktaking_shortage_posts(auth, page: Page, server: dict, cb_prefix: str, tmp_path):
    b = BasePage(page)
    base = server["base_url"]
    now = datetime.datetime.now()
    card = f"{cb_prefix}{now:%d%m}-4962-{now:%H%M%S}"
    auth.switch_filial(server["default_filial"])

    with step(f"0 - Old shart: karta {card} bo'yicha ortiqcha +1 (hujjat {card}-P) → «Проведена»"):
        S.create(b, base, f"{card}-P", card, 1, tmp_path)
        S.post(b)
        r = S.list_row(b, base, f"{card}-P")
        allure.attach(str(r), name="ortiqcha hujjat")
        assert r["status_name"] == "Проведена" and num(r["c_income_amount"]) > 0, f"ortiqcha hujjat: {r}"

    with step(f"1-2 - «Создать» {card}-M: «Разрешить проводку» standart ✓; karta {card} «Кол-во по факту» 0"):
        rows = S.create(b, base, f"{card}-M", card, 0, tmp_path)
        allure.attach(str(rows), name="kamomad hujjat qatorlari")
        assert len(rows) == 1, f"hujjatda karta {card} qatori {len(rows)} ta: {rows}"
        r = rows[0]
        assert (num(r["balance"]), num(r["new_quant"]), num(r["quantity"])) == (1, 0, -1), \
            f"qator: Общий остаток 1, Кол-во по факту 0, Разница -1 kutilgan: {r}"

    with step("3 - «Провести» → «Да»: xato yo'q; ro'yxatda «Проведена», «Сумма недостач» > 0"):
        S.post(b)
        r = S.list_row(b, base, f"{card}-M")
        allure.attach(str(r), name="kamomad hujjat")
        assert r["status_name"] == "Проведена", f"holat: {r}"
        assert num(r["c_expense_amount"]) > 0, f"«Сумма недостач» (c_expense_amount) > 0 emas: {r}"
