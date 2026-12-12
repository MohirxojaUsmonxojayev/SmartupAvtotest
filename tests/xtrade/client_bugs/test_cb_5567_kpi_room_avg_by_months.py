"""
TC-CB-5567 — «КПЭ по рабочим зонам (создание)»: «Загрузить данные продаж за прошлый период» → «Среднее значение» =
Σ(oylar) / oylar soni (kun soniga emas); min ≤ среднее ≤ max.

Jira: DEV-5567 (Customer Care, 05.09.2025, CLOSED) — «Успешные визиты» o'rtachasi noto'g'ri (kun soniga bo'lingandek).
TC: SmartUp_QA/Regression/Test_caselar/02_Торговый маркетинг/22_КПЭ по рабочим зонам/test_cases.md (COWORK-035,
22.11 Pass qisman). Hujjat SAQLANMAYDI.
Davr — forma standarti (joriy oydan oldingi 3 oy; jonli 27.11: Август–Октябрь 2026), zona `data.ZONA`.
Oylik qiymatlarni hisobotdan olmasdan, 3 oy uchun qat'iy chegara: max + 2·min ≤ 3·среднее ≤ 2·max + min
(Σ = 3·среднее). Kun soniga bo'linsa (~92) среднее ≪ max/3 — chegara buziladi. Barcha 6 ustun (shu jumladan
«Успешные визиты») tekshiriladi; QA ma'lumotida vizit 0 bo'lsa — ustun 0 = 0 (Cowork 22.11 kabi, 4-qadam to'liq emas).
Jonli (s0, 27.11.2026, Август–Октябрь): АКБ min 2 > max 1 (среднее 1) — TC 3-qadam (min ≤ среднее ≤ max) buziladi;
boshqa 5 ustun chegarada. 12.12 COWORK-098: BUG-229 (min 55 > max 1) — strict xfail + `cb_bug`.
"""
import allure
import pytest
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs.pages.cb_order import num
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("КПЭ по рабочим зонам")]

ADD = "/a2/anor/mkpi/room_plan+add"
LOAD = "Загрузить данные продаж за прошлый период"
COLS = {"delivery_sum": "Сумма заказов", "quantity": "Кол-во", "weight": "Вес", "acb": "АКБ",
        "successful_visit": "Успешные визиты", "paid_sum": "Сумма оплат"}
MONTHS = 3
EPS = 0.02 * MONTHS          # 2 xona yaxlitlash


def _load(b: BasePage, mode: str) -> dict[str, float]:
    page = b.page
    main = page.locator("main")
    main.locator(f"label[smtvalue={mode}]").first.click()
    expect(main.locator(f"input[name=rp_history_type][value={mode}]")).to_have_attribute("aria-checked", "true")
    main.get_by_role("button", name="Загрузить данные", exact=True).first.click()
    pane = page.locator(".cdk-overlay-pane:visible").filter(has_text="Выберите тип КПЭ").last
    expect(pane).to_be_visible(timeout=15_000)
    for name in COLS.values():                          # «Выберите тип КПЭ»: barcha 6 tur ✓
        box = pane.locator("label[smt-checkbox]").filter(has_text=name).first
        if box.locator("[aria-checked]").first.get_attribute("aria-checked") != "true":
            box.locator("p").first.click()
        expect(box.locator("[aria-checked]").first).to_have_attribute("aria-checked", "true")
    pane.get_by_role("button", name="Загрузить", exact=True).click()
    expect(pane).to_be_hidden(timeout=30_000)
    page.wait_for_timeout(3_000)
    errs = [t for t in page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t or "ORA-" in t]
    assert not errs, f"«Загрузить данные» ({mode}) xatosi: {errs}"
    row = main.locator(".smt-data-row").filter(has_text=D.ZONA).first
    expect(row).to_be_visible(timeout=30_000)
    vals = row.evaluate("r=>Object.fromEntries([...r.querySelectorAll('[data-smt-col-key]')].map(c=>"
                        "[c.getAttribute('data-smt-col-key'),(c.querySelector('input')?c.querySelector('input').value"
                        ":c.textContent).trim()]))")
    allure.attach(str(vals), name=mode)
    return {k: num(vals.get(k, "")) for k in COLS}


