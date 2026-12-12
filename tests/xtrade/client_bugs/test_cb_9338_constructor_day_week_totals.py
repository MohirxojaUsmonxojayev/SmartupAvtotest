"""
TC-CB-9338 — Конструктор отчётов по продажам: «Дата доставки» kunlik va haftalik guruhlash — davr yig'indilari va
ИТОГО bir xil; bitta kun filtri ИТОГО = shu kunning kunlik qiymati.

Jira: DEV-9338 (Customer Care, yaratilgan 23.07.2026, CLOSED) — sana bo'yicha va hafta/oy bo'yicha filtrlashda turli natija.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/21_Конструктор отчётов по продажам/test_cases.md (COWORK-034, 20.11 Pass).
Faqat o'qish: standart filtrlar (Тип ТМЦ = Товар, Статус = Архив), o'tgan davr 01.11.2026–20.11.2026 (20.11 Cowork:
kunlik ИТОГО 19 418 440 = haftalik 7 500 000 + 5 720 000 + 6 198 440). Tekshiruv invariant — ma'lumotga bog'liq emas
(o'tgan davr arxiv zakazlari o'zgarsa ham kunlik = haftalik). Hisobot iframe'da (`…:run?`).
"""
import re
from datetime import datetime

import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import _constructor as C
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Конструктор отчётов по продажам")]

PERIOD = ("01.11.2026", "20.11.2026")
FIELD = "Дата доставки"
DATE_RE = re.compile(r"\d{2}\.\d{2}\.\d{4}")


def _d(s: str):
    return datetime.strptime(s, "%d.%m.%Y").date()


def _run(b: BasePage, base: str, period: tuple[str, str], week: bool) -> tuple[dict[str, float], float]:
    C.open_constructor(b, base, period)
    C.to_zone(b.page, FIELD, "Строка")
    if week:
        C.field_period(b.page, FIELD, "Неделя")
    head, body = C.preview_rows(b.page)
    allure.attach("\n".join(" ¦ ".join(r) for r in [head, *body]), name=f"{period} — {'hafta' if week else 'kun'}")
    return C.totals(head, body)


@qase.id(139)  # TC-CB-9338
@title("TC-CB-9338 (DEV-9338): Конструктор — «Дата доставки» kunlik va haftalik summalar bir xil")
def test_cb_9338_constructor_day_week_totals(auth, page: Page, server: dict):
    b = BasePage(page)
    base = server["base_url"]
    auth.switch_filial(server["default_filial"])

    with step(f"1 - «{FIELD}» → «Строки», {PERIOD[0]}–{PERIOD[1]} → «Просмотр»: kunlik qatorlar, ИТОГО = Σ kunlar"):
        days, day_total = _run(b, base, PERIOD, week=False)
        if not days:
            raise RuntimeError(f"Old shart: {PERIOD} da Архив sotuvlari yo'q")
        assert round(sum(days.values()), 2) == day_total, f"kunlar yig'indisi {sum(days.values())} ≠ ИТОГО {day_total}"
        daily = {_d(DATE_RE.search(k).group()): v for k, v in days.items() if DATE_RE.search(k)}
        assert len(daily) == len(days), f"kunlik qator nomlarida sana yo'q: {list(days)}"

    with step("2 - ⇄ «Тип периода» = «Неделя» → «Просмотр»: har hafta = shu kunlar yig'indisi, ИТОГО o'zgarmaydi"):
        weeks, week_total = _run(b, base, PERIOD, week=True)
        print("[cb9338] haftalar:", weeks)
        assert week_total == day_total, f"haftalik ИТОГО {week_total} ≠ kunlik ИТОГО {day_total}"
        assert len(weeks) < len(days) or len(days) == 1, f"haftalik guruhlanmadi: {list(weeks)}"
        for name, value in weeks.items():
            ds = [_d(x) for x in DATE_RE.findall(name)]
            if len(ds) != 2:
                continue        # hafta nomi sana oralig'isiz bo'lsa — faqat ИТОГО tekshiriladi
            exp = round(sum(v for d, v in daily.items() if ds[0] <= d <= ds[1]), 2)
            assert value == exp, f"hafta «{name}» = {value} ≠ kunlar yig'indisi {exp}"

    with step("3 - Filtr bitta kunga qisqartiriladi → ИТОГО = 1-qadamdagi shu kun qiymati"):
        day, value = max(daily.items(), key=lambda kv: kv[1])
        one = f"{day:%d.%m.%Y}"
        _, one_total = _run(b, base, (one, one), week=False)
        assert one_total == value, f"{one}: ИТОГО {one_total} ≠ kunlik {value}"
