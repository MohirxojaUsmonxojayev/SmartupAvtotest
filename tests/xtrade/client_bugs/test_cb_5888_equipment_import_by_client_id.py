"""
TC-CB-5888 — «Ввод начального оборудования» importida mijoz «по ИД» bo'yicha aniqlanadi (kodi bo'sh mijoz ham).

Jira: DEV-5888 (Customer Care, yaratilgan 07.10.2025, CLOSED) — mijozda import «по ИД» bo'lsa ham kodi bo'sh mijoz
aniqlanmagan.
TC: SmartUp_QA/Regression/Test_caselar/05_Оборудование/10_Ввод начального оборудования/test_cases.md (COWORK-041, 18.11
**Pass**). Regress testi.
Joy: Склад → «Ввод начальных остатков оборудования клиента» (`/a2/anor/mkw/init_balance/init_client_inventory_balance_list`)
→ «Создать» → «Импорт ТМЦ» (ichki panel: «Настройки» — «Идентифицировать по коду или ИД?» standart «ИД»).
Old shart: testning o'z QA mijozi `<cb_prefix>5888 Mijoz` (Физ. лицо, kodi bo'sh; yo'q bo'lsa yaratiladi, saqlanib
qoladi) — ИД'si «Клиенты» qidiruvi javobidan; jihoz — mavjud «Welcome add» (kod 2002). Import fayli test ichida
(Cowork fayli `QA-CB-1811-5888_jihoz_import.xlsx` ustunlari): Клиент (ИД), Код ТМЦ, Серийный номер, Номер карточки,
Срок годности, Номер договора, Цена, Установил, Дата установки.
25.11 jonli: mijoz ИД bo'yicha aniqlanadi, lekin xatolar ro'yxatida 2-qator «Отсутствует доступ к пользователю»
(«Установил» bo'sh; test user ИД'si yozilsa ham «… 159719») — Cowork 18.11 kuzatuvi; TC kutilgan natijasi «Ошибки»
bo'sh — test moslashtirilmadi. 12.12 COWORK-098: mavjud BUG-064 — strict xfail + `cb_bug`.
Yozuv: hujjat «Номер» = `<cb_prefix>5888-<HHMMSS>` (saqlanadi, проведено QILINMAYDI — qoldiq o'zgarmaydi).
"""
import allure
import openpyxl
import pytest
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import ttn as make_ttn
from tests.xtrade.client_bugs._client import client_id, ensure_client, qa_client_name
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Ввод начального оборудования")]

LIST_PATH = "/a2/anor/mkw/init_balance/init_client_inventory_balance_list"
HEADER = ["Клиент (ИД)", "Код ТМЦ", "Серийный номер", "Номер карточки", "Срок годности", "Номер договора", "Цена",
          "Установил", "Дата установки"]
PRICE = 1_000


def _file(path, cid: str, serial: str) -> str:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(HEADER)
    ws.append([int(cid), D.EQUIP_CODE, serial, serial, None, None, PRICE, None, None])
    wb.save(path)
    return str(path)


_INPUTS_JS = ("r=>Object.fromEntries([...r.querySelectorAll('[data-smt-col-key]')].map(c=>[c.getAttribute('data-smt-col-key'),"
              "(c.querySelector('input')?c.querySelector('input').value:c.textContent).trim()]))")


def _rows(scope) -> list[str]:
    return [t.replace("\n", " | ") for t in scope.locator(".smt-data-row").all_inner_texts()]


