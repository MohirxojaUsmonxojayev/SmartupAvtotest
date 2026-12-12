"""
TC-CB-5710 — «КПЭ» hisoboti (Тип КПЭ = «КПЭ по ТМЦ»): «С планом» = Да bo'lsa faqat reja qo'yilgan TMC'lar chiqadi.

Jira: DEV-5710 (Customer Care, yaratilgan 18.09.2025, CLOSED) — mijozda «С планом» bo'lsa ham barcha TMC'lar chiqqan.
TC: SmartUp_QA/Regression/Test_caselar/02_Торговый маркетинг/06_КПЭ КПЭ по ТМЦ/test_cases.md (COWORK-041, 18.11 Pass).

Faqat o'qish: rejalar — «КПЭ по ТМЦ» ro'yxati (`room_product_plan_list:table`, default filtr = joriy oy; s0 25.11:
Room - Yashnobod / QA-C040-TMC, Cowork yozuvi — faqat o'qiladi). Joriy oyda reja bo'lmasa (har oy boshida shunday,
CODE-117) — «Фильтр по датам» dan rejali eng oxirgi o'tgan oy tanlanadi va hisobot «Дата»si shu oyning oxirgi kuni
qilinadi. Hech bir oyda reja bo'lmasa — RuntimeError (muhit, TC 1-qadami: reja qo'yish). Hisobot asinxron: «Сформировать» → «Генерация отчета … завершено» → «История»
(`lazy_report_list:table`, file_sha) → xlsx `b/biruni/m:download_file_v2?sha=` (UI'da yuklash tugmasi yo'q).
Jonli (s0, 25.11.2026): xlsx «КПЭ» varag'i: `Рабочая зона | ТМЦ | Сумма План | Сумма Факт` sarlavhasidan keyin zona
jami qatori (ТМЦ bo'sh) va TMC qatorlari; «С планом» = Да → 1 TMC, Нет → 57 TMC.
Kutilgan: Да → TMC to'plami = reja qo'yilgan TMC'lar; Нет → ko'proq (filtr haqiqatan ishlashini ko'rsatadi).
"""
import calendar
import datetime as dt
import io
import re

import allure
import openpyxl
from playwright.sync_api import Page, expect
from qase.pytest import qase

from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("КПЭ по ТМЦ")]

PLAN_LIST = "/a2/anor/mkpi/room_product_plan_list"
REPORT = "/a2/anor/rep/mkpi/general_kpi"
PRODUCT_TYPE = "My_Type"          # «Характеристики ТМЦ» (majburiy); Cowork 18.11 ham shu
DONE_TEXT = "Генерация отчета с именем КПЭ завершено"
MONTHS = "Январь Февраль Март Апрель Май Июнь Июль Август Сентябрь Октябрь Ноябрь Декабрь".split()


def _past_month(b: BasePage) -> tuple[dict | None, str]:
    """«Фильтры» → «Фильтр по датам»: rejali eng oxirgi o'tgan oy → «Применить». (javob, hisobot «Дата»si)."""
    page = b.page
    page.locator("smt-data-table-filter button").first.click()
    panel = page.get_by_text("Фильтры", exact=True).first.locator(
        "xpath=ancestor::*[.//button[normalize-space()='Применить']][1]")
    options = panel.get_by_text(re.compile(rf"^\s*({'|'.join(MONTHS)}) \d{{4}}\s*$"))
    expect(options.first).to_be_visible(timeout=15_000)
    today = dt.date.today()
    found = [(int(y), MONTHS.index(m) + 1) for m, y in (t.split() for t in options.all_inner_texts())]
    past = [p for p in found if p < (today.year, today.month)]
    if not past:
        return None, ""
    year, month = max(past)
    panel.get_by_text(f"{MONTHS[month - 1]} {year}", exact=True).click()
    with page.expect_response(lambda r: "room_product_plan_list:table" in r.url, timeout=60_000) as ri:
        panel.get_by_role("button", name="Применить", exact=True).click()
    allure.attach(ri.value.request.post_data or "", name="plan_list so'rovi (o'tgan oy)")
    return ri.value.json(), f"{calendar.monthrange(year, month)[1]:02d}.{month:02d}.{year}"


def _plans(b: BasePage, base: str) -> tuple[list[dict], str]:
    """«КПЭ по ТМЦ» rejalari → ([{zona, tmc, oy}], hisobot «Дата»si; joriy oyda reja bo'lsa ""), UI javobidan."""
    with b.page.expect_response(lambda r: "room_product_plan_list:table" in r.url, timeout=60_000) as ri:
        b.goto_retry(base + PLAN_LIST)
    d, date = ri.value.json(), ""
    allure.attach(ri.value.request.post_data or "", name="plan_list so'rovi")
    if not d["data"]:
        d, date = _past_month(b)
        if d is None:
            return [], ""
    if d["count"] > len(d["data"]):
        raise RuntimeError(f"rejalar {d['count']} ta — 1-sahifadan ko'p ({len(d['data'])}); test kengaytirilsin")
    plans = [{"zona": r[0], "tmc": r[1], "oy": r[2]} for r in d["data"]]
    if len({p["oy"] for p in plans}) > 1:
        raise RuntimeError(f"rejalar bir nechta oydan: {plans}")
    return plans, date


