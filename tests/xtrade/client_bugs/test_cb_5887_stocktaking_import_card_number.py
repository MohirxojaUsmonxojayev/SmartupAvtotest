"""
TC-CB-5887 — «Инвентаризация» ga karta raqamli TMC import qilib o'tkazilgach, hujjatda va «Остатки ТМЦ» detallarida
«Номер карточки» ko'rinadi.

Jira: DEV-5887 (Customer Care, yaratilgan 07.10.2025, CLOSED) — mijozda importdan keyin karta raqamlari hujjatda va
qoldiqlarda ko'rinmagan (Jira izohi: «Разбить по номерам карточек и срокам годности» belgisi qo'yilmagan).
TC: SmartUp_QA/Regression/Test_caselar/01_Склад/09_Инвентаризации/test_cases.md (COWORK-041, 18.11 Pass).

Yozuvlar: inventarizatsiya «Номер» = karta raqami = `<cb_prefix><DDMM>-5887-<HHMMSS>` (WH-Yashnobod, TMS-1, shu
karta bo'yicha Кол-во по факту 1 → ortiqcha +1, проведено). Ombor qoldig'i TMS-1 (shu karta) +1.
Jonli (s0, 26.11.2026): «Импорт» dialogi (`Импорт инвентаризации`): fayl → «Импорт» tugmasi (tab emas) → ko'rinish
(Номер карточки) → «Сохранить» → hujjat jadvaliga qator. Fayl ustunlari — «Шаблон» bilan bir xil:
Код | Название | Номер карточки | Срок годности | Номер партии | Кол-во | Кол-во кейсов | Цена.
"""
import datetime
import re

import allure
import openpyxl
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.e2e_xarid_sotuv.pages._grid import click_row_button
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Инвентаризации")]

ADD = "/a2/anor/mkw/stocktaking/stocktaking+add"
LIST = "/a2/anor/mkw/stocktaking/stocktaking_list"
BALANCE = "/a2/anor/mkw/balance/balance_list"
SPLIT = "Разбить по номерам карточек и срокам годности"
HEADER = ["Код", "Название", "Номер карточки", "Срок годности", "Номер партии", "Кол-во", "Кол-во кейсов", "Цена"]

_ROWS_JS = ("rs=>rs.map(r=>Object.fromEntries([...r.querySelectorAll('[data-smt-col-key]')].map(c=>"
            "[c.getAttribute('data-smt-col-key'),(c.querySelector('input')?c.querySelector('input').value:c.textContent).trim()])))")


def _rows(scope) -> list[dict]:
    return scope.locator(".smt-data-row").evaluate_all(_ROWS_JS)


def _card_rows(scope, card: str, where: str) -> list[dict]:
    rows = _rows(scope)
    allure.attach("\n".join(map(str, rows)), name=f"{where} — qatorlar")
    return [r for r in rows if card in r.values()]


