"""client_bugs — «Инвентаризация» (a2) yordamchisi (CODE-082, TC-CB-4962 / 3479). TC-CB-5887 import usuli:
«Разбить по номерам карточек и срокам годности» ✓ → «Импорт» (xlsx: Код | Название | Номер карточки | Срок годности |
Номер партии | Кол-во | Кол-во кейсов | Цена) → «Сохранить» → «Провести».
Har run o'z kartasi: avval shu karta bo'yicha ortiqcha +1 (Кол-во 1), keyin kamomad −1 (Кол-во 0) — umumiy TMS-1
qoldig'iga ta'siri 0.
"""
import openpyxl
from playwright.sync_api import Page, expect

from tests.xtrade.client_bugs import data as D
from tests.xtrade.e2e_xarid_sotuv.pages._grid import click_row_button
from utils.base_page import BasePage

ADD = "/a2/anor/mkw/stocktaking/stocktaking+add"
LIST = "/a2/anor/mkw/stocktaking/stocktaking_list"
SPLIT = "Разбить по номерам карточек и срокам годности"
ALLOW = "Разрешить проводку"
HEADER = ["Код", "Название", "Номер карточки", "Срок годности", "Номер партии", "Кол-во", "Кол-во кейсов", "Цена"]
ROWS_JS = ("rs=>rs.map(r=>Object.fromEntries([...r.querySelectorAll('[data-smt-col-key]')].map(c=>"
           "[c.getAttribute('data-smt-col-key'),(c.querySelector('input')?c.querySelector('input').value:c.textContent).trim()])))")


def errors(page: Page) -> list[str]:
    return [t for t in page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t or "ORA-" in t]


def checkbox_state(page: Page, text: str) -> bool:
    return page.evaluate(
        """(t) => {
            const lab=[...document.querySelectorAll('p,span,label')].find(
                e => e.children.length===0 && (e.innerText||'').trim()===t);
            if(!lab) return null;
            let box = lab.id ? document.querySelector(`[aria-labelledby="${lab.id}"]`) : null;
            if(!box){ const r=lab.closest('div'); box = r ? r.parentElement.querySelector('[aria-checked]') : null; }
            return box ? box.getAttribute('aria-checked') === 'true' : null;
        }""", text)


def create(b: BasePage, base: str, number: str, card: str, qty: int, tmp_path) -> list[dict]:
    """Hujjat `number` (WH-Yashnobod, TMS-1, karta `card`, Кол-во по факту = qty) → «Сохранить» (dialog) → hujjat
    qatorlari (o'tkazishdan oldin). «Разрешить проводку» standart holati tekshiriladi (TC-CB-4962 1-qadam)."""
    page = b.page
    xlsx = tmp_path / f"{number}.xlsx"
    wb = openpyxl.Workbook()
    wb.active.append(HEADER)
    wb.active.append([D.TMS1_CODE, D.TMS1, card, None, None, qty, None, 1])
    wb.save(xlsx)
    b.goto_retry(base + ADD)
    b.expect_form_open("создани")
    page.wait_for_timeout(2_000)
    assert checkbox_state(page, ALLOW) is True, f"«{ALLOW}» standart belgilanmagan"
    b.input(label="Номер", value=number, expect_value=number)
    b.select("Склад", D.SKLAD, exact=False)
    page.wait_for_timeout(1_000)
    b.checkbox(SPLIT, True)
    page.wait_for_timeout(1_000)
    page.locator("main").get_by_role("button", name="Импорт").first.click()
    dlg = page.locator(".cdk-overlay-pane").filter(has_text="Импорт инвентаризации").last
    expect(dlg).to_be_visible(timeout=30_000)
    page.locator("input[type=file]").last.set_input_files(str(xlsx))
    expect(dlg).to_contain_text(xlsx.name, timeout=15_000)
    dlg.get_by_role("button", name="Импорт").first.click()
    b.confirm_yes_if_any(timeout=3_000)
    expect(dlg).to_contain_text(card, timeout=30_000)
    tail = dlg.inner_text().split("Ошибка", 1)[-1]
    assert "Нет результатов" in tail, f"import xatolari: {tail.strip()[:400]!r}"
    dlg.get_by_role("button", name="Сохранить").first.click()
    b.confirm_yes_if_any(timeout=3_000)
    expect(dlg).to_be_hidden(timeout=30_000)
    row = page.locator("main .smt-data-row").filter(has_text=card).first
    expect(row).to_be_visible(timeout=30_000)
    page.wait_for_timeout(1_500)
    return [r for r in page.locator("main .smt-data-row").evaluate_all(ROWS_JS) if card in r.values()]


def post(b: BasePage) -> None:
    """«Провести» → «Да» → forma yopiladi; xato oynasi bo'lsa AssertionError (masalan «лимит счёта … превышен»)."""
    page = b.page
    page.get_by_role("button", name="Провести", exact=True).first.click()
    b.confirm_yes_if_any(timeout=10_000)
    page.wait_for_timeout(2_000)
    assert not errors(page), f"inventarizatsiya o'tkazilmadi: {errors(page)}"
    expect(page.get_by_role("button", name="Провести", exact=True)).to_have_count(0, timeout=60_000)


def list_row(b: BasePage, base: str, number: str) -> dict:
    b.open_list_page(base + LIST)
    cell = b.search_list_row(number)
    return cell.locator("xpath=ancestor-or-self::*[contains(@class,'smt-data-row')][1]").evaluate(
        "r=>Object.fromEntries([...r.querySelectorAll('[data-smt-col-key]')].map(c=>"
        "[c.getAttribute('data-smt-col-key'),c.textContent.trim()]))")


def open_view(b: BasePage, base: str, number: str) -> None:
    b.open_list_page(base + LIST)
    click_row_button(b, number, "Просмотреть", exact=True)
    b.expect_form_open("просмотр")
