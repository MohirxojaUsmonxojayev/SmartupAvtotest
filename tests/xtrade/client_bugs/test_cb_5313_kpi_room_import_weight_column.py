"""
TC-CB-5313 — «КПЭ по рабочим зонам (импорт)»: «Настройки» moslashuvi (Вес 4, Успешный визит 5) saqlanadi; import
qilingan «Вес» «Вес» ustuniga tushadi, «Успешный визит» ga emas.

Jira: DEV-5313 (Customer Care, 01.08.2025, CLOSED) — Вес (4-ustun) importda «Успешный визит» ga o'tgan, sozlama saqlanmagan.
TC: SmartUp_QA/Regression/Test_caselar/02_Торговый маркетинг/22_КПЭ по рабочим зонам/test_cases.md (COWORK-037,
22.11 Pass qisman — 3–5-qadam tekshirilmagan). Usul — TC-CB-6877 (КПЭ клиентов по ТМЦ importi) bilan bir xil.
Ma'lumot TC'dagidan farqli: test user'ga faqat Room - Yashnobod / Room-Olmazor zonalari ochiq (Штат; QA zona
biriktirish — umumiy sozlama), shuning uchun fayl `data.IMPORT_ZONA_ID` (Room - Yashnobod) bilan va import
**ko'rinishi** («Загрузить файл» → jadval) tekshiriladi; yakuniy «Импорт» (saqlash) bosilmaydi — umumiy zona KPI
rejasini qayta yozadi. «Сохранить настройки» bosilmaydi (faqat o'qiladi; standartdan farq — test yiqiladi).
"""
import allure
import openpyxl
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs.pages.cb_order import num
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("КПЭ по рабочим зонам")]

IMPORT = "/a2/anor/mkpi/room_plan_import"
HEADER = ["Рабочая зона (ИД)", "Сумма заказов", "Кол-во", "Вес", "Успешный визит", "АКБ", "Сумма оплат"]
VALUES = {"delivery_sum": 5_000, "quantity": 10, "weight": 7, "successful_visit": 3, "acb": 2, "paid_sum": 4_000}
SETTINGS = {"Рабочая зона": "1", "Сумма заказов": "2", "Кол-во": "3", "Вес": "4", "Успешный визит": "5", "АКБ": "6",
            "Сумма оплат": "7"}
_ROW_JS = ("r=>Object.fromEntries([...r.querySelectorAll('[data-smt-col-key]')].map(c=>[c.getAttribute('data-smt-col-key'),"
           "(c.querySelector('input')?c.querySelector('input').value:c.textContent).trim()]))")


def _settings(b: BasePage) -> dict:
    page = b.page
    main = page.locator("main")
    main.get_by_role("button", name="Настройки", exact=True).first.click()
    expect(main).to_contain_text("Номер столбца", timeout=15_000)
    page.wait_for_timeout(1_000)
    cols = {r.evaluate("r=>r.cells[0].innerText.replace('*','').trim()"): r.locator("input").first.input_value()
            for r in main.locator("tr").filter(has=page.locator("input")).all()}
    cols["Начальная строка"] = b.control("Начальная строка").locator("input").first.input_value()
    cols["По ИД"] = main.locator("input[name=rpi_unique_key][value=room_id]").get_attribute("aria-checked") == "true" \
        or main.locator("input[name=rpi_unique_key][value=room_id]").is_checked()
    allure.attach(str(cols), name="Настройки")
    return cols


def _check_settings(cols: dict) -> None:
    exp = {**SETTINGS, "Начальная строка": "2", "По ИД": True}
    diff = {k: (cols.get(k), v) for k, v in exp.items() if cols.get(k) != v}
    assert not diff, f"«Настройки» moslashuvi standartdan farq qiladi (bor, kutilgan): {diff}"


@qase.id(97)  # TC-CB-5313
@title("TC-CB-5313 (DEV-5313): «КПЭ по рабочим зонам (импорт)» — Вес «Успешный визит» ga siljimaydi, sozlama saqlanadi")
def test_cb_5313_kpi_room_import_weight_column(auth, page: Page, server: dict, tmp_path):
    b = BasePage(page)
    main = page.locator("main")
    xlsx = tmp_path / "qa_cb_5313_room_plan.xlsx"
    wb = openpyxl.Workbook()
    wb.active.append(HEADER)
    wb.active.append([D.IMPORT_ZONA_ID, *VALUES.values()])
    wb.save(xlsx)
    auth.switch_filial(server["default_filial"])

    with step("1 - «Импорт» → «Настройки»: Начальная строка 2, «По ИД», Рабочая зона 1 … Вес 4, Успешный визит 5 … 7"):
        b.goto_retry(server["base_url"] + IMPORT)
        expect(main).to_contain_text("КПЭ по рабочим зонам (импорт)", timeout=30_000)
        page.wait_for_timeout(1_500)
        _check_settings(_settings(b))

    with step(f"3 - «Импорт» tabi → fayl (zona ИД {D.IMPORT_ZONA_ID}; Вес 7, Успешный визит 3) → «Загрузить файл» → «Да»"):
        main.get_by_role("button", name="Импорт", exact=True).first.click()
        page.locator("input[type=file]").first.set_input_files(str(xlsx))
        expect(main).to_contain_text(xlsx.name, timeout=15_000)
        main.get_by_role("button", name="Загрузить файл").first.click()
        b.confirm("Да")                                  # «Загрузить файл?»
        prev = main.locator(".smt-data-row").filter(has_text=D.ZONA).first
        expect(prev).to_be_visible(timeout=30_000)
        errors = main.inner_text().split("ИД ошибки", 1)[-1]
        p = prev.evaluate(_ROW_JS)
        allure.attach(f"{p}\n--- xatolar ---\n{errors}", name="import ko'rinishi")
        assert "Нет результатов" in errors, f"import xatolari: {errors.strip()[:400]!r}"

    with step("4 - Ko'rinish qatori: Вес = 7, Успешный визит = 3 (almashmagan), qolganlari o'z ustunida"):
        got = {k: num(p.get(k, "")) for k in VALUES}
        assert got == VALUES, f"import ko'rinishida qiymatlar ustunlarga noto'g'ri tushdi (bor / kutilgan): {got} / {VALUES}"

    with step("5 - «Закрыть» (yakuniy «Импорт» bosilmaydi) → qayta ochish → «Настройки» o'zgarmagan"):
        b.close()
        b.confirm_yes_if_any(timeout=5_000)
        b.goto_retry(server["base_url"] + IMPORT)
        expect(main).to_contain_text("КПЭ по рабочим зонам (импорт)", timeout=30_000)
        page.wait_for_timeout(1_500)
        _check_settings(_settings(b))
