"""
TC-CB-6877 — «КПЭ клиентов по ТМЦ» importida 6-ustun «Вес», 7-ustun «Успешный визит» ga to'g'ri yoziladi (almashmaydi).

Jira: DEV-6877 (Customer Care, yaratilgan 24.12.2025, CLOSED) — mijozda importda «Вес» va «Успешный визит» qiymatlari
almashgan.
TC: SmartUp_QA/Regression/Test_caselar/02_Торговый маркетинг/09_КПЭ КПЭ клиентов по ТМЦ/test_cases.md (COWORK-041,
18.11 **Pass**). Regress testi.
Joy: Торговый маркетинг → «КПЭ клиентов по ТМЦ» (`/a2/anor/mkpi/client_product_plan_list`) → «Создать ▾» → «Импорт»
(`client_product_plan_import`): «Настройка» (standart: ТМЦ / Рабочая зона / Клиент «По коду», Вес → 6, Успешный
визит → 7 — faqat o'qiladi, «Сохранить настройки» bosilmaydi) → fayl → «Загрузить файл» → «Да» → ko'rinish →
«Импорт» → «Сохранить?» «Да».
Old shart: testning o'z QA mijozi `<cb_prefix>6877 Mijoz` kod `<cb_prefix>6877` bilan (yo'q bo'lsa yaratiladi, saqlanib
qoladi) — Cowork mijozi QA-CB-1811-5980 Mijoz'ga tegilmaydi; ТМЦ TMS-1 (kod 1000), Room - Yashnobod (kod 1000001).
Yozuv: joriy oy rejasi (mijoz × TMS-1): Сумма = 1 000 + HHMMSS sekundlari (har run'da yangilanadi — ro'yxatdagi qator
shu importniki ekani tasdiqlanadi), Кол-во 2, Вес 11, Успешный визит 7.
"""
import datetime

import allure
import openpyxl
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._client import ensure_client, qa_client_name
from tests.xtrade.client_bugs.pages.cb_order import num
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("КПЭ клиентов по ТМЦ")]

LIST_PATH = "/a2/anor/mkpi/client_product_plan_list"
HEADER = ["ТМЦ (код)", "Рабочая зона (код)", "Клиент (код)", "Сумма", "Кол-во", "Вес", "Успешный визит", "Описание"]
QTY, WEIGHT, VISITS = 2, 11, 7
_ROW_JS = ("r=>Object.fromEntries([...r.querySelectorAll('[data-smt-col-key]')].map(c=>[c.getAttribute('data-smt-col-key'),"
           "(c.querySelector('input')?c.querySelector('input').value:c.textContent).trim()]))")


def _file(path, client_code: str, summ: int) -> str:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(HEADER)
    ws.append([D.TMS1_CODE, D.ZONA_CODE, client_code, summ, QTY, WEIGHT, VISITS, None])
    wb.save(path)
    return str(path)


@qase.id(93)  # TC-CB-6877
@title("TC-CB-6877 (DEV-6877): «КПЭ клиентов по ТМЦ» importi — Вес (6-ustun) va Успешный визит (7-ustun) almashmaydi")
def test_cb_6877_kpi_client_import_columns(auth, page: Page, server: dict, cb_prefix: str, tmp_path):
    b = BasePage(page)
    client, code = qa_client_name(cb_prefix, "6877"), f"{cb_prefix}6877"
    summ = 1_000 + datetime.datetime.now().second + 60 * datetime.datetime.now().minute
    auth.switch_filial(server["default_filial"])
    main = page.locator("#main-content")

    with step(f"0 - Old shart: QA mijoz «{client}» (kod {code}; yo'q bo'lsa yaratiladi)"):
        ensure_client(b, server["base_url"], client, code=code)
        xlsx = _file(tmp_path / f"{code}.xlsx", code, summ)

    with step("1 - «КПЭ клиентов по ТМЦ» → «Создать ▾» → «Импорт» → «Настройка»: Вес → 6, Успешный визит → 7"):
        b.open_list_page(server["base_url"] + LIST_PATH)
        page.locator("main button", has_text="Создать").first.locator("xpath=following-sibling::button[1]").click()
        page.locator(".cdk-overlay-pane").last.get_by_text("Импорт", exact=True).first.click()
        expect(main).to_contain_text("КПЭ клиентов по ТМЦ (импорт)", timeout=30_000)
        main.locator("button", has_text="Настройка").first.click()
        expect(main).to_contain_text("Номер столбца", timeout=15_000)
        cols = {r.evaluate("r=>r.cells[0].innerText.replace('*','').trim()"): r.locator("input").first.input_value()
                for r in main.locator("tr").filter(has=page.locator("input")).all()}
        allure.attach(str(cols), name="Настройка — ustunlar")
        assert cols.get("Вес") == "6" and cols.get("Успешный визит") == "7", f"standart moslik o'zgargan: {cols}"

    with step(f"2 - «Импорт» tabi → fayl (Вес {WEIGHT}, Успешный визит {VISITS}) → «Загрузить файл» → «Да» → ko'rinish"):
        main.locator("button", has_text="Импорт").first.click()
        page.locator("input[type=file]").first.set_input_files(xlsx)
        expect(main).to_contain_text(xlsx.rsplit("/", 1)[-1], timeout=15_000)
        main.locator("button", has_text="Загрузить файл").first.click()
        b.confirm("Да")                                  # «Загрузить файл?»
        prev = main.locator(".smt-data-row").filter(has_text=client).first
        expect(prev).to_be_visible(timeout=30_000)
        errors = main.inner_text().split("Ошибка", 1)[-1]
        p = prev.evaluate(_ROW_JS)
        allure.attach(f"{p}\n--- xatolar ---\n{errors}", name="import ko'rinishi")
        assert "Нет результатов" in errors, f"import xatolari: {errors.strip()[:400]!r}"
        assert (num(p["weight"]), num(p["successful_visit"])) == (WEIGHT, VISITS), \
            f"ko'rinishda Вес / Успешный визит almashgan yoki noto'g'ri: {p}"

    with step("3 - «Импорт» → «Сохранить?» «Да» → ro'yxatda reja qatori: Вес 11, Успешный визит 7"):
        main.locator("button", has_text="Импорт").nth(1).click()
        b.confirm("Да")                                  # «Сохранить?»
        page.wait_for_timeout(3_000)
        errs = [t for t in page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t]
        assert not errs, f"import saqlanmadi: {errs}"
        b.open_list_page(server["base_url"] + LIST_PATH)
        row = page.locator("main smt-data-table .smt-data-row").filter(has_text=client).filter(has_text=D.TMS1).first
        expect(row).to_be_visible(timeout=30_000)
        r = row.evaluate(_ROW_JS)
        allure.attach(str(r), name="reja qatori (ro'yxat)")
        assert num(r["s_value"]) == summ, f"ro'yxatdagi qator shu import emas (Сумма {r['s_value']} ≠ {summ}): {r}"
        assert (num(r["w_value"]), num(r["r_value"])) == (WEIGHT, VISITS), \
            f"saqlangan rejada Вес / Успешный визит almashgan yoki noto'g'ri: {r}"
