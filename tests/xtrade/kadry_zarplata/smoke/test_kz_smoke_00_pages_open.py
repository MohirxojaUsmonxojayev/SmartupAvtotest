"""
T18 «Кадры и зарплата» smoke: 8 forma a2 route bo'yicha xatosiz ochiladi.

Har test (TC-KDR-*-001):
  1. Route bo'yicha ochish → title forma nomi.
  2. «Ошибка» / «Не удалось загрузить» oynasi yo'q.
  3. Kutilgan ustunlar (yoki hisobotda parametr yorliqlari) bor.
  4. Kutilgan toolbar tugmalari bor.
  5. Forma so'rovlarida (/xtrade/b/anor/…) 4xx/5xx yo'q.
Kutilgan qiymatlar: data.SMOKE (test case'dan, natijaga moslanmaydi).
Qase: @qase.id (XTRADE, suite «Кадры и зарплата»; CODE-084) — TC ID sarlavhada.
"""
import allure
from qase.pytest import qase

from config.servers import resolve_server
from utils.step import step, title

from ..data import SMOKE
from ..pages.bonus_page import BonusPage
from ..pages.book_page import BookPage
from ..pages.employee_page import EmployeePage
from ..pages.oper_type_page import OperTypePage
from ..pages.payment_page import PaymentPage
from ..pages.report_page import ReportPage

# Ilova qobig'i (shell) so'rovlari — har a2 sahifada kadrlarga bog'liq bo'lmagan holda yiqiladi:
#   app$widget_session → 404 = BUG-197, plugin:get_survey_data → 500 = BUG-198 (registry, Главное).
# Forma tekshiruvidan chiqariladi, Allure'ga biriktiriladi. Bug tuzatilganini bugs/test_qaerr_t18_012/013
# (strict xfail → XPASS) ko'rsatadi; shundan keyin bu istisno olib tashlanadi.
SHELL_REQUESTS = ("/b/trade/tcc/app$widget_session", "/b/trade/tr/plugin:get_survey_data")   # CODE-080: /b/ va /ka/b/


def _base_url() -> str:
    return resolve_server("xtrade")["base_url"]


def _check_page(page_obj, key: str, net: list):
    exp = SMOKE[key]
    allure.dynamic.label("tc", exp["tc"])

    with step(f"1 - {page_obj.TITLE}: route bo'yicha ochish ({page_obj.PATH})"):
        page_obj.open()

    with step("2 - Xato oynasi («Ошибка» / «Не удалось загрузить») yo'q"):
        err = page_obj.error_dialog_text()
        assert err is None, f"{exp['tc']}: xato oynasi chiqdi: {err}"

    if "columns" in exp:
        with step("3 - Ustun sarlavhalari", expected=", ".join(exp["columns"])):
            headers = page_obj.column_headers()
            missing = [c for c in exp["columns"] if c not in headers]
            assert not missing, f"{exp['tc']}: ustunlar yo'q: {missing}. Bor: {headers}"
    else:
        with step("3 - Parametr yorliqlari", expected=", ".join(exp["labels"])):
            missing = page_obj.missing_labels(exp["labels"])
            assert not missing, f"{exp['tc']}: yorliqlar yo'q: {missing}"

    with step("4 - Toolbar tugmalari", expected=", ".join(exp["buttons"])):
        buttons = page_obj.toolbar_buttons()
        missing = [b for b in exp["buttons"] if b not in buttons]
        assert not missing, f"{exp['tc']}: tugmalar yo'q: {missing}. Bor: {buttons}"

    with step("5 - Forma so'rovlarida 4xx/5xx yo'q"):
        shell = [e for e in net if e[1].split("?")[0].endswith(SHELL_REQUESTS)]
        form = [e for e in net if e not in shell]
        if shell:
            allure.attach("\n".join(f"{s} {u}" for s, u in shell), name="shell_sorov_xatolari",
                          attachment_type=allure.attachment_type.TEXT)
        assert not form, f"{exp['tc']}: so'rov xatolari: {form}"


@qase.id(47)  # TC-KDR-EMP-001
@title("TC-KDR-EMP-001: Сотрудники — sahifa xatosiz ochiladi")
def test_kz_smoke_emp(kz_page, kz_net):
    """TC-KDR-EMP-001 — Сотрудники ro'yxati: ustunlar, Создать/Закрыть, xatosiz."""
    _check_page(EmployeePage(kz_page, _base_url()), "emp", kz_net)


@qase.id(20)  # TC-KDR-BOK-001
@title("TC-KDR-BOK-001: Расчеты зарплаты — sahifa xatosiz ochiladi")
def test_kz_smoke_bok(kz_page, kz_net):
    """TC-KDR-BOK-001 — Расчеты зарплаты ro'yxati: ustunlar, Создать, xatosiz."""
    _check_page(BookPage(kz_page, _base_url()), "bok", kz_net)


@qase.id(29)  # TC-KDR-PAY-001
@title("TC-KDR-PAY-001: Выплаты — sahifa xatosiz ochiladi")
def test_kz_smoke_pay(kz_page, kz_net):
    """TC-KDR-PAY-001 — Выплаты ro'yxati: ustunlar, Создать/Добавить аванс/Закрыть, xatosiz."""
    _check_page(PaymentPage(kz_page, _base_url()), "pay", kz_net)


@qase.id(42)  # TC-KDR-BON-001
@title("TC-KDR-BON-001: Бонусная система — sahifa xatosiz ochiladi")
def test_kz_smoke_bon(kz_page, kz_net):
    """TC-KDR-BON-001 — Бонусная система ro'yxati: ustunlar, 3 tugma, xatosiz."""
    _check_page(BonusPage(kz_page, _base_url()), "bon", kz_net)


@qase.id(54)  # TC-KDR-ACC-001
@title("TC-KDR-ACC-001: Виды начислений — sahifa xatosiz ochiladi")
def test_kz_smoke_acc(kz_page, kz_net):
    """TC-KDR-ACC-001 — Виды начислений ro'yxati: ustunlar, Создать/Закрыть, xatosiz."""
    _check_page(OperTypePage(kz_page, _base_url(), "accrual"), "acc", kz_net)


@qase.id(63)  # TC-KDR-DED-001
@title("TC-KDR-DED-001: Виды удержаний — sahifa xatosiz ochiladi")
def test_kz_smoke_ded(kz_page, kz_net):
    """TC-KDR-DED-001 — Виды удержаний ro'yxati: ustunlar, Создать/Закрыть, xatosiz."""
    _check_page(OperTypePage(kz_page, _base_url(), "deduction"), "ded", kz_net)


@qase.id(69)  # TC-KDR-PYT-001
@title("TC-KDR-PYT-001: Виды выплат — sahifa xatosiz ochiladi")
def test_kz_smoke_pyt(kz_page, kz_net):
    """TC-KDR-PYT-001 — Виды выплат ro'yxati: ustunlar, Создать/Закрыть, xatosiz."""
    _check_page(OperTypePage(kz_page, _base_url(), "payout"), "pyt", kz_net)


@qase.id(76)  # TC-KDR-REP-001
@title("TC-KDR-REP-001: Отчёт по начислениям и выплатам персоналу — sahifa xatosiz ochiladi")
def test_kz_smoke_rep(kz_page, kz_net):
    """TC-KDR-REP-001 — Отчёт по начислениям и выплатам: parametrlar, Сформировать/Скачать Excel/Закрыть."""
    _check_page(ReportPage(kz_page, _base_url()), "rep", kz_net)
