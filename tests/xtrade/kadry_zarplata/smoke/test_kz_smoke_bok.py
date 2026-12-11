"""
Smoke — Расчеты зарплаты (TC-KDR-BOK-002…006; COWORK-005: 003 mos, 002/004/005/006 eskirgan).
BOK-006: «Помесячная оплата труда», o'z xodimi (kz_employee), Начислено 10 000 → Сохранить (Провести YO'Q) → o'chirish.
BOK-007/008 (CODE-013): o'z xodimlari, summalar Tab bilan (BUG-191/195 chetlab); hisoblar o'tkazilgan holda qoladi.
"""
import datetime
import warnings

import allure
import pytest
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from qase.pytest import qase

from config.shards import shard
from utils.step import step, title

from ..data import BOK7, BOK9, ENV, NDFL_RATE, PROFILE, SPR, SUM, names
from ..e2e._common import report_totals
from ..pages.book_page import BookPage
from ..pages.kz_base_page import num
from ..pages.payment_page import PaymentPage
from ..pages.report_page import ReportPage
from ._common import missing, tc

SYSTEM_TYPES = ["Больничные", "Взвешенная оплата труда (за отработанные часы)",
                "Дополнительная оплата труда в ночное время", "Зарплата с внутренних командировок", "Командировочные",
                "Отпускные", "Поденная оплата труда", "Пользовательская помесячная оплата труда",
                "Пользовательская помесячная оплата труда (за отработанные часы)", "Помесячная оплата труда",
                "Помесячная оплата труда (за отработанные часы)", "Почасовая оплата труда", "Сверхурочная оплата труда",
                "Сверхурочная оплата труда по дневному коэффициенту"]
VIEW = ["Номер", "Дата", "Проведено", "Валюта", "Месяц", "Примечание", "Начислено", "Начислено в базовой валюте",
        "Удержано", "Удержано в базовой валюте", "НДФЛ", "ИНПС", "ЕСП", "Создал", "Дата создания", "Изменил",
        "Дата последнего изменения"]
MONTHLY = "Помесячная оплата труда"


def _menu(book: BookPage):
    book.open()
    book.b.click_button("Создать")
    pane = book.page.locator(".cdk-overlay-pane:visible").last
    pane.wait_for(state="visible", timeout=15_000)
    book.settle()      # CODE-043: 1,5 + 1 s o'rniga — menyu bandlari so'rovi
    return pane, [t.strip() for t in pane.inner_text().split("\n") if t.strip()]


def _open_monthly(book: BookPage):
    pane, _ = _menu(book)
    pane.get_by_text(MONTHLY, exact=True).first.click()
    book.b.expect_form_open(f"{MONTHLY} (создание)")
    book.settle()      # CODE-043: 2 s o'rniga


@qase.id(21)  # TC-KDR-BOK-002
@title("TC-KDR-BOK-002: Qator bosilganda amal tugmalari (Проведено ga bog'liq)")
def test_kz_smoke_bok_002(kz_page, kz_server):
    tc("TC-KDR-BOK-002")
    book = BookPage(kz_page, kz_server["base_url"])
    with step("1 - Расчеты зарплаты → birinchi qator", expected="Нет: Просмотр/Изменить/Провести/Удалить; "
                                                               "Да: Просмотр/Изменить/Отменить/Проводки"):
        book.open()
        row = kz_page.locator("smt-data-table .smt-data-row").first
        headers = [h.strip() for h in kz_page.locator("smt-data-table smt-cell-header").all_inner_texts()][1:]
        posted = dict(zip(headers, [c.strip() for c in row.locator("div.smt-cell").all_inner_texts()]))["Проведено"]
        acts = book.row_actions(row)
        print(f"[BOK-002] Проведено={posted}, {acts}")
    want = ["Просмотр", "Изменить", "Отменить", "Проводки"] if posted == "Да" else ["Просмотр", "Изменить", "Провести", "Удалить"]
    assert acts == want, f"Проведено={posted}: amallar {acts}, kutilgan {want}"


