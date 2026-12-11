"""
Smoke — Сотрудники (TC-KDR-EMP-002…007; COWORK-005 tasdig'i 11.11.2026: 002/003/005/007 mos, 004 KDR-004, 006 BUG-200).
"""
from qase.pytest import qase

from utils.step import step, title

from ..data import PROFILE_KZ, SPR, names
from ..known_bug import known_bug
from ..pages.employee_page import EmployeePage
from ._common import i18n_status, missing, tc

FORM = ["Физическое лицо *", "ПИНФЛ", "ИНПС", "Табельный номер", "Отдел", "Должность", "Разряд", "Руководитель"]
VIEW = ["Табельный номер", "Сотрудник", "Отдел", "Должность", "Разряд", "Создал", "Дата создания", "Изменил",
        "Дата последнего изменения"]


def _create_form(emp: EmployeePage) -> None:
    emp.open()
    emp.b.click_button("Создать")
    emp.b.expect_form_open("создани")
    emp.settle()      # CODE-043: 1,5 s o'rniga


@qase.id(48)  # TC-KDR-EMP-002
@title("TC-KDR-EMP-002: Qator bosilganda amal tugmalari chiqadi")
def test_kz_smoke_emp_002(kz_page, kz_server):
    tc("TC-KDR-EMP-002")
    emp = EmployeePage(kz_page, kz_server["base_url"])
    with step("1 - Сотрудники → birinchi qator", expected="Просмотреть, Изменить, Неактивный, Удалить"):
        emp.open()
        acts = emp.row_actions(kz_page.locator("smt-data-table .smt-data-row").first)
    assert acts == ["Просмотреть", "Изменить", "Неактивный", "Удалить"], f"Amallar: {acts}"


@qase.id(49)  # TC-KDR-EMP-003
@title("TC-KDR-EMP-003: Ko'rish sahifasi: maydonlar va tablar")
def test_kz_smoke_emp_003(kz_page, kz_server):
    tc("TC-KDR-EMP-003")
    emp = EmployeePage(kz_page, kz_server["base_url"])
    with step("1 - birinchi qator → «Просмотреть»", expected="«Сотрудник (просмотр)»"):
        emp.open()
        emp.row_actions(kz_page.locator("smt-data-table .smt-data-row").first)
        emp.b.click_button("Просмотреть")
        emp.b.expect_form_open("просмотр")
        kz_page.wait_for_timeout(1_500)
    with step("2 - Maydonlar", expected=", ".join(VIEW)):
        miss = missing(VIEW, emp.form_labels())
    with step("3 - Har tab xatosiz yuklanadi"):
        tabs = emp.tabs_without_error()
    assert not miss, f"Ko'rishda yo'q maydonlar: {miss}"
    assert tabs and not any(tabs.values()), f"Tablar: {tabs}"


@known_bug("QAERR-T18-021")
@qase.id(50)  # TC-KDR-EMP-004
@title("TC-KDR-EMP-004: Yaratish formasi: maydonlar, majburiy belgilar, i18n 200")
def test_kz_smoke_emp_004(kz_page, kz_server, kz_i18n):
    tc("TC-KDR-EMP-004")
    emp = EmployeePage(kz_page, kz_server["base_url"])
    with step("1 - «Создать»", expected="«Сотрудник (создание)»"):
        _create_form(emp)
    with step("2 - Maydonlar", expected=", ".join(FORM)):
        miss = missing(FORM, emp.form_labels())
    with step("3 - GET …/i18n/…/mhr/employee.json", expected="200"):
        st = i18n_status(kz_i18n, "/mhr/employee.json")
    assert not miss, f"Formada yo'q maydonlar: {miss}"
    assert st == [200], f"employee.json status: {st} (yuklangan i18n: {kz_i18n})"