@pytest.mark.cb_bug
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="BUG-229 / DEV-5567: КПЭ «АКБ» — «Минимальное» > «Максимальное» (teskari)")
@qase.id(96)  # TC-CB-5567
@title("TC-CB-5567 (DEV-5567): КПЭ по рабочим зонам — «Среднее значение» oylar soniga bo'linadi")
def test_cb_5567_kpi_room_avg_by_months(auth, page: Page, server: dict):
    b = BasePage(page)
    main = page.locator("main")
    auth.switch_filial(server["default_filial"])

    try:
        with step(f"1 - «КПЭ по рабочим зонам (создание)»: Месяц joriy, Рабочая зона «{D.ZONA}»"):
            b.goto_retry(server["base_url"] + ADD)
            b.expect_form_open("создани")
            page.wait_for_timeout(2_000)
            b.select("Рабочая зона", D.ZONA, exact=False)
            page.wait_for_timeout(1_500)

        with step(f"2 - «{LOAD}» ✓: davr — {MONTHS} oy (Дата начала / Дата окончания)"):
            b.checkbox(LOAD, True)
            dates = main.locator("smt-date-picker input")
            expect(dates.nth(1)).not_to_have_value("", timeout=15_000)
            period = (dates.nth(0).input_value(), dates.nth(1).input_value())
            allure.attach(" – ".join(period), name="davr")
            months = "Январь Февраль Март Апрель Май Июнь Июль Август Сентябрь Октябрь Ноябрь Декабрь".split()
            (m1, y1), (m2, y2) = (p.split() for p in period)
            span = (int(y2) - int(y1)) * 12 + months.index(m2) - months.index(m1) + 1
            if span != MONTHS:
                raise RuntimeError(f"Old shart (muhit): forma standart davri {period} — {span} oy, {MONTHS} kutilgan")

        with step("3 - «Максимальное» / «Минимальное» / «Среднее значение» → «Загрузить данные»"):
            mn, avg, mx = _load(b, "min"), _load(b, "avg"), _load(b, "max")
            allure.attach("\n".join(f"{COLS[k]}: min {mn[k]} / avg {avg[k]} / max {mx[k]}" for k in COLS), name="qiymatlar")
            if not any(mx.values()):
                raise RuntimeError(f"Old shart (muhit): {D.ZONA} da {period} davrida sotuv yo'q — tekshirib bo'lmaydi")
    except AssertionError as e:
        raise RuntimeError(f"UI/tayyorlash xatosi (BUG-229 assert'i emas): {e}") from e

    with step(f"4 - Har ustun: min ≤ среднее ≤ max va max + 2·min ≤ {MONTHS}·среднее ≤ 2·max + min (oylar soniga)"):
        # Oylar soniga bo'linish min/max tartibidan qat'i nazar tekshiriladi: BUG-229 xfail'i uni yashirmasin.
        for k, name in COLS.items():
            lo, hi = sorted((mn[k], mx[k]))
            if not hi + 2 * lo - EPS <= MONTHS * avg[k] <= 2 * hi + lo + EPS:
                pytest.fail(f"{name}: «Среднее значение» oylar soniga bo'linmagan: {lo} / {avg[k]} / {hi}")
        bad = []
        for k, name in COLS.items():
            s = MONTHS * avg[k]
            if not (mn[k] - EPS <= avg[k] <= mx[k] + EPS and mx[k] + 2 * mn[k] - EPS <= s <= 2 * mx[k] + mn[k] + EPS):
                bad.append(f"{name}: min {mn[k]}, среднее {avg[k]} (×{MONTHS} = {s:.2f}), max {mx[k]}")
        assert not bad, "«Среднее значение» oylar soniga bo'linmagan: " + "; ".join(bad)

    with step("5 - «Закрыть» (saqlamasdan)"):
        b.close()
        b.confirm_yes_if_any(timeout=5_000)