@qase.id(22)  # TC-KDR-BOK-003
@title("TC-KDR-BOK-003: Ko'rish sahifasi: maydonlar va tablar")
def test_kz_smoke_bok_003(kz_page, kz_server):
    tc("TC-KDR-BOK-003")
    book = BookPage(kz_page, kz_server["base_url"])
    with step("1 - birinchi qator → «Просмотр»"):
        book.open()
        book.row_actions(kz_page.locator("smt-data-table .smt-data-row").first)
        book.b.click_button("Просмотр")
        book.b.expect_form_open("просмотр")
        kz_page.wait_for_timeout(1_500)
    with step("2 - Maydonlar", expected=", ".join(VIEW)):
        miss = missing(VIEW, book.form_labels())
    with step("3 - Har tab xatosiz"):
        tabs = book.tabs_without_error()
    assert not miss, f"Ko'rishda yo'q: {miss}"
    assert tabs and not any(tabs.values()), f"Tablar: {tabs}"


@qase.id(23)  # TC-KDR-BOK-004
@title("TC-KDR-BOK-004: «Создать» menyusi: qidiruv + hisob turlari (14 tizim turi bor)")
def test_kz_smoke_bok_004(kz_page, kz_server):
    tc("TC-KDR-BOK-004")
    with step("1 - «Создать»"):
        pane, items = _menu(BookPage(kz_page, kz_server["base_url"]))
        search = pane.locator("input").count()
        print(f"[BOK-004] qidiruv={search}, {len(items)} ta: {items}")
    assert search >= 1, "Qidiruv maydoni yo'q"
    assert not missing(SYSTEM_TYPES, items), f"Yo'q tizim turlari: {missing(SYSTEM_TYPES, items)}"


@qase.id(24)  # TC-KDR-BOK-005
@title("TC-KDR-BOK-005: Validatsiya: xodimlarsiz saqlash")
def test_kz_smoke_bok_005(kz_page, kz_server):
    tc("TC-KDR-BOK-005")
    book = BookPage(kz_page, kz_server["base_url"])
    with step(f"1 - «Создать» → «{MONTHLY}»", expected="Месяц, Дата *, Номер, Название, Отдел, Валюта; Начисления/Удержания"):
        _open_monthly(book)
        labels = book.form_labels()
        tabs = [t.strip() for t in kz_page.locator("main [role=tab]").all_inner_texts() if t.strip()]
    with step("2 - «Сохранить»", expected="«Необходимо выбрать хотя бы один элемент в Начисления или Удержания»"):
        book.b.click_button("Сохранить")
        kz_page.wait_for_timeout(1_500)
        if kz_page.locator("[role=dialog]:visible").count() and not book.error_dialog_text():
            book.confirm("Да")
            kz_page.wait_for_timeout(1_500)
        err = book.error_dialog_text()
        if err:
            book.close_error_dialog()
    assert not missing(["Месяц", "Дата *", "Номер", "Название", "Отдел", "Валюта"], labels), f"Yorliqlar: {labels}"
    assert {"Начисления", "Удержания"} <= set(tabs), f"Tablar: {tabs}"
    assert err and "Необходимо выбрать хотя бы один элемент в Начисления или Удержания" in err, f"Xabar: {err!r}"


@qase.id(25)  # TC-KDR-BOK-006
@title("TC-KDR-BOK-006: Ijobiy: QA- hisob (Провести siz) yaratish va o'chirish")
def test_kz_smoke_bok_006(kz_page, kz_server, kz_data, kz_employee):
    tc("TC-KDR-BOK-006")
    book = BookPage(kz_page, kz_server["base_url"])
    name = names(kz_data["d"], "BOK6")["hisob"]
    with step(f"1 - «{MONTHLY}» → Номер/Название {name}, xodim {kz_employee}, Начислено 10 000",
              expected="К выплате 10 000; shapka Начислено 10 000"):
        _open_monthly(book)
        book.b.input(label="Номер", value=name)
        book.b.input(label="Название", value=name)
        book.add_row()
        book.set_employee(kz_employee)
        book.set_accrued(10_000)
        to_pay = num(book._cell(3).input_value())
        head = book.header_value("Начислено")
    with step("2 - «Сохранить»", expected="ro'yxatda, Проведено: Нет"):
        book.save()
        book.open()
        book.search(name)      # CODE-043: javobga bog'langan
        row = book.row(name)
        headers = [h.strip() for h in kz_page.locator("smt-data-table smt-cell-header").all_inner_texts()][1:]
        posted = dict(zip(headers, [c.strip() for c in row.locator("div.smt-cell").all_inner_texts()]))["Проведено"]
    with step("3 - «Удалить» → «Да»", expected="qator yo'qoladi"):
        book.row_actions(row)
        book.b.click_button("Удалить")
        text = book.confirm("Да")
        kz_page.wait_for_timeout(1_500)
        err = book.error_dialog_text()
        book.open()
        book.search(name)      # CODE-043: javobga bog'langan
        left = book.row(name).count()
        print(f"[BOK-006] К выплате={to_pay}, Начислено={head}, Проведено={posted}, dialog={text!r}, qoldi={left}")
    assert to_pay == 10_000 and head == 10_000, f"К выплате={to_pay}, Начислено (shapka)={head}"
    assert posted == "Нет", f"Проведено={posted}"
    assert err is None and left == 0 and "Удалить" in text, f"O'chirish: dialog={text!r}, xato={err}, qoldi={left}"


