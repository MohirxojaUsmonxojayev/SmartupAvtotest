"""
E2E-B 02 — Расчет зарплаты QA_T18_Oklad, joriy oy: avval xodim, keyin Начислено 30 000 (Tab bilan — BUG-191/195
chetlab) → Сохранить → Провести.
Assert (tasdiqlangan): НДФЛ = Удержано = 3 600 (12 %), «Операции»: Подоходный налог 3 600.
"""
import datetime

import allure

from qase.pytest import qase

from utils.step import step, title

from ...data import E2E, NDFL_RATE, SPR, names
from ...pages.book_page import BookPage
from ...pages.kz_base_page import num


@qase.id(202)  # TC-KDR-E2E-B, qadam 02
@title("E2E-B 02: Расчет зарплаты 30 000 → Провести — НДФЛ = Удержано = 3 600")
def test_kz_e2e_02_oklad(kz_page, kz_server, kz_data, chain, chain_attach):
    book = BookPage(kz_page, kz_server["base_url"])
    name = names(kz_data["d"], "E2E")["hisob"]
    ndfl = round(E2E["oklad"] * NDFL_RATE)

    with step(f"1 - {SPR['oklad']['name']} {name}: {chain['xodim']}, Начислено {E2E['oklad']} → Сохранить → Провести"):
        book_id = book.create_posted(SPR["oklad"]["id"], datetime.date.today().month, name, chain["xodim"], E2E["oklad"])
        chain["oklad_book_id"] = book_id

    with step("2 - Ko'rish: НДФЛ, Удержано, Операции", expected=f"{ndfl}"):
        book.open_view(book_id)
        got = {k: num(book.view_value(k)) for k in ("Начислено", "НДФЛ", "Удержано")}
        ops = book.operations()
        allure.attach(f"{got}\n{ops}", name="natija", attachment_type=allure.attachment_type.TEXT)
        print(f"[E2E-B 02] book_id={book_id}, {got}, ops={ops}")
    chain["oklad_ndfl"] = got["НДФЛ"]

    assert got["Начислено"] == E2E["oklad"], f"Начислено={got['Начислено']:,.0f} (book_id={book_id})"
    assert got["НДФЛ"] == ndfl and got["Удержано"] == ndfl, \
        f"НДФЛ={got['НДФЛ']:,.0f}, Удержано={got['Удержано']:,.0f}, kutilgan {ndfl:,} (book_id={book_id})"
    tax = [o["amount"] for o in ops if o["op_type"] == "Подоходный налог"]
    assert tax == [ndfl], f"Операции: Подоходный налог={tax}, kutilgan [{ndfl:,}] (book_id={book_id})"
