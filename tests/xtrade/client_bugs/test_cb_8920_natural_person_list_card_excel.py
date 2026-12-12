"""
TC-CB-8920 — Filialda «Физические лица» ro'yxati ochiladi, karta ko'riladi, Excel'ga yuklanadi.

Jira: DEV-8920 (Customer Care, yaratilgan 16.06.2026, CLOSED) — bitta filialda jismoniy shaxs kartasi ochilmagan,
eksport bo'sh.
TC: SmartUp_QA/Regression/Test_caselar/04_Справочники/14_Физические лица/test_cases.md (COWORK-034, 20.11 Pass qisman).
Faqat o'qish: QA jismoniy shaxs `data.CLIENT_A_FULL` (ИД 405211). 4-qadam (boshqa filial — Buxoro) avtotestda yo'q:
profil filiali bitta (s0 Toshkent; Buxoro — S1 Кадры shard'i), TC 1–3-qadamlari profil filialida.
Jonli (s0, 26.11.2026): ro'yxat hisoblagichi «50/1095»; ⋮ — `svg-icon-dots-vertical` tugmasi; qator → «Просмотр».
"""

import allure
import openpyxl
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.e2e_xarid_sotuv.pages._grid import click_row_button
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Физические лица")]

LIST = "/a2/anor/mr/person/natural_person_list"
CARD_TABS = ("Основная информация", "Детали", "Характеристика контрагента", "Расчетный счет", "Файлы",
             "Адреса доставки")
BAD = ("Ошибка", "ORA-")


def _errors(page: Page) -> list[str]:
    return [t for t in page.locator("[role=dialog]:visible").all_inner_texts() if any(x in t for x in BAD)]


def _total(page: Page) -> int:
    btn = page.locator("main").get_by_role("button", name="Строк на странице").first
    expect(btn).to_be_visible(timeout=30_000)
    return int(btn.inner_text().split("/")[1])


@qase.id(161)  # TC-CB-8920
@title("TC-CB-8920 (DEV-8920): «Физические лица» — ro'yxat, karta va «Скачать в Excel»")
def test_cb_8920_natural_person_list_card_excel(auth, page: Page, server: dict, tmp_path):
    b = BasePage(page)
    base = server["base_url"]
    auth.switch_filial(server["default_filial"])

    with step("1 - «Физические лица» ro'yxati yuklanadi, xato yo'q"):
        b.open_list_page(base + LIST)
        page.locator("main smt-data-table .smt-data-row").first.wait_for(timeout=30_000)
        page.wait_for_timeout(1_500)
        total = _total(page)
        allure.attach(str(total), name="ro'yxat jami")
        assert total > 0 and not _errors(page), (total, _errors(page))

    with step("3 - ⋮ → «Скачать в Excel»: xlsx yuklanadi, qatorlar soni = ro'yxat jami"):
        page.locator("main button:visible").filter(has=page.locator("[class*=svg-icon-dots-vertical]")).first.click()
        item = page.locator(".cdk-overlay-pane").last.get_by_text("Скачать в Excel", exact=False).first
        expect(item).to_be_visible(timeout=10_000)
        with page.expect_download(timeout=180_000) as d:
            item.click()
        path = tmp_path / (d.value.suggested_filename or "natural_persons.xlsx")
        d.value.save_as(path)
        allure.attach.file(str(path), name=path.name, extension="xlsx")
        assert not _errors(page), _errors(page)
        ws = openpyxl.load_workbook(path, read_only=True).active
        data = [r for r in ws.iter_rows(values_only=True) if any(v not in (None, "") for v in r)]
        assert len(data) >= 2, f"Excel bo'sh: {data[:3]}"
        names = {str(v) for r in data for v in r if v is not None}
        assert D.CLIENT_A_FULL in names, f"Excel'da «{D.CLIENT_A_FULL}» yo'q"
        assert len(data) - 1 == total, f"Excel qatorlari {len(data) - 1} ≠ ro'yxat jami {total} (sarlavha: {data[0]})"

    with step(f"2 - «{D.CLIENT_A_FULL}» → «Просмотр»: karta ochiladi, tablar bor"):
        b.search_list_row(D.CLIENT_A)
        click_row_button(b, D.CLIENT_A, "Просмотр", exact=True)
        b.expect_form_open()
        main = page.locator("main")
        # Karta qiymatlari faqat input'larda (main matnida yo'q).
        last, first, middle = D.CLIENT_A_FULL.split()[0], D.CLIENT_A_FULL.split()[1], D.CLIENT_A_FULL.split()[2]
        for field, value in (("viewName", D.CLIENT_A_FULL), ("viewLastName", last), ("viewFirstName", first),
                             ("viewMiddleName", middle)):
            expect(main.locator(f"input[name={field}]")).to_have_value(value, timeout=30_000)
        expect(main.locator("input[name=viewPersonId]")).not_to_have_value("")
        page.wait_for_timeout(1_500)
        txt = main.inner_text()
        missing = [t for t in CARD_TABS if t not in txt]
        assert not missing and not _errors(page), f"kartada tablar yo'q: {missing}; xato: {_errors(page)}"