# ======================================================================================================================
# CODE-013: TC-KDR-BOK-007 / 008 (kashfiyot 12.11, COWORK-008; matn — Test_caselar_json_hammasi.json)
# ======================================================================================================================
POSTED_ACTS = ["Просмотр", "Изменить", "Отменить", "Проводки"]
DRAFT_ACTS = ["Просмотр", "Изменить", "Провести", "Удалить"]


def _prov_pairs(rows: list[dict], employees: list[str]) -> list[tuple[str, float]]:
    """Проводки qatorlari → [(xodim, summa)] (xodim — Субконто'lardan biri). Hisob raqamlari assert qilinmaydi."""
    out = []
    for r in rows:
        emp = next((e for e in employees if e in (r["debit_sub"], r["credit_sub"])), r["debit_sub"] + "/" + r["credit_sub"])
        out.append((emp, r["amount"]))
    return sorted(out)


def _attach_prov(prov: dict, name: str) -> None:
    accounts = "\n".join(f"Дт {r['debit']} {r['debit_sub']} / Кт {r['credit']} {r['credit_sub']}: {r['amount']:,.0f} "
                         f"({r['created']})" for r in prov["rows"])
    allure.attach(f"Jurnallar: {prov['journals']}\n{accounts}\n(hisob raqamlari faqat ma'lumot — assert yo'q)",
                  name=name, attachment_type=allure.attachment_type.TEXT)


@qase.id(26)  # TC-KDR-BOK-007
@title("TC-KDR-BOK-007: Bir hisobda bir nechta xodim: qator o'chirish, bitta xodimga ikkinchi qator — shapka, "
       "Удержания, Проводки")
