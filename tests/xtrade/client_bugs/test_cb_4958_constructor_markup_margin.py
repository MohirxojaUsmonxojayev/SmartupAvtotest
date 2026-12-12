"""
TC-CB-4958 — Конструктор отчётов по продажам: «Наценка (%)» va «Валовая маржа (%)» har qatorda va ИТОГО da formula
bo'yicha (foizlar yig'indisi emas), guruhlashdan qat'i nazar.

Jira: DEV-4958 (Customer Care, yaratilgan 09.06.2025, CLOSED) — «Markup %» va «Margin %» noto'g'ri; formulalar:
Наценка = (Сумма − Себестоимость) / Себестоимость × 100, Маржа = (Сумма − Себестоимость) / Сумма × 100 (DoD 4:
guruhlash/filtrdan qat'i nazar bir xil).
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/21_Конструктор отчётов по продажам/test_cases.md (COWORK-035, 22.11
**Fail** → BUG-224). BUG-224 (hali bor, 25.11 jonli: Клиент bo'yicha Client-1 Yashnobod 1 340 000 / 805 000 →
Наценка 2 325.11, ИТОГО 4 606.97) — test yiqilgan holda qoladi: xfail(strict=True). Bug tuzatilsa XPASS → strict FAILED.
Faqat o'qish: standart filtrlar (Тип ТМЦ = Товар, Статус = Архив) + «Дата доставки» 01.11.2026–22.11.2026 (o'tgan
davr). Tekshiruv ma'lumotga bog'liq emas — har qator va ИТОГО uchun foiz o'sha qatorning «Сумма со скидкой/наценкой» va
«Сумма себестоимости» dan formula bo'yicha (±0.011, 2 xona yaxlitlash). Hisobot iframe'da (HTML, `…:run?`) o'qiladi.
UI qadamlaridagi Playwright expect xatosi RuntimeError ga aylantiriladi — soxta XFAIL bo'lmasin.
"""
import allure
import pytest
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs.pages.cb_order import num
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Конструктор отчётов по продажам")]

PATH = "/a2/trade/rep/mbi/tdeal/order"
PERIOD = ("01.11.2026", "22.11.2026")
SUM, MARKUP, MARGIN, COST = "Сумма со скидкой/наценкой", "Наценка (%)", "Валовая маржа (%)", "Сумма себестоимости"
TOL = 0.011


def _open(b: BasePage, base_url: str) -> None:
    b.goto_retry(base_url + PATH)
    b.page.get_by_role("button", name="Клиент", exact=True).first.wait_for(timeout=30_000)
    b.page.wait_for_timeout(2_000)
    ins = b.page.locator("app-mbi-report-constructor-zone[zone=F] smt-date-picker input")
    expect(ins).to_have_count(2, timeout=10_000)
    for el, v in zip(ins.all(), PERIOD):
        el.click(); el.press("ControlOrMeta+A"); el.press("Backspace"); el.press_sequentially(v, delay=60); el.press("Tab")
        b.page.wait_for_timeout(800)
        expect(el).to_have_value(v)


def _to_zone(page: Page, field: str, zone: str) -> None:
    """Katalog maydoni tugmasi (aria-label = nom) → menyu «Строка / Столбец / Значение / Фильтр»."""
    page.get_by_role("button", name=field, exact=True).first.click()
    page.wait_for_timeout(800)
    page.locator(".cdk-overlay-pane").last.get_by_text(zone, exact=True).first.click()
    page.wait_for_timeout(1_000)
    if page.locator(".cdk-overlay-pane").filter(has=page.locator("label[smt-checkbox]")).count():
        page.keyboard.press("Escape")     # maydon qo'shilgach ba'zan sozlama paneli ochiq qoladi (25.11 jonli)
        page.wait_for_timeout(500)


def _preview(page: Page) -> list[dict]:
    """«Просмотр» → iframe hisobot jadvali: sarlavha qatoridan keyingi qatorlar → {nom, SUM, MARKUP, MARGIN, COST}."""
    page.keyboard.press("Escape")
    page.locator("main button", has_text="Просмотр").first.click()
    frame = None
    for _ in range(60):
        frame = next((f for f in page.frames if ":run?" in f.url), None)
        if frame and frame.locator("td", has_text="ИТОГО").count():
            break
        page.wait_for_timeout(1_000)
    else:
        raise RuntimeError("Konstruktor hisoboti (iframe) 60 s da yuklanmadi")
    rows = frame.locator("tr").evaluate_all("rs=>rs.map(r=>[...r.cells].map(c=>c.innerText.trim()))")
    head = next(i for i, r in enumerate(rows) if SUM in r and MARKUP in r)
    cols = rows[head]
    out = []
    for r in rows[head + 1:]:
        if len(r) != len(cols):
            continue
        d = dict(zip(cols, r))
        out.append({"name": r[0], **{k: num(d[k]) for k in (SUM, MARKUP, MARGIN, COST)}})
    allure.attach("\n".join(map(str, rows)), name="hisobot qatorlari")
    return out


def _wrong(rows: list[dict]) -> list[dict]:
    bad = []
    for r in rows:
        s, c = r[SUM], r[COST]
        if not c or not s:
            continue
        exp_markup, exp_margin = round((s - c) / c * 100, 2), round((s - c) / s * 100, 2)
        if abs(r[MARKUP] - exp_markup) > TOL or abs(r[MARGIN] - exp_margin) > TOL:
            bad.append({**r, "kutilgan": (exp_markup, exp_margin)})
    return bad


@pytest.mark.cb_bug
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="BUG-224 / DEV-4958: guruhlangan qator va ИТОГО da Наценка/Маржа (%) qatorlar foizlari yig'indisi")
@qase.id(143)  # TC-CB-4958
@title("TC-CB-4958 (DEV-4958): Конструктор — «Наценка (%)» / «Валовая маржа (%)» har qatorda va ИТОГО da formula bo'yicha")
def test_cb_4958_constructor_markup_margin(auth, page: Page, server: dict):
    b = BasePage(page)
    auth.switch_filial(server["default_filial"])
    result: dict[str, list[dict]] = {}
    try:
        for n, group in ((1, "Клиент"), (3, "ТМЦ")):
            with step(f"{n} - Filtrlar (Товар, Архив, {PERIOD[0]}–{PERIOD[1]}), «Строки» = «{group}», «Значения» + "
                      f"{MARKUP}, {MARGIN}, {COST} → «Просмотр»"):
                _open(b, server["base_url"])
                _to_zone(page, group, "Строка")
                for f in (MARKUP, MARGIN, COST):
                    _to_zone(page, f, "Значение")
                rows = _preview(page)
                if not any(r["name"] == "ИТОГО" for r in rows) or len(rows) < 2:
                    raise RuntimeError(f"Old shart: hisobotda ma'lumot yo'q ({group}): {rows}")
                result[group] = rows
            with step(f"{n + 1} - «{group}»: har qator va ИТОГО — foizlar formula bo'yicha"):
                allure.attach(str(_wrong(rows)), name=f"{group}: formula bo'yicha emas")
    except AssertionError as e:
        raise RuntimeError(f"UI/tayyorlash xatosi (BUG-224 assert'i emas): {e}") from e

    with step("Natija: Наценка = (Сумма − Себест.)/Себест.×100, Маржа = (Сумма − Себест.)/Сумма×100 (Клиент va ТМЦ)"):
        wrong = {g: _wrong(rows) for g, rows in result.items()}
        wrong = {g: v for g, v in wrong.items() if v}
        assert not wrong, f"Foizlar formula bo'yicha emas (BUG-224): {wrong}"
