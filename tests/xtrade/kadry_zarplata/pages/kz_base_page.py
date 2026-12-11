"""
Кадры и зарплата — a2 ro'yxat/hisobot sahifalari uchun umumiy asos.

Jonli tasdiqlangan (mohir@xan, Toshkent, 2026-11-10):
  - Sahifa ochilgani: document.title shell «Smartup Online» dan forma nomiga aylanadi
    (Сотрудники, Расчеты зарплаты, Выплаты, Бонусная система, Виды начислений/удержаний/выплат,
    Отчёт по начислениям и выплатам персоналу, Кассовые документы).
  - Ustun sarlavhalari: `smt-cell-header` (birinchisi bo'sh — checkbox ustuni). Ro'yxat sarlavhalari
    DOM'da ko'rinmaydigan (yashirin) ustunlarni ham o'z ichiga oladi.
  - Toolbar tugmalari: matnli `button` (Создать, Закрыть, Добавить аванс, Сформировать …).
  - Xato oynasi: `[role=dialog]` ichida «Ошибка» (lokatorlar/07_kadry_zarplata.md).
Route'lar: docs/e2e/lokatorlar/07_kadry_zarplata.md («Route'lar» jadvali).
"""
import fcntl
import json
import os
import re
import tempfile
import time

import allure

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, expect
from playwright.sync_api import TimeoutError as PlaywrightTimeout

from utils.base_page import BasePage

from ..data import PREFIX as OWN_PREFIX   # o'z yozuvlari prefiksi (profil bo'yicha, CODE-055)
from ..data import PROFILE as OWN_PROFILE  # CODE-056: s0 da user jadval sozlamasi o'zgartirilmaydi

# Yuqori menyu tugmalari — toolbar ro'yxatidan chiqariladi (forma tugmasi emas).
_TOP_MENU = {
    "Главное", "Продажа", "Склад", "Финансы", "Кадры и зарплата", "Производство", "Справочники",
    "Торговый маркетинг", "Оборудование", "Плагин", "Старый интерфейс",
}


_RED_JS = """() => [...document.querySelectorAll('main smt-control')].filter(c => c.offsetParent &&
  [...c.querySelectorAll('*')].some(e => /(^|\\s)(border|outline)-error-\\d+/.test(e.className.toString())))
  .map(c => (c.querySelector('label') || {innerText: '?'}).innerText.trim())"""
_LABELS_JS = """() => [...new Set([...document.querySelectorAll('main label')].filter(l => l.offsetParent)
  .map(l => l.innerText.replace(/\\s+/g, ' ').trim()).filter(Boolean))]"""


# M-7: tarjima yuklanmaganda ko'rinadigan xom i18n kalitlari (jonli, 16.11.2026 — Выплаты ro'yxati)
_RAW_HEADER = re.compile(r"table\.[a-z0-9_.]+")
_RAW_BUTTONS = {"change status"}
# M-7 ning 2-ko'rinishi (17.11.2026, e2e_02_oklad): forma sarlavhasi tarjimasiz — «QA_T18_Oklad (edit)» («(изменение)» o'rniga)
_RAW_TITLE = re.compile(r"\((edit|add|view|create|new)\)\s*$", re.IGNORECASE)


# Backend so'rovlari: `/xtrade/b/…` va (jonli, 26.11.2026 dan) `/xtrade/ka/b/…` — bir sahifada aralash
# (masalan `employee_list:model` → /b/, `employee_list:table` → /ka/b/). CODE-080: faqat /b/ kutilsa settle()/search()
# /ka/b/ so'rovlarini ko'rmaydi (qidiruv 30 s timeout).
BACKEND = re.compile(r"/xtrade/(?:ka/)?b/")

# Ilova qobig'i so'rovlari (BUG-197/198: har sahifada 404/500) — «server tinchidi» hisobiga kirmaydi.
_SHELL_REQUESTS = ("app$widget_session", "plugin:get_survey_data")
_RAF2_JS = "() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"


