"""
Дашборд по КПЭ — a2 (Торговый маркетинг). Route: /a2/anor/mkpi/kpi_dashboard, title «Дашборд по КПЭ».

Jonli tasdiqlangan (11.11.2026, faqat o'qish): parametrlar Вид плана (Сумма), Месяц* (default joriy), Год*,
Сортировать по*, Статусы заказов (Архив, Новый, В обработке, В ожидании, Отгружен, Доставлен) → «Сформировать».
Natija: «<Филиал>» bloki, qator «План: X | Факт: Y | Прогноз: … | Осталось: …»; ostida ХП/ХК jadvallari.
Shtat kesimi yo'q (T18_javob_4 kpi_zanjir 5) — shuning uchun filial umumiy Факт o'qiladi.
"""
import re

from playwright.sync_api import expect

from .kz_base_page import KzListPage, num

_FACT = re.compile(r"План:\s*([\d\s .,]+)\|\s*Факт:\s*([\d\s .,]+)\|")


class KpiDashboardPage(KzListPage):
    PATH = "/a2/anor/mkpi/kpi_dashboard"
    TITLE = "Дашборд по КПЭ"
    HAS_GRID = False

    def open(self) -> None:
        self.goto(self.PATH, "main button:has-text('Сформировать')")
        expect(self.page).to_have_title(re.compile(self.TITLE), timeout=30_000)

    def fact(self) -> float:
        """Joriy oy, standart parametrlar → «Сформировать» → filial umumiy «Факт»."""
        self.open()
        self.b.click_button("Сформировать")
        self.settle()      # CODE-043: 1 s o'rniga — hisobot so'rovi
        loc = self.page.locator("main").get_by_text(re.compile(r"План:.*Факт:")).first
        expect(loc).to_be_visible(timeout=60_000)
        self.settle(quiet_ms=200)      # CODE-043: 1,5 s o'rniga
        m = _FACT.search(loc.inner_text())
        if not m:
            raise RuntimeError(f"Дашборд: «План/Факт» qatori o'qilmadi: {loc.inner_text()!r}")
        return num(m.group(2))
