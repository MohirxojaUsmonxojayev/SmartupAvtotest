"""
TC-CB-6579 — «Выплаты» (avans) yaratish formasida «Отдел» ro'yxati ochiladi va bo'lim darhol tanlanadi (saqlash /
«Изменить» aylanma yo'lisiz).

Jira: DEV-6579 (Customer Care, 27.11.2025, CLOSED) — «Расчёт аванса»da bo'lim ko'rinmagan/tanlanmagan; faqat xodimni qo'lda
qo'shib, saqlab, qayta «Изменить» qilgandan keyin chiqqan.
TC: SmartUp_QA/Regression/Test_caselar/07_Кадры и зарплата/05_Выплаты/test_cases.md (COWORK-037, 22.11 Pass qisman).
Hujjat SAQLANMAYDI. To'lov turi `data.PAYMENT_OPER_TYPE` («Naqd1», s0). Bo'limlar — QA bo'limlari (`data.QA_OTDELS`).
4-qadam («Заполнить» shu bo'lim qarzli xodimlari bilan) avtotestda faqat xatosizlik bo'yicha: qarzli QA xodim va QA kassa
yo'q (Cowork ham to'ldirmagan; DEV-9438 savoli) — jadval to'ldirilishi tekshirilmaydi.
"""
import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Выплаты")]

ADD = "/a2/anor/mpr/payment+add?oper_type_id={}"
FIELDS = ("Номер", "Дата выдачи", "Дата брони", "Отдел", "Валюта", "Тип ведомости", "Касса", "Округление")
BAD = ("Ошибка", "ORA-")


def _errors(page: Page) -> list[str]:
    return [t for t in page.locator("[role=dialog]:visible").all_inner_texts() if any(x in t for x in BAD)]


@qase.id(185)  # TC-CB-6579
@title("TC-CB-6579 (DEV-6579): «Выплаты» — «Отдел» ro'yxati ochiladi, bo'lim darhol tanlanadi")
def test_cb_6579_payment_department_select(auth, page: Page, server: dict):
    b = BasePage(page)
    auth.switch_filial(server["default_filial"])

    with step("1 - «Выплаты» → «Создать» → to'lov turi: forma maydonlari"):
        b.goto_retry(server["base_url"] + ADD.format(D.PAYMENT_OPER_TYPE))
        b.expect_form_open("создани")
        page.wait_for_timeout(2_000)
        txt = page.locator("main").inner_text()
        missing = [f for f in FIELDS if f not in txt]
        assert not missing and not _errors(page), f"formada yo'q: {missing}; xato: {_errors(page)}"

    with step(f"2 - «Отдел» ochiladi: bo'limlar ro'yxati ({', '.join(D.QA_OTDELS)} bor)"):
        b.control("Отдел").locator("smt-tree-select smt-select-trigger").first.click()   # smt-tree-select (input'siz)
        pane = page.locator(".cdk-overlay-pane:visible").last
        expect(pane).to_contain_text(D.QA_OTDELS[0], timeout=20_000)
        page.wait_for_timeout(1_000)
        opts = [t.strip() for t in pane.inner_text().split("\n") if t.strip()]
        allure.attach("\n".join(opts), name="Отдел")
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)
        assert all(o in opts for o in D.QA_OTDELS), f"«Отдел» ro'yxatida QA bo'limlar yo'q: {opts}"

    with step(f"3 - QA bo'lim «{D.QA_OTDELS[0]}» tanlanadi → maydonda nomi turadi (saqlashsiz)"):
        b.tree_select("Отдел", D.QA_OTDELS[0])
        expect(b.control("Отдел")).to_contain_text(D.QA_OTDELS[0], timeout=10_000)
        assert not _errors(page), _errors(page)

    with step("4 - «Заполнить» → «Да»: xato yo'q (qarzli QA xodim yo'q — jadval tekshirilmaydi)"):
        page.locator("main").get_by_role("button", name="Заполнить").first.click()
        b.confirm_yes_if_any(timeout=10_000)
        page.wait_for_timeout(2_500)
        assert not _errors(page), f"«Заполнить» xatosi: {_errors(page)}"

    with step("5 - «Закрыть» (saqlamasdan)"):
        b.close()
        b.confirm_yes_if_any(timeout=5_000)
