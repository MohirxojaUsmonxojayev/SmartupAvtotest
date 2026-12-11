"""
E2E-06 — Результат → QA-KZ-AT-Shtat qatorini belgilash → «Утвердить» → ochilgan Расчет зарплаты (book+add …
bonus_amount) → Номер/Название QA-KZ → Сохранить. «Провести» YO'Q (CODE-008: A02-02-019, COWORK-006 natijasigacha).
Hisob 07 da (yoki teardown'da) o'chiriladi — K-3 qulfi ochiladi (CODE-010).
Assert (tasdiqlangan): hisob saqlandi, xodim = QA-KZ-AT-Xodim, Начислено = Результат qatori «Сумма бонуса к оплате»
(oyning 1-run'ida 1 000; CODE-010: har run yangi sozlama qo'shadi — «Утвердить» shtatning oydagi barcha sozlamalari
yig'indisini oladi, 05 qatordan o'qiydi; 05 o'z KPI'si uchun 1 000 ni alohida tekshiradi).
Ochiq savollar K-1 (Месяц) va K-2 (вид начисления) — ASSERT QILINMAYDI, faqat Allure'ga yoziladi.
"""
import re

import allure

from qase.pytest import qase

from utils.step import step, title

from ...data import AT, names
from ...pages.bonus_page import BonusPage
from ...pages.book_page import BookPage
from ...pages.kz_base_page import num


@qase.id(201)  # TC-KDR-E2E-A, qadam 06
@title("E2E-06: Утвердить → Расчет зарплаты saqlandi: QA-KZ-AT-Xodim, Начислено = Результат к оплате")
def test_kz_e2e_06_utverdit(kz_page, kz_server, kz_data, chain, chain_attach):
    base = kz_server["base_url"]
    bonus, book = BonusPage(kz_page, base), BookPage(kz_page, base)
    name = names(kz_data["d"], "E2EB")["hisob"]

    with step(f"1 - Результат → {AT['shtat']} belgilash → «Утвердить»"):
        url = bonus.approve(AT["shtat"], chain["month"])
        form = {"url": url, "title": kz_page.title(),
                "Месяц": book.b.control("Месяц").locator("input").first.input_value(),
                "xodim": book._cell(0).input_value(), "Начислено": book._cell(2).input_value()}
        allure.attach(str(form), name="K-1_K-2_forma (assert yo'q)", attachment_type=allure.attachment_type.TEXT)
        print(f"[E2E-06] Утвердить formasi: {form}")
        chain["bonus_book_form"] = form

    with step(f"2 - Номер/Название {name} → Сохранить (Провести yo'q)"):
        chain["bonus_book_name"] = name   # teardown: ИД olinmasa ham nom bo'yicha topib o'chiradi (CODE-010)
        book.b.input(label="Номер", value=name)
        book.b.input(label="Название", value=name)
        book.save()
        book_id = book.find_id(name)
        chain["bonus_book_id"] = book_id

    want = chain["result_row_to_pay"]
    with step("3 - Ko'rish: Начислено, xodim (Проведено — faqat Allure)", expected=f"{want:,.0f}, {AT['xodim']}"):
        book.open_view(book_id)
        posted, accrued = book.view_value("Проведено"), num(book.view_value("Начислено"))
        book.open_edit(book_id)   # saqlangan hisob qatori (o'tkazilmagan hujjatda «Операции» bo'sh bo'lishi mumkin)
        rows = [(book._cell(0, r).input_value(), num(book._cell(2, r).input_value()))
                for r in range(book.page.locator("smt-table input").count() // 7)]
        m = re.search(r"oper_type_id=(\d+)", url)
        chain["bonus_oper_type_id"] = m.group(1) if m else None
        allure.attach(f"Проведено={posted} (assert yo'q)\nqatorlar={rows}", name="hisob", attachment_type=allure.attachment_type.TEXT)
        print(f"[E2E-06] book_id={book_id}, Проведено={posted}, Начислено={accrued:,.0f}, qatorlar={rows}")

    assert rows == [(AT["xodim"], want)], f"Hisob qatorlari={rows}, kutilgan [({AT['xodim']}, {want:,.0f})] (book_id={book_id})"
    assert accrued == want, f"Начислено={accrued:,.0f}, kutilgan Результат к оплате {want:,.0f} (book_id={book_id})"
