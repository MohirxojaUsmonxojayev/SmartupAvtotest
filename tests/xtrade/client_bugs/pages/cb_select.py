"""client_bugs — dropdown tanlovi qat'iy kutishsiz (CODE-119).

CODE-118 (12.12.2026) trace'lari: app3 qidiruv javoblari 4.7–10.8 s, qat'iy 1.8 s kutish esa yetmagan —
3882 (javobsiz «ro'yxatda yo'q» xulosasi), 3904 (qisman matnli `.first` «Добавить "…"» tugmasini bosgan),
4961 (zona tanlangach ketgan `order+add:robots` 10.8 s da qaytib, ochiq ro'yxat ustidan formani yangilagan).

Yechim: ilova so'rovlari (`…:rooms|robots|persons|warehouses|…`) tugashini kutish + variant FAQAT ro'yxat qatoridan.
Ro'yxat DOM'i (s0, 14.12): `li[data-testid=smt-select-option]`; «Добавить "…"» — alohida `button`, qatorga kirmaydi.
"""
import re
import time

from playwright.sync_api import Locator, Page, expect

from tests.xtrade.e2e_xarid_sotuv.pages.sale_order_page import SaleOrderPage
from utils.base_page import BasePage

TIMEOUT = 30_000
QUIET_MS = 1_000     # qidiruv so'rovi fill'dan ~0.3 s keyin ketadi — tinchlik oynasi undan uzun
# Ilova so'rovlari: `/b/anor/...:persons`, `/b/anor/mcg/action+add:warehouses`. `biruni/` (sessiya, xabarnoma) kirmaydi.
_APP_REQUEST = re.compile(r"/b/(?!biruni/).+:")
_OPTIONS = "li[data-testid=smt-select-option], li[data-option-index], [role=option]"


class Requests:
    """Sahifadagi tugallanmagan ilova so'rovlari. Kuzatuv ulangandan keyingilari sanaladi — sahifa obyekti
    yaratilganda ulanadi (`watch`), shunda tanlovdan OLDIN ketgan so'rov ham kutiladi."""

    def __init__(self, page: Page):
        self.page = page
        self.pending = set()
        page.on("request", self._started)
        page.on("requestfinished", self._ended)
        page.on("requestfailed", self._ended)
        # Sahifa almashganda uzilgan so'rovlarga Playwright tugash hodisasini bermasligi mumkin (s0: order_list:table).
        page.on("domcontentloaded", self._new_document)

    def _started(self, request):
        if _APP_REQUEST.search(request.url):
            self.pending.add(request)

    def _ended(self, request):
        self.pending.discard(request)

    def _new_document(self, _page):
        self.pending.clear()

    def settle(self, timeout: int = TIMEOUT):
        """QUIET_MS davomida bitta ham kutilayotgan so'rov qolmaguncha kutadi; timeout — RuntimeError."""
        deadline = time.monotonic() + timeout / 1000
        quiet_since = None
        while True:
            now = time.monotonic()
            if self.pending:
                quiet_since = None
            elif quiet_since is None:
                quiet_since = now
            elif now - quiet_since >= QUIET_MS / 1000:
                return
            if now > deadline:
                urls = sorted(r.url.split("/b/")[-1] for r in self.pending)
                raise RuntimeError(f"Sayt {timeout // 1000} s da javob bermadi: {urls}")
            self.page.wait_for_timeout(100)


def watch(page: Page) -> Requests:
    requests = getattr(page, "_cb_requests", None)
    if requests is None:
        requests = page._cb_requests = Requests(page)
    return requests


def open_and_search(b: BasePage, label: str, text: str) -> Locator:
    """Select'ni ochib `text` bo'yicha qidiradi, javoblar kelgach ochiq ro'yxat (pane)ni qaytaradi."""
    requests = watch(b.page)
    requests.settle()
    b._open_select(label)
    requests.settle()
    b.filter_dropdown(b.control(label), text, wait_ms=0)
    requests.settle()
    return b.page.locator(".cdk-overlay-pane").last


def option_row(pane: Locator, text: str, *, exact: bool) -> Locator:
    """Ro'yxat qatori, ichidagi bitta katak `text` ga teng (exact) yoki u bilan boshlanadi («QA-E2E Mijoz3010»
    → «QA-E2E Mijoz3010 Testovich»). Qisman/o'rtadan moslik yo'q, tugmalar qator emas."""
    cell = re.compile(rf"^\s*{re.escape(text)}" + (r"\s*$" if exact else r"(?=\s|$)"), re.IGNORECASE)
    return pane.locator(_OPTIONS).filter(has=pane.page.get_by_text(cell)).first


def click_row(b: BasePage, label: str, text: str, *, exact: bool = False) -> None:
    """Qidiradi va aniq qatorni bosadi. Qator chiqmasa AssertionError — yangi yozuv yaratilmaydi."""
    pane = open_and_search(b, label, text)
    row = option_row(pane, text, exact=exact)
    try:
        expect(row).to_be_visible(timeout=TIMEOUT)
    except AssertionError as e:
        shown = [t.strip().replace("\n", " ") for t in pane.locator(_OPTIONS).all_inner_texts()][:10]
        raise AssertionError(f"«{label}» ro'yxatida «{text}» qatori yo'q; ro'yxatda: {shown}") from e
    b.click_option(row)
    expect(b.page.get_by_role("heading", name="Клиент (создание)")).to_have_count(0)


def pick(b: BasePage, label: str, text: str, *, exact: bool = False) -> None:
    """smt-data-select: aniq qator → tanlov yozilgani tasdiqlanadi → bog'liq so'rovlar tugaydi."""
    click_row(b, label, text, exact=exact)
    b.expect_selected(b.control(label), text)
    b._close_overlay()
    watch(b.page).settle()


class CbSaleOrderPage(SaleOrderPage):
    """e2e `SaleOrderPage` — faqat `_pick` client_bugs uchun almashtirilgan (e2e/kadry o'zgarmaydi)."""

    def __init__(self, page: Page, base_url: str):
        super().__init__(page, base_url)
        watch(page)

    def _pick(self, label: str, text: str, *, exact: bool = False):
        control = self.b.control(label)
        expect(control).to_be_visible(timeout=TIMEOUT)
        if control.locator("smt-data-select, smt-multi-data-select").count() == 0:
            return super()._pick(label, text, exact=exact)   # qidiruvsiz smt-select (statik variantlar)
        pick(self.b, label, text, exact=exact)
