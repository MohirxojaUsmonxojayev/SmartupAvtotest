"""
TC-CB-2154 — Mijoz uchun ketma-ket ikkita yangi «Договор» yaratish «dup val on index» (ORA-20999) xatosisiz saqlanadi.

Jira: DEV-2154 (Customer Care, yaratilgan 22.04.2024, CLOSED) — yuridik shaxsga shartnoma yaratishda mavjud bo'lmagan
dublikat uchun ORA-20999 (mkf_contracts dup val) chiqqan.
TC: SmartUp_QA/Regression/Test_caselar/04_Справочники/15_Юридические лица/test_cases.md (COWORK-033, 17.11 Pass).
Yozuvlar: 2 ta shartnoma `<cb_prefix><DDMM>-2154-<HHMMSS>-1/-2` (Физическое лицо = QA-E2E Mijoz3010 Testovich,
Узбекский сум, Основной «нет», Активный) — har run o'z shartnomalari.
Jonli (s0, 26.11.2026): «Номер» yozilganda «Название» avtomatik «Договор № … от …» bo'ladi (Cowork kuzatuvi) —
«Название» «Номер» dan KEYIN tozalab yoziladi. Ro'yxat hisoblagichi «50/206» (jami) bo'yicha +1 tekshiriladi.
"""
import datetime
import re

import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Договоры")]

LIST = "/a2/anor/mkf/contract_list"
ADD = "/a2/anor/mkf/contract+add?table_name_contract=MKF_CONTRACTS"
CURRENCY = "Узбекский сум"
BAD = ("Ошибка", "ORA-", "dup val")


def _total(b: BasePage, base: str) -> int:
    b.open_list_page(base + LIST)
    b.page.locator("main smt-data-table .smt-data-row").first.wait_for(timeout=30_000)
    b.page.wait_for_timeout(1_500)
    txt = b.page.get_by_role("button", name="Строк на странице").first.inner_text()
    return int(txt.split("/")[1])


def _create(b: BasePage, base: str, number: str) -> None:
    page = b.page
    b.goto_retry(base + ADD)
    b.expect_form_open("создани")
    page.wait_for_timeout(2_000)
    b.input(label="Номер", value=number, expect_value=number, press_tab=True)
    page.wait_for_timeout(800)
    b.input(label="Название", value=number, expect_value=number)
    page.locator("main").get_by_text("Физическое лицо", exact=True).first.click()
    page.wait_for_timeout(1_000)
    person = page.locator("smt-control").filter(      # radio «Физическое лицо» ham smt-control — select'da «*» bor
        has=page.locator("label", has_text=re.compile(r"^\s*Физическое лицо\s*\*\s*$"))).first
    b.select_field(person, D.CLIENT_A_FULL, search=D.CLIENT_A, exact=False)
    b.select("Валюта", CURRENCY, search="Узбек", exact=False)
    page.wait_for_timeout(500)
    b.save()
    b.confirm_yes_if_any(timeout=5_000)
    page.wait_for_timeout(2_500)
    errs = [t for t in page.locator("[role=dialog]:visible").all_inner_texts() if any(x in t for x in BAD)]
    assert not errs, f"shartnoma «{number}» saqlanmadi: {errs}"
    expect(page.get_by_role("button", name="Сохранить", exact=True)).to_have_count(0, timeout=30_000)


def _row(b: BasePage, number: str) -> dict:
    row = b.search_list_row(number).locator("xpath=ancestor-or-self::*[contains(@class,'smt-data-row')][1]")
    return row.evaluate("r=>Object.fromEntries([...r.querySelectorAll('[data-smt-col-key]')].map(c=>"
                        "[c.getAttribute('data-smt-col-key'),c.textContent.trim()]))")


@qase.id(165)  # TC-CB-2154
@title("TC-CB-2154 (DEV-2154): ketma-ket 2 ta «Договор» dublikat xatosisiz saqlanadi")
def test_cb_2154_contract_sequential_create(auth, page: Page, server: dict, cb_prefix: str):
    b = BasePage(page)
    base = server["base_url"]
    now = datetime.datetime.now()
    stem = f"{cb_prefix}{now:%d%m}-2154-{now:%H%M%S}"
    auth.switch_filial(server["default_filial"])
    start = _total(b, base)

    for n in (1, 2):
        number = f"{stem}-{n}"
        with step(f"{n} - «Создать»: Номер/Название {number}, Физическое лицо {D.CLIENT_A_FULL}, {CURRENCY} → "
                  f"«Сохранить»: xatosiz, ro'yxatda qator (Основной «Нет», Активный), jami +{n}"):
            _create(b, base, number)
            total = _total(b, base)
            assert total == start + n, f"ro'yxat jami {start} → {total} (kutilgan +{n})"
            r = _row(b, number)
            allure.attach(str(r), name=f"shartnoma {n}")
            assert r.get("name") == number and r.get("person_name", "").startswith(D.CLIENT_A), r
            assert r.get("state_name") == "Активный" and r.get("is_main_name") == "Нет", r
