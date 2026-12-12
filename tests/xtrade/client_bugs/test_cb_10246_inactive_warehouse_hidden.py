"""
TC-CB-10246 — «Общий отчет по складам»: «Склады» filtrida va hisobotda faqat faol omborlar.

Jira: DEV-10246 (Customer Care, yaratilgan 09.10.2026, CLOSED) — barcha tashkilot/ombor tanlanganda nofaol tashkilot va
omborlar ham chiqqan.
TC: SmartUp_QA/Regression/Test_caselar/01_Склад/20_Общий отчет по складам/test_cases.md (COWORK-034, 20.11 Pass qisman).
Yozuv: nofaol QA ombor `<cb_prefix>10246` (Тип склада Main, Статус o'chiq) — bir marta yaratiladi va saqlanib qoladi
(keyingi run'lar qayta ishlatadi). Nofaol tashkilot qismi avtotestda yo'q (filialda nofaol tashkilot yo'q, yaratish —
filial tuzilmasi, umumiy sozlama). 3-qadam (hisobot fayli) avtotestda YO'Q: hisobot asinxron va og'ir — 26.11 jonli
3 urinishda «История» da 5+ daqiqa «В процессе» qoldi (bitta tayyor bo'lgani faylsiz HTML) — barqaror emas.
Jonli (s0, 26.11.2026): «Склады» ro'yxati standart filtri faqat «Активный» — filtr panelida «Неактивный» + «Применить».
"""
import re

import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Общий отчет по складам")]

LIST = "/a2/anor/mkw/warehouse_list"
ADD = "/a2/anor/mkw/warehouse+add"
REPORT = "/a2/anor/rep/mkw/warehouse_balance/warehouse_balance"
BAD = ("Ошибка", "ORA-")


def _errors(page: Page) -> list[str]:
    return [t for t in page.locator("[role=dialog]:visible").all_inner_texts() if any(x in t for x in BAD)]


def _list_rows(b: BasePage, base: str, name: str) -> list[dict]:
    """«Склады» ro'yxatida «Статус» = Активный + Неактивный filtri bilan `name` qatorlari.
    `search_list_row` ishlatilmaydi: u qator chiqmasa sahifani yangilaydi va filtr tushib qoladi (26.11 jonli)."""
    page = b.page
    b.open_list_page(base + LIST)
    page.locator("main smt-data-table .smt-data-row").first.wait_for(timeout=30_000)
    page.wait_for_timeout(1_000)
    # ro'yxat standart filtri — faqat «Активный»: filtr paneli → «Статус» = Неактивный ham (TC 1-qadam)
    page.locator("main button:visible").filter(has=page.locator("[class*=svg-icon-filter-funnel]")).first.click()
    page.wait_for_timeout(1_500)
    b.checkbox("Неактивный", True)
    page.get_by_role("button", name="Применить", exact=True).first.click()
    page.wait_for_timeout(2_500)
    with page.expect_response(lambda r: r.url.split("?")[0].endswith(":table") and r.request.method == "POST",
                              timeout=30_000):
        box = page.locator("main").get_by_placeholder("Поиск...").first
        box.fill(name); box.press("Enter")
    page.wait_for_timeout(2_000)
    rows = page.locator("main smt-data-table .smt-data-row").evaluate_all(
        "rs=>rs.map(r=>Object.fromEntries([...r.querySelectorAll('[data-smt-col-key]')].map(c=>"
        "[c.getAttribute('data-smt-col-key'),c.textContent.trim()])))")
    return [r for r in rows if r.get("name") == name]


def _ensure_inactive(b: BasePage, base: str, name: str) -> dict:
    rows = _list_rows(b, base, name)
    if rows:
        print(f"[cb10246] ombor «{name}» mavjud — qayta ishlatiladi: {rows}")
        return rows[0]
    page = b.page
    b.goto_retry(base + ADD)
    b.expect_form_open("создани")
    page.wait_for_timeout(1_500)
    b.input(label="Название", value=name, expect_value=name)
    assert b.control("Тип склада").locator("input").first.input_value() == "Main"
    sw = page.locator("main header div").filter(has=page.locator("span", has_text=re.compile(r"^\s*Статус\s*$"))) \
        .locator("[role=switch]").first     # «Статус» — karta sarlavhasida (smt-control emas)
    if sw.get_attribute("aria-checked") == "true":
        sw.click()
    expect(sw).to_have_attribute("aria-checked", "false", timeout=5_000)
    b.save()
    b.confirm_yes_if_any(timeout=5_000)
    page.wait_for_timeout(2_500)
    assert not _errors(page), f"ombor saqlanmadi: {_errors(page)}"
    rows = _list_rows(b, base, name)
    assert rows, f"yaratilgan ombor «{name}» ro'yxatda yo'q (Статус filtri Активный + Неактивный)"
    return rows[0]


@qase.id(90)  # TC-CB-10246
@title("TC-CB-10246 (DEV-10246): nofaol ombor «Общий отчет по складам» filtrida va hisobotida yo'q")
def test_cb_10246_inactive_warehouse_hidden(auth, page: Page, server: dict, cb_prefix: str):
    b = BasePage(page)
    base = server["base_url"]
    name = f"{cb_prefix}10246"
    auth.switch_filial(server["default_filial"])

    with step(f"1 - Nofaol QA ombor «{name}» (Main, Статус o'chiq): «Склады» ro'yxatida «Неактивный»"):
        row = _ensure_inactive(b, base, name)
        allure.attach(str(row), name="ombor qatori")
        assert row.get("state_name") == "Неактивный", f"ombor holati: {row}"

    with step(f"2 - Hisobot → «Склады»: «Все» olinadi, «{name}» qidiruvi → «Ничего не найдено»"):
        b.goto_retry(base + REPORT)
        page.get_by_role("button", name="Сформировать").first.wait_for(timeout=30_000)
        page.wait_for_timeout(2_000)
        ctl = b.control("Склады")
        ctl.get_by_role("checkbox", name="Выбрать все").click()          # smt-multi-data-select (TC-CB-8548 kabi)
        page.wait_for_timeout(800)
        ctl.locator("smt-select-trigger").click()
        inp = ctl.locator("input:not([type=checkbox])").first
        inp.fill(name)
        cont = page.locator(".cdk-overlay-container")
        expect(cont).to_contain_text(re.compile(r"\S"), timeout=15_000)
        expect(cont).not_to_contain_text("Загрузка", timeout=30_000)
        page.wait_for_timeout(1_000)
        ov = cont.inner_text().strip()
        allure.attach(ov, name="Склады variantlari")
        assert name not in ov, f"nofaol ombor «Склады» ro'yxatida bor: {ov[:300]!r}"
        assert "Ничего не найдено" in ov, f"«Ничего не найдено» chiqmadi: {ov[:300]!r}"
        inp.fill("")
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)
        ctl.get_by_role("checkbox", name="Выбрать все").click()          # «Все» qaytariladi
        page.wait_for_timeout(800)
        expect(ctl.get_by_role("checkbox", name="Выбрать все")).to_have_attribute("aria-checked", "true")
