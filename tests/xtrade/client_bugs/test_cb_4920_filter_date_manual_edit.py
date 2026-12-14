"""
TC-CB-4920 — filtrdagi sana maydoniga sana qo'lda to'liq kiritiladi va keyin qismi (kun/yil) tozalamasdan tahrirlanadi;
avto-to'ldirish erta ishlamaydi; kiritilgan qiymat «Применить» da qo'llanadi.

Jira: DEV-4920 (Customer Care, 03.06.2025, CLOSED) — mijozda filtr sanasi yozib bo'linmasdan avto-to'ldirilgan va
keyin faqat butunlay o'chirib qayta yozish mumkin bo'lgan.
TC: SmartUp_QA/Regression/Test_caselar/01_Склад/00_Qidiruv_filtr_saralash/test_cases.md (COWORK-038, 22.11):
1–5-qadam **Pass** (Jira xatosi takrorlanmadi) — `test_cb_4920_filter_date_manual_edit` (regress);
6-qadam (22.11 da **Fail** → BUG-225: fokus maydonda turganda «Применить» tahrirlangan sanani qo'llamasdi; 12.12
COWORK-098: tuzalgan) — `test_cb_4920_filter_date_apply_without_blur` (regress).
Namuna ro'yxat: Склад → «Инвентаризации». Faqat o'qish. Old shart: ro'yxatda 18.11.2026 (17–19.11 oralig'i) va
20.11.2026 dan keyingi yozuvlar (s0 25.11: 18.11 — QA-…-ST / QA-CB-1811-5887, 22.11 — QA-CB-2211-4962) — yo'q bo'lsa
muhit xatosi (RuntimeError).
"""
import datetime as dt
import re

import allure
import pytest
from playwright.sync_api import Page, expect
from qase.pytest import qase

from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Инвентаризации")]

LIST_PATH = "/a2/anor/mkw/stocktaking/stocktaking_list"
D20 = dt.date(2026, 11, 20)
D17 = dt.date(2026, 11, 17)


def _d(s: str) -> dt.date:
    return dt.datetime.strptime(s.strip()[:10], "%d.%m.%Y").date()


def _dates(page: Page) -> list[dt.date]:
    return [_d(t) for t in page.locator("main smt-data-table .smt-data-row [data-smt-col-key=stocktaking_date]")
            .all_text_contents() if t.strip()]


def _page_button(page: Page, number: int):
    return page.locator("main smt-pagination button[data-testid=smt-pagination-page]").filter(
        has_text=re.compile(rf"^\s*{number}\s*$"))


def _go_to_page(page: Page, number: int) -> None:
    button = _page_button(page, number)
    if button.get_attribute("aria-current") == "page":
        return
    with page.expect_response(lambda r: r.url.split("?")[0].endswith(":table") and r.request.method == "POST",
                              timeout=30_000):
        button.click()
    expect(button).to_have_attribute("aria-current", "page")
    page.wait_for_timeout(1_500)


def _open_list(b: BasePage, base_url: str) -> list[dt.date]:
    """Old shart uchun sanalar — filtrsiz, hamma sahifadan (CODE-123: eski yozuvlar 2-sahifaga surilgan). Filtr
    ishlatilmaydi: u testlanayotgan joy (DEV-4920). Ro'yxat sahifani sessiya ichida eslab qoladi — oxirida 1-sahifaga
    qaytiladi, keyingi qadamlar avvalgidek holatdan boshlanadi."""
    page = b.page
    b.open_list_page(base_url + LIST_PATH)
    page.locator("main smt-data-table .smt-data-row").first.wait_for(timeout=30_000)
    page.wait_for_timeout(1_500)
    dates = _dates(page)
    number = 2
    while not _enough(dates) and _page_button(page, number).count():
        _go_to_page(page, number)
        dates += _dates(page)
        number += 1
    if number > 2:
        _go_to_page(page, 1)
    return dates


