"""
TC-CB-9435 — Saleswork (Kimberly-Clark): «Использовать серийный номер как LOCALCODE» yoqilganda LocalPOSes.xml da
jihoz ichki kodi o'rniga seriya raqami turadi (LocalPOS, LocalPOSArchivedStock, LocalPOSTransferDetail,
LocalPOSSalInDetail).

Jira: DEV-9435 (Customer Care, yaratilgan 29.07.2026, CLOSED) — LocalPOSTransferDetail (va SalInDetail) teglarida ichki
kod qolgan.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/20_Saleswork/test_cases.md (COWORK-034, 20.11 takrorlanmadi — qisman).
Yozuv: TC-CB-9915 ning o'z K-C shabloni `<cb_prefix>9915 K-C` (`_saleswork.py`; LOCALCODE bayrog'i ✓, yo'q bo'lsa
yaratiladi; bu test shablonni o'zgartirmaydi). Cowork shabloni QA-CB-2011-9915 ga tegilmaydi.
Tekshiruv: LocalPOS — LOCALCODE = SERIAL_NO; ArchivedStock/TransferDetail/SalInDetail teglaridagi LOCALCODE —
LocalPOS seriya raqamlaridan biri. Davrda jihoz harakati bo'lmasa (Cowork 20.11 kabi, bo'limlar bo'sh) — bu teglar
Allure'da «tekshirilmadi» deb belgilanadi (harakat yaratish — tashqi jihoz hujjatlari, avtotestda yo'q).
"""
import datetime
import xml.etree.ElementTree as ET

import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs._saleswork import ensure_template, export_xml
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Saleswork")]

DETAIL_TAGS = ("LocalPOSArchivedStock", "LocalPOSTransferDetail", "LocalPOSSalInDetail")


@qase.id(138)  # TC-CB-9435
@title("TC-CB-9435 (DEV-9435): Saleswork K-C — seriya raqami LOCALCODE sifatida LocalPOSes.xml teglarida")
def test_cb_9435_saleswork_serial_localcode(auth, page: Page, server: dict, cb_prefix: str):
    b = BasePage(page)
    base = server["base_url"]
    name = f"{cb_prefix}9915 K-C"
    today = datetime.date.today()
    period = (f"01.{(today - datetime.timedelta(days=62)):%m.%Y}", f"{today:%d.%m.%Y}")
    auth.switch_filial(server["default_filial"])

    with step(f"0 - Old shart: o'z K-C shabloni «{name}» («Использовать серийный номер как LOCALCODE» ✓)"):
        ensure_template(b, base, name)

    with step(f"1 - «Экспорт» ({period[0]}–{period[1]}) → LocalPOSes.xml"):
        root = ET.fromstring(export_xml(b, base, name, "9435", period))

    with step("2 - LocalPOS: LOCALCODE = SERIAL_NO (har jihoz)"):
        pos = list(root.iter("LocalPOS"))
        assert pos, "LocalPOSes.xml da LocalPOS yo'q (shablon jihozlari yo'q)"
        bad = [(e.get("NAME"), e.get("LOCALCODE"), e.get("SERIAL_NO")) for e in pos
               if not e.get("SERIAL_NO") or e.get("LOCALCODE") != e.get("SERIAL_NO")]
        assert not bad, f"LOCALCODE ≠ SERIAL_NO (NAME, LOCALCODE, SERIAL_NO): {bad}"
        serials = {e.get("SERIAL_NO") for e in pos}

    with step(f"3 - {', '.join(DETAIL_TAGS)}: LOCALCODE — seriya raqami (bo'lsa)"):
        checked = {}
        for tag in DETAIL_TAGS:
            items = [e for e in root.iter(tag) if e.get("LOCALCODE") is not None]
            checked[tag] = len(items)
            bad = [e.attrib for e in items if e.get("LOCALCODE") not in serials]
            assert not bad, f"{tag}: LOCALCODE seriya raqami emas (ichki kod?) — {bad[:5]}; seriyalar {sorted(serials)}"
        allure.attach("\n".join(f"{t}: {n} ta" + ("" if n else " — davrda harakat yo'q, tekshirilmadi")
                                for t, n in checked.items()), name="detal teglar")
        print(f"[cb] 9435: LocalPOS {len(pos)} ta; detal teglar {checked}")
