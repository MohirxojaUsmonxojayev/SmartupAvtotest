"""
Smoke — Umumiy (TC-KDR-GEN-001, GEN-002; CODE-073). Ikkalasi bug-test (TC last_run 28.09.2026 Fail):
GEN-001 — KDR-004 (i18n 404; forma endi employee.json yuklaydi), GEN-002 — KDR-003 («Вид орперации», «Счет дебит»).
Navigatsiya — boshqa smoke'lar kabi a2 route bo'yicha (TC'dagi «qora menyu → …» bilan bir xil sahifa).
GEN-002: «Счет дебет» ko'rishda faqat qiymat bo'lsa chiqadi (_oper.CONDITIONAL) — yo'qligi Allure'ga yoziladi.
"""
from utils.step import step, title

from ..known_bug import known_bug
from ..pages.employee_page import EmployeePage
from ..pages.oper_type_page import OperTypePage
from . import _oper
from ._common import i18n_status, tc

GEN2_LABELS = ["Вид операции", "Счет дебет"]


@known_bug("QAERR-T18-021")
@title("TC-KDR-GEN-001: Tarjima fayllari yuklanadi — mhr/employee.json 200")
def test_kz_smoke_gen_001(kz_page, kz_server, kz_i18n):
    tc("TC-KDR-GEN-001")
    emp = EmployeePage(kz_page, kz_server["base_url"])
    with step("1-2 - «Кадры и зарплата» → «Сотрудники»", expected="«Сотрудники» sahifasi ochiladi"):
        emp.open()
    with step("3 - «Создать»", expected="Forma ochiladi"):
        emp.b.click_button("Создать")
        emp.b.expect_form_open("создани")
        emp.settle()
    with step("4 - GET …/i18n/modules/anor/ru/anor/mhr/employee.json", expected="Status 200"):
        st = i18n_status(kz_i18n, "/mhr/employee.json")
    assert st == [200], f"employee.json status: {st} (yuklangan i18n: {kz_i18n})"


@known_bug("QAERR-T18-020")
@title("TC-KDR-GEN-002: Yorliq va sarlavhalar imlo xatosiz — «Вид операции», «Счет дебет»")
def test_kz_smoke_gen_002(kz_page, kz_server):
    tc("TC-KDR-GEN-002")
    r = _oper.view_labels(OperTypePage(kz_page, kz_server["base_url"], "deduction"), GEN2_LABELS)
    print(f"[GEN-002] {r}")
    assert not r["typos"], f"Imlo xatosi (KDR-003): {r['typos']}"
    assert not r["always_missing"], f"Ko'rishda yo'q yorliqlar: {r['always_missing']}"
