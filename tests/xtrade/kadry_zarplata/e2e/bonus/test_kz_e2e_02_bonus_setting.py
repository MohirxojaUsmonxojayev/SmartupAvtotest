"""
E2E-02 — Настройка бонусной системы: Роль Торговый представитель, KPI = E2E-01 dagi, Сумма бонуса 1 000,
Методика Линейная (50–100 %), Матрица штатов → faqat QA-KZ-AT-Shtat → Сохранить.
Assert (tasdiqlangan): saqlandi (xato oynasi yo'q), ro'yxatda «ИД настройки» bor.
"""
from qase.pytest import qase

from utils.step import step, title

from ...data import AT, E2E, KPI, names
from ...pages.bonus_page import BonusPage


@qase.id(201)  # TC-KDR-E2E-A, qadam 02
@title("E2E-02: Настройка бонусной системы — 1 000, Линейный, Матрица штатов → QA-KZ-AT-Shtat")
def test_kz_e2e_02_bonus_setting(kz_page, kz_server, kz_data, chain, chain_attach):
    bonus = BonusPage(kz_page, kz_server["base_url"])
    name = names(kz_data["d"], "E2E")["bonus"]
    kpi = chain["kpi_name"]

    with step(f"1 - «Создать» {name}: {KPI['role']}, KPI {kpi}, {E2E['bonus']}, Линейная {E2E['bonus_min']}–{E2E['bonus_max']} %, "
              f"Матрица → {AT['shtat']} → Сохранить", expected="saqlandi, xato yo'q"):
        setting_id = bonus.create_setting(name, KPI["role"], kpi, AT["shtat"], E2E["bonus"],
                                          E2E["bonus_min"], E2E["bonus_max"])
        chain.update(bonus_name=name, bonus_setting_id=setting_id)
        print(f"[E2E-02] bonus sozlamasi {name}, ИД {setting_id}")

    assert setting_id > 0
