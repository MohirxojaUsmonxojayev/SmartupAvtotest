"""
TC-CB-5980 — «Накладная №5 (2018)» bosma shaklidagi «Предыдущая / Текущая / Общая задолженность» mijozning haqiqiy
qarziga mos keladi.

Jira: DEV-5980 (Customer Care, yaratilgan 20.10.2025, CLOSED) — mijozda «Накладные 2018» qarz bilan chop etilganda qarz
summasi noto'g'ri chiqqan.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/11_Заказы/test_cases.md (COWORK-041, 18.11 **Fail** → BUG-221).
BUG-221 (hali bor, 24.11 jonli: Баланс клиента 2 000 → nakladnoyda «Предыдущая» −2 000, «Общая» 12 000) — test
yiqilgan holda qoladi: xfail(strict=True). Bug tuzatilsa XPASS → strict FAILED (xfail olib tashlanadi).
Old shart (CODE-075-fix): testning o'z QA mijozi `<cb_prefix>5980 Mijoz` (Room - Yashnobod, faqat so'm; yo'q bo'lsa
test yaratadi, keyin saqlanib qoladi) — Cowork mijozi QA-CB-1811-5980 Mijoz'ga tegilmaydi. «Баланс клиента» da qarz
bo'lmasa test o'zi so'm qarzini yaratadi: arxiv zakaz TMS-1 × 1 (Sotish sum 10 000) → Доставлен → Архив (Cowork
kuzatuvi: faqat Архив zakaz qarz sifatida hisoblanadi). Qarz bor bo'lsa (oldingi run'lar) — qayta ishlatiladi.
Yozuvlar: QA mijoz (bir marta), kerak bo'lsa arxiv zakaz ТТН `<cb_prefix>5980-<HHMMSS>`, zakaz TMS-1 × 1
(Sotish sum 10 000) ТТН `<cb_prefix>5980-<HHMMSS>` («Новый»).
UI qadamlaridagi Playwright expect xatosi RuntimeError ga aylantiriladi — soxta XFAIL bo'lmasin (kadry CODE-006 kabi).
"""
import re

import allure
import pytest
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import ttn as make_ttn
from tests.xtrade.client_bugs._client import ensure_client, qa_client_name
from tests.xtrade.client_bugs._return_flow import archived_order
from tests.xtrade.client_bugs.pages.cb_order import CbOrder, num
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Заказы")]

FIELDS = ("Текущая задолженность", "Предыдущая задолженность", "Общая задолженность")


def _client_balance(o: CbOrder, client: str, *, empty_is_zero: bool = False) -> float:
    """1-qadam: Рабочая зона, Штат, Клиент → «Баланс клиента» bloki (qarz).
    `empty_is_zero` — faqat old shart uchun: yangi mijozda blokda faqat sarlavha (summa yo'q, jonli 24.11) → 0."""
    o.so._pick("Рабочая зона", D.ZONA)
    o.page.wait_for_timeout(1_500)
    o.so._pick("Штат", D.SHTAT)
    o.so._pick("Клиент", client)
    block = o.page.locator("main").get_by_text("Баланс клиента", exact=True).first.locator("xpath=ancestor::*[3]")
    o.page.wait_for_timeout(2_500)
    text = block.inner_text().replace(" ", " ")
    if empty_is_zero and text.strip() == "Баланс клиента":
        return 0.0
    m = re.search(r"Баланс клиента\s*\n\s*(-?[\d\s.,]+)", text)
    assert m, f"«Баланс клиента» o'qilmadi: {text!r}"
    return num(m.group(1))


def _invoice_values(text: str) -> dict:
    t = text.replace(" ", " ")
    out = {}
    for k in FIELDS:
        m = re.search(rf"{k}\t(-?[\d .,]+)", t)
        assert m, f"Накладная №5 da «{k}» yo'q"
        out[k] = num(m.group(1))
    m = re.search(r"К оплате:\s*(-?[\d .,]+)", t)
    assert m, "Накладная №5 da «К оплате» yo'q"
    out["К оплате"] = num(m.group(1))
    return out


@pytest.mark.cb_bug
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="BUG-221 / DEV-5980: «Накладная №5 (2018)» — «Предыдущая задолженность» manfiy (−qarz)")
@qase.id(123)  # TC-CB-5980
@title("TC-CB-5980 (DEV-5980): «Накладная №5 (2018)» — Предыдущая = mijoz qarzi, Общая = Предыдущая + К оплате")
def test_cb_5980_invoice5_previous_debt(auth, page: Page, server: dict, cb_prefix: str):
    o = CbOrder(page, server["base_url"])
    client = qa_client_name(cb_prefix, "5980")
    auth.switch_filial(server["default_filial"])
    try:
        with step(f"0 - Old shart: QA mijoz «{client}» va uning so'm qarzi (yo'q bo'lsa arxiv zakaz bilan yaratiladi)"):
            ensure_client(o.b, server["base_url"], client)
            o.open_create()
            debt0 = _client_balance(o, client, empty_is_zero=True)
            allure.attach(str(debt0), name="Баланс клиента (old shart)")
            if debt0 <= 0:
                o.close_without_save()
                arch = archived_order(o, make_ttn(cb_prefix, "5980"), qty=1, client=client, client_full=client)
                allure.attach(str(arch), name="qarz uchun arxiv zakaz")

        with step("1 - Yangi zakaz: QA mijoz → «Баланс клиента» (qarz) yozib olinadi"):
            ttn = make_ttn(cb_prefix, "5980")
            before = o.top_deal_id()
            o.open_create()
            debt = _client_balance(o, client)
            allure.attach(str(debt), name="Баланс клиента")
            if debt <= 0:
                raise RuntimeError(f"Old shart: «{client}» da so'm qarzi yo'q (Баланс клиента {debt}) — arxiv zakazdan "
                                   "keyin ham qarz paydo bo'lmadi")
            o.so._next()
            o.add(D.SKLAD, D.PRICE_TYPE_SUM, D.TMS1, 1)
            o.to_finish()
            o.save(D.PAYMENT_CASH, ttn)
            deal = o.new_order(before, client)["deal_id"]

        with step("2 - Zakaz belgilanadi → «Накладные» → «Накладная №5 (2018)» (yangi oyna)"):
            rep = o.print_form(deal, client, "Накладная №5 (2018)")
            try:
                text = rep.locator("body").inner_text()
            finally:
                rep.close()
            allure.attach(text, name="Накладная №5 (2018)")
            v = _invoice_values(text)
            allure.attach(str(v), name="qarz qiymatlari")
    except AssertionError as e:
        raise RuntimeError(f"UI/tayyorlash xatosi (BUG-221 assert'i emas): {e}") from e

    with step(f"3 - «Предыдущая задолженность» = {debt} (mijoz qarzi), «Общая» = Предыдущая + К оплате"):
        assert v["Предыдущая задолженность"] == debt, \
            f"«Предыдущая задолженность» {v['Предыдущая задолженность']} ≠ mijoz qarzi {debt} (BUG-221): {v}"
        assert v["Общая задолженность"] == v["Предыдущая задолженность"] + v["К оплате"], v
