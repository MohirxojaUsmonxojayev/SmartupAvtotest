"""
Smoke — Отчёт по начислениям и выплатам персоналу (TC-KDR-REP-002, 003; COWORK-005: 003 mos, 002 KDR-002 = QAERR-008).
REP-004 (CODE-014): o'z xodimi 2 ketma-ket oy hisobi + bo'lim QA_T18_Otdel; qiymatlar 2 xonagacha (KDR-002).
REP-002 assert: sarlavhalar mazmunli (ПИНФЛ — KDR-003 «ПНФЛ») va nol kataklarda «0.000001» yo'q (KDR-002).
"""
import datetime

import allure
from qase.pytest import qase

from utils.step import step, title

from ..data import NDFL_RATE, REP4, REP5, SPR, names
from ..known_bug import known_bug
from ..pages.book_page import BookPage
from ..pages.kz_base_page import num
from ..pages.payment_page import PaymentPage
from ..pages.report_page import ReportPage
from ._common import RU_MONTHS, month_pair, tc

HEADERS = ["СОТРУДНИК", "ТАБЕЛЬНЫЙ №", "ПИНФЛ", "САЛЬДО НА НАЧАЛО", "НАЧИСЛЕНО", "УДЕРЖАНО", "ВЫПЛАЧЕНО", "САЛЬДО НА КОНЕЦ"]


@known_bug("QAERR-T18-008")
@qase.id(77)  # TC-KDR-REP-002
@title("TC-KDR-REP-002: Ijobiy: joriy oy bo'yicha hisobot")
def test_kz_smoke_rep_002(kz_page, kz_server):
    tc("TC-KDR-REP-002")
    rep = ReportPage(kz_page, kz_server["base_url"])
    t = datetime.date.today()
    want_month = f"{RU_MONTHS[t.month - 1]}, {t.year}"
    with step("1 - Hisobot ochiladi", expected=f"Тип даты = Месяц, Месяц = {want_month}"):
        rep.open()
        month = rep.b.control("Месяц *").locator("input").first.input_value() if False else \
            kz_page.locator("smt-control").filter(has_text="Месяц *").locator("input").first.input_value()
        mode_checked = kz_page.locator("main label").filter(has_text="Месяц").locator("input[type=radio]").first.is_checked()
    with step("2 - «Сформировать»", expected=", ".join(HEADERS)):
        table = rep.generate()
        cols = " | ".join(table["cols"]).upper()
        zeros = sum(1 for r in table["body"] for c in r if c == "0.000001")
        print(f"[REP-002] Месяц={month!r}, radio={mode_checked}, ustunlar={table['cols'][:14]}, 0.000001={zeros}")
    assert month == want_month and mode_checked, f"Месяц={month!r}, Тип даты=Месяц: {mode_checked}"
    assert not [h for h in HEADERS if h not in cols], f"Yo'q sarlavhalar: {[h for h in HEADERS if h not in cols]}"
    assert zeros == 0, f"«0.000001» {zeros} ta katakda"


@qase.id(78)  # TC-KDR-REP-003
@title("TC-KDR-REP-003: Validatsiya: «Месяц» bo'sh bo'lsa hisobot shakllanmaydi")
def test_kz_smoke_rep_003(kz_page, kz_server):
    tc("TC-KDR-REP-003")
    rep = ReportPage(kz_page, kz_server["base_url"])
    runs = []
    with step("1 - Месяц tozalanadi", expected="maydon bo'sh"):
        rep.open()
        box = kz_page.locator("smt-control").filter(has_text="Месяц *").locator("input").first
        box.click()
        kz_page.keyboard.press("Escape")
        box.press("ControlOrMeta+A")
        box.press("Backspace")
        kz_page.locator("main").first.get_by_text("Тип даты").first.click()
        kz_page.wait_for_timeout(500)
        value = box.input_value()
    with step("2 - «Сформировать»", expected="Месяц qizil; hisobot shakllanmaydi"):
        kz_page.on("request", lambda r: runs.append(r.url) if "employee_accruals_and_payments:run" in r.url else None)
        rep.b.click_button("Сформировать")
        kz_page.wait_for_timeout(3_000)
        red = rep.red_fields()
    assert value == "", f"Месяц tozalanmadi: {value!r}"
    assert "Месяц *" in red, f"Qizil: {red}"
    assert not runs, f"Hisobot so'rovi ketdi: {runs}"


# ======================================================================================================================
# CODE-014: TC-KDR-REP-004 (kashfiyot 13.11, COWORK-009)
# ======================================================================================================================
FIRST_SUM_COL = "САЛЬДО НА НАЧАЛО"   # shu ustundan o'ngdagilar — summa ustunlari (ИТОГО tekshiruvi)


def _report(rep: ReportPage, ym: tuple[int, int], otdel: str) -> dict:
    rep.open()
    rep.set_month(ym[1], ym[0])
    rep.filter_departments(otdel)
    return rep.generate()


