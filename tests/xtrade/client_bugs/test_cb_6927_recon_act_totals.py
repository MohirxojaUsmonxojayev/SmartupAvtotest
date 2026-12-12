"""
TC-CB-6927 — «Акт-сверки»: kontragent qarzdorligi to'liq — «ВСЕГО» va «Остаток на конец» hujjatlar yig'indisiga teng;
davr boshi hujjatlar o'rtasiga surilganda oldingi hujjatlar «Остаток на начало» ga o'tadi, «Остаток на конец» o'zgarmaydi.

Jira: DEV-6927 (Customer Care, yaratilgan 05.01.2026, CLOSED) — Smartup 5 → X migratsiyasidan keyin aktda qarzning bir
qismi chiqmagan.
TC: SmartUp_QA/Regression/Test_caselar/08_Финансы/20_Акт сверки/test_cases.md (COWORK-035, 22.11 Pass qisman).
Faqat o'qish: QA mijoz `data.RECON_CLIENT` (Cowork: 04.11.2026 zakaz 599459 375 000 + 2 ta kassa kirimi 200 000 /
175 000). Tekshiruv ma'lumotga bog'liq emas (invariant): ВСЕГО = Σ qatorlar; Остаток на конец = Остаток на начало +
ВСЕГО ДТ − ВСЕГО КТ; davr siljiganda конец o'zgarmaydi. Migratsiya qoldig'i xtrade'da yo'q — TC ham tekshirmagan.
"""
import datetime

import allure
from playwright.sync_api import Page
from qase.pytest import qase

from tests.xtrade.client_bugs import _recon as R
from tests.xtrade.client_bugs import data as D
from utils.base_page import BasePage
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Акт сверки")]


def _check(act: R.Act, where: str) -> None:
    allure.attach("\n".join(" ¦ ".join(r) for r in act.raw), name=f"akt — {where}")
    dt, kt = round(sum(d["dt"] for d in act.docs), 2), round(sum(d["kt"] for d in act.docs), 2)
    assert act.total == (dt, kt), f"{where}: ВСЕГО {act.total} ≠ qatorlar yig'indisi ({dt}, {kt}); qatorlar {act.docs}"
    exp_end = round(act.net(act.start) + dt - kt, 2)
    assert act.net(act.end) == exp_end, \
        f"{where}: Остаток на конец {act.end} ≠ начало {act.start} + ДТ {dt} − КТ {kt} = {exp_end}"


@qase.id(189)  # TC-CB-6927
@title("TC-CB-6927 (DEV-6927): Акт-сверки — ВСЕГО = qatorlar, Остаток на конец = начало + ДТ − КТ")
def test_cb_6927_recon_act_totals(auth, page: Page, server: dict):
    b = BasePage(page)
    today = f"{datetime.date.today():%d.%m.%Y}"
    auth.switch_filial(server["default_filial"])

    with step(f"1 - Davr {D.RECON_BEGIN} – bugun, «Контрагент» = {D.RECON_CLIENT} → «Сформировать»: hujjatlar qatorlarda"):
        R.open_form(b, server["base_url"])
        R.set_dates(page, D.RECON_BEGIN, today)
        b.select("Контрагент", D.RECON_CLIENT, search=D.RECON_CLIENT, exact=False)
        full = R.generate(page)
        if len(full.docs) < 2:
            raise RuntimeError(f"Old shart: {D.RECON_CLIENT} da davrda ≥ 2 hujjat yo'q: {full.docs}")
        assert any(d["name"].startswith("Заказ") for d in full.docs), full.docs

    with step("2 - «ВСЕГО» = qatorlar yig'indisi; «Остаток на конец» = начало + ВСЕГО ДТ − ВСЕГО КТ"):
        _check(full, "to'liq davr")

    with step("3 - «Дата начала» = 1-hujjatdan keyingi kun → oldingi hujjatlar «Остаток на начало» da, конец o'zgarmaydi"):
        first = datetime.datetime.strptime(full.docs[0]["date"], "%d.%m.%Y").date()
        later = [d for d in full.docs if datetime.datetime.strptime(d["date"], "%d.%m.%Y").date() > first]
        begin = f"{first + datetime.timedelta(days=1):%d.%m.%Y}"
        R.open_form(b, server["base_url"])
        R.set_dates(page, begin, today)
        b.select("Контрагент", D.RECON_CLIENT, search=D.RECON_CLIENT, exact=False)
        part = R.generate(page)
        _check(part, f"davr {begin} dan")
        moved = [d for d in full.docs if d not in later]
        exp_start = round(full.net(full.start) + sum(d["dt"] - d["kt"] for d in moved), 2)
        assert part.net(part.start) == exp_start, f"Остаток на начало {part.start} ≠ {exp_start} (o'tgan: {moved})"
        assert len(part.docs) == len(later), f"qatorlar {part.docs} ≠ {later}"
        assert part.net(part.end) == full.net(full.end), f"Остаток на конец o'zgardi: {full.end} → {part.end}"
