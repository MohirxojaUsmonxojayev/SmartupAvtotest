"""
QAERR-T18-010 / BUG-195 — mavjud Расчет зарплаты tahririda Начислено o'zgarsa НДФЛ qayta hisoblanishi kerak.
Manba: SmartUp_QA/_Claude/buglar/manba/T18/07_Кадры и зарплата/BUG-195_*.md; registry BUG-195 tarix (COWORK-003, 11.11).

Bug sharti (COWORK-003): Начислено yozilib KATAKDAN CHIQMASDAN (Tab/blur yo'q) «Сохранить» yoki darhol «Провести»
bosilsa — НДФЛ eski summada qoladi. Faqat mavjud hujjat tahririda.
Blur'siz kiritish: BookPage.type_accrued_no_blur() — `press_sequentially` (harfma-harf), Tab YO'Q, `fill()` emas;
so'ng darhol tugma bosiladi.
  yol=saqlash:  Изменить → blur'siz 150 000 → «Сохранить» → «Да» → Изменить → «Провести» → «Да»
  yol=provesti: Изменить → blur'siz 150 000 → «Провести» → «Да»
Kutilgan (o'zgarmagan): НДФЛ = Удержано = 18 000, «Операции» da Подоходный налог 18 000.
"""
import datetime

import allure
import pytest

from utils.step import step, title

from ..data import NDFL_RATE, SPR, SUM, names
from ..known_bug import known_bug
from ..pages.book_page import BookPage
from ..pages.kz_base_page import num


@known_bug("QAERR-T18-010")
@title("QAERR-T18-010 (BUG-195): blur'siz tahrirdan keyin НДФЛ yangi summadan qayta hisoblanadi")
@pytest.mark.parametrize("yol", ["saqlash", "provesti"])
def test_qaerr_t18_010_tahrir_ndfl_qayta(kz_page, kz_server, kz_data, kz_employee, yol):
    book = BookPage(kz_page, kz_server["base_url"])
    hisob = names(kz_data["d"], "010")["hisob"] + yol[:1].upper()
    new_amount = SUM["tahrir"]
    ndfl = round(new_amount * NDFL_RATE)

    with step(f"1 - Расчет зарплаты {hisob} (Начислено {SUM['kichik']}) → saqlash → Провести"):
        book_id = book.create_posted(SPR["oklad"]["id"], datetime.date.today().month, hisob, kz_employee,
                                     SUM["kichik"])

    with step(f"2 - «Изменить» → Начислено {new_amount} blur'siz (Tab yo'q) → darhol «{'Сохранить' if yol == 'saqlash' else 'Провести'}»"):
        book.open_edit(book_id)
        book.type_accrued_no_blur(new_amount)
        if yol == "saqlash":
            book.save()
            book.open_view(book_id)
            saved = {k: book.view_value(k) for k in ("Проведено", "Начислено", "НДФЛ", "Удержано")}
            allure.attach(str(saved), name="shapka_saqlangach", attachment_type=allure.attachment_type.TEXT)
            print(f"[QAERR-010/{yol}] shapka saqlangach: {saved}")
            book.open_edit(book_id)
        err = book.post()
        if err is not None:
            raise RuntimeError(f"Provesti xatosi: {err}")

    with step("3 - Ko'rish: shapka", expected=f"Начислено {new_amount}, НДФЛ = Удержано = {ndfl}"):
        book.open_view(book_id)
        got = {k: num(book.view_value(k)) for k in ("Начислено", "НДФЛ", "Удержано")}
        posted = book.view_value("Проведено")
        allure.attach(f"Проведено={posted}, {got}", name="shapka_otkazilgach", attachment_type=allure.attachment_type.TEXT)
        print(f"[QAERR-010/{yol}] shapka o'tkazilgach: Проведено={posted}, {got}")

    with step("4 - «Операции»: Подоходный налог", expected=f"{ndfl}"):
        ops = book.operations()
        allure.attach(str(ops), name="operatsiyalar", attachment_type=allure.attachment_type.TEXT)
        print(f"[QAERR-010/{yol}] Операции: {ops}")

    assert got["Начислено"] == new_amount, f"Начислено={got['Начислено']:,.0f}, kutilgan {new_amount:,}"
    assert got["НДФЛ"] == ndfl and got["Удержано"] == ndfl, \
        f"НДФЛ={got['НДФЛ']:,.0f}, Удержано={got['Удержано']:,.0f}, kutilgan {ndfl:,} (book_id={book_id})"
    tax = [o["amount"] for o in ops if o["op_type"] == "Подоходный налог"]
    assert tax == [ndfl], f"Операции: Подоходный налог={tax}, kutilgan [{ndfl:,}] (book_id={book_id})"
