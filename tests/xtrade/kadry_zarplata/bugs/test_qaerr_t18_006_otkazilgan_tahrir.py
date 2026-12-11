"""
QAERR-T18-006 / BUG-193 — o'tkazilgan/bron qilingan hujjat tahrirlab saqlansa holat ogohlantirishsiz bekor bo'ladi.
Manba: Buglar/07_Кадры и зарплата/BUG-193_*.md; T18_javob_4.json → bug_qayta (BUG-06); CODE-023 (kashfiyot 15.11,
Выплата 2812, 2/2): Выплата varianti.

Variantlar (parametrize):
  hisob   — o'tkazilgan Расчет зарплаты → «Изменить» → Начислено → «Сохранить».
            Kutilgan (ikkisidan biri = pass): A) tahrir bloklangan; B) tasdiq matnida o'tkazish bekor bo'lishi aytiladi.
            Tasdiqda «Нет» — hujjat o'zgartirilmaydi.
  vyplata — Забронирована (Выдано ✓) o'z to'lovi → «Изменить» → faqat «Примечание» → «Сохранить».
            Kutilgan: A) tahrir bloklangan; B) tasdiqda holat/kassa o'zgarishi aytiladi («Нет» bosiladi);
            C) «Да» dan keyin holat «Забронирована» qoladi. Bug: jim «Черновик», kassa «Нет», Задолженность oshadi.
            Tozalash: o'z to'lovi → Черновик → o'chiriladi (muvaffaqiyatsiz — ogohlantirish, jim emas).
            Tahrir formasiga yo'l (COWORK-014, 16.11.2026; BUG-193 md «UI yo'li»): Выплата'da «Изменить» faqat Черновик
            holatida chiqadi; Забронирована/Завершена'da ro'yxatda faqat Просмотреть / Статус / Проводки, ko'rishda
            «Изменить статус» / «Закрыть». Demak bu variantda UI yo'li YO'Q — forma faqat URL orqali
            (`payment%2Bedit?payment_id=…`, PaymentPage.open_edit_id) ochiladi; bug — to'g'ridan-to'g'ri URL bilan
            kirishda server himoyasi/ogohlantirish yo'qligi. Расчет (hisob) varianti UI orqali takrorlanadi.
            UI'da «Изменить» paydo bo'lsa (kelajakda) test avval shu tugmani ishlatadi.
"""
import datetime
import re
import warnings

import allure
import pytest
from playwright.sync_api import TimeoutError as PlaywrightTimeout

from utils.step import step, title

from ..data import ENV, Q006V, SPR, SUM, names
from ..known_bug import known_bug
from ..pages.book_page import BookPage
from ..pages.payment_page import PaymentPage

WARN_RE = re.compile(r"провед|отмен", re.IGNORECASE)
WARN_PAY_RE = re.compile(r"черновик|брон|отмен|провед|касс", re.IGNORECASE)
RESERVED = "Забронирована"


def _hisob(kz_page, base, kz_data, kz_employee) -> tuple[bool, str]:
    """Qaytaradi: (pass, izoh)."""
    book = BookPage(kz_page, base)
    hisob = names(kz_data["d"], "006")["hisob"]

    with step(f"1 - Расчет зарплаты {hisob} (Начислено {SUM['kichik']}) → saqlash → Провести"):
        book_id = book.create_saved(SPR["oklad"]["id"], datetime.date.today().month, hisob, kz_employee, SUM["kichik"])
        book.open_edit(book_id)
        err = book.post()
        if err is not None:
            raise RuntimeError(f"Tayyorlash: Provesti xatosi: {err}")
        book.open_view(book_id)
        if book.view_value("Проведено") != "Да":
            raise RuntimeError("Tayyorlash: hisob o'tkazilmadi")

    with step(f"2 - «Изменить» → Начислено {SUM['tahrir']} → «Сохранить»"):
        book.open_edit(book_id)
        blocked, confirm_text = False, ""
        cell = book._cell(2)
        save_btn = kz_page.get_by_role("button", name="Сохранить", exact=True)
        if not cell.is_editable() or save_btn.count() == 0 or save_btn.first.is_disabled():
            blocked = True
        else:
            book.set_accrued(SUM["tahrir"])
            save_btn.first.click()
            kz_page.wait_for_timeout(1_500)
            err = book.error_dialog_text()
            if err:
                blocked = True
                confirm_text = err
            else:
                confirm_text = book.confirm("Нет")   # hujjatni o'zgartirmaymiz
        allure.attach(f"bloklandi: {blocked}\noyna: {confirm_text}", name="tahrir_natijasi",
                      attachment_type=allure.attachment_type.TEXT)

    warned = bool(WARN_RE.search(confirm_text)) and not blocked
    variant = "A: bloklandi" if blocked else ("B: ogohlantirish" if warned else "hech biri")
    allure.dynamic.parameter("natija", variant)
    return blocked or warned, (f"O'tkazilgan hisob tahriri bloklanmadi, tasdiq oynasi: {confirm_text!r} — o'tkazish "
                               f"bekor bo'lishi aytilmagan (book_id={book_id})")


def _warn(msg: str) -> None:
    print(f"[006V] {msg}")
    allure.attach(msg, name="tozalash ogohlantirishi", attachment_type=allure.attachment_type.TEXT)
    warnings.warn(msg, stacklevel=2)


