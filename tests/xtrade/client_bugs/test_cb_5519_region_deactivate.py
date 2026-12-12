"""
TC-CB-5519 — Справочники → «Регионы» da QA regionni «Неактивный» ga o'tkazish xatosiz saqlanadi.

Jira: DEV-5519 (Customer Care, yaratilgan 28.08.2025, CLOSED) — mijozda regionni nofaol qilishda xato chiqqan.
TC: SmartUp_QA/Regression/Test_caselar/04_Справочники/09_Регионы/test_cases.md (COWORK-041, 18.11 Pass).
Variant: ota region (Страна) + ichki region (Регион) → ota region «Неактивный».
TC 3-qadamidagi «mijoz biriktirilgan» varianti avtotestda yo'q: «Прикрепить юридическое лицо» mavjud yuridik shaxsni
o'zgartiradi (QA yuridik shaxs yaratish — keyingi partiya).
Yozuvlar: `<cb_prefix><DDMM>-5519-<HHMMSS>` (+ `-ichki`), test oxirida ota region «Неактивный» bo'lib qoladi.
"""
import datetime

import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.e2e_xarid_sotuv.pages._grid import click_row_button
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Регионы")]

LIST_PATH = "/a2/anor/mr/region_list"


def _error_dialogs(page: Page) -> list[str]:
    return [t.strip() for t in page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t or "ORA-" in t]


def _create_region(page: Page, b: BasePage, name: str) -> None:
    """Joriy ro'yxatda «Создать» → «Название» → «Сохранить» → ro'yxatda «Активный» qator."""
    page.get_by_role("button", name="Создать", exact=True).first.click()
    b.expect_form_open()
    b.input(label="Название", value=name, expect_value=name)
    b.save()
    expect(page.get_by_role("button", name="Сохранить", exact=True)).to_have_count(0, timeout=30_000)
    assert not _error_dialogs(page), f"region «{name}» saqlanmadi: {_error_dialogs(page)}"
    row = page.locator(".smt-data-row").filter(has_text=name).first
    expect(row).to_be_visible(timeout=15_000)
    expect(row).to_contain_text("Активный")


@qase.id(160)  # TC-CB-5519
@title("TC-CB-5519 (DEV-5519): ichki regionli QA region «Неактивный» — xatosiz")
def test_cb_5519_region_deactivate(auth, page: Page, server: dict, cb_prefix: str):
    b = BasePage(page)
    now = datetime.datetime.now()
    parent = f"{cb_prefix}{now:%d%m}-5519-{now:%H%M%S}"
    child = f"{parent}-ichki"
    auth.switch_filial(server["default_filial"])

    with step(f"1 - «Регионы» → «Создать»: «{parent}» → ro'yxatda «Активный»"):
        b.open_list_page(server["base_url"] + LIST_PATH)
        _create_region(page, b, parent)

    with step(f"2 - Qator → «Регионы» → ichki region «{child}»"):
        click_row_button(b, parent, "Регионы", exact=True)
        expect(page.locator("main")).to_contain_text(f"Регионы: {parent}", timeout=30_000)
        _create_region(page, b, child)
        page.get_by_role("button", name="Закрыть", exact=True).first.click()
        b.open_list_page(server["base_url"] + LIST_PATH)

    with step("3 - Ota region → «Неактивный» → «Да»: xatosiz, «Активный» ro'yxatidan chiqadi"):
        click_row_button(b, parent, "Неактивный", exact=True)
        dlg = page.locator("[role=dialog]").last
        expect(dlg).to_contain_text(f"Изменить статус с {parent} на Неактивный", timeout=15_000)
        b.confirm("Да")
        page.wait_for_timeout(2_000)
        assert not _error_dialogs(page), f"region nofaol qilinmadi — xato: {_error_dialogs(page)}"
        expect(page.locator(".smt-data-row").filter(has_text=parent)).to_have_count(0, timeout=20_000)
