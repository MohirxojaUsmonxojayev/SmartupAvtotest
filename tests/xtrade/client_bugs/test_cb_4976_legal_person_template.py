"""
TC-CB-4976 — «Юридические лица (импорт)» → «Шаблон» xatosiz Excel fayl beradi, barcha import maydonlari bor.

Jira: DEV-4976 (Customer Care, yaratilgan 11.06.2025, CLOSED) — mijozda shablon yuklab olishda ORA-01427 xatosi chiqqan.
TC: SmartUp_QA/Regression/Test_caselar/04_Справочники/15_Юридические лица/test_cases.md (COWORK-032, 17.11 Pass).
Faqat o'qish: yozuv yaratilmaydi (fayl `test-results/` ga saqlanadi).
"""
import allure
import openpyxl
import pytest
from playwright.sync_api import Page
from qase.pytest import qase

from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Юридические лица")]

IMPORT_PATH = "/a2/anor/mr/person/legal_person_import"
# TC 3-qadam: «Импорт» varag'i — 36 ustun; asosiy ustunlar
EXPECTED_COLUMNS = 36
KEY_HEADERS = ("ИД", "Код", "ИНН(*)", "Название(*)", "Регион", "Рабочая зона", "Время доставки по")


@pytest.mark.flaky(reruns=1, reruns_delay=3)  # faqat o'qish
@qase.id(164)  # TC-CB-4976
@title("TC-CB-4976 (DEV-4976): Юр. лица импорт → «Шаблон» xatosiz, 36 ustun")
def test_cb_4976_legal_person_template(auth, page: Page, server: dict):
    b = BasePage(page)
    auth.switch_filial(server["default_filial"])

    with step("1 - «Юридические лица (импорт)» formasi"):
        b.goto_retry(server["base_url"] + IMPORT_PATH)
        b.expect_form_open("импорт")
        page.get_by_role("button", name="Шаблон", exact=True).first.wait_for(timeout=30_000)

    with step("2 - «Шаблон» → xato oynasisiz xlsx yuklanadi"):
        with page.expect_download(timeout=60_000) as d:
            page.get_by_role("button", name="Шаблон", exact=True).first.click()
        dl = d.value
        path = "test-results/cb_4976_legal_person_template.xlsx"
        dl.save_as(path)
        allure.attach.file(path, name=dl.suggested_filename, extension="xlsx")
        errors = [t for t in page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t or "ORA-" in t]
        assert not errors, f"«Шаблон» bosilganda xato oynasi: {errors}"
        assert dl.suggested_filename.endswith(".xlsx"), f"fayl nomi: {dl.suggested_filename}"

    with step(f"3 - «Импорт» varag'i: {EXPECTED_COLUMNS} ustun, asosiy maydonlar va mavjud yozuvlar"):
        wb = openpyxl.load_workbook(path, read_only=True)
        assert "Импорт" in wb.sheetnames, f"varaqlar: {wb.sheetnames}"
        rows = list(wb["Импорт"].iter_rows(values_only=True))
        headers = [str(h).strip() for h in rows[0] if h is not None]
        assert len(headers) == EXPECTED_COLUMNS, f"ustunlar {len(headers)} ta (kutilgan {EXPECTED_COLUMNS}): {headers}"
        missing = [h for h in KEY_HEADERS if h not in headers]
        assert not missing, f"shablonda ustun yo'q: {missing}"
        assert len(rows) >= 2, "shablonda mavjud yuridik shaxslar qatori yo'q"
