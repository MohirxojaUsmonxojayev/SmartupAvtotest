"""
TC-CB-6038 — Mavjud «Ограничение по клиенту» ni tahrirlab saqlash mumkin (qayta yaratish shart emas).

Jira: DEV-6038 (Customer Care, yaratilgan 23.10.2025, CLOSED) — mijozda saqlangan ограничение tahrirlanmagan.
TC: SmartUp_QA/Regression/Test_caselar/04_Справочники/30_Правила ограничений/test_cases.md (COWORK-017, 16.11 Pass).
Yozuv: «Ограничения по клиенту» `<cb_prefix><DDMM>-6038-<HHMMSS>` (+ `-E`) — faqat QA-E2E Mijoz3010 qatori «Активный»;
test oxirida (va yiqilsa teardown'da) ограничение «Неактивный» (faol qolsa shu mijoz zakazlarini cheklaydi).

Jonli (s0, 22.11.2026): forma `client_order_restriction+add`; mijozlar jadvali (330 qator, 50/sahifa) kalitlari
client_name / monthly_limit(input) / order_limit(input) / control(switch); «Статус» — switch (Активный/Неактивный).
Ro'yxat default faqat «Активный»; tahrir — qatorni ikki marta bosish.
"""
import datetime

import allure
import pytest
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Правила ограничений")]

LIST_PATH = "/a2/anor/mcg/client_order_restriction_list"
ACTIVE_ROW = "main .smt-data-row:has([data-smt-col-key=control] [role=switch][aria-checked=true])"


def _client_row(page: Page):
    row = page.locator("main .smt-data-row").filter(has_text=D.CLIENT_A_FULL).first
    expect(row).to_be_visible(timeout=30_000)
    return row


def _set_limits(page: Page, monthly: int, order: int):
    row = _client_row(page)
    for key, value in (("monthly_limit", monthly), ("order_limit", order)):
        inp = row.locator(f"[data-smt-col-key={key}] input")
        inp.click(); inp.press("ControlOrMeta+A"); inp.fill(str(value)); inp.press("Tab")
    page.wait_for_timeout(500)


def _active_rows(page: Page) -> list[dict]:
    return page.locator(ACTIVE_ROW).evaluate_all(
        "rs=>rs.map(r=>({client:r.querySelector('[data-smt-col-key=client_name]').textContent.trim(),"
        "monthly:r.querySelector('[data-smt-col-key=monthly_limit] input').value,"
        "order:r.querySelector('[data-smt-col-key=order_limit] input').value}))")


def _save_to_list(page: Page, b: BasePage):
    page.get_by_role("button", name="Сохранить", exact=True).first.click()
    expect(page.get_by_role("button", name="Добавить", exact=True).first).to_be_visible(timeout=30_000)
    errs = [t for t in page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t]
    assert not errs, f"ограничение saqlanmadi: {errs}"


def _open(page: Page, b: BasePage, name: str):
    b.grid_row(name, timeout=30_000).dblclick()
    b.expect_form_open()
    expect(b.control("Название").locator("input")).to_have_value(name, timeout=30_000)
    _client_row(page)


@pytest.fixture
def restriction_cleanup(auth, page: Page, server: dict):
    """[nom] — teardown'da ro'yxatda (faol) bo'lsa «Статус» → Неактивный."""
    names: list[str] = []
    yield names
    b = BasePage(page)
    for name in names:
        b.open_list_page(server["base_url"] + LIST_PATH, "Добавить")
        page.locator("smt-data-table .smt-data-row").or_(page.get_by_text("Нет результатов")).first.wait_for(timeout=30_000)
        page.wait_for_timeout(1_500)
        if page.locator("smt-data-table").get_by_text(name, exact=True).count():
            _deactivate(page, b, name)


def _deactivate(page: Page, b: BasePage, name: str):
    _open(page, b, name)
    sw = b.control("Статус").get_by_role("switch")
    if sw.get_attribute("aria-checked") == "true":
        sw.click()
    expect(sw).to_have_attribute("aria-checked", "false")
    _save_to_list(page, b)
    expect(page.locator("smt-data-table").get_by_text(name, exact=True)).to_have_count(0, timeout=20_000)


@qase.id(172)  # TC-CB-6038
@title("TC-CB-6038 (DEV-6038): «Ограничение по клиенту» tahrirlanadi va saqlanadi")
def test_cb_6038_client_restriction_edit(auth, page: Page, server: dict, cb_prefix: str, restriction_cleanup: list):
    b = BasePage(page)
    now = datetime.datetime.now()
    name = f"{cb_prefix}{now:%d%m}-6038-{now:%H%M%S}"
    auth.switch_filial(server["default_filial"])

    with step("1 - «Ограничения по клиенту» → «Добавить» → «(создание)»"):
        b.open_list_page(server["base_url"] + LIST_PATH, "Добавить")
        page.get_by_role("button", name="Добавить", exact=True).first.click()
        b.expect_form_open("создани")

    with step(f"2 - «{name}», Контроль возвратов / Все роли / 3 месяца; faqat QA mijoz: 8 000 / 4 000, «Активный»"):
        b.input(label="Название", value=name, expect_value=name)
        assert b.select_value("Тип ограничения") == "Контроль возвратов", b.select_value("Тип ограничения")
        assert b.select_value("Роль") == "Все роли", b.select_value("Роль")
        assert b.select_value("Период исторических данных") == "3 месяца"
        assert not _active_rows(page), f"yangi formada faol qatorlar bor: {_active_rows(page)}"
        _set_limits(page, 8_000, 4_000)
        _client_row(page).locator("[data-smt-col-key=control] [role=switch]").click()
        assert [r["client"] for r in _active_rows(page)] == [D.CLIENT_A_FULL], _active_rows(page)

    with step("3 - «Сохранить» → ro'yxatda: Название, «Контроль возвратов», «Активный»"):
        restriction_cleanup.append(name)
        _save_to_list(page, b)
        row_text = b.grid_row(name, timeout=30_000).evaluate("e=>e.closest('.smt-data-row').innerText")
        assert "Контроль возвратов" in row_text and "Активный" in row_text, row_text

    with step("4 - Qatorni ochish → «-E», limitlar 9 000 / 5 000 → «Сохранить» (xatosiz)"):
        _open(page, b, name)
        b.input(label="Название", value=f"{name}-E", expect_value=f"{name}-E")
        restriction_cleanup.append(f"{name}-E")
        _set_limits(page, 9_000, 5_000)
        _save_to_list(page, b)

    with step("5 - Qayta ochish: «-E», QA mijoz 9 000 / 5 000, «Активный»"):
        _open(page, b, f"{name}-E")
        rows = _active_rows(page)
        allure.attach(str(rows), name="faol qatorlar")
        assert rows == [{"client": D.CLIENT_A_FULL, "monthly": "9 000", "order": "5 000"}], rows
        page.get_by_role("button", name="Закрыть", exact=True).first.click()
        b.confirm_yes_if_any(timeout=3_000)
        expect(page.get_by_role("button", name="Добавить", exact=True).first).to_be_visible(timeout=30_000)

    with step("6 - Tozalash: «Статус» → «Неактивный» → «Активный» ro'yxatidan chiqadi"):
        _deactivate(page, b, f"{name}-E")