@pytest.mark.cb_bug
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="BUG-064 / DEV-5888: importda «Установил» bo'sh → «Отсутствует доступ к пользователю»")
@qase.id(175)  # TC-CB-5888
@title("TC-CB-5888 (DEV-5888): jihoz boshlang'ich qoldig'i importi — kodi bo'sh mijoz «по ИД» aniqlanadi")
def test_cb_5888_equipment_import_by_client_id(auth, page: Page, server: dict, cb_prefix: str, tmp_path):
    b = BasePage(page)
    number = make_ttn(cb_prefix, "5888")
    client = qa_client_name(cb_prefix, "5888")
    auth.switch_filial(server["default_filial"])

    try:
        with step(f"0 - Old shart: kodi bo'sh QA mijoz «{client}» (yo'q bo'lsa yaratiladi) va uning ИД'si"):
            ensure_client(b, server["base_url"], client)
            cid = client_id(b, server["base_url"], client)
            allure.attach(cid, name="mijoz ИД")
            xlsx = _file(tmp_path / f"{number}.xlsx", cid, number)

        with step(f"1 - «Ввод начальных остатков оборудования клиента» → «Создать»: «Номер» {number} → «Импорт ТМЦ»"):
            b.open_list_page(server["base_url"] + LIST_PATH)
            page.locator("main button", has_text="Создать").first.click()
            expect(page.locator("main").first).to_contain_text("(создание)", timeout=30_000)
            page.get_by_role("button", name="Импорт ТМЦ", exact=True).first.wait_for(timeout=30_000)
            page.wait_for_timeout(1_500)
            b.input(label="Номер", value=number, expect_value=number)
            page.get_by_role("button", name="Импорт ТМЦ", exact=True).first.click()
            drawer = page.locator("main").filter(has_text="Загрузить файл").last
            expect(drawer).to_be_visible(timeout=15_000)

        with step("2 - Fayl (mijoz ИД, kod bo'sh) → «Загрузить файл» → «Да» → «Ошибки» bo'sh, mijoz aniqlangan"):
            drawer.locator("input[type=file]").first.set_input_files(xlsx)
            expect(drawer).to_contain_text(xlsx.rsplit("/", 1)[-1], timeout=15_000)
            drawer.locator("button", has_text="Загрузить файл").first.click()
            b.confirm("Да")                         # «Загрузить выбранный файл?»
            expect(drawer.locator(".smt-data-row").filter(has_text=number).first).to_be_visible(timeout=30_000)
            page.wait_for_timeout(2_000)
            text = drawer.inner_text()
            rows = _rows(drawer)
            allure.attach(text, name="import paneli")
            errors = text.split("Ошибка", 1)[-1]
            assert any(client in r and number in r for r in rows), f"mijoz «{client}» ИД bo'yicha aniqlanmadi: {rows}"
    except AssertionError as e:
        raise RuntimeError(f"UI/tayyorlash xatosi (BUG-064 assert'i emas): {e}") from e

    with step("2a - «Ошибки» ro'yxati bo'sh"):
        assert "Нет результатов" in errors, f"import xatolar ro'yxati bo'sh emas: {errors.strip()[:500]!r}"

    with step("3 - panel «Сохранить» → qator hujjatga tushadi → hujjat «Сохранить» → ro'yxatda (проведено emas)"):
        drawer.get_by_role("button", name="Сохранить", exact=True).first.click()   # «Импорт»/«Настройки» — tablar
        b.confirm_yes_if_any(timeout=5_000)
        expect(drawer).to_be_hidden(timeout=15_000)
        doc_row = page.locator("#main-content .smt-data-row").first
        expect(doc_row.locator("[data-smt-col-key=serial_number] input")).to_have_value(number, timeout=30_000)
        vals = doc_row.evaluate(_INPUTS_JS)
        allure.attach(str(vals), name="hujjat qatori")
        assert vals.get("client", "").startswith(client) and vals.get("product_name", "").startswith(D.EQUIP_NAME), vals
        page.get_by_role("button", name="Сохранить", exact=True).first.click()
        b.confirm_yes_if_any(timeout=10_000)
        page.wait_for_timeout(3_000)
        errs = [t for t in page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t]
        assert not errs, f"hujjat saqlanmadi: {errs}"
        b.open_list_page(server["base_url"] + LIST_PATH)
        row = page.locator("main smt-data-table .smt-data-row").filter(has_text=number).first
        expect(row).to_be_visible(timeout=30_000)
        allure.attach(row.inner_text(), name="hujjat (ro'yxat)")
        assert "Нет" in row.inner_text(), f"hujjat проведено bo'lmasligi kerak: {row.inner_text()!r}"
