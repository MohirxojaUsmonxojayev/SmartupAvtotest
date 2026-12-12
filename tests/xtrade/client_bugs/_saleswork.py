"""client_bugs — Saleswork (Kimberly-Clark) o'z shabloni va «Экспорт» (CODE-079 TC-CB-9915 dan ajratildi, CODE-082
TC-CB-9435 ham ishlatadi). Shablon `<cb_prefix>9915 K-C`: KimberlyClark, «Продуктовое направление» PG12, narx turi
kodlari QA1/QA2/QA3, «Использовать серийный номер как LOCALCODE» ✓, faqat LocalPOSes fayli.
"""
import io
import json
import zipfile

import allure
from playwright.sync_api import expect

from tests.xtrade.e2e_xarid_sotuv.pages._grid import click_row_button
from utils.base_page import BasePage

LIST = "/a2/trade/rep/integration/saleswork_template_list"
ADD = "/a2/trade/rep/integration/saleswork_template+add"
EXPORT = "/a2/trade/rep/integration/saleswork"
DIRECTION = "PG12"
PERIOD = ("01.10.2026", "31.10.2026")
FLAG = "Применять продуктовое направление к оборудованию в файле LocalPOSes"
OTHER_FILES = ("ParentCompanies", "Outlets", "ArchivedStocks", "InitStock", "Orders", "LocalProducts", "OutletDebts",
               "OutletPayForms", "PriceList", "SalOuts", "SalIns")


def save(b: BasePage, kind: str) -> dict:
    page = b.page
    with page.expect_response(lambda r: f"saleswork_template+{kind}$save" in r.url, timeout=60_000) as ri:
        page.get_by_role("button", name="Сохранить").first.click()
    assert ri.value.ok, f"shablon saqlanmadi: {ri.value.status} {ri.value.text()[:300]}"
    settings = json.loads(json.loads(ri.value.request.post_data)["settings"])
    allure.attach(str(settings), name=f"shablon sozlamalari ({kind})")
    return settings


def ensure_template(b: BasePage, base: str, name: str) -> None:
    page = b.page
    b.open_list_page(base + LIST)
    page.locator("main smt-data-table .smt-data-row").or_(page.get_by_text("Нет результатов")).first \
        .wait_for(timeout=30_000)
    page.wait_for_timeout(1_500)
    if page.locator("main smt-data-table").get_by_text(name, exact=True).count():
        return
    b.goto_retry(base + ADD)
    page.locator("main input[name='ng.form1.name']").wait_for(timeout=30_000)
    page.wait_for_timeout(2_000)
    page.locator("main input[name='ng.form1.name']").fill(name)
    b.select("Продуктовое направление", DIRECTION)
    page.locator("main").get_by_text("KimberlyClark", exact=True).first.click()
    page.locator("main input[name='ng.form1.ptc_action']").wait_for(timeout=15_000)
    for key, code in (("ptc_action", "QA1"), ("ptc_gift", "QA2"), ("ptc_return", "QA3")):
        page.locator(f"main input[name='ng.form1.{key}']").fill(code)
    b.checkbox("Использовать серийный номер как LOCALCODE", True)
    b.checkbox(FLAG, True)
    for f in OTHER_FILES:
        b.checkbox(f, False)
    b.checkbox("LocalPOSes", True)
    s = save(b, "add")
    assert (s["report_type"], s["file_local_poses"], s["kc_poses_product_filter"]) == ("KimberlyClark", "Y", "Y"), s
    print(f"[cb] 9915: shablon «{name}» yaratildi")


def set_flag(b: BasePage, base: str, name: str, on: bool) -> None:
    page = b.page
    b.open_list_page(base + LIST)
    with page.expect_response(lambda r: "saleswork_template+edit:model" in r.url, timeout=60_000) as ri:
        click_row_button(b, name, "Редактировать", exact=True)
    model = ri.value.json()[2]
    if (model.get("product_group_name"), model.get("report_type"), model.get("file_local_poses")) != \
            (DIRECTION, "KimberlyClark", "Y"):
        raise RuntimeError(f"Old shart (muhit): shablon «{name}» sozlamalari o'zgargan: {model}")
    page.locator("main input[name='ng.form1.name']").wait_for(timeout=30_000)
    page.wait_for_timeout(2_000)
    b.checkbox(FLAG, on)
    s = save(b, "edit")
    assert s["kc_poses_product_filter"] == ("Y" if on else "N"), f"bayroq saqlanmadi: {s}"


def export_xml(b: BasePage, base: str, name: str, tag: str, period: tuple[str, str] = PERIOD) -> bytes:
    """Saleswork «Экспорт» (davr `period`, shablon `name`) → zip → LocalPOSes.xml (bytes, Allure'ga ham)."""
    page = b.page
    b.goto_retry(base + EXPORT)
    page.get_by_role("button", name="Экспорт").first.wait_for(timeout=30_000)
    page.wait_for_timeout(2_000)
    dates = page.locator("main input[placeholder='Выберите дату']")
    for i, v in enumerate(period):
        d = dates.nth(i)
        d.click(); d.fill(v); d.press("Enter")
        page.keyboard.press("Escape"); page.wait_for_timeout(500)
        expect(d).to_have_value(v)
    b.select("Шаблон", name)
    with page.expect_download(timeout=120_000) as dl:
        page.get_by_role("button", name="Экспорт").first.click()
    data = open(dl.value.path(), "rb").read()
    allure.attach(data, name=f"sales_work.zip ({tag})", extension="zip")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert "LocalPOSes.xml" in z.namelist(), f"zip da LocalPOSes.xml yo'q: {z.namelist()}"
        xml = z.read("LocalPOSes.xml")
    allure.attach(xml, name=f"LocalPOSes.xml ({tag})", extension="xml")
    return xml
