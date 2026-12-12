"""
TC-CB-8548 — «Возвраты и отказы» hisobotining «Экспедиторы» filtri faqat joriy filialning «Экспедитор» rolidagi
foydalanuvchilarini ko'rsatadi.

Jira: DEV-8548 (Customer Care, yaratilgan 14.05.2026, CLOSED) — mijozda «Доставщики» ro'yxatida barcha filiallar
foydalanuvchilari va экспедитор bo'lmagan rollar chiqqan.
TC: SmartUp_QA/Regression/Test_caselar/09_Главное/09_Отчeты/test_cases.md (COWORK-030, 16–17.11 Pass).
Faqat o'qish (hisobot shakllantirilmaydi). Old shart: filialda «Экспедитор» rolidagi QA_Ekspeditor (Cowork/Mokhir
tayyorlagan); экспедитор bo'lmagan user'lar — `data.NON_EXPEDITOR_USERS` (zakaz formasining «Экспедитор» ro'yxatida bor,
rol bo'yicha filtrlanmaydi). 3-qadam (Пользователи bilan rol solishtirish) — shu ro'yxatlar orqali.
Jonli (s0, 24.11.2026): «Экспедиторы» — smt-multi-data-select; «Выбрать все» belgisi yoqiq turganda ro'yxat ochilmaydi.
"""
import re

import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Отчёты")]

REPORT_PATH = "/a2/trade/rep/tdeal/deal_return"
PARAMS = ("Дата начала периода", "Дата окончания периода", "Рабочие зоны", "Экспедиторы", "Склады", "Тип документа",
          "Статус", "Тип отчёта")


def _options(page: Page, ctl, text: str = "") -> list[str]:
    inp = ctl.locator("input:not([type=checkbox])").first
    inp.fill(text)
    page.wait_for_timeout(2_500)
    ov = page.locator(".cdk-overlay-container")
    expect(ov).not_to_have_text("", timeout=15_000)
    body = ov.inner_text().strip()
    if body.startswith("Ничего не найдено"):
        return []
    return [t.strip() for t in body.split("\n") if t.strip()]


@qase.id(195)  # TC-CB-8548
@title("TC-CB-8548 (DEV-8548): «Возвраты и отказы» — «Экспедиторы» = faqat filial экспедиторлари")
def test_cb_8548_report_expeditors_filter(auth, page: Page, server: dict):
    b = BasePage(page)
    auth.switch_filial(server["default_filial"])

    with step("1 - Главное → Отчёты → «Возвраты и отказы»: parametrlar"):
        b.goto_retry(server["base_url"] + REPORT_PATH)
        main = page.locator("main")
        expect(main.get_by_role("button", name="Сформировать")).to_be_visible(timeout=30_000)
        for p in PARAMS:
            expect(main.get_by_text(re.compile(rf"^\s*{re.escape(p)}\s*\*?\s*$")).first).to_be_visible()

    ctl = b.control("Экспедиторы")
    with step("2 - «Экспедиторы» ro'yxati (qidiruvsiz): faqat «Экспедитор» rolidagi filial user'lari"):
        ctl.get_by_role("checkbox", name="Выбрать все").click()
        ctl.locator("smt-select-trigger").click()
        opts = _options(page, ctl)
        allure.attach("\n".join(opts), name="Экспедиторы")
        if not opts:
            raise RuntimeError("Old shart: filialda «Экспедитор» rolidagi user yo'q (muhit, Mokhir/Cowork)")
        assert D.EXPEDITOR_ROLE_USER in opts, f"«{D.EXPEDITOR_ROLE_USER}» (Экспедитор roli) ro'yxatda yo'q: {opts}"

    with step("3 - Экспедитор bo'lmagan user'lar ro'yxatda yo'q"):
        wrong = [u for u in D.NON_EXPEDITOR_USERS if u in opts]
        assert not wrong, f"«Экспедиторы» ro'yxatida экспедитор bo'lmagan user'lar: {wrong} (hammasi: {opts})"

    with step("4 - Экспедитор bo'lmagan user ismi qismi qidiruvda → «Ничего не найдено»"):
        for u in D.NON_EXPEDITOR_USERS:
            part = u[:5]
            found = [o for o in _options(page, ctl, part) if o.startswith(part)]
            assert not found, f"qidiruv «{part}»: экспедитор bo'lmagan user topildi: {found}"
