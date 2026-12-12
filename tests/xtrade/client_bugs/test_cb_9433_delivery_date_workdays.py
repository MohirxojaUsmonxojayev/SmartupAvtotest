"""
TC-CB-9433 — zakaz yaratishda «Дата отгрузки» avtomatik hisobi ish kunlari sozlamasiga mos: dam olish kuniga tushmaydi
va ish kunini o'tkazib yubormaydi.

Jira: DEV-9433 (Customer Care, yaratilgan 28.07.2026, CLOSED) — mijozda shanba kungi zakazning yetkazish sanasi birinchi
ish kuniga emas, dam olish kuniga qo'yilgan.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/11_Заказы/test_cases.md (COWORK-018, 16.11 **Fail** → BUG-217).
BUG-217 (hali bor, 25.11 jonli: «Дата заказа» 20.11.2026 juma → «Дата отгрузки» 22.11.2026 yakshanba) — test yiqilgan
holda qoladi: xfail(strict=True). Bug tuzatilsa XPASS → strict FAILED (xfail olib tashlanadi).
Sozlama (faqat ko'rish, TC 0-qadam, 16.11): 6 kunlik hafta (dushanba–shanba), «Количество дней от даты заказа до даты
доставки» = 2. Sozlama UI'da o'qilmaydi — kalibrovka: 18.11 (chorshanba) → 20.11 bo'lmasa sozlama o'zgargan (RuntimeError,
bug emas). Zakaz saqlanmaydi (yozuv yo'q).
UI qadamlaridagi Playwright expect xatosi RuntimeError ga aylantiriladi — soxta XFAIL bo'lmasin.
Sana kalendar orqali tanlanadi: maydonga yozish (fill/Tab) «Дата отгрузки» ni qayta hisoblatmaydi yoki oldingi
qiymat bilan hisoblaydi (25.11 jonli) — foydalanuvchi kabi kalendardagi belgilangan kun bosiladi.
"""
import re

import allure
import pytest
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs.pages.cb_order import CbOrder
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Заказы")]

# (Дата заказа, kutilgan Дата отгрузки) — 6 kunlik hafta, +2 kun (TC 1–5-qadam)
CASES = (
    ("18.11.2026", "20.11.2026"),   # chorshanba → juma
    ("19.11.2026", "21.11.2026"),   # payshanba → shanba (ish kuni)
    ("20.11.2026", "23.11.2026"),   # juma → 22.11 yakshanba → dushanba
    ("21.11.2026", "23.11.2026"),   # shanba → dushanba
    ("22.11.2026", "24.11.2026"),   # yakshanba → seshanba
)


def _set_order_date(o: CbOrder, value: str) -> str:
    """«Дата заказа» ga `value` yoziladi (kalendar shu oyga o'tadi) → kalendarda belgilangan kun bosiladi →
    «Дата отгрузки» qiymati qaytariladi."""
    el = o.b.control("Дата заказа").locator("input").first
    el.click()
    el.press("ControlOrMeta+A")
    el.press("Backspace")
    el.press_sequentially(value, delay=40)
    o.page.wait_for_timeout(800)
    pane = o.page.locator(".cdk-overlay-pane").last
    day = str(int(value[:2]))
    btn = pane.locator("[data-testid=smt-calendar-day].bg-blue-light-600").filter(
        has_text=re.compile(rf"^\s*{day}\s*$"))
    if btn.count() != 1:
        raise RuntimeError(f"Kalendarda belgilangan kun «{day}» topilmadi ({btn.count()} ta) — sana {value}")
    btn.click()
    o.page.wait_for_timeout(2_500)
    got = el.input_value()
    if not got.startswith(value):
        raise RuntimeError(f"«Дата заказа» {value} qo'yilmadi: {got!r}")
    return o.b.control("Дата отгрузки").locator("input").first.input_value().strip()


@pytest.mark.cb_bug
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="BUG-217 / DEV-9433: juma zakazi «Дата отгрузки» yakshanbaga tushadi (6 kunlik hafta, +2)")
@qase.id(107)  # TC-CB-9433
@title("TC-CB-9433 (DEV-9433): «Дата отгрузки» — dam olish kuniga tushmaydi (6 kunlik hafta, +2 kun)")
def test_cb_9433_delivery_date_workdays(auth, page: Page, server: dict):
    o = CbOrder(page, server["base_url"])
    auth.switch_filial(server["default_filial"])
    got: dict[str, str] = {}

    try:
        with step("1 - Заказы → «Создать»: «Дата заказа» 18.11.2026 (chorshanba) → «Дата отгрузки» 20.11.2026 (kalibrovka)"):
            o.open_create()
            got[CASES[0][0]] = _set_order_date(o, CASES[0][0])
            if got[CASES[0][0]] != CASES[0][1]:
                raise RuntimeError(f"Muhit: 18.11.2026 → «Дата отгрузки» {got[CASES[0][0]]} (kutilgan 20.11.2026) — "
                                   "«Настройки системы» (6 kunlik hafta, +2 kun) o'zgargan; TC kutilgan sanalari qayta "
                                   "hisoblanishi kerak")

        for i, (d, _exp) in enumerate(CASES[1:], start=2):
            with step(f"{i} - «Дата заказа» = {d} → «Дата отгрузки»"):
                got[d] = _set_order_date(o, d)
        allure.attach(str(got), name="Дата заказа → Дата отгрузки")

        with step("6 - «Закрыть» → «Да» (zakaz saqlanmaydi)"):
            o.close_without_save()
    except AssertionError as e:
        raise RuntimeError(f"UI xatosi (BUG-217 assert'i emas): {e}") from e

    with step("Natija: har sana TC'dagi ish kuniga teng (dam olish kuniga tushmaydi)"):
        wrong = {d: (got[d], exp) for d, exp in CASES if got[d] != exp}
        assert not wrong, f"«Дата отгрузки» noto'g'ri (olingan, kutilgan) (BUG-217): {wrong}"