def _by_employee(table: dict) -> dict:
    """{xodim: {ustun: son (2 xonagacha — 0.000001 KDR-002 nol)}} — ИТОГО qatorisiz."""
    i0 = table["cols"].index(FIRST_SUM_COL)
    out = {}
    for row in table["body"]:
        r = dict(zip(table["cols"], row))
        if "ИТОГО" in " ".join(row[:i0]).upper():
            continue
        out[r["СОТРУДНИК"]] = {c: round(num(r[c]), 2) for c in table["cols"][i0:]}
    return out


def _itogo_diff(table: dict) -> dict:
    """ИТОГО qatori − ustun bo'yicha qatorlar yig'indisi (|farq| ≥ 0.01 bo'lgan ustunlar)."""
    i0 = table["cols"].index(FIRST_SUM_COL)
    itogo = [r for r in table["body"] if "ИТОГО" in " ".join(r[:i0]).upper()]
    if len(itogo) != 1:
        raise RuntimeError(f"ИТОГО qatori {len(itogo)} ta")
    rows = _by_employee(table)
    diff = {}
    for j, col in enumerate(table["cols"][i0:], start=i0):
        total = round(num(itogo[0][j]), 2)
        s = round(sum(v[col] for v in rows.values()), 2)
        if abs(total - s) >= 0.01:
            diff[col] = (total, s)
    return diff


@qase.id(79)  # TC-KDR-REP-004
@title("TC-KDR-REP-004: Oylar o'tishi: Сальдо на конец (N) = Сальдо на начало (N+1), ИТОГО = qatorlar yig'indisi")
def test_kz_smoke_rep_004(kz_page, kz_server, kz_data, kz_employee):
    tc("TC-KDR-REP-004")
    base = kz_server["base_url"]
    rep, book = ReportPage(kz_page, base), BookPage(kz_page, base)
    n0, n1 = month_pair(datetime.date.today())   # yanvarda: o'tgan yil dekabri + yanvar (CODE-016)
    l0, l1 = (f"{RU_MONTHS[m - 1]} {y}" for y, m in (n0, n1))
    otdel = SPR["otdel"]["name"]
    n = names(kz_data["d"], "REP4")
    with step(f"Tayyorlash: {kz_employee} — {l0} va {l1} hisoblari {REP4['oklad']:,} (o'tkazilgan)"):
        book.create_posted(SPR["oklad"]["id"], n0[1], n["hisob"] + "a", kz_employee, REP4["oklad"], year=n0[0])
        book.create_posted(SPR["oklad"]["id"], n1[1], n["hisob"] + "b", kz_employee, REP4["oklad"], year=n1[0])
    with step(f"2-3 - Месяц {l0}, Отделы {otdel} → «Сформировать»; Сальдо на конец"):
        t0 = _by_employee(_report(rep, n0, otdel))
    with step(f"4 - Месяц {l1} (filtr o'zgarmaydi) → «Сформировать»"):
        tbl1 = _report(rep, n1, otdel)
        t1 = _by_employee(tbl1)
    with step("5 - har xodim: Сальдо на начало (N+1) = Сальдо на конец (N)", expected="teng (0.000001 = 0)"):
        if kz_employee not in t0 or kz_employee not in t1:
            raise RuntimeError(f"Tayyorlash: {kz_employee} hisobotda yo'q (N: {kz_employee in t0}, N+1: {kz_employee in t1})")
        mism = {e: (t0.get(e, {}).get("САЛЬДО НА КОНЕЦ", 0.0), t1.get(e, {}).get("САЛЬДО НА НАЧАЛО", 0.0))
                for e in set(t0) | set(t1)}
        mism = {e: v for e, v in mism.items() if abs(v[0] - v[1]) >= 0.01}
    with step(f"6 - {l1} ИТОГО = qatorlar yig'indisi"):
        diff = _itogo_diff(tbl1)
        own = (t0[kz_employee]["САЛЬДО НА КОНЕЦ"], t1[kz_employee]["САЛЬДО НА НАЧАЛО"])
        allure.attach(f"xodimlar N={len(t0)}, N+1={len(t1)}; o'z xodimi {kz_employee}: {own}\nfarqlar: {mism}\nИТОГО: {diff}",
                      name="REP-004", attachment_type=allure.attachment_type.TEXT)
        print(f"[REP-004] N={len(t0)} N+1={len(t1)} own={own} mism={mism} itogo_diff={diff}")
    assert not mism, f"Сальдо на конец (N) ≠ Сальдо на начало (N+1): {mism}"
    assert not diff, f"ИТОГО ≠ qatorlar yig'indisi: {diff}"


