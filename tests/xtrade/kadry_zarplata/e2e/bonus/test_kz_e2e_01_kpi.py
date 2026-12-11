"""
E2E-01 — КПЭ по штатам: Сумма заказов, joriy oy, Роли = Торговый представитель, faqat QA-KZ-AT-Shtat,
Цель 10 000 SEKIN terish (press_sequentially delay=60 — BUG-196 shartini chetlab, COWORK-004).
Assert (tasdiqlangan): saqlangan Цель = 10 000.
"""
import datetime

from qase.pytest import qase

from utils.step import step, title

from ...data import AT, E2E, KPI, names
from ...pages.kpi_plan_page import KpiPlanPage, month_label


@qase.id(201)  # TC-KDR-E2E-A, qadam 01
@title("E2E-01: КПЭ по штатам — Цель 10 000 (sekin terish), faqat QA-KZ-AT-Shtat")
def test_kz_e2e_01_kpi(kz_page, kz_server, kz_data, chain, chain_attach):
    base = kz_server["base_url"]
    today = datetime.date.today()
    month = month_label(today.year, today.month)
    name = names(kz_data["d"], "E2E")["kpi"]
    chain.update(month=month, kpi_name=name)

    kpi = KpiPlanPage(kz_page, base)
    with step(f"1 - КПЭ {name}: {KPI['type']}, {month}, {KPI['role']}, faqat {AT['shtat']}, Цель {E2E['kpi_cel']} → Сохранить"):
        plan_id, used = kpi.create(name, KPI["type"], [month], KPI["role"], AT["shtat"], E2E["kpi_cel"], "sekin")
        chain["kpi_plan_id"] = plan_id

    with step("2 - Ko'rish → «Штаты»: Цель", expected=f"{E2E['kpi_cel']}"):
        goal = kpi.view_goal(plan_id, AT["shtat"])
        print(f"[E2E-01] plan_id={plan_id}, oy={used}, Цель={goal:,.0f}")

    assert goal == E2E["kpi_cel"], f"Цель={goal:,.0f}, kutilgan {E2E['kpi_cel']:,} (plan_id={plan_id})"
