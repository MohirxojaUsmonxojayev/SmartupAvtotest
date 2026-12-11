"""
E2E-05 — Результат бонусной системы → QA-KZ-AT-Shtat (joriy oy) qatorini ochish → «Обновить» (natija avtomatik
yangilanmaydi — T18_javob_4 kpi_zanjir 7). Assert (tasdiqlangan, Цель 10 000 to'g'ri saqlangani uchun):
Факт − Факт_oldin (03-qadam bazasi) = 10 000, Цель 10 000, Выполнение = Факт / Цель × 100 (oyning 1-run'ida 100 %),
Сумма бонуса к оплате 1 000 (Линейная 50–100 %, ≥ 100 % → to'liq bonus).
CODE-010: zanjir har run'da yuradi — Факт oyning barcha QA-KZ-AT-Shtat buyurtmalarini yig'adi, shuning uchun absolyut
10 000 emas, farq tekshiriladi. Qator jami «Сумма бонуса к оплате» (oyning barcha sozlamalari) 06 uchun saqlanadi.
"""
import allure

from qase.pytest import qase

from utils.step import step, title

from ...data import AT, E2E, ORDER
from ...pages.bonus_page import BonusPage
from ...pages.kz_base_page import num


@qase.id(201)  # TC-KDR-E2E-A, qadam 05
@title("E2E-05: Результат → Обновить — Факт +10 000, Цель 10 000, Выполнение = Факт/Цель, к оплате 1 000")
def test_kz_e2e_05_bonus_result(kz_page, kz_server, chain, chain_attach):
    bonus = BonusPage(kz_page, kz_server["base_url"])
    total = ORDER["qty"] * ORDER["price"]
    with step(f"1 - Результат → {AT['shtat']} / {chain['month']} → ochish → «Обновить»"):
        d = bonus.result_detail(AT["shtat"], chain["month"], chain["kpi_name"], refresh=True)
        allure.attach(str(d), name="natija", attachment_type=allure.attachment_type.TEXT)
        print(f"[E2E-05] {d}")
    with step(f"2 - Результат ro'yxati: {AT['shtat']} / {chain['month']} qatori «Сумма бонуса к оплате» (06 uchun)"):
        row = bonus.result_list_values(AT["shtat"], chain["month"])
        chain["result_row_to_pay"] = num(row["Сумма бонуса к оплате"])
        allure.attach(str(row), name="Результат qatori", attachment_type=allure.attachment_type.TEXT)
        print(f"[E2E-05] Результат qatori: {row}")
    got = {k: num(d[k].replace("%", "")) for k in ("Факт", "Цель", "Выполнение (%)", "Сумма бонуса к оплате")}
    chain["bonus_to_pay"] = got["Сумма бонуса к оплате"]
    before = chain["result_fact_before"]
    want_pct = round((before + total) / E2E["kpi_cel"] * 100)
    assert got["Факт"] - before == total, f"Факт {got['Факт']:,.0f} − baza {before:,.0f} ≠ {total:,} (natija {got})"
    assert got["Цель"] == E2E["kpi_cel"], f"Цель={got['Цель']:,.0f}, kutilgan {E2E['kpi_cel']:,}"
    assert round(got["Выполнение (%)"]) == want_pct, f"Выполнение={got['Выполнение (%)']}, kutilgan {want_pct} (Факт/Цель)"
    assert got["Сумма бонуса к оплате"] == E2E["bonus"], f"к оплате={got['Сумма бонуса к оплате']:,.0f}, kutilgan {E2E['bonus']:,}"
