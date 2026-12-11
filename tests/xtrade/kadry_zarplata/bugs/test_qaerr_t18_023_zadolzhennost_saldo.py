"""
QAERR-T18-023 / BUG-205 — Подоходный qatori yo'q hisobda Выплата «Задолженность» = Отчёт «Сальдо на конец».
Manba: SmartUp_QA/_Claude/buglar/manba/T18/07_Кадры и зарплата/BUG-205_zadolzhennost-shapka-ndfl.md.

Ssenariy (o'z xodimi, joriy oy): Расчет QA_T18_Oklad — qatorda AVVAL Начислено Q023 (100 000), keyin xodim (BUG-191
sharti: shapkada НДФЛ, Удержано 0, Подоходный qatori yo'q) → Провести → Выплата formasida Задолженность (saqlanmaydi) →
Отчёт (joriy oy) Сальдо на конец.
Kutilgan (bug fayli 5-qadam, Lead sharti): ikkala joyda bir xil — Задолженность = Сальдо на конец.
"""
import datetime

import allure

from utils.step import step, title

from ..data import Q023, SPR, names
from ..known_bug import known_bug
from ..pages.book_page import BookPage
from ..pages.kz_base_page import num
from ..pages.payment_page import PaymentPage
from ..pages.report_page import ReportPage


@known_bug("QAERR-T18-023")
@title("QAERR-T18-023 (BUG-205): Подоходный qatorisiz hisob — Задолженность = Отчёт «Сальдо на конец»")
def test_qaerr_t18_023_zadolzhennost_saldo(kz_page, kz_server, kz_data, kz_employee):
    base = kz_server["base_url"]
    book, pay, rep = BookPage(kz_page, base), PaymentPage(kz_page, base), ReportPage(kz_page, base)
    n = names(kz_data["d"], "023")
    with step(f"1-2 - Расчет {n['hisob']}: Начислено {Q023['amount']:,} xodimdan OLDIN → Провести"):
        book_id = book.create_saved(SPR["oklad"]["id"], datetime.date.today().month, n["hisob"], kz_employee,
                                    Q023["amount"], employee_first=False)
        book.open_edit(book_id)
        err = book.post()
        if err is not None:
            raise RuntimeError(f"Tayyorlash: Провести xatosi: {err}")
    with step(f"3 - Выплата formasi: «+» → {kz_employee} → Задолженность (saqlanmaydi)"):
        pay.open_add(SPR["oylik"]["id"])
        pay.add_row(kz_employee)
        debt = pay.debt()
        pay.b.click_button("Закрыть")
        kz_page.wait_for_timeout(1_000)
    with step("4 - Отчёт (joriy oy, shu xodim) → Сальдо на конец"):
        rep.open()
        rep.filter_employees(kz_employee)
        row = ReportPage.row_for(rep.generate(), kz_employee)
        if row is None:
            raise RuntimeError(f"Tayyorlash: hisobotda {kz_employee} qatori yo'q")
        saldo = round(num(row["САЛЬДО НА КОНЕЦ"]), 2)
        allure.attach(str(row), name="hisobot_qatori", attachment_type=allure.attachment_type.TEXT)
    with step("5 - solishtirish", expected="Задолженность = Сальдо на конец"):
        print(f"[QAERR-023] Задолженность={debt:,.0f}, Сальдо на конец={saldo:,.2f}")
    assert debt == saldo, f"Задолженность {debt:,.0f} ≠ Сальдо на конец {saldo:,.2f} (Начислено {Q023['amount']:,}, Удержано 0)"