def _all_dates(page: Page) -> list[dt.date]:
    """Joriy (filtrlangan) ro'yxatning hamma sahifasidagi sanalar (CODE-124); oxirida 1-sahifaga qaytadi."""
    if not _page_button(page, 2).count():
        return _dates(page)
    _go_to_page(page, 1)
    dates = _dates(page)
    number = 2
    while _page_button(page, number).count():
        _go_to_page(page, number)
        dates += _dates(page)
        number += 1
    _go_to_page(page, 1)
    return dates


def _enough(dates: list[dt.date]) -> bool:
    return any(D17 <= d < D20 for d in dates) and any(d > D20 for d in dates)


def _panel(page: Page):
    """«Фильтры» paneli (smt-data-table-filter tugmasi; TC-CB-3487 kabi)."""
    page.locator("smt-data-table-filter button").first.click()
    panel = page.get_by_text("Фильтры", exact=True).first.locator(
        "xpath=ancestor::*[.//button[normalize-space()='Применить']][1]")
    expect(panel).to_be_visible(timeout=15_000)
    return panel


def _apply(page: Page, panel) -> list[dt.date]:
    with page.expect_response(lambda r: r.url.split("?")[0].endswith(":table") and r.request.method == "POST",
                              timeout=30_000):
        panel.get_by_role("button", name="Применить", exact=True).click()
    page.wait_for_timeout(2_000)
    return _all_dates(page)


def _select_day(inp) -> None:
    """Home → kun qismi (2 belgi) belgilanadi. Maskali maydonda Shift+→ belgilamaydi (kursor oxirga o'tadi, 25.11
    jonli) — belgilash sichqoncha bilan qilingandek setSelectionRange(0, 2)."""
    inp.press("Home")
    inp.evaluate("e => e.setSelectionRange(0, 2)")


def _precondition(dates: list[dt.date]) -> None:
    if not _enough(dates):
        raise RuntimeError(f"Old shart: «Инвентаризации» da 17–19.11.2026 va 20.11.2026 dan keyingi yozuvlar yo'q: "
                           f"{sorted(set(dates))}")


def _from_20(page: Page, b: BasePage, base_url: str) -> list[dt.date]:
    """5-qadam: «Дата: От» = 20.11.2026 + Tab → «Применить»."""
    panel = _panel(page)
    inp = panel.locator("input[placeholder='От']").first
    inp.click()
    inp.press("ControlOrMeta+A"); inp.press("Backspace")
    inp.press_sequentially("20.11.2026", delay=80)
    inp.press("Tab")
    page.wait_for_timeout(800)
    expect(inp).to_have_value("20.11.2026")
    return _apply(page, panel)


