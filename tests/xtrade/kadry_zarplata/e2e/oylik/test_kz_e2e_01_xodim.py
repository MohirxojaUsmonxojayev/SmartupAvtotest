"""
E2E-B 01 — o'z xodimi: Физ. лицо (inline) + Сотрудник QA-KZ-<run>-XodimE2EO, Отдел QA_T18_Otdel, Должность QA_T18_Lavozim
(kz_employee uslubida, EmployeePage.create — Отдел/Должность ro'yxatda tekshiriladi). Har run yangi xodim →
10-qadam hisobot qiymatlari absolyut.
"""
from qase.pytest import qase

from utils.step import step, title

from ...data import SPR, names
from ...pages.employee_page import EmployeePage


@qase.id(202)  # TC-KDR-E2E-B, qadam 01
@title("E2E-B 01: o'z xodimi yaratiladi (Отдел/Должность QA_T18_*)")
def test_kz_e2e_01_xodim(kz_page, kz_server, kz_data, chain, chain_attach):
    name = names(kz_data["d"], "E2EO")["xodim"]
    emp = EmployeePage(kz_page, kz_server["base_url"])
    with step(f"1 - Сотрудник {name}: {SPR['otdel']['name']}, {SPR['lavozim']['name']}"):
        emp.create(name, SPR["otdel"]["name"], SPR["lavozim"]["name"])
    with step("2 - Ro'yxatda: Отдел, Должность, Статус", expected=f"{SPR['otdel']['name']}, {SPR['lavozim']['name']}, Активный"):
        row = emp.list_row_values(name)
        print(f"[E2E-B 01] {name}: {row}")
    chain["xodim"] = name
    assert (row.get("Отдел"), row.get("Должность"), row.get("Статус")) == \
        (SPR["otdel"]["name"], SPR["lavozim"]["name"], "Активный"), f"Xodim qatori: {row}"