def _vyplata(kz_page, base, kz_data, kz_employee) -> tuple[bool, str]:
    pay = PaymentPage(kz_page, base)
    n = names(kz_data["d"], "006V")
    nom, amt = n["tolov1"], Q006V["tolov"]
    today = f"{datetime.date.today():%d.%m.%Y}"

    with step(f"Tayyorlash: o'tkazilgan hisob {n['hisob']} ({kz_employee}, {Q006V['oklad']:,})"):
        BookPage(kz_page, base).create_posted(SPR["oklad"]["id"], datetime.date.today().month, n["hisob"],
                                              kz_employee, Q006V["oklad"])
    with step(f"1 - Выплата {nom}: {kz_employee} × {amt:,}, Выдано ✓ → «Забронировать»", expected=f"Статус «{RESERVED}»"):
        pay.open_header(ENV["kassa"], SPR["oylik"]["id"], nom)
        pay.add_row(kz_employee)
        pay.set_amount(amt)
        pay.set_issued(today)
        err = pay.reserve()
        if err is not None:
            raise RuntimeError(f"Tayyorlash: «Забронировать» xatosi: {err}")
        row1 = pay.list_row(nom)
        if row1["Статус"] != RESERVED:
            raise RuntimeError(f"Tayyorlash: to'lov bron qilinmadi: {row1}")

    blocked, warned, confirm_text, status = False, False, "", RESERVED
    try:
        with step("2 - «Изменить» → faqat «Примечание» → «Сохранить»",
                  expected=f"bloklanadi / ogohlantirish / holat «{RESERVED}» qoladi"):
            acts = pay.list_actions(nom)
            allure.attach(f"ro'yxat amallari (Забронирована): {acts}", name="amallar",
                          attachment_type=allure.attachment_type.TEXT)
            if "Изменить" in acts:
                pay.open_edit(nom)
            else:
                # UI yo'li yo'q — faqat URL (COWORK-014 tasdiqladi, 16.11.2026): ИД bo'yicha PaymentPage.open_edit_id
                pay.open_edit_id(pay.find_id(nom))
            save_btn = kz_page.get_by_role("button", name="Сохранить", exact=True)
            if save_btn.count() == 0 or save_btn.first.is_disabled():
                blocked, confirm_text = True, "tahrir formasida «Сохранить» yo'q"
            else:
                pay.set_note(f"{nom} izoh (QAERR-006)")
                form_url = kz_page.url
                pay.b.click_button("Сохранить")
                kz_page.wait_for_timeout(800)
                err = pay.error_dialog_text()
                if err:
                    blocked, confirm_text = True, err
                else:
                    dlg = kz_page.locator("[role=dialog]:visible").last
                    dlg.wait_for(state="visible", timeout=15_000)
                    confirm_text = dlg.inner_text().strip()
                    warned = bool(WARN_PAY_RE.search(confirm_text))
                    if warned:
                        pay.confirm("Нет")
                    else:
                        pay.confirm("Да")
                        err = pay.wait_left_form(form_url)
                        if err is not None:
                            raise RuntimeError(f"«Сохранить» xatosi: {err}")
                        status = pay.list_row(nom)["Статус"]
            allure.attach(f"bloklandi: {blocked}\nogohlantirish: {warned}\noyna: {confirm_text}\nholat: {status}",
                          name="tahrir_natijasi", attachment_type=allure.attachment_type.TEXT)
            print(f"[006V] row1={row1} blocked={blocked} warned={warned} «{confirm_text}» status={status}")
    finally:
        with step(f"Tozalash: {nom} → Черновик → o'chirish (o'z to'lovi)"):
            try:
                if pay.list_row(nom)["Статус"] != "Черновик":
                    pay.list_status(nom, "Черновик")
                err = pay.delete_own_row(nom)
                if err is not None:
                    _warn(f"to'lov {nom} o'chirilmadi: {err}")
            except (RuntimeError, AssertionError, PlaywrightTimeout) as e:
                _warn(f"to'lov {nom} tozalanmadi: {type(e).__name__}: {e}")

    ok = blocked or warned or status == RESERVED
    variant = ("A: bloklandi" if blocked else "B: ogohlantirish" if warned
               else "C: holat saqlandi" if status == RESERVED else f"hech biri (holat {status})")
    allure.dynamic.parameter("natija", variant)
    return ok, (f"Забронирована to'lov faqat Примечание bilan saqlanganda holat «{status}» bo'ldi, tasdiq oynasi "
                f"{confirm_text!r} — ogohlantirish yo'q ({nom})")


@pytest.mark.parametrize("hujjat", [pytest.param("hisob", marks=known_bug("QAERR-T18-006-hisob")),
                                    pytest.param("vyplata", marks=known_bug("QAERR-T18-006"))])
@title("QAERR-T18-006 (BUG-193): o'tkazilgan hisob / bron qilingan to'lov tahriri — blok yoki ogohlantirish")
def test_qaerr_t18_006_otkazilgan_tahrir(kz_page, kz_server, kz_data, kz_employee, hujjat):
    run = {"hisob": _hisob, "vyplata": _vyplata}[hujjat]
    ok, msg = run(kz_page, kz_server["base_url"], kz_data, kz_employee)
    assert ok, msg