@pytest.mark.flaky(reruns=1, reruns_delay=3)  # faqat o'qish
@qase.id(83)  # TC-CB-4920
@title("TC-CB-4920 (DEV-4920): filtr sanasi qo'lda kiritiladi, kun/yil tozalamasdan tahrirlanadi (1–5-qadam)")
def test_cb_4920_filter_date_manual_edit(auth, page: Page, server: dict):
    b = BasePage(page)
    auth.switch_filial(server["default_filial"])
    with step("0 - «Инвентаризации» ro'yxati: 17–19.11 va 20.11 dan keyingi yozuvlar bor"):
        _precondition(_open_list(b, server["base_url"]))

    panel = _panel(page)
    inp = panel.locator("input[placeholder='От']").first
    with step("1 - «Дата: От» → «18»: maydonda faqat «18» (avto-to'ldirish yo'q), kalendar ochiq"):
        inp.click()
        inp.press_sequentially("18", delay=120)
        page.wait_for_timeout(1_000)
        assert inp.input_value() == "18", f"«18» yozilgach maydon: {inp.input_value()!r} (erta avto-to'ldirish)"
        expect(page.locator("[data-testid=smt-date-picker-overlay]").last).to_be_visible(timeout=5_000)

    with step("2 - davomiga «112026» → «18.11.2026»"):
        inp.press_sequentially("112026", delay=120)
        page.wait_for_timeout(800)
        assert inp.input_value() == "18.11.2026", f"maydon: {inp.input_value()!r}"

    with step("3 - Home → kun belgilanadi → «19» → «19.11.2026» (tozalamasdan)"):
        _select_day(inp)
        inp.press_sequentially("19", delay=120)
        page.wait_for_timeout(800)
        assert inp.input_value() == "19.11.2026", f"kun tahriridan keyin maydon: {inp.input_value()!r}"

    with step("4 - End → Backspace ×4 → «2025» → «19.11.2025»"):
        inp.press("End")
        inp.evaluate("e => e.setSelectionRange(e.value.length, e.value.length)")   # End maskali maydonda ishlamaydi
        for _ in range(4):
            inp.press("Backspace")
        inp.press_sequentially("2025", delay=120)
        page.wait_for_timeout(800)
        assert inp.input_value() == "19.11.2025", f"yil tahriridan keyin maydon: {inp.input_value()!r}"
        inp.press("Escape")
        page.wait_for_timeout(500)

    with step("5 - «20.11.2026» + Tab → «Применить» → faqat 20.11 dan keyingi yozuvlar"):
        b.open_list_page(server["base_url"] + LIST_PATH)
        page.locator("main smt-data-table .smt-data-row").first.wait_for(timeout=30_000)
        got = _from_20(page, b, server["base_url"])
        allure.attach(str(sorted(set(got))), name="filtr От 20.11.2026 — sanalar")
        assert got and all(d >= D20 for d in got), f"«От 20.11.2026» filtrida: {sorted(set(got))}"


@qase.id(83)  # TC-CB-4920
@title("TC-CB-4920 (DEV-4920): filtr sanasini tahrirlab darhol «Применить» — yangi sana qo'llanadi (6-qadam)")
def test_cb_4920_filter_date_apply_without_blur(auth, page: Page, server: dict):
    b = BasePage(page)
    auth.switch_filial(server["default_filial"])
    try:
        with step("0 - «Инвентаризации»: 17–19.11 va 20.11 dan keyingi yozuvlar bor"):
            _precondition(_open_list(b, server["base_url"]))
        with step("5 - «Дата: От» = 20.11.2026 + Tab → «Применить» → faqat 20.11 dan keyingi yozuvlar"):
            got5 = _from_20(page, b, server["base_url"])
            if not got5 or any(d < D20 for d in got5):
                raise RuntimeError(f"5-qadam (Tab bilan) filtr qo'llanmadi: {sorted(set(got5))}")
        with step("6 - «Фильтры» → kun «17» ga tahrir (fokus maydonda, kalendar ochiq) → darhol «Применить»"):
            panel = _panel(page)
            inp = panel.locator("input[placeholder='От']").first
            inp.click()
            _select_day(inp)
            inp.press_sequentially("17", delay=120)
            page.wait_for_timeout(800)
            if inp.input_value() != "17.11.2026":
                raise RuntimeError(f"kun tahriridan keyin maydon: {inp.input_value()!r}")
            got6 = _apply(page, panel)
            allure.attach(str(sorted(set(got6))), name="filtr От 17.11.2026 (Tab'siz) — sanalar")
        with step("6a - «Фильтры» qayta ochiladi → «Дата: От» qiymati"):
            panel = _panel(page)
            from_value = panel.locator("input[placeholder='От']").first.input_value()
            allure.attach(from_value, name="«Дата: От» (qayta ochilganda)")
            page.keyboard.press("Escape")
    except AssertionError as e:
        raise RuntimeError(f"UI/tayyorlash xatosi (BUG-225 assert'i emas): {e}") from e

    with step("Natija: filtr 17.11.2026 bilan qo'llanadi — 17–19.11 yozuvlari ham chiqadi"):
        assert any(D17 <= d < D20 for d in got6) and from_value == "17.11.2026", \
            (f"Tab'siz «Применить»: filtr eski qiymatda qoldi — sanalar {sorted(set(got6))}, «Дата: От» = "
             f"{from_value!r} (BUG-225)")