def test_kz_smoke_bok_007(kz_page, kz_server, kz_data, kz_employees):
    tc("TC-KDR-BOK-007")
    book = BookPage(kz_page, kz_server["base_url"])
    a, b, c = kz_employees("A", "B", "C")
    name = names(kz_data["d"], "BOK7")["hisob"]
    s = BOK7
    nd = lambda x: round(x * NDFL_RATE)  # noqa: E731

    with step(f"2 - «QA_T18_Oklad» → Месяц joriy, Номер/Название {name}"):
        book.open_add(SPR["oklad"]["id"])
        book.fill_header(datetime.date.today().month, name)
    with step(f"3 - 3 qator (Tab bilan): {a} {s['a']:,}, {b} {s['b']:,}, {c} {s['c']:,}",
              expected="К выплате = Начислено − 12 %, НДФЛ 12 %; shapka Начислено 600 000, Удержано = НДФЛ = 72 000"):
        for emp, amt in ((a, s["a"]), (b, s["b"]), (c, s["c"])):
            book.add_line(emp, amt)
        lines3 = book.lines()
        head3 = {k: book.header_value(k) for k in ("Начислено", "Удержано", "НДФЛ")}
    with step("4 - «Удержания»", expected="3 qator «Подоходный налог»: 12 000 / 24 000 / 36 000"):
        ded3 = book.deductions()
    with step(f"5 - 2-qator ({b}) savatcha bilan o'chiriladi", expected="shapka Начислено 400 000, Удержано 48 000"):
        book.delete_line(1)
        head5 = {k: book.header_value(k) for k in ("Начислено", "Удержано")}
    with step(f"6 - «+» → {a} yana, {s['a2']:,} (Tab)",
              expected="К выплате 44 000, НДФЛ 6 000; shapka Начислено 450 000, Удержано 54 000"):
        book.add_line(a, s["a2"])
        lines6 = book.lines()
        head6 = {k: book.header_value(k) for k in ("Начислено", "Удержано")}
    with step("7 - «Удержания»", expected=f"{b} yo'q; {a} bitta qator 18 000; {c} 36 000"):
        ded7 = book.deductions()
    with step("8 - «Сохранить» → «Да»", expected="ro'yxatda Начислено 450 000, Удержано 54 000, Проведено «Нет»"):
        book.save()
        saved = book.list_row(name)
    with step("9 - ro'yxat → «Провести» → «Да»", expected=f"Проведено «Да»; amallar {POSTED_ACTS}"):
        book.list_post_action(name, "Провести")
        posted = book.list_row(name)["Проведено"]
        acts = book.list_actions(name)
    with step("10 - «Проводки»", expected="6 ta (qator × 2); summalar Начислено va НДФЛ ga mos"):
        prov = book.transactions() if "Проводки" in acts else {"journals": [], "rows": [], "text": ""}
        _attach_prov(prov, "BOK-007 Проводки")
        print(f"[BOK-007] lines3={lines3} head3={head3} ded3={ded3} head5={head5} lines6={lines6} head6={head6} "
              f"ded7={ded7} saved={saved} posted={posted} acts={acts} prov={len(prov['rows'])}")

    want3 = [{"employee": e, "accrued": x, "to_pay": x - nd(x), "ndfl": nd(x)}
             for e, x in ((a, s["a"]), (b, s["b"]), (c, s["c"]))]
    total3 = s["a"] + s["b"] + s["c"]
    assert lines3 == want3, f"3 qator: {lines3}, kutilgan {want3}"
    assert head3 == {"Начислено": total3, "Удержано": nd(total3), "НДФЛ": nd(total3)}, f"Shapka (3 qator): {head3}"
    want_d3 = [{"employee": e, "type": "Подоходный налог", "amount": nd(x)} for e, x in ((a, s["a"]), (b, s["b"]), (c, s["c"]))]
    assert ded3 == want_d3, f"Удержания (3 qator): {ded3}, kutilgan {want_d3}"
    total5 = s["a"] + s["c"]
    assert head5 == {"Начислено": total5, "Удержано": nd(total5)}, f"Shapka (B o'chirilgach): {head5}"
    want_last = {"employee": a, "accrued": s["a2"], "to_pay": s["a2"] - nd(s["a2"]), "ndfl": nd(s["a2"])}
    assert lines6 and lines6[-1] == want_last, f"Yangi qator: {lines6[-1] if lines6 else None}, kutilgan {want_last}"
    total6 = total5 + s["a2"]
    assert head6 == {"Начислено": total6, "Удержано": nd(total6)}, f"Shapka (A ikkinchi qator): {head6}"
    want_d7 = sorted([(a, nd(s["a"]) + nd(s["a2"])), (c, nd(s["c"]))])
    got_d7 = sorted((d["employee"], d["amount"]) for d in ded7)
    assert got_d7 == want_d7, f"Удержания: {ded7}, kutilgan {want_d7} ({b} yo'q, {a} bitta qator)"
    assert (num(saved["Начислено в базовой валюте"]), num(saved["Удержано в базовой валюте"]), saved["Проведено"]) == \
        (total6, nd(total6), "Нет"), f"Ro'yxat (saqlangach): {saved}"
    assert posted == "Да" and acts == POSTED_ACTS, f"Провести'dan keyin Проведено={posted}, amallar {acts}"
    want_prov = sorted([(a, s["a"]), (a, nd(s["a"])), (c, s["c"]), (c, nd(s["c"])), (a, s["a2"]), (a, nd(s["a2"]))])
    got_prov = _prov_pairs(prov["rows"], [a, b, c])
    assert got_prov == want_prov, f"Проводки {len(prov['rows'])} ta: {got_prov}, kutilgan {want_prov}"


