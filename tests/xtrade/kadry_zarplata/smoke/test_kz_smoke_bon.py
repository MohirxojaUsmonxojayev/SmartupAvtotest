"""
Smoke — Бонусная система (TC-KDR-BON-002…004; COWORK-005: 004 mos, 002 KDR-004, 003 BUG-201).
BON-005 (CODE-018): o'z КПЭ + sozlama (AT shtat), Цель Факт'dan — 75 % / 49 % / 150 %; Утвердить yo'q (K-3);
oxirida o'z sozlamasi va КПЭ o'chiriladi (CODE-020), Факт = 0 bo'lsa skip.
"""
import datetime

from qase.pytest import qase

from utils.step import step, title

from .._kpi_bonus import KpiBonus
from ..data import AT, B05, names
from ..known_bug import known_bug
from ..pages.bonus_page import BonusPage
from ..pages.kpi_plan_page import month_label
from ._common import i18n_status, missing, tc

FORM = ["Название *", "Месяц *", "Роль *"]
GRID = ["Название КПЭ", "Описание", "Сумма бонуса (100% выполнение)", "Максимальный бонус", "Методика расчёта"]
RESULT = ["Штат", "Пользователь", "Роль", "Месяц", "Сумма бонуса при 100% выполнении", "Максимальная сумма бонуса",
          "Сумма бонуса к оплате", "Количество показателей"]


def _create(bon: BonusPage):
    bon.open()
    bon.b.click_button("Создать")
    bon.b.expect_form_open("Настройка бонусной системы по штатам (создание)")
    bon.page.wait_for_timeout(1_500)


@known_bug("QAERR-T18-021")
@qase.id(43)  # TC-KDR-BON-002
@title("TC-KDR-BON-002: Yaratish formasi: maydonlar, i18n robot_bonus_setting.json 200")
def test_kz_smoke_bon_002(kz_page, kz_server, kz_i18n):
    tc("TC-KDR-BON-002")
    bon = BonusPage(kz_page, kz_server["base_url"])
    with step("1 - «Создать»", expected="«Настройка бонусной системы по штатам (создание)»"):
        _create(bon)
    with step("2 - Maydonlar va jadval ustunlari", expected=", ".join(FORM + GRID)):
        miss = missing(FORM, bon.form_labels())
        cols = [h.strip() for h in kz_page.locator("main smt-cell-header").all_inner_texts() if h.strip()]
        miss += missing(GRID, cols)
    with step("3 - GET …/i18n/…/mkpi/robot_bonus_setting.json", expected="200"):
        st = i18n_status(kz_i18n, "/mkpi/robot_bonus_setting.json")
    assert not miss, f"Yo'q: {miss}"
    assert st == [200], f"robot_bonus_setting.json status: {st}"


@known_bug("QAERR-T18-016")
@qase.id(44)  # TC-KDR-BON-003
@title("TC-KDR-BON-003: Validatsiya: bo'sh saqlash — Название *, Роль * belgilanadi")
def test_kz_smoke_bon_003(kz_page, kz_server, kz_data):
    tc("TC-KDR-BON-003")
    bon = BonusPage(kz_page, kz_server["base_url"])
    t = datetime.date.today()
    with step("1 - «Создать»", expected=f"Месяц = {month_label(t.year, t.month)}"):
        _create(bon)
        month = bon.b.control("Месяц").inner_text().replace("Месяц", "").replace("*", "").strip()
    url = kz_page.url
    with step("2 - «Сохранить» (bo'sh)", expected="Название *, Роль * qizil; yozuv yaratilmaydi"):
        bon.b.click_button("Сохранить")
        kz_page.wait_for_timeout(1_500)
        red1 = bon.red_fields()
    with step("3 - Название → «Сохранить»", expected="Роль * qizil"):
        bon.b.input(label="Название", value=names(kz_data["d"], "BON3")["bonus"])
        bon.b.click_button("Сохранить")
        kz_page.wait_for_timeout(1_500)
        red2 = bon.red_fields()
        print(f"[BON-003] Месяц={month!r}, bo'sh={red1}, nom bilan={red2}, url={kz_page.url == url}")
    assert month == month_label(t.year, t.month), f"Месяц={month!r}"
    assert kz_page.url == url, "Forma yopildi (yozuv yaratilgan bo'lishi mumkin)"
    assert {"Название *", "Роль *"} <= set(red1), f"Bo'sh saqlashda qizil: {red1}"
    assert "Роль *" in red2, f"Название to'ldirilgach qizil: {red2}"


@qase.id(45)  # TC-KDR-BON-004
@title("TC-KDR-BON-004: «Результат бонусной системы» tabi ustunlari")
def test_kz_smoke_bon_004(kz_page, kz_server):
    tc("TC-KDR-BON-004")
    bon = BonusPage(kz_page, kz_server["base_url"])
    with step("1 - «Результат бонусной системы»", expected=", ".join(RESULT)):
        bon.open_results()
        cols = [h.strip() for h in kz_page.locator("smt-data-table smt-cell-header:visible").all_inner_texts() if h.strip()]
        err = bon.error_dialog_text()
    assert err is None, f"Xato: {err}"
    assert not missing(RESULT, cols), f"Ustunlar: {cols}"


# ======================================================================================================================
# CODE-018: TC-KDR-BON-005 (kashfiyot 14.11, COWORK-010) — KPI bonus chegarasi; 50 % chegarasi — QAERR-T18-026 (BUG-208)
# ======================================================================================================================
@qase.id(46)  # TC-KDR-BON-005
@title("TC-KDR-BON-005: KPI bonus chegarasi — 75 % → к оплате 75 %, 49 % → 0, 150 % → max (100 %)")
def test_kz_smoke_bon_005(kz_page, kz_server, kz_data):
    tc("TC-KDR-BON-005")
    kb = KpiBonus(kz_page, kz_server["base_url"], kz_data["d"], "B05")
    bonus = B05["bonus"]
    try:
        with step(f"Tayyorlash: КПЭ {kb.kpi_name} ({AT['shtat']}, Цель sekin) + sozlama {kb.bonus_name} "
                  f"({bonus:,}, Линейная {B05['min']}–{B05['max']} %) → Результат «Обновить»: Факт"):
            kb.setup()
            fact = kb.fact()
        res = {}
        for pct in (75, 49, 150):
            goal = kb.goal_for(fact, pct)
            want = 0 if pct < B05["min"] else round(bonus * min(pct, B05["max"]) / 100)
            with step(f"Цель {goal:,} (Факт {fact:,.0f} → {pct} %) → «Сохранить» → Результат «Обновить»",
                      expected=f"Выполнение {pct} %, к оплате {want:,}"):
                res[pct] = (kb.measure(goal), want)
    finally:
        with step(f"Tozalash: o'z sozlamasi {kb.bonus_name} va КПЭ {kb.kpi_name} o'chiriladi (bo'lmasa — park, ogohlantirish)"):
            kb.cleanup()
    bad = {p: (r["pct_text"], r["pay"], want) for p, (r, want) in res.items()
           if round(r["pct"]) != p or r["pay"] != want}
    assert not bad, f"Выполнение / к оплате mos emas {{%: (ekran, to'lov, kutilgan)}}: {bad}"
