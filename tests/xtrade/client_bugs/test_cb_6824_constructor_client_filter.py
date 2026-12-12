"""
TC-CB-6824 — Конструктор отчётов по продажам: «Клиент» filtrida bir nechta mijoz — hisobot xatosiz (440 yo'q) va faqat
tanlangan mijozlar bo'yicha.

Jira: DEV-6824 (Customer Care, yaratilgan 19.12.2025, CLOSED) — shablonda «Клиенты» filtri qo'llanganda xato 440
(200–300 mijoz — brauzer cheklovi; dasturchi: kamroq mijoz bilan filtrlash).
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/21_Конструктор отчётов по продажам/test_cases.md (COWORK-035, 22.11 Pass qisman).
Faqat o'qish: standart filtrlar (Товар, Архив), «Дата доставки» 01.11.2026–22.11.2026 (o'tgan davr). Mijozlar —
filtrsiz «Клиент» bo'yicha hisobotdagi sotuvi bor `QA-E2E` mijozlaridan 6 tasi (Cowork ham 6 ta QA-E2E mijoz olgan).
Kutilgan: filtrlangan qatorlar = tanlanganlar, summalar filtrsiz hisobot bilan bir xil. Shablon saqlanmaydi (4-qadam
ixtiyoriy). 200+ mijoz — Jira bo'yicha brauzer cheklovi (kutilgan xulq), tekshirilmaydi.
"""
import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import _constructor as C
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Конструктор отчётов по продажам")]

PERIOD = ("01.11.2026", "22.11.2026")
BAD = ("Ошибка", "440", "ORA-")


def _errors(page: Page) -> list[str]:
    return [t for t in page.locator("[role=dialog]:visible").all_inner_texts() if any(x in t for x in BAD)]


def _run(b: BasePage, base: str, clients: list[str]) -> tuple[dict[str, float], float]:
    C.open_constructor(b, base, PERIOD)
    C.to_zone(b.page, "Клиент", "Строка")
    C.to_zone(b.page, "Клиент", "Фильтр")
    if clients:
        C.filter_pick(b.page, clients)
    head, body = C.preview_rows(b.page)
    allure.attach("\n".join(" ¦ ".join(r) for r in [head, *body]), name=f"Клиент filtri: {len(clients)} ta")
    assert not _errors(b.page), f"hisobot xatosi: {_errors(b.page)}"
    return C.totals(head, body)


@qase.id(141)  # TC-CB-6824
@title("TC-CB-6824 (DEV-6824): Конструктор — «Клиент» filtrida 1 va 6 mijoz, xato yo'q, faqat tanlanganlar")
def test_cb_6824_constructor_client_filter(auth, page: Page, server: dict):
    b = BasePage(page)
    base = server["base_url"]
    auth.switch_filial(server["default_filial"])

    with step("0 - «Клиент» → «Строки» va «Фильтры» (filtrsiz) → sotuvi bor QA-E2E mijozlar"):
        full, _ = _run(b, base, [])
        qa = sorted(n for n, v in full.items() if n.startswith("QA-E2E") and v)
        if len(qa) < 6:
            raise RuntimeError(f"Old shart: {PERIOD} da sotuvi bor QA-E2E mijozlar < 6: {qa}")
        six = qa[:6]

    with step(f"2 - «Клиент» filtri: 1 mijoz ({six[0]}) → faqat shu qator, xato yo'q"):
        rows, total = _run(b, base, six[:1])
        assert list(rows) == six[:1], f"qatorlar: {list(rows)}"
        assert rows[six[0]] == full[six[0]] and total == full[six[0]], (rows, total, full[six[0]])

    with step("3 - «Клиент» filtri: 6 mijoz → faqat shu 6 qator, summalar filtrsiz bilan bir xil, xato/440 yo'q"):
        rows, total = _run(b, base, six)
        assert sorted(rows) == six, f"qatorlar {sorted(rows)} ≠ tanlangan {six}"
        diff = {n: (rows[n], full[n]) for n in six if rows[n] != full[n]}
        assert not diff, f"summalar filtrsiz hisobotdan farq qiladi: {diff}"
        assert total == round(sum(full[n] for n in six), 2), f"ИТОГО {total}"