@qase.id(27)  # TC-KDR-BOK-008
@title("TC-KDR-BOK-008: Провести → Отменить → Провести: holat, tugmalar, Проводки takrorlanmaydi")
def test_kz_smoke_bok_008(kz_page, kz_server, kz_data, kz_employee):
    tc("TC-KDR-BOK-008")
    base = kz_server["base_url"]
    book = BookPage(kz_page, base)
    name = names(kz_data["d"], "BOK8")["hisob"]
    amount = SUM["oklad"]
    parse = lambda t: datetime.datetime.strptime(t, "%d.%m.%Y %H:%M:%S")  # noqa: E731

    with step(f"Tayyorlash: o'tkazilgan hisob {name} ({kz_employee}, {amount:,})"):
        book.create_posted(SPR["oklad"]["id"], datetime.date.today().month, name, kz_employee, amount)
    with step("2 - ro'yxat → qator", expected=f"amallar {POSTED_ACTS}; Проводки N ta"):
        acts1 = book.list_actions(name)
        prov1 = book.transactions() if "Проводки" in acts1 else {"journals": [], "rows": [], "text": ""}
        _attach_prov(prov1, "BOK-008 Проводки (1-o'tkazish)")
    with step("3 - «Отменить» → «Да»", expected=f"Проведено «Нет»; amallar {DRAFT_ACTS}"):
        _, text3 = book.list_post_action(name, "Отменить")
        posted3 = book.list_row(name)["Проведено"]
        acts3 = book.list_actions(name)
    with step("4 - «Провести» → «Да»", expected=f"Проведено «Да»; amallar {POSTED_ACTS}"):
        book.list_post_action(name, "Провести")
        posted4 = book.list_row(name)["Проведено"]
        acts4 = book.list_actions(name)
    with step("5 - «Проводки»", expected="yana N ta (ikki baravar emas), summalar avvalgidek, Дата создания yangi"):
        prov5 = book.transactions() if "Проводки" in acts4 else {"journals": [], "rows": [], "text": ""}
        _attach_prov(prov5, "BOK-008 Проводки (qayta o'tkazish)")
    with step("6 - Hisobot (joriy oy, shu xodim)", expected=f"Итого начисления {amount:,} — bir marta"):
        got = report_totals(ReportPage(kz_page, base), kz_employee)
        print(f"[BOK-008] acts1={acts1} prov1={len(prov1['rows'])} «{text3}» posted3={posted3} acts3={acts3} "
              f"posted4={posted4} acts4={acts4} prov5={len(prov5['rows'])} report={got}")

    n = len(prov1["rows"])
    assert acts1 == POSTED_ACTS and n == 2, f"Boshlang'ich: amallar {acts1}, Проводки {n} (kutilgan 2: Начислено + НДФЛ)"
    assert "Отменить" in text3, f"Tasdiq matni: {text3!r}"
    assert posted3 == "Нет" and acts3 == DRAFT_ACTS, f"Отменить'dan keyin Проведено={posted3}, amallar {acts3}"
    assert posted4 == "Да" and acts4 == POSTED_ACTS, f"Qayta Провести: Проведено={posted4}, amallar {acts4}"
    assert len(prov5["rows"]) == n, f"Проводки qayta o'tkazishdan keyin {len(prov5['rows'])} ta, kutilgan {n}"
    assert sorted(r["amount"] for r in prov5["rows"]) == sorted(r["amount"] for r in prov1["rows"]), \
        f"Summalar o'zgardi: {prov1['rows']} → {prov5['rows']}"
    old = max(parse(r["created"]) for r in prov1["rows"])
    assert all(parse(r["created"]) > old for r in prov5["rows"]), \
        f"Eski проводки qolgan: {[r['created'] for r in prov5['rows']]} (1-o'tkazish {old})"
    assert got["nachisl"] == amount, f"Hisobot Итого начисления {got['nachisl']:,.0f}, kutilgan {amount:,} (bir marta)"


# ======================================================================================================================
# CODE-023: TC-KDR-BOK-009 (kashfiyot 15.11 X19, COWORK-012). TC bazada bo'lmagani uchun matn — COWORK-012 5-band.
# Tozalash (o'z yozuvlari): to'lov → Черновик → o'chirish; hisob → Отменить → o'chirish. Muvaffaqiyatsiz bo'lsa —
# ogohlantirish (print + Allure + warnings), jim yutilmaydi.
# ======================================================================================================================
A02_02_019 = "A02-02-019"
FILIAL = shard(PROFILE)["filial"]      # Организация (Toshkent / Buxoro)


def _warn(msg: str) -> None:
    print(f"[BOK-009] {msg}")
    allure.attach(msg, name="tozalash ogohlantirishi", attachment_type=allure.attachment_type.TEXT)
    warnings.warn(msg, stacklevel=2)


def _list_post_result(book: BookPage, name: str, action: str) -> tuple[str, str | None]:
    """Ro'yxat: qator → `action` → «Да». Qaytaradi: (tasdiq matni, xato oynasi matni yoki None).
    Bloklanishi KUTILGAN amal uchun — xato RuntimeError emas, qiymat. Tugma yo'q → RuntimeError."""
    acts = book.list_actions(name)
    if action not in acts:
        raise RuntimeError(f"«{name}»: «{action}» tugmasi yo'q, amallar {acts}")
    book.b.click_button(action)
    text = book.confirm("Да")
    for _ in range(10):
        book.page.wait_for_timeout(500)
        err = book.error_dialog_text()
        if err:
            book.close_error_dialog()
            return text, err
    return text, None


