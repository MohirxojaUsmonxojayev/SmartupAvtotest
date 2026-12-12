"""
TC-CB-10255 — «Анализ работы команд»: «Руководитель» ustunida faqat joriy rahbar (bitta foydalanuvchi); faol zona
qatorida ТП va ko'rsatkichlar to'ldirilgan (hisobot bo'sh emas).

Jira: DEV-10255 (Customer Care, yaratilgan 12.10.2026, CLOSED) — «Руководитель» da 2 foydalanuvchi (eski rahbar / tahrir
qilgan operator) chiqqan; bir filialda hisobot bo'sh chiqqan.
TC: SmartUp_QA/Regression/Test_caselar/09_Главное/09_Отчeты/test_cases.md (COWORK-033, 17.11 Pass qisman).
Faqat o'qish: standart parametrlar (joriy oy, barcha zonalar) → «Сформировать» → «История» xlsx. Kutilgan rahbar —
`data.ZONA_LEADER` (Room - Yashnobod, Cowork 17.11 fayli). Rahbar tarixi o'zgartirilgan Штат varianti avtotestda yo'q
(Штат tarixini o'zgartirish — umumiy sozlama); boshqa filial — profil filiali bitta.
"""
import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._lazy_report import generate_xlsx
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Отчёты")]

PATH = "/a2/trade/rep/route_analysis_two"
COLS = ("Рабочая зона", "Торговый представитель", "Руководитель", "ОКБ")


@qase.id(196)  # TC-CB-10255
@title("TC-CB-10255 (DEV-10255): «Анализ работы команд» — «Руководитель» bitta, faol zona to'ldirilgan")
def test_cb_10255_team_analysis_single_leader(auth, page: Page, server: dict):
    b = BasePage(page)
    base = server["base_url"]
    auth.switch_filial(server["default_filial"])

    with step("1 - Parametrlar: joriy oy, «Все рабочие зоны» → «Сформировать» → «История»: fayl tayyor"):
        b.goto_retry(base + PATH)
        page.get_by_role("button", name="Сформировать").first.wait_for(timeout=30_000)
        page.wait_for_timeout(2_000)
        body, rows = generate_xlsx(page, base)
        allure.attach(body, name="Анализ работы команд.xlsx", extension="xlsx")

    with step(f"2 - Ustunlar: {', '.join(COLS)} …"):
        hi = next((i for i, r in enumerate(rows) if all(c in r for c in COLS)), None)
        assert hi is not None, f"xlsx sarlavhasida {COLS} yo'q: {rows[:4]}"
        head = rows[hi]
        data = [dict(zip(head, r)) for r in rows[hi + 1:] if r and r[head.index("Рабочая зона")]]
        allure.attach("\n".join(map(str, data)), name="zona qatorlari")
        zone = [r for r in data if r["Рабочая зона"] == D.ZONA]
        assert len(zone) == 1, f"«{D.ZONA}» qatori {len(zone)} ta: {data}"
        z = zone[0]

    with step(f"3 - «Руководитель» ({D.ZONA}) — bitta foydalanuvchi: {D.ZONA_LEADER}"):
        leader = str(z["Руководитель"] or "").strip()
        assert leader == D.ZONA_LEADER, f"«Руководитель» = «{leader}» (kutilgan bitta: «{D.ZONA_LEADER}»)"

    with step(f"4 - Faol zona ({D.ZONA}) qatori: ТП va ОКБ to'ldirilgan"):
        assert str(z["Торговый представитель"] or "").strip(), f"ТП bo'sh: {z}"
        assert (z["ОКБ"] or 0) > 0, f"ОКБ bo'sh/0: {z}"
