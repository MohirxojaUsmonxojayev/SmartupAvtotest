"""
E2E-07 (CODE-010) — 06 da shu run yaratgan Расчет зарплаты ni o'chirish → K-3 qulfi ochiladi (COWORK-007).
Faqat `chain["bonus_book_id"]` (ИД + Номер QA-KZ- tekshiruvi bilan, BookPage.delete_own).
Assert: Результат QA-KZ-AT-Shtat joriy oy qatori holati «ochiq».
"""
from qase.pytest import qase

from utils.step import step, title

from ...data import AT
from ...pages.bonus_page import BonusPage
from ...pages.book_page import BookPage


@qase.id(201)  # TC-KDR-E2E-A, qadam 07
@title("E2E-07: o'z bonus hisobini o'chirish → Результат qatori ochiq (K-3)")
def test_kz_e2e_07_cleanup(kz_page, kz_server, chain, chain_attach):
    base = kz_server["base_url"]
    bonus, book = BonusPage(kz_page, base), BookPage(kz_page, base)
    book_id = chain["bonus_book_id"]

    with step(f"1 - Расчеты зарплаты → hisob {book_id} → «Удалить» → «Да»", expected="qator yo'qoladi"):
        nomer = book.delete_own(book_id)
        chain["bonus_book_deleted"] = True
        print(f"[E2E-07] hisob {book_id} «{nomer}» o'chirildi")

    with step(f"2 - Результат → {AT['shtat']} / {chain['month']} holati", expected="ochiq"):
        state = bonus.result_state(AT["shtat"], chain["month"])
        print(f"[E2E-07] Результат holati: {state}")

    assert state == "ochiq", f"Hisob {book_id} o'chirilgach Результат qatori holati={state!r}, kutilgan 'ochiq'"
