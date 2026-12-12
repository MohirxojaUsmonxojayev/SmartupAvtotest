"""
TC-CB-9944 — «Реестр оборудования» (5009) xatosiz shakllanadi; yuklash formatlari — «ПЕЧАТЬ» va «EXCEL» (CSV qasddan
olib tashlangan); Excel qatorlari HTML bilan bir xil.

Jira: DEV-9944 (Customer Care, yaratilgan 09.09.2026, CLOSED) — CSV yuklashda xato; qaror (17.09): faqat Excel qoladi.
TC: SmartUp_QA/Regression/Test_caselar/05_Оборудование/20_Реестр оборудования/test_cases.md (COWORK-034, 20.11 Pass).
Faqat o'qish. Eski UI (`#/!<sessiya>/trade/rep/tvt/rep_one`) — global qidiruv «Реестр оборудования» orqali (TC-CB-5066
kabi). Parametrlar standart: «Все рабочие зоны», «Группа», «Все» (jonli 26.11: shu qiymatlar oldindan turadi).
"""
import re

import allure
import openpyxl
from playwright.sync_api import Page, expect
from qase.pytest import qase

from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Реестр оборудования")]

START = "/a2/anor/mr/person/natural_person_list"     # global qidiruv tugmasi bor istalgan a2 sahifa
COLUMNS = ("Дата установки", "Оборудование", "Серийный номер", "Статус оборудования", "Склад", "Договор",
           "ИД клиента", "Код клиента", "Клиент")


def _open(b: BasePage, base: str) -> None:
    page = b.page
    b.goto_retry(base + START)
    page.get_by_role("button", name="Поиск").first.click()
    page.wait_for_timeout(1_000)
    page.keyboard.type("Реестр оборудования", delay=50)
    expect(page.locator(".cdk-overlay-container").get_by_text("Реестр оборудования", exact=True).first) \
        .to_be_visible(timeout=15_000)
    page.keyboard.press("Enter")
    expect(page).to_have_url(re.compile(r"/trade/rep/tvt/rep_one"), timeout=30_000)
    expect(page.locator("input[ng-model='d.product_group_name']")).to_be_visible(timeout=30_000)


def _table(rep: Page) -> list[list[str]]:
    return rep.locator("tr").evaluate_all("rs=>rs.map(r=>[...r.cells].map(c=>c.innerText.trim()))")


@qase.id(176)  # TC-CB-9944
@title("TC-CB-9944 (DEV-9944): «Реестр оборудования» — xatosiz, faqat ПЕЧАТЬ/EXCEL, Excel = HTML")
def test_cb_9944_equipment_registry_excel(auth, page: Page, server: dict, tmp_path):
    b = BasePage(page)
    auth.switch_filial(server["default_filial"])

    with step("1 - «Реестр оборудования»: Все рабочие зоны, Группа, Все → «Сформировать» → yangi tabda HTML"):
        _open(b, server["base_url"])
        assert page.locator("input[ng-model='q.is_all_rooms']").is_checked(), "«Рабочая зона» = Все emas"
        expect(page.locator("input[ng-model='d.product_group_name']")).to_have_value("Группа")
        assert page.locator("input[ng-model='q.is_all_product_types']").is_checked(), "«Подтипы» = Все emas"
        with page.context.expect_page(timeout=180_000) as info:
            page.get_by_role("button", name="Сформировать", exact=True).click()
        rep = info.value
        rep.wait_for_load_state("load", timeout=120_000)
        expect(rep.locator("body")).to_contain_text("Серийный номер", timeout=120_000)
        rows = _table(rep)
        allure.attach("\n".join("\t".join(r) for r in rows), name="Реестр (HTML)")

    with step("2 - Ustunlar va jihoz qatorlari"):
        hi = next((i for i, r in enumerate(rows) if "Серийный номер" in r), None)
        assert hi is not None, f"sarlavha yo'q: {rows[:5]}"
        head = rows[hi]
        missing = [c for c in COLUMNS if c not in head]
        assert not missing, f"ustunlar yo'q: {missing} (sarlavha {head})"
        data = [r for r in rows[hi + 1:] if len(r) == len(head) and r[0].isdigit()]
        assert data, f"jihoz qatorlari yo'q: {rows[hi + 1:hi + 5]}"

    with step("3 - Yuklash tugmalari: «ПЕЧАТЬ» va «EXCEL», CSV yo'q"):
        btns = [t.strip().upper() for t in rep.locator("button:visible, a:visible").all_inner_texts() if t.strip()]
        allure.attach("\n".join(btns), name="tugmalar")
        assert "ПЕЧАТЬ" in btns and "EXCEL" in btns, f"tugmalar: {btns}"
        assert not [t for t in btns if t in ("CSV", "XML")], f"CSV/XML tugmasi bor: {btns}"

    with step("4 - «EXCEL» → xlsx: jihoz qatorlari soni HTML bilan bir xil"):
        with rep.expect_download(timeout=120_000) as d:
            rep.locator("button:visible").filter(has_text=re.compile(r"^\s*EXCEL")).first.click()   # «EXCEL<pm>xlsx</pm>»
        path = tmp_path / (d.value.suggested_filename or "reestr.xlsx")
        d.value.save_as(path)
        allure.attach.file(str(path), name=path.name, extension="xlsx")
        ws = openpyxl.load_workbook(path, read_only=True).active
        xrows = [[("" if v is None else str(v)).strip() for v in r] for r in ws.iter_rows(values_only=True)]
        xhi = next((i for i, r in enumerate(xrows) if "Серийный номер" in r), None)
        assert xhi is not None, f"Excel'da sarlavha yo'q: {xrows[:5]}"
        xdata = [r for r in xrows[xhi + 1:] if r and re.fullmatch(r"\d+(\.0)?", r[0] or "")]
        assert len(xdata) == len(data), f"Excel qatorlari {len(xdata)} ≠ HTML {len(data)}"
        rep.close()