# ======================================================================================================================
# CODE-081: TC-KDR-REP-005 (COWORK-062, kashfiyot 24.11). TC'dagi «Bonus nachisleniya» o'rniga QA_T18_Oklad (data.REP5);
# Задолженность — farq (Z2 − Z1), mutlaq qiymat emas (BUG-189). Hisoblar o'tkazilgan holda qoladi (TC tozalash).
# ======================================================================================================================
def _saldo(rep: ReportPage, ym: tuple[int, int], employee: str) -> tuple[float, float]:
    """Hisobot (Месяц ym, Сотрудники = employee) → (Сальдо на начало, Сальдо на конец), 2 xonagacha (KDR-002).
    Xodim qatori yo'q → RuntimeError (tayyorlashda harakat yaratilgan)."""
    rep.open()
    rep.set_month(ym[1], ym[0])
    rep.filter_employees(employee)
    table = rep.generate()
    row = ReportPage.row_for(table, employee)
    if row is None:
        raise RuntimeError(f"Hisobot {ym[1]:02d}.{ym[0]}: {employee} qatori yo'q")
    return round(num(row["САЛЬДО НА НАЧАЛО"]), 2), round(num(row["САЛЬДО НА КОНЕЦ"]), 2)


@qase.id(80)  # TC-KDR-REP-005
@title("TC-KDR-REP-005: O'tgan oyga keyin qo'shilgan Расчет: Сальдо uzluksizligi (oy N oxiri = oy N+1 boshi) va "
       "Выплата «Задолженность»")
def test_kz_smoke_rep_005(kz_page, kz_server, kz_data, kz_employee):
    tc("TC-KDR-REP-005")
    base = kz_server["base_url"]
    rep, book, pay = ReportPage(kz_page, base), BookPage(kz_page, base), PaymentPage(kz_page, base)
    n0, n1 = month_pair(datetime.date.today())
    l0, l1 = (f"{RU_MONTHS[m - 1]} {y}" for y, m in (n0, n1))
    n = names(kz_data["d"], "REP5")
    late = REP5["late"]
    delta = late - round(late * NDFL_RATE)      # К выплате (НДФЛ 12 %)

    with step(f"Tayyorlash: {kz_employee} — {l0} va {l1} hisoblari {REP5['oklad']:,} (o'tkazilgan; {l1} oldindan)"):
        book.create_posted(SPR["oklad"]["id"], n0[1], n["hisob"] + "a", kz_employee, REP5["oklad"], year=n0[0])
        book.create_posted(SPR["oklad"]["id"], n1[1], n["hisob"] + "b", kz_employee, REP5["oklad"], year=n1[0])
    with step(f"1 - Hisobot {l1}, Сотрудники = {kz_employee}: A = Сальдо на начало, B = Сальдо на конец"):
        a, b = _saldo(rep, n1, kz_employee)
        _, end0 = _saldo(rep, n0, kz_employee)      # 5-qadam uchun: «oldingi Октябрь oxiri»
    with step(f"2 - Выплата ({SPR['oylik']['name']}) → {kz_employee}: Задолженность Z1 (saqlanmaydi)"):
        z1 = pay.read_debt(SPR["oylik"]["id"], kz_employee)
    with step(f"3-4 - Расчет {n['hisob']}c: Месяц {l0}, {kz_employee} × {late:,} → «Провести» → «Да»",
              expected=f"К выплате {delta:,}; ro'yxatda Проведено «Да»"):
        book.create_posted(SPR["oklad"]["id"], n0[1], n["hisob"] + "c", kz_employee, late, year=n0[0])
        row4 = book.list_row(n["hisob"] + "c")
    with step(f"5 - Hisobot {l0}", expected=f"Сальдо на конец = {end0:,.2f} + {delta:,}"):
        _, end0b = _saldo(rep, n0, kz_employee)
    with step(f"6 - Hisobot {l1}", expected=f"Сальдо на начало = {l0} oxiri; Сальдо на конец = B + {delta:,}"):
        a2, b2 = _saldo(rep, n1, kz_employee)
    with step("7 - Задолженность Z2 (saqlanmaydi)", expected=f"Z2 = Z1 + {delta:,}"):
        z2 = pay.read_debt(SPR["oylik"]["id"], kz_employee)
        msg = (f"A={a} B={b} end0={end0} Z1={z1} row4={row4} end0b={end0b} A2={a2} B2={b2} Z2={z2} delta={delta}")
        allure.attach(msg, name="REP-005", attachment_type=allure.attachment_type.TEXT)
        print(f"[REP-005] {msg}")

    assert row4["Проведено"] == "Да", f"Kech qo'shilgan hisob: {row4}"
    assert round(end0b - end0, 2) == delta, f"{l0} Сальдо на конец {end0:,.2f} → {end0b:,.2f}, kutilgan +{delta:,}"
    assert a2 == end0b, f"{l1} Сальдо на начало {a2:,.2f} ≠ {l0} Сальдо на конец {end0b:,.2f} (uzilish)"
    assert round(a2 - a, 2) == delta, f"{l1} Сальдо на начало {a:,.2f} → {a2:,.2f}, kutilgan +{delta:,}"
    assert round(b2 - b, 2) == delta, f"{l1} Сальдо на конец {b:,.2f} → {b2:,.2f}, kutilgan +{delta:,}"
    assert round(z2 - z1, 2) == delta, f"Задолженность {z1:,.2f} → {z2:,.2f}, kutilgan +{delta:,}"