@qase.id(51)  # TC-KDR-EMP-005
@title("TC-KDR-EMP-005: Validatsiya: «Физическое лицо» siz saqlash")
def test_kz_smoke_emp_005(kz_page, kz_server):
    tc("TC-KDR-EMP-005")
    emp = EmployeePage(kz_page, kz_server["base_url"])
    _create_form(emp)
    url = kz_page.url
    with step("1 - «Сохранить»", expected="«Физическое лицо *» ostida «Обязательное»; forma yopilmaydi"):
        emp.b.click_button("Сохранить")
        kz_page.wait_for_timeout(1_500)
        ctl = emp.b.control("Физическое лицо").inner_text()
    assert "Обязательное" in ctl, f"«Физическое лицо *» matni: {ctl!r}"
    assert kz_page.url == url, f"Forma yopildi: {kz_page.url}"


@known_bug("QAERR-T18-015")
@qase.id(52)  # TC-KDR-EMP-006
@title("TC-KDR-EMP-006: Salbiy: ПИНФЛ/ИНПС maydoniga harf kiritish")
def test_kz_smoke_emp_006(kz_page, kz_server):
    tc("TC-KDR-EMP-006")
    emp = EmployeePage(kz_page, kz_server["base_url"])
    _create_form(emp)
    with step("1 - ПИНФЛ = abc123, ИНПС = xyz", expected="faqat raqam qabul qilinadi yoki format xatosi"):
        emp.b.input(label="ПИНФЛ", value="abc123")
        emp.b.input(label="ИНПС", value="xyz")
        kz_page.keyboard.press("Tab")
        kz_page.wait_for_timeout(800)
        pinfl = emp.b.control("ПИНФЛ").locator("input").first.input_value()
        inps = emp.b.control("ИНПС").locator("input").first.input_value()
        red = emp.red_fields()
        print(f"[EMP-006] ПИНФЛ={pinfl!r}, ИНПС={inps!r}, qizil={red}")
    pinfl_ok = pinfl.isdigit() or pinfl == "" or "ПИНФЛ" in red
    inps_ok = inps.isdigit() or inps == "" or "ИНПС" in red
    assert pinfl_ok and inps_ok, f"Harflar qabul qilindi, format xatosi yo'q: ПИНФЛ={pinfl!r}, ИНПС={inps!r}, qizil={red}"


@qase.id(53)  # TC-KDR-EMP-007
@title("TC-KDR-EMP-007: Ijobiy: jismoniy shaxsdan xodim → tahrir (Должность) → o'chirish")
def test_kz_smoke_emp_007(kz_page, kz_server, kz_data):
    tc("TC-KDR-EMP-007")
    emp = EmployeePage(kz_page, kz_server["base_url"])
    n = names(kz_data["d"], "EMP7")
    person, tabel = n["xodim"], n["xodim"].replace("Xodim", "EMP")
    # CODE-056: TC dagi «ERP» / «Xodim» — Toshkent spravochnigi (S1 filialida yo'q) → profilning o'z QA Отдел/Должность'i
    otdel, lavozim = PROFILE_KZ["otdel"]["name"], PROFILE_KZ["lavozim"]["name"]
    with step(f"1 - «Создать»: Физ. лицо {person} (QA, inline), Табельный {tabel}, Отдел {otdel} → Сохранить"):
        emp.create(person, otdel, None, tabel=tabel)
        row = emp.list_row_values(person)
    with step(f"2 - «Изменить» → Должность {lavozim} → Сохранить"):
        emp.set_position(person, lavozim)
        row2 = emp.list_row_values(person)
    with step("3 - «Удалить» → «Да»", expected="Удалить …? → qator yo'qoladi"):
        text = emp.delete(person)
        print(f"[EMP-007] {row} → {row2}; dialog={text!r}")
    assert row["Табельный номер"] == tabel and row["Отдел"] == otdel, f"Yaratilgan qator: {row}"
    assert row2["Должность"] == lavozim, f"Tahrirdan keyin: {row2}"
    assert "Удалить" in text, f"O'chirish so'rovi: {text!r}"
