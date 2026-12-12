"""client_bugs — «Акт-сверки» (a2, `/a2/anor/rep/mkr/reconciliation_acts`) yordamchisi (CODE-082, TC-CB-6926/6927).

Jonli (s0, 26.11.2026): sana maydonlari — [Дата сверки, Дата начала периода, Дата окончания периода]; «Сформировать»
HTML hisobotni iframe'da ochadi (`/b/anor/rep/mkr/reconciliation_acts:run?rt=htmla…`). Jadval: Дата | Название
документа | <filial> ДТ | КТ | <kontragent> ДТ | КТ | Валюта | Проект; «Остаток на начало», hujjat qatorlari,
«ВСЕГО», «Остаток на конец» (nol qoldiq — bo'sh kataklar).
"""
from dataclasses import dataclass

from playwright.sync_api import Page, expect

from tests.xtrade.client_bugs.pages.cb_order import num
from utils.base_page import BasePage

PATH = "/a2/anor/rep/mkr/reconciliation_acts"


@dataclass
class Act:
    start: tuple[float, float]           # Остаток на начало (ДТ, КТ) — filial tomoni
    docs: list[dict]                     # {date, name, dt, kt, currency, project}
    total: tuple[float, float]           # ВСЕГО (ДТ, КТ)
    end: tuple[float, float]             # Остаток на конец (ДТ, КТ)
    raw: list[list[str]]

    def net(self, pair: tuple[float, float]) -> float:
        return round(pair[0] - pair[1], 2)


def open_form(b: BasePage, base_url: str) -> None:
    b.goto_retry(base_url + PATH)
    b.page.get_by_role("button", name="Сформировать").first.wait_for(timeout=30_000)
    b.page.wait_for_timeout(2_000)


def set_dates(page: Page, begin: str, end: str) -> None:
    """«Сформировать» dan keyin forma «Просмотреть» rejimida — avval «Параметры» ga qaytiladi."""
    params = page.get_by_role("button", name="Параметры", exact=True).first
    if params.count() and not page.get_by_placeholder("Выберите дату").count():
        params.click()
        page.wait_for_timeout(1_500)
    ds = page.get_by_placeholder("Выберите дату")
    try:
        expect(ds).to_have_count(3, timeout=30_000)
    except AssertionError:
        page.screenshot(path="test-results/cb_recon_dates.png", full_page=True)
        print("[recon] url", page.url, "inputs", page.locator("input").evaluate_all("es=>es.map(e=>e.placeholder)"))
        raise
    for i, v in ((1, begin), (2, end)):
        d = ds.nth(i)
        d.click(); d.press("ControlOrMeta+A"); d.press("Backspace"); d.press_sequentially(v, delay=50); d.press("Tab")
        page.wait_for_timeout(500)
        expect(d).to_have_value(v)


def _pair(r: list[str]) -> tuple[float, float]:
    """Yig'ma qator (label colspan=2): [label, ДТ, КТ, ДТ, КТ, Валюта, …] — filial tomoni."""
    return num(r[1]) if len(r) > 1 else 0.0, num(r[2]) if len(r) > 2 else 0.0


def generate(page: Page, timeout_s: int = 90) -> Act:
    old = {f.url for f in page.frames if ":run?" in f.url}
    page.get_by_role("button", name="Сформировать").first.click()
    frame = None
    for _ in range(timeout_s):
        frame = next((f for f in page.frames if ":run?" in f.url and f.url not in old), None)
        if frame and frame.locator("td", has_text="Остаток на конец").count():
            break
        page.wait_for_timeout(1_000)
    else:
        errs = page.locator("[role=dialog]:visible").all_inner_texts()
        raise RuntimeError(f"Акт-сверки {timeout_s} s da shakllanmadi (dialog: {errs[:2]})")
    rows = frame.locator("tr").evaluate_all("rs=>rs.map(r=>[...r.cells].map(c=>c.innerText.trim()))")
    first = {r[0]: r for r in rows if r}
    head = next(i for i, r in enumerate(rows) if r and r[0] == "Остаток на начало")
    tail = next(i for i, r in enumerate(rows) if r and r[0] == "ВСЕГО")
    docs = [{"date": r[0], "name": r[1], "dt": num(r[2]), "kt": num(r[3]),
             "currency": r[6] if len(r) > 6 else "", "project": r[7] if len(r) > 7 else ""}
            for r in rows[head + 1:tail] if len(r) >= 4 and r[1]]
    return Act(_pair(first["Остаток на начало"]), docs, _pair(first["ВСЕГО"]), _pair(first["Остаток на конец"]), rows)
