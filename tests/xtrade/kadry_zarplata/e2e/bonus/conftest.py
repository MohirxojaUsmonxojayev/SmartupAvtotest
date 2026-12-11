"""
E2E-A bonus (CODE-008, CODE-010):
- Boshida K-3 qulf tekshiruvi: QA-KZ-AT-Shtat uchun joriy oy Результат qatori qulflangan bo'lsa («Утвердить» qilingan
  hisob bor, masalan oldingi run tozalanmagan) — butun E2E-A skip, sabab + bog'liq hisob ИД si; hech narsa yaratilmaydi.
- Oxirida (07 qadam) shu run 06 da yaratgan hisob o'chiriladi → qulf ochiladi → zanjir har run'da yuradi (COWORK-007).
- Teardown (`bonus_book_cleanup`): 06/07 yiqilsa ham, shu run yaratgan hisob qolgan bo'lsa — o'chiriladi.
  Faqat shu run'ning ИД si (`chain["bonus_book_id"]`) yoki nomi (`chain["bonus_book_name"]`, ИД hali olinmagan bo'lsa).
- CODE-021: hisob o'chirilgach (yoki yaratilmagan bo'lsa) — shu run'ning o'z bonus sozlamasi (02) → o'z КПЭ (01)
  o'chiriladi (`delete_own_row`, faqat QA-KZ-; jonli 14.11.2026: Утвердить hisobi o'chirilgach o'chadi, «Количество
  показателей» darhol kamayadi). Xato — ogohlantirish (warnings + Allure), RuntimeError emas. Hisob qolgan bo'lsa (K-3)
  sozlama/КПЭ o'chirilmaydi.
"""
import datetime
import warnings

import allure
import pytest
from playwright.sync_api import TimeoutError as PlaywrightTimeout

from ...data import AT
from ...pages.bonus_page import BonusPage
from ...pages.book_page import BookPage
from ...pages.kpi_plan_page import KpiPlanPage, month_label


@pytest.fixture(scope="session")
def _bonus_lock(kz_page, kz_server) -> dict:
    today = datetime.date.today()
    month = month_label(today.year, today.month)
    bonus = BonusPage(kz_page, kz_server["base_url"])
    state = bonus.result_state(AT["shtat"], month)
    book_id = bonus.locked_book_id(AT["shtat"], month) if state == "qulflangan" else None
    print(f"[E2E-A] Результат {AT['shtat']} / {month}: {state}" + (f", hisob ИД {book_id}" if book_id else ""))
    return {"state": state, "month": month, "book_id": book_id}


@pytest.fixture(autouse=True)
def bonus_lock_check(_bonus_lock):
    lock = _bonus_lock
    allure.dynamic.parameter("K-3 holati", f"{lock['state']} ({lock['month']})")
    if lock["state"] == "qulflangan":
        pytest.skip(f"K-3: {AT['shtat']} {lock['month']} bonusi tasdiqlangan — bog'liq Расчет зарплаты "
                    f"ИД {lock['book_id']} (oldingi run tozalanmagan?)")


@pytest.fixture(scope="session", autouse=True)
def bonus_book_cleanup(kz_page, kz_server, _chains):
    """Session oxirida: shu run yaratgan va 07 o'chirmagan hisob — o'chiriladi (xato yashirilmaydi);
    keyin o'z sozlamasi va КПЭ (CODE-021)."""
    yield
    chain = _chains["bonus"]
    _delete_book(kz_page, kz_server, chain)
    _delete_kpi_setting(kz_page, kz_server, chain)


def _warn(msg: str) -> None:
    print(f"[E2E-A teardown] OGOHLANTIRISH: {msg}")
    allure.attach(msg, name="E2E-A tozalash ogohlantirishi", attachment_type=allure.attachment_type.TEXT)
    warnings.warn(msg, stacklevel=2)


def _delete_kpi_setting(kz_page, kz_server, chain: dict) -> None:
    """Shu run'ning o'z bonus sozlamasi → o'z КПЭ (CODE-021). Hisob hali bor bo'lsa — o'chirilmaydi (K-3)."""
    if chain.get("bonus_book_id") and not chain.get("bonus_book_deleted"):
        _warn(f"hisob {chain['bonus_book_id']} o'chirilmagan — sozlama/КПЭ qoldirildi (K-3)")
        return
    base = kz_server["base_url"]
    for key, page_cls, name_key in (("bonus_setting_id", BonusPage, "bonus_name"), ("kpi_plan_id", KpiPlanPage, "kpi_name")):
        if not chain.get(key):
            continue
        name = chain[name_key]
        try:
            err = page_cls(kz_page, base).delete_own_row(name)
        except (RuntimeError, AssertionError, PlaywrightTimeout) as e:
            err = f"{type(e).__name__}: {e}"
        if err is not None:
            _warn(f"«{name}» o'chirilmadi: {err}")
            return   # sozlama o'chmasa КПЭ ham o'chmaydi (bog'liq)
        print(f"[E2E-A teardown] «{name}» o'chirildi")


def _delete_book(kz_page, kz_server, chain: dict) -> None:
    if chain.get("bonus_book_deleted"):
        return
    book = BookPage(kz_page, kz_server["base_url"])
    book_id = chain.get("bonus_book_id")
    if book_id is None and chain.get("bonus_book_name"):
        book.open()
        book.b.search_list(chain["bonus_book_name"])
        kz_page.wait_for_timeout(1_500)
        if book.row(chain["bonus_book_name"]).count():
            book_id = book.find_id(chain["bonus_book_name"])
    if book_id is None:
        return
    nomer = book.delete_own(book_id)
    chain["bonus_book_deleted"] = True
    print(f"[E2E-A teardown] hisob {book_id} «{nomer}» o'chirildi")
