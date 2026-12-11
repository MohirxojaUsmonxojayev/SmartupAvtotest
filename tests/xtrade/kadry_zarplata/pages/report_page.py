"""
Отчёт по начислениям и выплатам персоналу — a2 hisobot (TC-KDR-REP-*).
Route: /a2/anor/rep/mpr/employee_accruals_and_payments. Grid YO'Q — parametrlar formasi:
Тип даты (Месяц / Период), Месяц * (default — joriy oy), Отделы / Должности / Сотрудники (multi-select),
«Всегда отображать знаки после запятой» (checkbox); tugmalar «Сформировать», «Скачать Excel».

Jonli tasdiqlangan (10.11.2026): «Сформировать» → POST …employee_accruals_and_payments:run, natija shu sahifada
<table> (2 qatorli sarlavha: guruh / ustun, masalan «НАЧИСЛЕНО / ИТОГО НАЧИСЛЕНИЯ»), oxirgi qator «ИТОГО».
Ustunlar to'plami dinamik (vid'larga qarab), shuning uchun qiymat ustun NOMI bo'yicha o'qiladi.
"""
from playwright.sync_api import expect

from .kz_base_page import KzListPage

DECIMALS_LABEL = "Всегда отображать знаки после запятой"

_TABLE_JS = """() => {
  const t = [...document.querySelectorAll('main table')].find(x => /ИТОГО/i.test(x.innerText));
  if (!t) return null;
  const grid = []; const rows = [...t.rows];
  rows.forEach((tr, r) => { grid[r] = grid[r] || []; let c = 0;
    [...tr.cells].forEach(td => { while (grid[r][c] !== undefined) c++;
      const rs = td.rowSpan || 1, cs = td.colSpan || 1, txt = td.innerText.replace(/\\s+/g, ' ').trim();
      for (let i = 0; i < rs; i++) for (let j = 0; j < cs; j++) { grid[r+i] = grid[r+i] || []; grid[r+i][c+j] = txt; }
      c += cs; }); });
  const hn = t.tHead ? t.tHead.rows.length : 2;
  const cols = grid[0].map((_, c) => { const parts = [];
    for (let r = 0; r < hn; r++) { const x = grid[r] && grid[r][c]; if (x && !parts.includes(x)) parts.push(x); }
    return parts.join(' / '); });
  return {cols, body: grid.slice(hn).map(row => row.map(x => x || ''))};
}"""


class ReportPage(KzListPage):
    PATH = "/a2/anor/rep/mpr/employee_accruals_and_payments"
    TITLE = "Отчёт по начислениям и выплатам персоналу"
    HAS_GRID = False

    def missing_labels(self, labels: list[str]) -> list[str]:
        """Sahifa matnida yo'q parametr yorliqlari ro'yxati."""
        text = self.body_text()
        return [lab for lab in labels if lab not in text]

    def set_month(self, month: int, year: int | None = None) -> None:
        """«Месяц *» picker: «янв.»…«дек.», yil — strelka bilan (CODE-016; default — joriy yil)."""
        from .book_page import pick_month
        pick_month(self.page, self.page.locator("smt-control").filter(has_text="Месяц *").locator("input").first,
                   month, year)

    def filter_employees(self, *names: str) -> None:
        self.b.multiselect("Сотрудники", *names)

    def filter_departments(self, *names: str) -> None:
        self.b.multiselect("Отделы", *names)

    def set_decimals(self, on: bool) -> None:
        self.b.checkbox(DECIMALS_LABEL, on)

    def generate(self) -> dict:
        """«Сформировать» → jadval. Qaytaradi {cols: [...], body: [[...], ...]} (oxirgi qator — ИТОГО)."""
        with self.page.expect_response(lambda r: "employee_accruals_and_payments:run" in r.url,
                                       timeout=90_000) as resp:
            self.b.click_button("Сформировать")
        if resp.value.status != 200:
            raise RuntimeError(f"Hisobot :run → {resp.value.status}")
        expect(self.page.locator("main table").filter(has_text="ИТОГО").first).to_be_visible(timeout=60_000)
        self.settle(quiet_ms=200)      # CODE-043: 1 s o'rniga
        table = self.page.evaluate(_TABLE_JS)
        if not table:
            raise RuntimeError("Hisobot jadvali topilmadi")
        return table

    @staticmethod
    def row_for(table: dict, employee: str) -> dict | None:
        """Xodim qatori {ustun_nomi: matn} (yo'q bo'lsa None)."""
        for row in table["body"]:
            if employee in row:
                return dict(zip(table["cols"], row))
        return None
