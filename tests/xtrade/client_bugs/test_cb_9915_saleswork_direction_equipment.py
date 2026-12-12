"""
TC-CB-9915 — Saleswork (Kimberly-Clark): «Продуктовое направление» filtri «Оборудование» (LocalPOSes.xml) ga ham
qo'llanadi.

Jira: DEV-9915 (Customer Care, yaratilgan 07.09.2026, CLOSED) — filtr «Товар» uchun ishlagan, jihozlar uchun e'tiborsiz.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/20_Saleswork/test_cases.md (COWORK-034, 20.11 takrorlanmadi).
Mokhir ruxsati (24.11): QA Saleswork shabloniga avtotest.

Yozuv: testning o'z shabloni `<cb_prefix>9915 K-C` (Шаблоны SalesWorks; yo'q bo'lsa yaratiladi, keyin qayta
ishlatiladi): KimberlyClark, «Продуктовое направление» PG12, narx turi kodlari QA1/QA2/QA3, «Использовать серийный
номер как LOCALCODE» ✓, faqat LocalPOSes fayli. Cowork shabloni QA-CB-2011-9915 (ID 2081) ga tegilmaydi.
Test bayroq «Применять продуктовое направление к оборудованию в файле LocalPOSes» ni o'z shablonida o'chirib
(nazorat eksporti) va yoqib (tekshiruv) saqlaydi; oxirida bayroq yoqiq qoladi.
Eksport: Saleswork → «Экспорт» (zip yuklanadi; «Сформировать(MQ)» — tashqi navbat, bosilmaydi), davr 01–31.10.2026.
Jonli (s0, 26.11.2026): PG12 jihozi «Rek oborudovaniya -2» (3 seriya); PG12 bo'sh «Welcome add» — bayroq o'chiqda
chiqadi, yoqiqda chiqmaydi.
"""
import xml.etree.ElementTree as ET

import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs._saleswork import DIRECTION, ensure_template, export_xml, set_flag
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Saleswork")]

PG12_EQUIP = {"Rek oborudovaniya -2"}
OTHER_EQUIP = "Welcome add"            # «Продуктовое направление» PG12 emas (Cowork 20.11, data.EQUIP_NAME)


def _export(b: BasePage, base: str, name: str, tag: str) -> list[str]:
    """Saleswork «Экспорт» → LocalPOSes.xml → LocalPOS NAME'lari."""
    names = [e.get("NAME") for e in ET.fromstring(export_xml(b, base, name, tag)).iter("LocalPOS")]
    allure.attach("\n".join(names), name=f"LocalPOS NAME ({tag})")
    return names


@qase.id(137)  # TC-CB-9915
@title("TC-CB-9915 (DEV-9915): Saleswork K-C — «Продуктовое направление» LocalPOSes jihozlariga ham qo'llanadi")
def test_cb_9915_saleswork_direction_equipment(auth, page: Page, server: dict, cb_prefix: str):
    b = BasePage(page)
    base = server["base_url"]
    name = f"{cb_prefix}9915 K-C"
    auth.switch_filial(server["default_filial"])

    with step(f"0 - Old shart: o'z K-C shabloni «{name}» ({DIRECTION}, faqat LocalPOSes)"):
        ensure_template(b, base, name)

    with step(f"1 - Nazorat: bayroq o'chiq → «Экспорт»: boshqa yo'nalishdagi jihoz «{OTHER_EQUIP}» ham bor"):
        set_flag(b, base, name, False)
        all_names = _export(b, base, name, "bayroq o'chiq")
        if OTHER_EQUIP not in all_names or not PG12_EQUIP & set(all_names):
            raise RuntimeError(f"Old shart (muhit): bayroqsiz eksportda «{OTHER_EQUIP}» yoki {DIRECTION} jihozi yo'q — "
                               f"filtrni tekshirib bo'lmaydi: {sorted(set(all_names))}")

    with step(f"2 - Bayroq yoqiq → «Экспорт»: LocalPOSes da faqat {DIRECTION} jihozlari, «{OTHER_EQUIP}» yo'q"):
        set_flag(b, base, name, True)
        names = _export(b, base, name, "bayroq yoqiq")
        assert names, f"bayroq yoqiq: LocalPOSes bo'sh ({DIRECTION} jihozlari ham yo'q)"
        assert OTHER_EQUIP not in names, f"«{OTHER_EQUIP}» ({DIRECTION} emas) LocalPOSes da chiqdi: {names}"
        assert set(names) <= PG12_EQUIP, f"LocalPOSes da {DIRECTION} dan boshqa jihozlar: {sorted(set(names))}"
