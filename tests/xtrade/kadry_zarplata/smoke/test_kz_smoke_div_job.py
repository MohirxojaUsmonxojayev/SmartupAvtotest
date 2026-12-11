"""
Smoke — Отделы / Должности Кадры menyusidan (TC-KDR-DIV-001, TC-KDR-JOB-001; CODE-009).
TC: «Кадры и зарплата > Отделы» → /xtrade/a2/anor/mhr/division_list, «Кадры и зарплата > Должности» →
/xtrade/a2/anor/mhr/job_list — sahifa ochiladi (Справочники bilan bir xil sahifa). Route: docs/e2e/lokatorlar/07_kadry_zarplata.md.
Menyu orqali bosiladi (TC `nav`): yuqori menyu tugmasi → band (<a href*=route>, matni = band nomi). Tekshiruv: URL, sarlavha, xato oynasi yo'q,
forma so'rovlarida 4xx/5xx yo'q (ilova qobig'i BUG-197/198 so'rovlari chiqariladi — 00_pages_open dagi kabi).
"""
import re

import pytest
from playwright.sync_api import expect
from qase.pytest import qase

from utils.step import step, title

from ..pages.kz_base_page import KzListPage
from ._common import tc
from .test_kz_smoke_00_pages_open import SHELL_REQUESTS

CASES = [
    pytest.param("TC-KDR-DIV-001", "Отделы", "/a2/anor/mhr/division_list", marks=qase.id(81)),
    pytest.param("TC-KDR-JOB-001", "Должности", "/a2/anor/mhr/job_list", marks=qase.id(82)),
]


@pytest.mark.parametrize("tc_id,item,route", CASES, ids=["div", "job"])
@title("TC-KDR-DIV/JOB-001: Кадры menyusidan ochish")
def test_kz_smoke_div_job(kz_page, kz_server, kz_net, tc_id, item, route):
    tc(tc_id)
    page = KzListPage(kz_page, kz_server["base_url"])
    with step(f"1 - «Кадры и зарплата» > «{item}»", expected=f"«{item}» sahifasi ochiladi ({route})"):
        page.goto("/a2/trade/intro/dashboard", "header button:has-text('Кадры и зарплата')")
        kz_page.get_by_role("button", name="Кадры и зарплата", exact=True).first.click()
        link = kz_page.locator(f"a[href*='{route}']:visible").first
        expect(link).to_be_visible(timeout=15_000)
        href, text = link.get_attribute("href") or "", link.inner_text().strip()
        link.click()
        kz_page.wait_for_url(re.compile(re.escape(route.split("/")[-1])), timeout=45_000)
        expect(kz_page).to_have_title(re.compile(item), timeout=45_000)
        kz_page.locator("smt-cell-header").nth(1).wait_for(state="attached", timeout=45_000)
        kz_page.wait_for_timeout(1_500)
        err = page.error_dialog_text()
        form_errors = [e for e in kz_net if not e[1].split("?")[0].endswith(SHELL_REQUESTS)]
        print(f"[{tc_id}] band={text!r}, href={href}, url={kz_page.url}, title={kz_page.title()!r}, xato={err}, so'rov={form_errors}")
    assert text == item, f"Menyu bandi matni={text!r}, kutilgan «{item}»"
    assert err is None, f"Xato oynasi: {err}"
    assert not form_errors, f"So'rov xatolari: {form_errors}"
