"""
TC-CB-6926 — «Акт-сверки»: «Проекты» filtri faqat faol proyektlarni taklif qiladi; «Все проекты» bilan akt shakllanadi.

Jira: DEV-6926 (Customer Care, yaratilgan 05.01.2026, CLOSED) — zakazda tanlangan proyekt keyin nofaol qilingani uchun
o'tgan davr zakazi aktda chiqmagan. Tuzatish: proyekt tanlashda faqat faollar, «Все» — barcha proyektlar bo'yicha.
TC: SmartUp_QA/Regression/Test_caselar/08_Финансы/20_Акт сверки/test_cases.md (COWORK-035, 22.11 Pass qisman).
Faqat o'qish. Avtotestda: 1-qadam (ro'yxat = `data.ACTIVE_PROJECTS`, 22.11 Cowork tasdiqlagan faol proyektlar) va
2-qadam o'xshashi («Все проекты» bilan QA mijoz akti xatosiz, zakaz qatori bor). Nofaol proyektli zakaz varianti YO'Q:
QA proyekt yaratish/nofaol qilish — filial tuzilmasi spravochnigi (umumiy sozlama, Mokhir ruxsati kerak — TC ham
tekshirmagan).
"""
import datetime

import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import _recon as R
from tests.xtrade.client_bugs import data as D
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Акт сверки")]


@qase.id(188)  # TC-CB-6926
@title("TC-CB-6926 (DEV-6926): Акт-сверки — «Проекты» ro'yxatida faqat faol proyektlar")
def test_cb_6926_recon_act_active_projects(auth, page: Page, server: dict):
    b = BasePage(page)
    auth.switch_filial(server["default_filial"])

    with step("1 - «Проекты»: «Все проекты» belgisi olinadi → ro'yxat = faqat faol proyektlar"):
        R.open_form(b, server["base_url"])
        ctl = b.control("Проекты")
        ctl.get_by_role("checkbox").first.click()
        page.wait_for_timeout(1_000)
        ctl.locator("smt-select-trigger").first.click()
        pane = page.locator(".cdk-overlay-container")
        expect(pane).to_contain_text(D.ACTIVE_PROJECTS[0], timeout=20_000)
        page.wait_for_timeout(1_500)
        opts = [t.strip() for t in pane.inner_text().split("\n") if t.strip()]
        allure.attach("\n".join(opts), name="Проекты")
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)
        assert sorted(opts) == sorted(D.ACTIVE_PROJECTS), \
            f"«Проекты» ro'yxati faol proyektlar emas: {opts} (kutilgan {list(D.ACTIVE_PROJECTS)})"

    with step(f"2 - «Все проекты» qaytariladi, «Контрагент» = {D.RECON_CLIENT} → «Сформировать»: zakaz qatori bor"):
        ctl.get_by_role("checkbox").first.click()
        page.wait_for_timeout(800)
        expect(ctl).to_contain_text("Все проекты")
        R.set_dates(page, D.RECON_BEGIN, f"{datetime.date.today():%d.%m.%Y}")
        b.select("Контрагент", D.RECON_CLIENT, search=D.RECON_CLIENT, exact=False)
        act = R.generate(page)
        allure.attach("\n".join(" ¦ ".join(r) for r in act.raw), name="akt")
        assert any(d["name"].startswith("Заказ") for d in act.docs), f"aktda zakaz qatori yo'q: {act.docs}"
