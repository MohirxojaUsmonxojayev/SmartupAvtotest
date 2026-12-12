"""client_bugs — «Конструктор отчётов по продажам» (a2, `/a2/trade/rep/mbi/tdeal/order`) yordamchisi (CODE-082).

TC-CB-4958 (CODE-079) dagi `_open` / `_to_zone` / `_preview` umumlashtirilgani: davr parametr, hisobot iframe
(`…:run?`) jadvali sarlavha qatori bo'yicha dict'larga o'qiladi. 4958 testi o'z nusxasida qoldi (xfail BUG-224).
"""
from playwright.sync_api import Page, expect

from tests.xtrade.client_bugs.pages.cb_order import num
from utils.base_page import BasePage

PATH = "/a2/trade/rep/mbi/tdeal/order"
SUM = "Сумма со скидкой/наценкой"


def open_constructor(b: BasePage, base_url: str, period: tuple[str, str], path: str = PATH) -> None:
    """`path` — boshqa konstruktor (masalan vizitlar: `/a2/trade/rep/mbi/tvt/visit`, filtr «Дата визита»)."""
    b.goto_retry(base_url + path)
    b.page.get_by_role("button", name="Клиент", exact=True).first.wait_for(timeout=30_000)
    b.page.wait_for_timeout(2_000)
    set_period(b.page, period)


def set_period(page: Page, period: tuple[str, str]) -> None:
    """«Фильтры» zonasidagi standart «Дата доставки» (2 ta sana)."""
    ins = page.locator("app-mbi-report-constructor-zone[zone=F] smt-date-picker input")
    expect(ins).to_have_count(2, timeout=10_000)
    for el, v in zip(ins.all(), period):
        el.click(); el.press("ControlOrMeta+A"); el.press("Backspace"); el.press_sequentially(v, delay=60); el.press("Tab")
        page.wait_for_timeout(800)
        expect(el).to_have_value(v)


def to_zone(page: Page, field: str, zone: str) -> None:
    """Katalog maydoni tugmasi (aria-label = nom) → menyu «Строка / Столбец / Значение / Фильтр»."""
    page.get_by_role("button", name=field, exact=True).first.click()
    page.wait_for_timeout(800)
    page.locator(".cdk-overlay-pane").last.get_by_text(zone, exact=True).first.click()
    page.wait_for_timeout(1_000)
    if page.locator(".cdk-overlay-pane").filter(has=page.locator("label[smt-checkbox]")).count():
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)


def preview_rows(page: Page, head_has: str = SUM, timeout_s: int = 90) -> tuple[list[str], list[list[str]]]:
    """«Просмотр» → iframe hisobot: (sarlavha, qatorlar) — sarlavhadan keyingi, ustunlar soni teng qatorlar."""
    page.keyboard.press("Escape")
    old = {f.url for f in page.frames if ":run?" in f.url}
    page.locator("main button", has_text="Просмотр").first.click()
    frame = None
    for _ in range(timeout_s):
        frame = next((f for f in reversed(page.frames) if ":run?" in f.url and f.url not in old), None) or \
            next((f for f in page.frames if ":run?" in f.url), None)
        if frame and frame.locator("td", has_text="ИТОГО").count():
            break
        page.wait_for_timeout(1_000)
    else:
        raise RuntimeError(f"Konstruktor hisoboti (iframe) {timeout_s} s da yuklanmadi")
    page.wait_for_timeout(1_000)
    rows = frame.locator("tr").evaluate_all("rs=>rs.map(r=>[...r.cells].map(c=>c.innerText.trim()))")
    head_i = next((i for i, r in enumerate(rows) if head_has in r), None)
    if head_i is None:
        raise RuntimeError(f"hisobot sarlavhasida «{head_has}» yo'q: {rows[:5]}")
    head = rows[head_i]
    body = [r for r in rows[head_i + 1:] if len(r) == len(head)]
    return head, body


def totals(head: list[str], body: list[list[str]], value: str = SUM) -> tuple[dict[str, float], float]:
    """{qator nomi (1-ustun): qiymat}, ИТОГО qiymati."""
    i = head.index(value)
    data = {r[0]: num(r[i]) for r in body if r[0] != "ИТОГО"}
    itogo = [num(r[i]) for r in body if r[0] == "ИТОГО"]
    if not itogo:
        raise RuntimeError(f"hisobotda ИТОГО qatori yo'q: {body[-3:]}")
    return data, itogo[0]


def field_period(page: Page, field: str, period_type: str) -> None:
    """«Строки» dagi maydon sozlamasi (⇄ «Настройки поля <field>») → «Тип периода» = День/Неделя/Месяц → «Применить»."""
    page.get_by_role("button", name=f"Настройки поля {field}").first.click()
    pane = page.locator(".cdk-overlay-pane").filter(has_text="Тип периода").last
    expect(pane).to_be_visible(timeout=10_000)
    pane.get_by_text(period_type, exact=True).first.click()
    page.wait_for_timeout(500)
    pane.get_by_role("button", name="Применить настройки").click()
    page.wait_for_timeout(1_000)


def filter_pick(page: Page, names: list[str]) -> None:
    """«Фильтры» zonasidagi oxirgi qo'shilgan maydon (qidiruv «Поиск») — `names` ni birma-bir tanlaydi
    (variant matni «<nom> (<kod>)» — nom bilan boshlanadi)."""
    inp = page.locator("app-mbi-report-constructor-zone[zone=F] input[placeholder='Поиск']").last
    for n in names:
        inp.click(); inp.fill(n)
        opt = page.locator(".cdk-overlay-pane").last.get_by_text(n, exact=False).first
        expect(opt).to_be_visible(timeout=20_000)
        page.wait_for_timeout(800)
        opt.click()
        page.wait_for_timeout(800)
    page.keyboard.press("Escape")
    page.wait_for_timeout(500)