class _Net:
    """Sahifaning tugallanmagan backend (`/xtrade/b/`, `/xtrade/ka/b/`) so'rovlari hisoblagichi (CODE-038) — `KzListPage.settle()` shunga qaraydi.
    Sahifaga bir marta ulanadi (`page._kz_net`). `ignore` — test ataylab ushlab turgan so'rovlar (debt_held/calc_held)."""

    STALE_S = 60        # shuncha vaqt tugamagan so'rov eskirgan deb tashlanadi (navigatsiyada uzilgan bo'lishi mumkin)

    def __init__(self, page: Page):
        self.page = page
        self.pending: dict[int, tuple[str, float]] = {}
        self.last = time.monotonic()
        self.ignore: list[re.Pattern] = []
        self._nav_requests: set[int] = set()
        page.on("request", self._start)
        page.on("response", self._response)
        page.on("requestfinished", self._end)
        page.on("requestfailed", self._end)

    def _start(self, req) -> None:
        url = req.url
        # Yangi hujjat yuklanishi (goto, reload, ilovaning o'zi qayta yo'naltirishi) boshlandi — javobi kelganda tozalanadi.
        try:
            is_nav = req.is_navigation_request() and req.frame == self.page.main_frame
        except PlaywrightError:      # frame aniqlanmadi (service worker so'rovi) — oddiy so'rov sifatida davom etadi
            is_nav = False
        if is_nav:
            self._nav_requests.add(id(req))
            return
        m = BACKEND.search(url)
        if m is None or any(x in url for x in _SHELL_REQUESTS) or any(p.search(url) for p in self.ignore):
            return
        self.pending[id(req)] = (url[m.end():].split("?")[0], time.monotonic())
        self.last = time.monotonic()

    def _response(self, resp) -> None:
        """Asosiy freymning hujjat so'roviga javob keldi = YANGI HUJJAT commit bo'lyapti: eski hujjatning tugallanmagan
        so'rovlari uziladi va ular uchun tugash hodisasi KELMAYDI. Eski hujjat commit'gacha ishlab turadi va shu
        oraliqda ham so'rov yuboradi (jonli, 17.11.2026: goto bilan bir vaqtda ilovaning SPA o'tishi → `:table`,
        `load_user_large_setting` 30 s «osilib» qoldi, timing = -1) — shuning uchun navigatsiya BOSHIDA emas, shu
        yerda tozalanadi. Bir hujjat ichidagi (SPA) o'tishda tozalanmaydi."""
        key = id(resp.request)
        if key in self._nav_requests:
            self._nav_requests.discard(key)
            self.pending.clear()
            self.last = time.monotonic()

    def _end(self, req) -> None:
        self._nav_requests.discard(id(req))
        if self.pending.pop(id(req), None) is not None:
            self.last = time.monotonic()

    def reset(self) -> None:
        """Yangi navigatsiya oldidan: eski hujjatning uzilgan so'rovlari kutilmaydi."""
        self.pending.clear()

    def active(self) -> list[str]:
        now = time.monotonic()
        for key in [k for k, (_, t) in self.pending.items() if now - t > self.STALE_S]:
            del self.pending[key]
        return [u for u, _ in self.pending.values()]


class KassaBudget:
    """Shard kassasi qoldig'i (CODE-055): S0 da tekshirilmaydi (None). Boshqa profilda sessiya boshida o'qiladi
    (kz_page) va har «Выдано» dan oldin `spend()` — qoldiq yetmasa RuntimeError (kirim qilinmaydi, skip emas).
    CODE-053: xdist'da (-n N) worker'lar bitta filial kassasini sarflaydi — qoldiq run bo'yicha UMUMIY fayl hisobida
    (`_ledger`, fcntl qulfi): birinchi o'qigan worker yozadi, keyingilar shu hisobdan ayiradi (worker'lar yig'indisi)."""

    balance: float | None = None
    kassa: str = ""
    unread: str = ""        # CODE-056: qoldiq o'qilmadi (sabab) — har «Выдано» RuntimeError, 0 deb taxmin qilinmaydi
    _ledger: str | None = None

    @classmethod
    def start(cls, kassa: str, kassa_id: int, balance: float | None, note: str) -> str:
        """Sessiya boshida: o'qilgan qoldiq (None — o'qilmadi, `note` sababi). Log uchun izoh qaytaradi."""
        cls.kassa, cls.unread, cls.balance = kassa, ("" if balance is not None else note), balance
        run = os.getenv("PYTEST_XDIST_TESTRUNUID")
        if not run or balance is None:
            return note
        cls._ledger = os.path.join(tempfile.gettempdir(), f"qa_kz_kassa_{run}_{kassa_id}.json")
        st = cls._update(lambda st: st.setdefault("balance", balance))
        return f"{note}; xdist umumiy hisobi: {st['balance']:,.0f} ({cls._ledger})"

    @classmethod
    def _update(cls, fn) -> dict:
        """Ledger faylini qulf ostida o'qib `fn(state)` qo'llaydi va yozadi."""
        with open(cls._ledger, "a+", encoding="utf-8") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.seek(0)
            raw = f.read()
            st = json.loads(raw) if raw else {}
            fn(st)
            f.seek(0)
            f.truncate()
            json.dump(st, f)
            return st

    @classmethod
    def spend(cls, amount: float) -> None:
        if cls.unread:
            raise RuntimeError(f"{cls.kassa} qoldig'i o'qilmadi: {cls.unread} — «Выдано» qilinmaydi (muhit)")
        if cls.balance is None:
            return
        if cls._ledger:
            ok = []

            def take(st):
                ok.append(amount <= st["balance"])
                if ok[0]:
                    st["balance"] -= amount
            cls.balance = cls._update(take)["balance"]      # boshqa worker'lar sarfi ham shu yerda ko'rinadi
            if not ok[0]:
                cls._short(amount, cls.balance)
            return
        if amount > cls.balance:
            cls._short(amount, cls.balance)
        cls.balance -= amount

    @classmethod
    def _short(cls, amount: float, balance: float) -> None:
        raise RuntimeError(f"{cls.kassa} qoldig'i yetarli emas: kerak {amount:,.0f}, qoldiq {balance:,.0f} "
                           f"(kirim qilinmaydi — MOKHIR-019 dan keyin qayta yurgiziladi)")