# CODE-081: variant B — joriy oy (COWORK-062, Lead hukmi 24.11). Kutilgan natija ikkalasida bir xil; B2 qo'shimcha:
# xato matnida Счет 6710, Организация (filial), С периода = hisob sanasi, Лицо = xodim.
@pytest.mark.parametrize("variant", ["kelajak", "joriy"])
@qase.id(28)  # TC-KDR-BOK-009
@title("TC-KDR-BOK-009: Kelajak oy (B: joriy oy) hisobi to'langach «Отменить» A02-02-019 bilan bloklanadi")
def test_kz_smoke_bok_009(kz_page, kz_server, kz_data, kz_employee, variant):
    tc("TC-KDR-BOK-009")
    base = kz_server["base_url"]
    book, pay = BookPage(kz_page, base), PaymentPage(kz_page, base)
    n = names(kz_data["d"], "BOK9" if variant == "kelajak" else "BOK9B")
    name, nom, oklad, amt = n["hisob"], n["tolov1"], BOK9["oklad"], BOK9["tolov"]
    today = datetime.date.today()
    if variant == "kelajak":
        month, year = today.month % 12 + 1, today.year + (today.month == 12)
    else:
        month, year = today.month, today.year

    with step(f"1 - Расчет {name}: Месяц {month:02d}.{year} ({variant}), {kz_employee} × {oklad:,} → Провести",
              expected="Проведено «Да»"):
        book_id = book.create_posted(SPR["oklad"]["id"], month, name, kz_employee, oklad, year=year)
        posted1 = book.list_row(name)["Проведено"]
    with step(f"2 - Выплата {nom}: {kz_employee} × {amt:,}, Выдано ✓ → «Завершить»", expected="Статус «Завершена»"):
        payment_id = pay.create(advance=False, oper_type_id=SPR["oylik"]["id"], nom=nom, kassa=ENV["kassa"],
                                employee=kz_employee, amount=amt, issued_date=f"{today:%d.%m.%Y}")
    with step(f"3 - ro'yxat → {name} → «Отменить» → «Да»", expected=f"xato {A02_02_019}; Проведено «Да» qoladi"):
        text3, err3 = _list_post_result(book, name, "Отменить")
        posted3 = book.list_row(name)["Проведено"]
        print(f"[BOK-009] posted1={posted1} payment_id={payment_id} «{text3}» err3={err3!r} posted3={posted3}")
        allure.attach(f"tasdiq: {text3}\nxato: {err3}\nПроведено: {posted3}", name="Отменить natijasi",
                      attachment_type=allure.attachment_type.TEXT)

    with step("Tozalash: to'lov → Черновик → o'chirish; hisob → Отменить → o'chirish (o'z yozuvlari)"):
        try:
            pay.change_status(payment_id, "Черновик")
            err = pay.delete_own_row(nom)
            if err is not None:
                _warn(f"to'lov {nom} o'chirilmadi: {err}")
            elif posted3 == "Да":
                _, err = _list_post_result(book, name, "Отменить")
                if err is not None:
                    _warn(f"hisob {name} to'lov o'chirilgach ham «Отменить» bo'lmadi: {err}")
            if book.list_row(name)["Проведено"] == "Нет":
                book.delete_own(book_id)
        except (RuntimeError, AssertionError, PlaywrightTimeout) as e:
            _warn(f"tozalash to'liq bajarilmadi (to'lov {nom}, hisob {name}): {type(e).__name__}: {e}")

    assert posted1 == "Да", f"Kelajak oy hisobi o'tkazilmadi: Проведено={posted1}"
    assert err3 is not None and A02_02_019 in err3, f"«Отменить» natijasi: {err3!r} (kutilgan {A02_02_019})"
    if variant == "joriy":      # B2 (COWORK-062): xato tafsilotlari
        want = {"Счет 6710": "6710", "Организация": FILIAL, "С периода": f"{today:%d.%m.%Y}", "Лицо": kz_employee}
        miss = {k: v for k, v in want.items() if v not in err3}
        assert not miss, f"A02-02-019 matnida yo'q: {miss}; xato: {err3!r}"
    assert posted3 == "Да", f"Bloklangan «Отменить»dan keyin Проведено={posted3} (kutilgan «Да»)"
