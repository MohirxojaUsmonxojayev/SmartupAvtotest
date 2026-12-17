"""
TC-CB-3487 — «Возвраты» ro'yxatida «Статус» filtri (Отправлено / Архив / Черновик) shu statusdagi vozvratlarni ko'rsatadi.

Jira: DEV-3487 (Customer Care, yaratilgan 03.10.2024, CLOSED) — «Отправлено» filtri vozvratlarni ko'rsatmagan.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/14_Возвраты/test_cases.md (COWORK-027, 16.11 Pass).
Faqat o'qish. Old shart: filialda har statusda kamida 1 vozvrat («Весь период»da s0 17.12: Отправлено 3 ta) — yo'q bo'lsa muhit xatosi.
CODE-145: ro'yxat default «30 дней» oynasida ochiladi — test «Весь период» ni tanlaydi (CODE-144).

Jonli (s0, 22.11.2026): filtr — `smt-data-table-filter` tugmasi → «Фильтры» paneli, «Статус» bo'limida checkbox'lar
(Черновик / Архив / Отправлено / Отменено) → «Применить»; filtr sahifa qayta ochilganda saqlanmaydi.
Qator → «Просмотреть» → «Возврат (просмотр)», «Статус» — readonly input.
"""
import re

import allure
import pytest
from playwright.sync_api import Page, expect
from qase.pytest import qase

from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Возвраты")]

LIST_PATH = "/a2/anor/mdeal/return/return_list"
STATUSES = ("Отправлено", "Архив", "Черновик")


def _filter_by_status(page: Page, b: BasePage, base_url: str, status: str) -> list[str]:
    """Ro'yxat qayta ochiladi → «Фильтры» → «Статус» = status → «Применить». Qaytaradi: qatorlar statuslari."""
    b.open_list_page(base_url + LIST_PATH)
    # CODE-145: ro'yxat default «30 дней» oynasi bilan ochiladi — eski vozvratlar (Отправлено 17.11, 17.06) oynadan
    # chiqib ketadi (CODE-144, run #20). «Весь период» tanlanadi va :table javobi kutiladi.
    with page.expect_response(lambda r: r.url.split("?")[0].endswith(":table") and r.request.method == "POST",
                              timeout=30_000):
        page.get_by_text("Весь период", exact=True).first.click()
    page.locator("smt-data-table-filter button").first.click()
    panel = page.get_by_text("Фильтры", exact=True).first.locator(
        "xpath=ancestor::*[.//button[normalize-space()='Применить']][1]")
    expect(panel).to_be_visible(timeout=15_000)
    box = panel.get_by_text(status, exact=True).last.locator("xpath=ancestor::label[1]").get_by_role("checkbox")
    expect(box).to_have_attribute("aria-checked", "false")
    box.click()
    expect(box).to_have_attribute("aria-checked", "true")
    with page.expect_response(lambda r: r.url.split("?")[0].endswith(":table") and r.request.method == "POST",
                              timeout=30_000):
        panel.get_by_role("button", name="Применить", exact=True).click()
    page.wait_for_timeout(2_000)
    return page.locator("main smt-data-table .smt-data-row [data-smt-col-key=status_name]").all_text_contents()


@pytest.mark.flaky(reruns=1, reruns_delay=3)  # faqat o'qish
@qase.id(135)  # TC-CB-3487
@title("TC-CB-3487 (DEV-3487): «Возвраты» — «Статус» filtri (Отправлено / Архив / Черновик)")
def test_cb_3487_return_status_filter(auth, page: Page, server: dict):
    b = BasePage(page)
    auth.switch_filial(server["default_filial"])
    b.open_list_page(server["base_url"] + LIST_PATH)

    for n, status in enumerate(STATUSES, 1):
        with step(f"{n} - Filtr «Статус» = «{status}» → faqat «{status}» qatorlari; qator ko'rinishida Статус"):
            got = [s.strip() for s in _filter_by_status(page, b, server["base_url"], status)]
            allure.attach(f"{len(got)} qator: {got}", name=f"filtr {status}")
            if not got:
                raise RuntimeError(f"Old shart: «Весь период»da ham filialda «{status}» statusidagi vozvrat yo'q (muhit, TC old sharti)")
            wrong = [s for s in got if s != status]
            assert not wrong, f"«{status}» filtrida boshqa statuslar: {wrong}"

            page.locator("main smt-data-table .smt-data-row").first.locator("[data-smt-col-key=deal_time]").click()
            btn = page.get_by_role("button", name="Просмотреть", exact=True).first
            expect(btn).to_be_visible(timeout=15_000)
            btn.click()
            b.expect_form_open("просмотр")
            st = b.control("Статус").locator("input").first
            expect(st).to_have_value(re.compile(rf"^\s*{status}\s*$"), timeout=30_000)
