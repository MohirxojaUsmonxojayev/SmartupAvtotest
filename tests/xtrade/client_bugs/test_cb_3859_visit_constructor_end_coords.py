"""
TC-CB-3859 — Конструктор отчётов по визитам: «Визит» qatorida boshlang'ich va yakuniy koordinatalar ikki alohida,
to'g'ri nomlangan ustunda (yakuniy ustunda ham boshlang'ich koordinata emas).

Jira: DEV-3859 (Customer Care, 20.11.2024, CLOSED) — ikkala koordinata yoqilganda hisobotda ikki marta boshlang'ich
koordinata chiqqan, yakuniy yo'q.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/26_Конструктор отчётов по визитам/test_cases.md (COWORK-036, 22.11 Pass qisman).
Faqat o'qish: mavjud mobil vizitlar (`data.VISIT_3859` — ИД 20943, Cowork 22.11 qiymatlari), shablon saqlanmaydi.
5-qadam (vizit kartasi bilan solishtirish) avtotestda yo'q — Cowork ham tekshirmagan; kutilgan koordinatalar — TC 4-qadami.
Jonli (s0, 26.11.2026): «Визит» ▾ → «По строке»; sozlama «Настройки поля: Визит» (ИД / Начало визита / Конец визита /
Начальные координаты / Конечные координаты / Примечание → «Применить»).
"""
import datetime

import allure
from playwright.sync_api import Page, expect
from qase.pytest import qase

from tests.xtrade.client_bugs import _constructor as C
from tests.xtrade.client_bugs import data as D
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Конструктор отчётов по визитам")]

PATH = "/a2/trade/rep/mbi/tvt/visit"
START, END = "Начальные координаты", "Конечные координаты"


@qase.id(148)  # TC-CB-3859
@title("TC-CB-3859 (DEV-3859): Конструктор по визитам — boshlang'ich va yakuniy koordinatalar alohida va to'g'ri")
def test_cb_3859_visit_constructor_end_coords(auth, page: Page, server: dict):
    b = BasePage(page)
    auth.switch_filial(server["default_filial"])
    period = ("01.01.2025", f"{datetime.date.today():%d.%m.%Y}")

    with step("1 - «Визит» ▾ → «По строке»: «Строки» = Визит; «Значения» = Сумма продаж"):
        C.open_constructor(b, server["base_url"], period, path=PATH)
        C.to_zone(page, "Визит", "По строке")
        expect(page.locator("app-mbi-report-constructor-zone[zone=R]")).to_contain_text("Визит")
        expect(page.locator("app-mbi-report-constructor-zone[zone=V]")).to_contain_text("Сумма продаж")

    with step(f"2 - «Настройки поля: Визит»: ИД, {START}, {END} ✔ → «Применить»"):
        page.get_by_role("button", name="Настройки поля: Визит").first.click()
        pane = page.locator(".cdk-overlay-pane").filter(has_text="Настройки поля: Визит").last
        expect(pane).to_be_visible(timeout=10_000)
        for f in ("ИД", START, END):
            cb = pane.locator("label", has=page.get_by_text(f, exact=True)).locator("[role=checkbox]").first
            if cb.get_attribute("aria-checked") != "true":
                cb.click(); page.wait_for_timeout(300)
            assert cb.get_attribute("aria-checked") == "true", f"«{f}» belgilanmadi"
        pane.get_by_role("button", name="Применить").click()
        expect(pane).to_be_hidden(timeout=10_000)

    with step(f"3 - «Дата визита» {period[0]}–{period[1]} → «Просмотр»: ustunlar ИД, {START}, {END}"):
        head, body = C.preview_rows(page, head_has=END, timeout_s=120)
        allure.attach("\n".join(" ¦ ".join(r) for r in [head, *body]), name="hisobot")
        assert START in head and head.count(END) == 1 and head.count(START) == 1, f"sarlavha: {head}"
        si, ei = head.index(START), head.index(END)
        rows = {r[0].split()[0]: r for r in body if r[0] != "ИТОГО"}

    with step(f"4 - Vizit {D.VISIT_3859['id']}: {END} ≠ {START} (TC qiymatlari); jami — yakuniy ustun boshlang'ichning nusxasi emas"):
        v = rows.get(D.VISIT_3859["id"])
        assert v, f"vizit {D.VISIT_3859['id']} hisobotda yo'q (qatorlar: {list(rows)[:20]})"
        assert (v[si], v[ei]) == (D.VISIT_3859["start"], D.VISIT_3859["end"]), \
            f"vizit {D.VISIT_3859['id']}: {START} «{v[si]}», {END} «{v[ei]}» (kutilgan {D.VISIT_3859})"
        coords = [r for r in rows.values() if "," in r[si] and "," in r[ei]]
        differ = [r[0] for r in coords if r[si] != r[ei]]
        assert differ, f"barcha vizitlarda {END} = {START} (yakuniy koordinata chiqmayapti): {coords[:5]}"
