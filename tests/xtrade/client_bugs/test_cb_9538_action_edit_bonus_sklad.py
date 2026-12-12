"""
TC-CB-9538 — Aksiyani «Изменить» bilan ochish va «Бонусный склад» ro'yxatini ochish «result of string concatenation
is too long» xatosisiz.

Jira: DEV-9538 (Customer Care, yaratilgan 05.08.2026, CLOSED) — mijoz serverida tahrir va bonus ombori tanlashda xato.
TC: SmartUp_QA/Regression/Test_caselar/04_Справочники/22_Акции/test_cases.md (COWORK-027/030, 16–17.11 Pass).
Old shart: Cowork QA aksiyasi `data.ACTION_9538_ID` (QA-CB-1611-6979, ИД 258617) — faqat ochiladi, SAQLANMAYDI.
Yangi aksiya formasi ham saqlanmaydi. Yozuv yo'q.
"""
import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs.pages.cb_action import CbAction
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Акции")]

EDIT_PATH = "/a2/anor/mcg/action+edit?action_id={}"
BAD = ("Ошибка", "ORA-", "concatenation")


def _errors(page: Page) -> list[str]:
    return [t for t in page.locator("[role=dialog]:visible, .cdk-overlay-pane:visible").all_inner_texts()
            if any(x in t for x in BAD)]


def _sklad_options(act: CbAction) -> list[str]:
    """«Бонусный склад» ni ochadi (qidiruvsiz) → variantlar matni; ro'yxat yopiladi."""
    page = act.page
    inp = act.b.control("Бонусный склад").locator("input").first
    inp.click(); inp.fill("")                     # TC: maydon tozalanadi → ro'yxat ochiladi
    page.wait_for_timeout(1_500)
    pane = page.locator(".cdk-overlay-pane:visible").last
    if not pane.count():
        inp.press("ArrowDown")
    expect(pane).not_to_have_text("", timeout=20_000)
    page.wait_for_timeout(2_000)
    opts = [t.strip() for t in pane.inner_text().split("\n") if t.strip()]
    inp.fill(D.SKLAD)                             # ro'yxat 10 talab sahifalanadi — WH-Yashnobod qidiruv bilan
    page.wait_for_timeout(2_000)
    opts += [t.strip() for t in page.locator(".cdk-overlay-pane:visible").last.inner_text().split("\n") if t.strip()]
    errs = _errors(page)
    page.keyboard.press("Escape")
    page.wait_for_timeout(500)
    assert not errs, f"«Бонусный склад» ochilganda xato: {errs}"
    return opts


@qase.id(168)  # TC-CB-9538
@title("TC-CB-9538 (DEV-9538): aksiya «Изменить» va «Бонусный склад» ro'yxati xatosiz")
def test_cb_9538_action_edit_bonus_sklad(auth, page: Page, server: dict):
    act = CbAction(page, server["base_url"])
    auth.switch_filial(server["default_filial"])

    with step(f"1 - QA aksiya (ИД {D.ACTION_9538_ID}) «Изменить» → forma xatosiz ochiladi"):
        act.b.goto_retry(server["base_url"] + EDIT_PATH.format(D.ACTION_9538_ID))
        act.b.expect_form_open()
        expect(page.get_by_role("button", name="Далее", exact=True).first).to_be_visible(timeout=30_000)
        page.wait_for_timeout(2_000)
        assert not _errors(page), _errors(page)
        cur = act.b.control("Бонусный склад").locator("input").first.input_value()
        assert cur == D.SKLAD, f"«Бонусный склад» = «{cur}» — aksiya ma'lumoti yuklanmadi"

    with step("2 - «Бонусный склад» ro'yxati: omborlar (WH-Yashnobod bor), xato yo'q"):
        opts = _sklad_options(act)
        allure.attach("\n".join(opts), name="Бонусный склад (tahrir)")
        assert any(D.SKLAD in o for o in opts), f"«{D.SKLAD}» ro'yxatda yo'q: {opts}"
        act.close_without_save()

    with step("3 - Yangi aksiya: «Рабочие зоны» → «Бонусный склад» ro'yxati xatosiz (saqlanmaydi)"):
        act.open_create()
        act.b.multiselect("Рабочие зоны", D.ZONA)
        page.wait_for_timeout(1_000)
        opts = _sklad_options(act)
        allure.attach("\n".join(opts), name="Бонусный склад (yangi)")
        assert any(D.SKLAD in o for o in opts), f"«{D.SKLAD}» ro'yxatda yo'q: {opts}"
        act.close_without_save()
