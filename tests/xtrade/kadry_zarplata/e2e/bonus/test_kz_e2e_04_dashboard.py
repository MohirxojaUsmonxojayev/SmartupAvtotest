"""
E2E-04 — Дашборд по КПЭ (joriy oy, standart statuslar, Архив kiradi): filial umumiy Факт 03-qadamdagi bazadan
kamida buyurtma summasiga (10 000) oshgan. Dashboard'da shtat kesimi yo'q (T18_javob_4) — filial Факт.
Assert (tasdiqlangan): Факт − Факт_oldin ≥ 10 000.
"""
from qase.pytest import qase

from utils.step import step, title

from ...data import ORDER
from ...pages.kpi_dashboard_page import KpiDashboardPage


@qase.id(201)  # TC-KDR-E2E-A, qadam 04
@title("E2E-04: Дашборд по КПЭ — Факт buyurtma summasiga oshgan")
def test_kz_e2e_04_dashboard(kz_page, kz_server, chain, chain_attach):
    total = ORDER["qty"] * ORDER["price"]
    before = chain["dash_fact_before"]
    with step("1 - Дашборд → Сформировать → Факт", expected=f"≥ {before:,.0f} + {total:,}"):
        after = KpiDashboardPage(kz_page, kz_server["base_url"]).fact()
        chain["dash_fact_after"] = after
        print(f"[E2E-04] Факт oldin={before:,.0f}, keyin={after:,.0f}")
    assert after - before >= total, f"Факт oshishi {after - before:,.0f} < {total:,} (oldin {before:,.0f}, keyin {after:,.0f})"