def _report(b: BasePage, base: str, with_plan: bool, on_date: str) -> list[dict]:
    """«КПЭ» → «КПЭ по ТМЦ», My_Type, Сумма, План+Факт, «С планом» → xlsx TMC qatorlari [{zona, tmc, plan, fakt}]."""
    page = b.page
    b.goto_retry(base + REPORT)
    page.get_by_role("button", name="Сформировать").first.wait_for(timeout=30_000)
    page.wait_for_timeout(1_500)
    b.control("Тип КПЭ").click()
    b.click_option(page.locator(".cdk-overlay-pane").last.get_by_text("КПЭ по ТМЦ", exact=True).first)
    page.wait_for_timeout(1_000)
    b.control("Характеристики ТМЦ").click()
    b.click_option(page.locator(".cdk-overlay-pane").last.get_by_text(PRODUCT_TYPE, exact=True).first)
    page.keyboard.press("Escape")
    for lbl in ("Сумма", "План", "Факт"):
        cb = page.locator("main label", has=page.get_by_text(lbl, exact=True)).locator("[role=checkbox]").first
        if cb.get_attribute("aria-checked") != "true":
            cb.click(); page.wait_for_timeout(300)
        assert cb.get_attribute("aria-checked") == "true", f"«{lbl}» belgilanmadi"
    sw = page.locator("main div", has=page.get_by_text("С планом", exact=True)).locator("[role=switch]").last
    if (sw.get_attribute("aria-checked") == "true") != with_plan:
        sw.click(); page.wait_for_timeout(500)
    assert (sw.get_attribute("aria-checked") == "true") == with_plan, "«С планом» o'rnatilmadi"
    date_input = b.control("Дата").locator("input").first
    if on_date:
        date_input.click(); date_input.press("ControlOrMeta+A"); date_input.press_sequentially(on_date, delay=80)
        date_input.press("Tab"); page.wait_for_timeout(500)
        expect(date_input).to_have_value(on_date)
    date = date_input.input_value()
    page.get_by_role("button", name="Сформировать").first.click()
    page.get_by_text(DONE_TEXT).first.wait_for(timeout=180_000)
    with page.expect_response(lambda r: r.url.endswith("/b/biruni/md/lazy_report_list:table"), timeout=60_000) as ri:
        page.get_by_text("История", exact=True).first.click()
    row = ri.value.json()["data"][0]       # eng yangisi (sort -created_on)
    if row[4] != "C" or not row[9]:
        raise RuntimeError(f"hisobot fayli tayyor emas: {row[:8]}")
    resp = page.request.get(base + f"/b/biruni/m:download_file_v2?sha={row[9]}")
    assert resp.ok, f"xlsx yuklanmadi: {resp.status}"
    allure.attach(resp.body(), name=f"КПЭ (С планом={'Да' if with_plan else 'Нет'}, {date}).xlsx",
                  extension="xlsx")
    ws = openpyxl.load_workbook(io.BytesIO(resp.body())).active
    rows = [list(r) for r in ws.iter_rows(values_only=True)]
    hi = next((i for i, r in enumerate(rows) if "ТМЦ" in r and "Рабочая зона" in r), None)
    assert hi is not None, f"xlsx da «Рабочая зона | ТМЦ» sarlavhasi yo'q: {rows[:6]}"
    h = rows[hi]
    iz, it = h.index("Рабочая зона"), h.index("ТМЦ")
    ip, i_f = h.index("Сумма План"), h.index("Сумма Факт")
    out = [{"zona": r[iz], "tmc": r[it], "plan": r[ip], "fakt": r[i_f]} for r in rows[hi + 1:] if r[it]]
    allure.attach("\n".join(map(str, out)), name=f"TMC qatorlari (С планом={'Да' if with_plan else 'Нет'})")
    return out


@qase.id(92)  # TC-CB-5710
@title("TC-CB-5710 (DEV-5710): «КПЭ по ТМЦ» hisoboti — «С планом» = Да faqat rejali TMC'larni ko'rsatadi")
def test_cb_5710_kpi_with_plan_filter(auth, page: Page, server: dict):
    b = BasePage(page)
    base = server["base_url"]
    auth.switch_filial(server["default_filial"])

    with step("0 - Old shart: «КПЭ по ТМЦ» rejalari — joriy oy, bo'lmasa rejali oxirgi o'tgan oy (faqat o'qish)"):
        plans, on_date = _plans(b, base)
        allure.attach("\n".join(map(str, plans)), name="rejalar")
        if not plans:
            raise RuntimeError("Old shart (muhit): «КПЭ по ТМЦ» rejasi hech bir oyda yo'q — TC 1-qadami (QA zona + QA "
                               "TMC rejasi) bajarilsin")
        planned = {p["tmc"] for p in plans}

    with step("1 - «С планом» = Нет: hisobotda rejasiz TMC'lar ham bor (filtr farqini ko'rsatish uchun)"):
        all_rows = _report(b, base, False, on_date)
        extra = {r["tmc"] for r in all_rows} - planned
        if not extra:
            raise RuntimeError(f"Old shart (muhit): «С планом» = Нет da ham faqat rejali TMC'lar ({planned}) — "
                               "farqni tekshirib bo'lmaydi")

    with step(f"2 - «С планом» = Да: faqat rejali TMC'lar ({', '.join(sorted(planned))})"):
        rows = _report(b, base, True, on_date)
        got = {r["tmc"] for r in rows}
        assert got == planned, (f"«С планом» = Да: TMC'lar {sorted(got)} (kutilgan faqat rejalilar {sorted(planned)}); "
                                f"ortiqcha: {sorted(got - planned)}, yo'q: {sorted(planned - got)}")
