"""E2E qadamlari uchun umumiy o'qish yordamchilari."""
from ..pages.kz_base_page import num
from ..pages.report_page import ReportPage

COLS = {
    "nachisl": "НАЧИСЛЕНО / ИТОГО НАЧИСЛЕНИЯ",
    "uderzh":  "УДЕРЖАНО / ИТОГО УДЕРЖАНИЯ",
    "vyplat":  "ВЫПЛАЧЕНО / ИТОГО ВЫПЛАТЫ",
}


def report_totals(report: ReportPage, employee: str) -> dict:
    """Отчёт по начислениям и выплатам (joriy oy) — xodim qatori jamlari; qator yo'q → nollar.
    Ustun topilmasa — RuntimeError (ustun nomlari ro'yxati bilan).
    Qiymatlar 2 xonagacha yaxlitlanadi: nol kataklar «0.000001» bo'lib chiqadi (KDR-002, bugs/008 da tekshiriladi) —
    E2E farq hisobini buzmasligi uchun."""
    report.open()
    report.filter_employees(employee)
    table = report.generate()
    missing = [c for c in COLS.values() if c not in table["cols"]]
    if missing:
        raise RuntimeError(f"Hisobotda ustun yo'q: {missing}; bor: {table['cols']}")
    row = ReportPage.row_for(table, employee)
    if row is None:
        return {k: 0.0 for k in COLS}
    return {k: round(num(row[c]), 2) for k, c in COLS.items()}