class KzListPage:
    """a2 ro'yxat sahifasi: ochish, ustunlar, toolbar tugmalari, xato oynasi."""

    PATH: str = ""      # /a2/... (base_url ga qo'shiladi)
    TITLE: str = ""     # document.title (forma nomi)
    HAS_GRID: bool = True
    # CODE-056: testlar o'qiydigan ro'yxat ustunlari. Ustun ko'rinishi — user'ning shaxsiy jadval sozlamasi
    # (mohir@xan da qo'shimcha ustunlar yoqilgan, yangi shard user'ida standart). `open()` birinchi marta shu
    # ustunlarni tekshiradi; yo'qlarini S0 bo'lmagan profilda o'z test user'i uchun «Настройка таблицы» da yoqadi.
    COLUMNS: tuple[str, ...] = ()
    _columns_checked: set[str] = set()     # sessiyada tekshirilgan PATH'lar (barcha sahifalar uchun umumiy)

    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url
        self.b = BasePage(page)
        if getattr(page, "_kz_net", None) is None:
            page._kz_net = _Net(page)
        self.net: _Net = page._kz_net

    # ---- hodisa kutishlari (CODE-038: qotib qolgan wait_for_timeout o'rniga) ---------------------
    SETTLE_TIMEOUT_S = 30

    def settle(self, quiet_ms: int = 300, timeout_s: int = SETTLE_TIMEOUT_S) -> None:
        """Server «tinchiguncha» kutadi: `/xtrade/b/` so'rovlari tugagan va chaqiruvdan beri kamida `quiet_ms`
        davomida yangisi boshlanmagan; so'ng brauzer 2 kadr chizadi. Server tez bo'lsa ~`quiet_ms`, sekin bo'lsa
        javob kelguncha. `timeout_s` ichida tugamasa — RuntimeError (muhit), bug orqasiga yashirinmaydi."""
        start = time.monotonic()
        while True:
            now = time.monotonic()
            active = self.net.active()
            if not active and (now - max(self.net.last, start)) * 1000 >= quiet_ms:
                break
            if now - start > timeout_s:
                raise RuntimeError(f"Muhit xatosi: {timeout_s} s ichida server so'rovlari tugamadi (timeout): {active[:5]} "
                                   f"(url={self.page.url})")
            self.page.wait_for_timeout(50)      # hodisa siklini aylantirish (poll qadami, qat'iy kutish emas)
        try:
            self.page.evaluate(_RAF2_JS)
        except PlaywrightError as e:            # sahifa shu paytda navigatsiya qilayotgan bo'lsa — chizish kutilmaydi
            print(f"[kz] settle: kadr kutilmadi ({str(e).splitlines()[0][:80]})")

    def wait_dialog_or_left(self, form_url: str, timeout_ms: int = 5_000) -> None:
        """Tugma bosilgach: oyna (tasdiq/xato) chiqishini YOKI forma yopilishini kutadi (≤ `timeout_ms`).
        Hech biri bo'lmasa xato emas — keyingi qadam (wait_left_form / confirm) o'z chegarasi bilan aniqlaydi."""
        deadline = time.monotonic() + timeout_ms / 1000
        while time.monotonic() < deadline:
            if self.page.locator("[role=dialog]:visible").count() or self.page.url != form_url:
                return
            self.page.wait_for_timeout(50)

    def wait_row_selected(self, row, timeout_ms: int = 5_000) -> bool:
        """Qator bosilgach tanlangani (`smt-expanded` klassi — jonli, 17.11.2026) va amal tugmalari ro'yxati
        barqarorlashishini kutadi. Qaytaradi: tanlandi-mi (False — chaqiruvchi o'z tekshiruvi bilan xato beradi)."""
        deadline = time.monotonic() + timeout_ms / 1000
        selected, prev = False, None
        while time.monotonic() < deadline:
            selected = "smt-expanded" in (row.get_attribute("class") or "")
            cur = self.page.locator("main button:visible").all_inner_texts()
            if selected and cur == prev:
                return True
            prev = cur
            self.page.wait_for_timeout(100)
        return selected

    # ---- navigatsiya --------------------------------------------------------------------------
    @property
    def url(self) -> str:
        return self.base_url + self.PATH

    def goto(self, path: str, ready: str, attempts: int = 3) -> None:
        """a2 sahifani ochadi va `ready` selektori chiqquncha kutadi.

        Jonli kuzatuv (10.11.2026): login'dan keyingi BIRINCHI a2 sahifa ba'zan 20+ s oq (bo'sh) turadi;
        qayta yuklash bilan ochiladi. Shuning uchun `attempts` marta urinadi, oxirgisida xato ko'tariladi.
        """
        for attempt in range(1, attempts + 1):
            started = time.strftime("%H:%M:%S")
            self.net.reset()
            try:
                # CODE-011: goto'ning o'zi ham (server 60 s javob bermasa) qayta urinishga kiradi — faqat navigatsiya,
                # yozuv yaratmaydi.
                self.page.goto(self.base_url + path, wait_until="commit", timeout=60_000)
                self.page.locator(ready).first.wait_for(state="attached", timeout=45_000)
            except PlaywrightTimeout as e:
                what = "goto 60 s" if "goto" in str(e).lower() else f"«{ready}» 45 s"
                msg = f"[kz] {path}: {attempt}-urinish ({started}) — {what} timeout"
                print(msg)
                allure.attach(msg, name=f"goto qayta urinish {attempt}", attachment_type=allure.attachment_type.TEXT)
                if attempt == attempts:
                    raise
                continue
            self.settle()      # CODE-038: 1,2 s o'rniga — sahifaning boshlang'ich so'rovlari tugashi
            return

    def open(self) -> None:
        """Route bo'yicha ochadi: title forma nomiga aylanadi, grid bo'lsa sarlavhalar chiziladi."""
        # 0-sarlavha bo'sh (checkbox) — 1-chisi matnli ustun. Grid yo'q sahifada — asosiy tugma.
        # M-7 (CODE-031): ro'yxat i18n'siz chizilsa (sarlavhalar «table.…», tugma «change status») — 1 marta qayta
        # ochiladi; baribir xom bo'lsa RuntimeError (muhit), test assert'iga yetib bormaydi.
        raw: list[str] = []
        for attempt in (1, 2):
            self.goto(self.PATH, "smt-cell-header >> nth=1" if self.HAS_GRID else "main button:has-text('Сформировать')")
            expect(self.page).to_have_title(re.compile(re.escape(self.TITLE)), timeout=30_000)
            raw = self.raw_i18n()
            if raw:                                   # tarjima kechikib kelgan bo'lishi mumkin — bir oz kutib qayta
                self.page.wait_for_timeout(2_500)
                raw = self.raw_i18n()
            if not raw:
                self._ensure_columns()
                return
            msg = f"[kz] M-7: {self.TITLE} — i18n xom ({raw[:5]}), {attempt}-ochish"
            print(msg)
            allure.attach(msg, name=f"M-7 i18n {attempt}", attachment_type=allure.attachment_type.TEXT)
        raise RuntimeError(f"M-7: i18n yuklanmadi — «{self.TITLE}» 2 marta ochildi, xom kalitlar: {raw[:8]}")

    def _ensure_columns(self) -> None:
        """CODE-056: `COLUMNS` dagi ustunlar jadvalda ko'rinishi (sessiyada har PATH uchun 1 marta).
        Yo'qlari S0 da (mohir@xan) o'zgartirilmaydi — faqat yoziladi, testning o'z assert'i ko'rsatadi.
        Boshqa profilda: ⋮ → «Настройка таблицы» → «Неактивные поля» dagi ustunni «+» → «Сохранить» → ro'yxat qayta
        ochiladi. Sozlamada umuman yo'q ustun yoqilmaydi (mahsulot farqi — assert ko'rsatadi, bu yerda yashirilmaydi).
        Saqlangach ham ko'rinmasa — RuntimeError (tayyorlash)."""
        if not self.COLUMNS or not self.HAS_GRID or self.PATH in KzListPage._columns_checked:
            return
        missing = [c for c in self.COLUMNS if c not in self.column_headers()]
        if not missing:
            KzListPage._columns_checked.add(self.PATH)
            return
        if OWN_PROFILE == "s0":
            print(f"[kz] {self.TITLE}: ustunlar ko'rinmaydi {missing} — S0 (mohir@xan) jadval sozlamasi o'zgartirilmaydi")
            KzListPage._columns_checked.add(self.PATH)
            return
        enabled = self._enable_columns(missing)
        msg = f"[kz] {self.TITLE}: {OWN_PROFILE} user jadval sozlamasida yoqildi {enabled}; sozlamada yo'q: " \
              f"{[c for c in missing if c not in enabled]}"
        print(msg)
        allure.attach(msg, name="jadval ustunlari (CODE-056)", attachment_type=allure.attachment_type.TEXT)
        KzListPage._columns_checked.add(self.PATH)
        if not enabled:
            return
        self.open()
        still = [c for c in enabled if c not in self.column_headers()]
        if still:
            raise RuntimeError(f"Tayyorlash: «{self.TITLE}» ustunlari saqlangach ham ko'rinmaydi: {still}")

    def _enable_columns(self, names: list[str]) -> list[str]:
        """Jadval sozlamasi dialogida `names` dan «Неактивные поля» da borlarini faollashtiradi va saqlaydi.
        Qaytaradi: yoqilganlar. Dialog ochilmasa / yopilmasa — RuntimeError."""
        self.page.locator("main smt-button-group-item[smticon='dots-vertical']:visible").last.click()
        item = self.page.get_by_role("menuitem", name="Настройка таблицы")
        expect(item).to_be_visible(timeout=10_000)
        item.click()
        dlg = self.page.locator(".cdk-overlay-pane:visible").filter(has_text="Неактивные поля").last
        try:
            expect(dlg).to_be_visible(timeout=15_000)
        except AssertionError as e:
            raise RuntimeError(f"Tayyorlash: «{self.TITLE}» — «Настройки таблицы» oynasi ochilmadi") from e
        enabled = []
        for name in names:
            chip = dlg.locator("smt-sortable-card.smt-settings-extra-item").filter(
                has=self.page.get_by_text(name, exact=True))
            if chip.count() != 1:
                continue
            chip.locator("button").last.click()
            expect(chip).to_have_count(0, timeout=5_000)      # «Активные поля» ga o'tdi
            enabled.append(name)
        button = "Сохранить" if enabled else "Отменить"
        dlg.get_by_role("button", name=button, exact=True).click()
        try:
            expect(dlg).to_be_hidden(timeout=15_000)
        except AssertionError as e:
            raise RuntimeError(f"Tayyorlash: «{self.TITLE}» — «Настройки таблицы» «{button}» dan keyin yopilmadi") from e
        self.settle()                                         # saqlash so'rovi tugashi
        return enabled

    def expect_form(self, title_part: str, reopen=None, timeout_ms: int = 60_000) -> None:
        """Forma sarlavhasida `title_part` borligini kutadi (BasePage.expect_form_open o'rniga, CODE-043).
        Sarlavha xom i18n bilan chiqsa («… (edit)» — M-7; 3 s o'zgarmasa yoki ro'yxat kalitlari `raw_i18n()` xom bo'lsa):
        `reopen` berilgan bo'lsa forma 1 marta qayta ochiladi; baribir xom — RuntimeError «M-7: i18n yuklanmadi».
        Sarlavha `timeout_ms` da kutilganga aylanmasa (xom ham emas) — RuntimeError (tayyorlash/muhit)."""
        title = ""
        for attempt in (1, 2):
            deadline = time.monotonic() + timeout_ms / 1000
            raw_since = None
            while True:
                now = time.monotonic()
                title = self.page.title()
                if title_part in title:
                    return
                if _RAW_TITLE.search(title) or (title != "Smartup Online" and self.raw_i18n()):
                    raw_since = raw_since or now
                    if now - raw_since >= 3:
                        break
                else:
                    raw_since = None
                if now >= deadline:
                    raise RuntimeError(f"Tayyorlash: forma sarlavhasi {timeout_ms // 1000} s da «{title_part}» bo'lmadi — "
                                       f"«{title}» (url={self.page.url})")
                self.page.wait_for_timeout(100)       # poll qadami
            msg = f"[kz] M-7: forma sarlavhasi xom «{title}» (kutilgan «{title_part}»), {attempt}-ochish"
            print(msg)
            allure.attach(msg, name=f"M-7 i18n forma {attempt}", attachment_type=allure.attachment_type.TEXT)
            if reopen is None or attempt == 2:
                break
            reopen()
        raise RuntimeError(f"M-7: i18n yuklanmadi — forma sarlavhasi xom «{title}» (kutilgan «{title_part}», "
                           f"url={self.page.url})")

    def raw_i18n(self) -> list[str]:
        """Tarjima qilinmagan (xom) i18n kalitlari: «table.…» ustun sarlavhalari va «change status» tugmasi (M-7)."""
        headers = [t.strip() for t in self.page.locator("smt-cell-header").all_inner_texts()]
        buttons = [t.strip() for t in self.page.locator("main button:visible").all_inner_texts()]
        return [t for t in headers if _RAW_HEADER.fullmatch(t)] + [t for t in buttons if t in _RAW_BUTTONS]

    # ---- tasdiq / xato oynalari ---------------------------------------------------------------
    def confirm(self, answer: str = "Да", timeout: int = 15_000) -> str:
        """Ochiq «Подтверждение» oynasi matnini qaytaradi va `answer` tugmasini bosadi."""
        dlg = self.page.locator("[role=dialog]:visible").last
        try:
            dlg.wait_for(state="visible", timeout=timeout)
        except PlaywrightTimeout as e:
            # CODE-006: expect() → AssertionError xfail(raises=AssertionError) ostida bug deb yashirinardi.
            invalid = self.page.locator("main input.ng-invalid:visible, main [aria-invalid=true]:visible").count()
            raise RuntimeError(f"Tasdiq oynasi chiqmadi ({timeout} ms, url={self.page.url}, "
                               f"invalid maydonlar={invalid})") from e
        text = dlg.inner_text().strip()
        handle = dlg.element_handle()
        dlg.get_by_role("button", name=answer, exact=True).click()
        # CODE-038: 0,8 s o'rniga — tasdiq oynasi yopilishi (≤ 10 s). Yopilmasa (o'rnida xato chiqqan) — xato emas:
        # chaqiruvchi error_dialog_text / wait_left_form bilan aniqlaydi.
        try:
            handle.wait_for_element_state("hidden", timeout=10_000)
        except PlaywrightTimeout:
            print(f"[kz] confirm «{answer}»: oyna 10 s da yopilmadi (url={self.page.url})")
        except PlaywrightError as e:              # element DOM'dan olib tashlangan — oyna yopilgan
            if "not attached" not in str(e) and "detached" not in str(e):
                raise
        return text

    def wait_left_form(self, form_url: str, timeout_s: int = 40) -> str | None:
        """Saqlash/o'tkazishdan keyin: forma yopilishini (URL `form_url` dan o'zgaradi) YOKI «Ошибка» oynasini kutadi.
        Qaytaradi: xato matni yoki None (forma yopildi). Ikkalasi ham bo'lmasa — RuntimeError (tayyorlash xatosi, xfail ostiga tushmaydi)."""
        for _ in range(timeout_s * 2):
            err = self.error_dialog_text()
            if err:
                return err
            if self.page.url != form_url:
                return None
            self.page.wait_for_timeout(500)       # poll qadami (URL o'zgarishi / xato oynasi)
        raise RuntimeError(f"{timeout_s} s ichida forma yopilmadi va xato chiqmadi: {self.page.url}")

    def submit(self, button: str = "Сохранить") -> str | None:
        """Forma tugmasi → (tasdiq bo'lsa «Да») → forma yopilishini kutadi. Qaytaradi: xato matni yoki None.
        Tasdiq oynasi ham, xato ham chiqmasa va forma yopilmasa — RuntimeError (wait_left_form)."""
        form_url = self.page.url
        self.b.click_button(button)
        self.wait_dialog_or_left(form_url)        # CODE-038: 1 s o'rniga — oyna yoki forma yopilishi
        err = self.error_dialog_text()
        if err:
            return err
        if self.page.locator("[role=dialog]:visible").count():
            self.confirm("Да")
        return self.wait_left_form(form_url)

    def close_error_dialog(self) -> None:
        dlg = self.page.locator("[role=dialog]:visible").last
        handle = dlg.element_handle()
        dlg.get_by_role("button", name="Закрыть", exact=True).first.click()
        try:                                      # CODE-043: 0,6 s o'rniga — oyna yopilishi (≤ 5 s)
            handle.wait_for_element_state("hidden", timeout=5_000)
        except PlaywrightTimeout:
            print(f"[kz] xato oynasi 5 s da yopilmadi (url={self.page.url})")
        except PlaywrightError as e:              # element DOM'dan olib tashlangan — oyna yopilgan
            if "not attached" not in str(e) and "detached" not in str(e):
                raise

    def row_actions(self, row) -> list[str]:
        """Qator katagini bosib, paydo bo'lgan amal tugmalari ro'yxati (yangi chiqqanlari)."""
        before = [t.strip() for t in self.page.locator("main button:visible").all_inner_texts() if t.strip()]
        row.locator("div.smt-cell").nth(1).click()
        self.wait_row_selected(row)               # CODE-038: 1,2 s o'rniga — qator tanlanishi va tugmalar
        after = [t.strip() for t in self.page.locator("main button:visible").all_inner_texts() if t.strip()]
        return [t for t in after if t not in before]

    def red_fields(self) -> list[str]:
        """Qizil ramka bilan belgilangan smt-control yorliqlari (klass border-error-N / outline-error-N; jonli, 11.11.2026).
        «text-error-500» (yulduzcha) hisobga olinmaydi."""
        return self.page.evaluate(_RED_JS)

    def form_labels(self) -> list[str]:
        """Ko'rinadigan barcha <label> matnlari (smt-control, radio, checkbox), takrorlarsiz."""
        return self.page.evaluate(_LABELS_JS)

    def tabs_without_error(self) -> dict:
        """Har tabni ochib, xato oynasi bor-yo'qligi: {tab: xato matni yoki None}."""
        out = {}
        for name in [t.strip() for t in self.page.locator("main [role=tab]:visible").all_inner_texts() if t.strip()]:
            self.page.get_by_role("tab", name=name, exact=True).first.click()
            self.settle()      # CODE-043: 1,5 s o'rniga — tab ma'lumoti so'rovlari
            out[name] = self.error_dialog_text()
        return out

    def select_list_row(self, text: str) -> None:
        """Ro'yxatda qidirib, `text` katagini bosib qatorni tanlaydi (amal tugmalari chiqadi:
        Просмотр / Изменить / Провести / Удалить — jonli, 10.11.2026)."""
        self.search(text)
        row = self.row(text)
        expect(row).to_be_visible(timeout=20_000)
        row.get_by_text(text, exact=True).first.click()
        self.wait_row_selected(row)               # CODE-038: 0,8 s o'rniga

    # ---- o'qish -------------------------------------------------------------------------------
    def column_headers(self) -> list[str]:
        return [t.strip() for t in self.page.locator("smt-cell-header").all_inner_texts() if t.strip()]

    def toolbar_buttons(self) -> list[str]:
        """Ko'rinadigan matnli tugmalar (yuqori menyu va sahifalash raqamlarisiz)."""
        texts = [t.strip() for t in self.page.locator("button:visible").all_inner_texts()]
        return [
            t for t in texts
            if t and t not in _TOP_MENU and "\n" not in t and not re.fullmatch(r"[\d/]+", t)
        ]

    def body_text(self) -> str:
        return self.page.locator("body").inner_text()

    def error_dialog_text(self) -> str | None:
        """Ochiq «Ошибка» oynasi matni (bo'lmasa None)."""
        dialogs = self.page.locator("[role=dialog]:visible")
        for i in range(dialogs.count()):
            txt = dialogs.nth(i).inner_text()
            if "Ошибка" in txt or "Не удалось загрузить" in txt:
                return txt.strip()
        return None

    # ---- ro'yxat amallari (keyingi vazifalar uchun) -------------------------------------------
    SEARCH_TIMEOUT_S = 30

    def search(self, text: str) -> None:
        """«Поиск...» → Enter va qidiruv so'rovi JAVOBINI kutadi (CODE-038: 1,5 s o'rniga; namuna — CODE-024
        `search_list_row`). So'rov: ro'yxatning POST `/xtrade/(ka/)b/…:table` (yoki tanasida `text` bo'lgan POST). Javob
        `SEARCH_TIMEOUT_S` da kelmasa yoki 200 bo'lmasa — RuntimeError (muhit). Maydonda shu matn turgan bo'lsa
        (ilova bir xil matnga qayta so'rov yubormaydi — jonli 16.11.2026) faqat server tinchishi kutiladi."""
        box = self.page.get_by_placeholder("Поиск...").first
        expect(box).to_be_visible(timeout=30_000)
        if box.input_value() == text:
            box.press("Enter")
            self.settle()
            return
        needle = json.dumps(text)[1:-1]

        def is_search(resp) -> bool:
            # Ro'yxatning `:table` so'rovi (open() dagi settle() dan keyin boshlang'ich yuklanish tugagan — bu qidiruvniki)
            # yoki tanasida matn bor POST. Matnning o'ziga tayanilmaydi: `_` kabi belgilar so'rovda boshqacha
            # kodlanadi (jonli, 17.11.2026: «…Xodimay_012» tanada topilmadi).
            req = resp.request
            if req.method != "POST" or not BACKEND.search(resp.url):
                return False
            body = req.post_data or ""
            return resp.url.split("?")[0].endswith(":table") or text in body or needle in body

        try:
            with self.page.expect_response(is_search, timeout=self.SEARCH_TIMEOUT_S * 1000) as info:
                box.fill(text)
                box.press("Enter")
        except PlaywrightTimeout as e:
            raise RuntimeError(f"Muhit xatosi (ro'yxat qidiruvi «{text}»): {self.SEARCH_TIMEOUT_S} s ichida javob kelmadi "
                               f"(timeout, url={self.page.url})") from e
        if info.value.status != 200:
            raise RuntimeError(f"Muhit xatosi (ro'yxat qidiruvi «{text}»): {info.value.url.split('/xtrade')[-1]} → "
                               f"{info.value.status}")
        self.settle(quiet_ms=150)

    def row(self, text: str):
        """`.smt-data-row` ichida matni bo'yicha qator."""
        return self.page.locator("smt-data-table .smt-data-row").filter(has_text=text).first

    def row_action(self, name: str) -> None:
        """Tanlangan qator ostidagi amal (Просмотр / Изменить / Провести / Удалить …)."""
        self.b.click_button(name, exact=False)

    def list_row(self, text: str, ready: str = "Валюта") -> dict:
        """Ro'yxatda `text` bo'yicha qidirib, YAGONA qator {ustun: matn}. Ro'yxat kataklari kech to'ladi
        (jonli, 13.11.2026: qidiruvdan oldin «Валюта»/«Выдано» bo'sh) — `ready` ustuni to'lguncha 3 marta o'qiladi."""
        self.open()
        self.search(text)
        headers = [h.strip() for h in self.page.locator("smt-data-table smt-cell-header").all_inner_texts()][1:]
        row = {}
        # CODE-038: 1,5 + 3 + 4,5 s o'rniga — `ready` ustuni to'lguncha (≤ 9 s) har 250 ms da o'qiladi
        rows = self.page.locator("smt-data-table .smt-data-row").filter(has_text=text)
        deadline = time.monotonic() + 9
        while True:
            n = rows.count()
            if n == 1:
                row = dict(zip(headers, [c.strip() for c in rows.first.locator("div.smt-cell").all_inner_texts()]))
                if row.get(ready):
                    return row
            if time.monotonic() >= deadline:
                break
            self.page.wait_for_timeout(250)       # poll qadami
        if n != 1:
            raise RuntimeError(f"Ro'yxatda «{text}» qatori {n} ta (1 kutilgan)")
        raise RuntimeError(f"«{text}» qatori to'liq yuklanmadi: {row}")

    def delete_own_row(self, name: str, prefix: str = OWN_PREFIX) -> str | None:
        """O'z yozuvini ro'yxatdan o'chiradi (CODE-020): nom `prefix` bilan boshlanishi SHART, qidiruvda YAGONA qator →
        «Удалить» → «Да» → qator yo'qolgani. Qaytaradi: xato matni yoki None (o'chirildi). Begona nom — PermissionError."""
        if not name.startswith(prefix):
            raise PermissionError(f"«{name}» — «{prefix}» emas, o'chirilmaydi")
        acts = self.list_actions(name)
        if "Удалить" not in acts:
            return f"«Удалить» tugmasi yo'q (amallar: {acts})"
        list_url = self.page.url
        self.b.click_button("Удалить")
        self.wait_dialog_or_left(list_url)        # CODE-038: 0,8 s o'rniga — tasdiq yoki xato oynasi
        err = self.error_dialog_text()
        if err:
            return err
        self.confirm("Да")
        self.settle()                             # CODE-038: 1,5 s o'rniga — o'chirish so'rovi tugashi
        err = self.error_dialog_text()
        if err:
            return err
        for attempt in range(1, 4):
            self.open()
            self.search(name)                     # javobga bog'langan — natija shu zahoti ishonchli
            if self.page.locator("smt-data-table .smt-data-row").filter(has_text=name).count() == 0:
                return None
            self.page.wait_for_timeout(1_500 * attempt)   # faqat qator hali ko'rinsa (indeks kechikishi) — qayta urinish oralig'i
        return f"«{name}» o'chirilgach ham ro'yxatda (3 tekshiruv)"

    def list_actions(self, text: str, _retry: bool = True) -> list[str]:
        """Ro'yxatni qayta ochib, `text` qatorini bosadi — chiqqan amal tugmalari."""
        self.open()
        self.search(text)
        rows = self.page.locator("smt-data-table .smt-data-row").filter(has_text=text)
        expect(rows.first).to_be_visible(timeout=20_000)
        if rows.count() != 1:
            raise RuntimeError(f"Ro'yxatda «{text}» qatori {rows.count()} ta (1 kutilgan)")
        acts = self.row_actions(rows.first)
        raw = [a for a in acts if a in _RAW_BUTTONS]
        if raw and _retry:                            # M-7: amal tugmalari xom — ro'yxat 1 marta qayta ochiladi
            print(f"[kz] M-7: {self.TITLE} — amal tugmalari xom ({raw}), qayta ochiladi")
            return self.list_actions(text, _retry=False)
        if raw:
            raise RuntimeError(f"M-7: i18n yuklanmadi — «{self.TITLE}» amal tugmalari xom: {raw} (2 urinish)")
        return acts

    def transactions(self) -> dict:
        """Tanlangan qator ostidagi «Проводки» (yangi tab, HTML hisobot …:transactions?rt=htmla) — o'qib, tabni yopadi.
        Qaytaradi {journals: ["Кассовые документы: 111287 (Расход)", …], rows: [{created, date, debit, debit_sub,
        credit, credit_sub, amount}], text}. Qator (TAB bilan ajratilgan): Дата создания | Дата | Дебет | Субконто |
        Кредит | Субконто | Кол-во | Сумма (jonli, 13.11.2026)."""
        with self.page.context.expect_page(timeout=30_000) as new:
            self.b.click_button("Проводки")
        tab = new.value
        try:
            tab.wait_for_load_state()
            tab.get_by_text("Журнал документов").first.wait_for(timeout=45_000)
            tab.wait_for_timeout(1_500)      # TODO: sabab — yangi tab (HTML hisobot) chizilishi; bu sahifa settle() kuzatuvida emas
            text = tab.locator("body").inner_text()
        finally:
            tab.close()
        journals = [ln.split("Журнал документов:", 1)[1].strip() for ln in text.splitlines()
                    if ln.strip().startswith("Журнал документов:")]
        rows = []
        for ln in text.splitlines():
            f = [x.strip() for x in ln.split("\t")]
            if len(f) >= 8 and re.fullmatch(r"\d\d\.\d\d\.\d{4} \d\d:\d\d:\d\d", f[0]):
                rows.append({"created": f[0], "date": f[1], "debit": f[2], "debit_sub": f[3], "credit": f[4],
                             "credit_sub": f[5], "amount": num(f[7])})
        return {"journals": journals, "rows": rows, "text": text}



def num(text: str) -> float:
    """«100 000» / «0.000001» / «» → son (bo'sh = 0)."""
    t = re.sub(r"[\s\u00a0]", "", text or "").replace(",", ".")
    return float(t) if t else 0.0
