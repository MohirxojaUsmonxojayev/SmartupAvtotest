"""
QAERR-T18-004 / BUG-191 — Расчет зарплаты: Начислено xodimdan OLDIN kiritilsa ham Подоходный налог ushlanishi kerak.
Manba: Buglar/07_Кадры и зарплата/BUG-191_*.md; T18_javob_4.json → bug_qayta (BUG-04).

Kutilgan: Начислено 100 000 (QA_T18_Oklad, НДФЛ 12%), keyin Сотрудник → saqlangach Удержано = НДФЛ = 12 000,
«Операции» da «Подоходный налог» 12 000.
"""
import datetime

import allure

from utils.step import step, title

from ..data import NDFL_RATE, SPR, SUM, names
from ..known_bug import known_bug
from ..pages.book_page import BookPage
from ..pages.kz_base_page import num


@known_bug("QAERR-T18-004")
@title("QAERR-T18-004 (BUG-191): summa xodimdan oldin — Подоходный налог ushlanadi")
def test_qaerr_t18_004_ndfl_summa_xodimdan_oldin(kz_page, kz_server, kz_data, kz_employee):
    book = BookPage(kz_page, kz_server["base_url"])
    hisob = names(kz_data["d"], "004")["hisob"]
    amount = SUM["kichik"]
    ndfl = round(amount * NDFL_RATE)

    with step(f"1 - Расчет зарплаты {hisob}: AVVAL Начислено {amount}, KEYIN Сотрудник → «Сохранить»"):
        book_id = book.create_saved(SPR["oklad"]["id"], datetime.date.today().month, hisob, kz_employee, amount,
                                    employee_first=False)

    with step("2 - Ko'rish: shapka", expected=f"НДФЛ = Удержано = {ndfl}"):
        book.open_view(book_id)
        got = {k: num(book.view_value(k)) for k in ("Начислено", "НДФЛ", "Удержано")}
        allure.attach(str(got), name="shapka", attachment_type=allure.attachment_type.TEXT)
        assert got["НДФЛ"] == ndfl and got["Удержано"] == ndfl, \
            f"НДФЛ={got['НДФЛ']:,.0f}, Удержано={got['Удержано']:,.0f}, kutilgan {ndfl:,} (book_id={book_id})"

    with step("3 - «Операции»: Подоходный налог", expected=f"Подоходный налог {ndfl}"):
        ops = book.operations()
        allure.attach(str(ops), name="operatsiyalar", attachment_type=allure.attachment_type.TEXT)
        tax = [o["amount"] for o in ops if o["op_type"] == "Подоходный налог"]
        assert tax == [ndfl], f"Операции: Подоходный налог={tax}, kutilgan [{ndfl:,}] (book_id={book_id})"
