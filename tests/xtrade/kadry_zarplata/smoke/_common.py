"""Smoke (CODE-008) umumiy yordamchilar. Kutilgan natijalar — TC'dan (Test_caselar_json_hammasi.json, COWORK-005 tasdig'i)."""
import datetime

import allure

RU_MONTHS = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август", "Сентябрь", "Октябрь",
             "Ноябрь", "Декабрь"]


def month_pair(today: datetime.date) -> tuple[tuple[int, int], tuple[int, int]]:
    """REP-004 (CODE-016): ketma-ket oylar ((yil, oy) N, (yil, oy) N+1) — N+1 = joriy oy, N = oldingi oy;
    yanvarda N = o'tgan yil dekabri (picker'da yil strelkasi bor)."""
    y, m = today.year, today.month
    return ((y - 1, 12) if m == 1 else (y, m - 1)), (y, m)


def tc(tc_id: str) -> None:
    allure.dynamic.label("tc", tc_id)


def missing(expected: list[str], actual: list[str]) -> list[str]:
    return [e for e in expected if e not in actual]


def today() -> str:
    return f"{datetime.date.today():%d.%m.%Y}"


def i18n_status(seen: list[tuple[int, str]], suffix: str) -> list[int]:
    """Yuklangan i18n fayllari orasida `suffix` (masalan «mhr/employee+add.json») bilan tugaganlarining statuslari."""
    return [s for s, path in seen if path.endswith(suffix)]
