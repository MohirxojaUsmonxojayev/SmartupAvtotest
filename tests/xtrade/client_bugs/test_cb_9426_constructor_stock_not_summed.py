"""
TC-CB-9426 — Конструктор отчётов по продажам, «Остатки» rejimi: oylar bo'yicha guruhlashda qoldiq jamlanmaydi —
ИТОГО = joriy qoldiq (oxirgi davr), oylar yig'indisi emas; guruhlashdan qat'i nazar bir xil.

Jira: DEV-9426 (Customer Care, yaratilgan 28.07.2026, CLOSED) — oylik guruhlashda qoldiq har oy takrorlangan va
ИТОГО = qoldiq × oylar soni.
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/21_Конструктор отчётов по продажам/test_cases.md (COWORK-034, 20.11 Pass qisman).
Faqat o'qish, davr 01.09.2026–20.11.2026 (o'tgan davr). Jonli (s0, 26.11.2026): «Остатки» belgilanganda «Строки» = ТМЦ,
«Значения» = «Остатки» (ustun «Текущие остатки»); «Дата доставки» (⇄ Месяц) qo'shilgach qator = ТМЦ × oy (faqat shu
oyda Архив yetkazishi bo'lgan oylar — ya'ni harakat bor). 3-qadam (ИТОГО oylar soniga ko'paymaydi) birinchi
tekshiriladi; 2-qadam (TC: har oy — o'sha oy oxiridagi qoldiq, harakat bo'lsa bir xil son takrorlanmaydi) oxirida.
26.11 jonli: TMS-1 Sentyabr va Noyabr qatorlarida bir xil 1 469 (joriy qoldiq) — TC kutganidan farq.
Mokhir qarori (12.12.2026, COWORK-099): bug tasdiqlandi — BUG-230 / TASK-2184 (oylar kesimida joriy qoldiq
takrorlanadi), BUG-228 / TASK-2135 (ИТОГО = ustundagi eng katta qiymat) — strict xfail + `cb_bug`.
"""
import allure
import pytest
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import _constructor as C
from tests.xtrade.client_bugs.pages.cb_order import num
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Конструктор отчётов по продажам")]

PERIOD = ("01.09.2026", "20.11.2026")
STOCK = "Текущие остатки"


def _open(b: BasePage, base: str) -> None:
    C.open_constructor(b, base, PERIOD)
    b.checkbox("Остатки", True)
    b.page.wait_for_timeout(2_000)


def _zone(page: Page, z: str) -> str:
    return page.locator(f"app-mbi-report-constructor-zone[zone={z}]").first.inner_text()


def _rows(head: list[str], body: list[list[str]]) -> tuple[dict[str, dict[str, float]], float]:
    """{ТМЦ: {oy: qoldiq}}, ИТОГО."""
    ti, mi, vi = head.index("ТМЦ"), head.index("Дата доставки"), head.index(STOCK)
    out: dict[str, dict[str, float]] = {}
    itogo = None
    for r in body:
        if r[0] == "ИТОГО":
            itogo = num(r[vi])
            continue
        out.setdefault(r[ti], {})[r[mi]] = num(r[vi])
    if itogo is None:
        raise RuntimeError(f"hisobotda ИТОГО yo'q: {body[-3:]}")
    return out, itogo


@pytest.mark.cb_bug
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="BUG-228 (TASK-2135), BUG-230 (TASK-2184): «Текущие остатки» ИТОГО = MAX; oylarda joriy "
                          "qoldiq takrorlanadi")
@qase.id(140)  # TC-CB-9426
@title("TC-CB-9426 (DEV-9426): Конструктор «Остатки» — oylik guruhlashda qoldiq jamlanmaydi/takrorlanmaydi")
def test_cb_9426_constructor_stock_not_summed(auth, page: Page, server: dict):
    b = BasePage(page)
    base = server["base_url"]
    auth.switch_filial(server["default_filial"])

    try:
        with step("0 - «Остатки» ✓ («Строки» = ТМЦ, «Значения» = Остатки) → «Просмотр»: ТМЦ bo'yicha ИТОГО"):
            _open(b, base)
            assert "ТМЦ" in _zone(page, "R") and "Остатки" in _zone(page, "V"), (_zone(page, "R"), _zone(page, "V"))
            h0, b0 = C.preview_rows(page, head_has=STOCK)
            allure.attach("\n".join(" ¦ ".join(r) for r in [h0, *b0]), name="ТМЦ bo'yicha")
            tmc, tmc_total = C.totals(h0, b0, STOCK)
            if not tmc:
                raise RuntimeError(f"Old shart: {PERIOD} da qoldiq ma'lumoti yo'q")

        with step("1 - «Строки» + «Дата доставки» (⇄ «Месяц») → «Просмотр»: ТМЦ, Дата доставки, «Текущие остатки»"):
            _open(b, base)
            C.to_zone(page, "Дата доставки", "Строка")
            C.field_period(page, "Дата доставки", "Месяц")
            head, body = C.preview_rows(page, head_has=STOCK)
            allure.attach("\n".join(" ¦ ".join(r) for r in [head, *body]), name="ТМЦ × oy")
            by_tmc, itogo = _rows(head, body)
            multi = {t: m for t, m in by_tmc.items() if len(m) >= 2}
            if not multi:
                raise RuntimeError(f"Old shart: {PERIOD} da 2+ oy harakatli ТМЦ yo'q")
            allure.attach("\n".join(f"{t}: {m}" for t, m in multi.items()), name="2+ oyli ТМЦ")
    except AssertionError as e:
        raise RuntimeError(f"UI/tayyorlash xatosi (BUG-228/230 assert'i emas): {e}") from e

    with step("3 - ИТОГО oylar bo'yicha jamlanmaydi: = ТМЦ bo'yicha ИТОГО, Σ qatorlar (× oylar soni) emas"):
        flat = round(sum(v for m in by_tmc.values() for v in m.values()), 2)
        assert itogo == tmc_total, f"ТМЦ × oy ИТОГО {itogo} ≠ ТМЦ bo'yicha ИТОГО {tmc_total}"
        assert itogo != flat or flat == tmc_total, f"ИТОГО = qatorlar yig'indisi {flat} (oylar bo'yicha jamlangan)"
        for t, m in multi.items():
            assert tmc.get(t) == list(m.values())[-1], f"«{t}»: ТМЦ qoldig'i {tmc.get(t)} ≠ oxirgi oy {m}"

    with step("2 - 2+ oy harakatli ТМЦ: har oy o'sha oy oxiridagi qoldiq — bir xil son takrorlanmaydi (TC)"):
        same = {t: m for t, m in multi.items() if len(set(m.values())) == 1}
        assert not same, f"oylar bo'yicha bir xil qoldiq takrorlangan (harakat bor oylar): {same}"