@qase.id(86)  # TC-CB-5887
@title("TC-CB-5887 (DEV-5887): inventarizatsiya importi — «Номер карточки» hujjatda va «Остатки ТМЦ» da saqlanadi")
def test_cb_5887_stocktaking_import_card_number(auth, page: Page, server: dict, cb_prefix: str, tmp_path):
    b = BasePage(page)
    base = server["base_url"]
    now = datetime.datetime.now()
    card = f"{cb_prefix}{now:%d%m}-5887-{now:%H%M%S}"
    auth.switch_filial(server["default_filial"])
    xlsx = tmp_path / f"{card}.xlsx"
    wb = openpyxl.Workbook()
    wb.active.append(HEADER)
    wb.active.append([D.TMS1_CODE, D.TMS1, card, None, None, 1, None, 1])
    wb.save(xlsx)
    allure.attach.file(str(xlsx), name="import fayli", extension="xlsx")

    with step(f"1 - «Инвентаризация» (создание): {D.SKLAD}, «{SPLIT}» ✓ → «Импорт» (karta {card}) → ko'rinishda raqam"):
        b.goto_retry(base + ADD)
        b.expect_form_open("создани")
        page.wait_for_timeout(2_000)
        b.input(label="Номер", value=card, expect_value=card)
        b.select("Склад", D.SKLAD, exact=False)
        page.wait_for_timeout(1_000)
        b.checkbox(SPLIT, True)
        page.wait_for_timeout(1_000)
        page.locator("main").get_by_role("button", name="Импорт").first.click()
        dlg = page.locator(".cdk-overlay-pane").filter(has_text="Импорт инвентаризации").last
        expect(dlg).to_be_visible(timeout=30_000)
        page.locator("input[type=file]").last.set_input_files(str(xlsx))
        expect(dlg).to_contain_text(xlsx.name, timeout=15_000)
        dlg.get_by_role("button", name="Импорт").first.click()       # tab emas — fayl yuklash tugmasi
        b.confirm_yes_if_any(timeout=3_000)
        expect(dlg).to_contain_text(card, timeout=30_000)
        errors = dlg.inner_text().split("Ошибка", 1)[-1]
        allure.attach(dlg.inner_text(), name="import ko'rinishi")
        assert "Нет результатов" in errors, f"import xatolari: {errors.strip()[:400]!r}"
        prev = _card_rows(dlg, card, "import ko'rinishi")
        assert len(prev) == 1, f"import ko'rinishida karta {card} qatori {len(prev)} ta"

    with step("2 - «Сохранить» (dialog) → hujjat jadvalida TMS-1 qatori shu «Номер карточки» bilan"):
        dlg.get_by_role("button", name="Сохранить").first.click()
        b.confirm_yes_if_any(timeout=3_000)
        expect(dlg).to_be_hidden(timeout=30_000)
        expect(page.locator("main .smt-data-row").filter(has_text=card).first).to_be_visible(timeout=30_000)
        rows = _card_rows(page.locator("main"), card, "hujjat (yaratish)")
        assert len(rows) == 1, f"hujjatda karta {card} qatori {len(rows)} ta"

    with step("3 - «Провести» → «Да» → ro'yxatda hujjat; «Просмотр» → «ТМЦ»: «Номер карточки» ko'rinadi"):
        page.get_by_role("button", name="Провести", exact=True).first.click()
        b.confirm_yes_if_any(timeout=10_000)
        expect(page.get_by_role("button", name="Провести", exact=True)).to_have_count(0, timeout=60_000)
        errs = [t for t in page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t]
        assert not errs, f"inventarizatsiya o'tkazilmadi: {errs}"
        b.open_list_page(base + LIST)
        click_row_button(b, card, "Просмотреть", exact=True)
        b.expect_form_open("просмотр")
        page.locator("main").get_by_text("ТМЦ", exact=True).first.click()
        expect(page.locator("main .smt-data-row").first).to_be_visible(timeout=30_000)
        rows = _card_rows(page.locator("main"), card, "hujjat (просмотр)")
        assert len(rows) == 1, f"o'tkazilgan hujjatda «Номер карточки» {card} ko'rinmadi"

    with step(f"4 - «Остатки ТМЦ» ({D.SKLAD}, TMS-1) → «Детали»: «Номер карточки» {card}"):
        b.goto_retry(base + BALANCE)
        page.get_by_role("button", name="Детали").first.click(timeout=30_000)
        expect(page).to_have_url(re.compile(r"balance_list%2Bdetail|balance_list\+detail"), timeout=30_000)
        # Sahifa almashinuvida eski ro'yxat bir muddat DOM'da qoladi — `.first` uning «Поиск...» iga yozib yuborardi.
        expect(page.get_by_text("Остатки ТМЦ (детали)").first).to_be_visible(timeout=30_000)
        expect(page.get_by_placeholder("Поиск...")).to_have_count(1, timeout=30_000)
        expect(page.locator("main .smt-data-row").first).to_be_visible(timeout=30_000)
        b.search_list(card)
        row = page.locator("main .smt-data-row").filter(has_text=card).first
        expect(row).to_be_visible(timeout=30_000)
        rows = _card_rows(page.locator("main"), card, "Остатки ТМЦ (детали)")
        assert len(rows) == 1, f"«Остатки ТМЦ» detallarida karta {card} qatori {len(rows)} ta"
        r = rows[0]
        assert (r.get("card_code"), r.get("warehouse_name"), r.get("product_code"), r.get("balance_quant")) == \
               (card, D.SKLAD, D.TMS1_CODE, "1"), f"«Остатки ТМЦ» detali: {r}"
