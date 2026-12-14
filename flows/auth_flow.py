"""
Auth oqimi — login / active-session kill / dashboard / filial switch / logout / relogin.

Ikkala server UI'sini qo'llab-quvvatlaydi (server["ui"] bo'yicha tarmoqlanadi):
  - "legacy" (xtrade) — eski UI: "Активные сеансы" modal, "Trade" heading, .pt-3.px-2 filial, #kt_header logout
  - "new"    (online) — yangi Angular UI: /concurrent_session_list sahifasi,
                        header org-switcher (chevron), avatar menyu -> "Выйти"

Boshqa testlarda `auth` fixture orqali avtomatik login+logout ICHIDA ishlatiladi.
Misol:
    def test_something(auth):
        auth.switch_filial("Boshqa filial")               # istalgancha filial switch
        auth.relogin(email="admin@test", password="greenwhite")  # login/parol o'zgartirish
        ...                                                # test tanasi login va logout ICHIDA
"""
import re
import time

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, expect
from playwright.sync_api import TimeoutError as PlaywrightTimeout

from pages.base_page import BasePage
from pages.login_page import LoginPage


# ======================================================================================================================
# YANGI ONLINE UI selektorlari
# ======================================================================================================================
_ORG_SWITCHER_NEW  = 'header button:has([aria-label="chevron-selector-vertical-icon"])'
# CODE-021 (jonli 14.11.2026): header yangilandi — avatar tugmasi `button.cdk-menu-trigger.ud-trigger`, aria/testid yo'q.
# Barqaror belgi: header'dagi menyu tugmalaridan faqat foydalanuvchi menyusida avatar <img> bor (Plugin Marketplace /
# Quick Actions tugmalarida yo'q). Eski klass zanjiri — fallback (frontend qaytsa).
_AVATAR_NEW        = 'header button[aria-haspopup=menu]:has(img)'
_AVATAR_NEW_OLD    = 'header button.cdk-menu-trigger.space-x-2'
# CODE-052 (jonli 19.11.2026): rasmsiz user'da (qa_s3_cb@xan) avatar o'rnida bosh harf («Q») — <img> yo'q, klass ud-trigger
_AVATAR_NEW_INITIAL = 'header button.cdk-menu-trigger.ud-trigger'
_CLOSE_SESSION_NEW = 'button[aria-label^="Close session"]'

# Login xatosi matni (noto'g'ri login/parol, bloklangan hisob va h.k.).
# "Пароль" label va "Забыли пароль?" linkiga tegmaslik uchun aniq iboralar.
_AUTH_ERROR_RE = re.compile(
    r"логин или пароль|(неправильн|неверн|ошибочн)\w*\s+(логин|парол)|не найден|заблокир",
    re.I,
)


# CODE-120: xato matni FAQAT login xato blokida qidiriladi. Sahifa bezagida ham «заблокирован: превышен лимит» bor
# (`app-auth-stage`) — butun sahifadan qidirish uni server xatosi deb o'qib, run'ni to'xtatgan (14.12, 6038).
_AUTH_ERROR_BOX = "app-auth-alert, .auth-alert"
_LOG_IN_PATH = "/b/biruni/s$log_in"

# CODE-066: vaqtinchalik paroldagi user — server har sahifani «Пароль (изменение)» ga yo'naltiradi (CODE-063, s1b).
_PASSWORD_CHANGE_PATH = "/md/change_password"

# CODE-057: login formasi (input#login) kutish — bir urinish; chiqmasa sahifa 1 marta qayta ochiladi.
_LOGIN_FORM_TIMEOUT = 30_000


class LoginBlocked(AssertionError):
    """Login o'tmadi va qayta urinish foydasiz (vaqtinchalik parol, noto'g'ri parol) — root conftest run'ni to'xtatadi."""


class LoginServerError(RuntimeError):
    """Login so'rovi HTTP 5xx qaytardi — muhit xatosi. LoginBlocked EMAS (user/parol aybdor emas) va test
    assert'i emas (cb_bug xfail uni yashirmasin)."""


def _watch_log_in(page: Page) -> None:
    """Oxirgi `s$log_in` javobi 5xx bo'lsa eslab qoladi; har login urinishida tozalanadi."""
    page._qa_log_in_error = None
    if getattr(page, "_qa_log_in_watched", False):
        return
    page._qa_log_in_watched = True

    def on_response(response):
        if _LOG_IN_PATH in response.url:
            page._qa_log_in_error = response if response.status >= 500 else None

    page.on("response", on_response)


def _raise_if_log_in_failed(page: Page) -> None:
    response = getattr(page, "_qa_log_in_error", None)
    if response is None:
        return
    try:
        body = response.text().strip()[:200]
    except PlaywrightError as e:
        body = f"(javob matni o'qilmadi: {e})"
    raise LoginServerError(f"Server login so'roviga HTTP {response.status} qaytardi: "
                           f"{response.request.method} {response.url} — {body}")


def _password_change_required(page: Page) -> bool:
    if _PASSWORD_CHANGE_PATH in page.url:
        return True
    try:
        return page.get_by_text("Пароль (изменение)", exact=True).first.is_visible()
    except PlaywrightError as e:
        # sahifa navigatsiyada — matn o'qilmadi; URL tekshiruvi keyingi aylanishda takrorlanadi
        print(f"  [auth] «Пароль (изменение)» tekshirilmadi: {e}")
        return False


def _raise_if_password_change(page: Page) -> None:
    if _password_change_required(page):
        who = getattr(page, "_qa_login", "?")
        raise LoginBlocked(f"{who}: vaqtinchalik parol — server parolni almashtirishni talab qilyapti (Mokhir)")


def _ui(server: dict) -> str:
    return server.get("ui", "legacy")


def _login_error_text(page: Page) -> str | None:
    """Login xato blokida ko'rinadigan xato matnini qaytaradi (bo'lmasa None).
    Regex Python'da tekshiriladi: Playwright'ga berilsa JS'da yuradi, u yerda `\\w` kirillga mos kelmaydi
    («Неверный пароль» ushlanmasdi)."""
    try:
        boxes = page.locator(_AUTH_ERROR_BOX)
        for i in range(min(boxes.count(), 5)):
            el = boxes.nth(i)
            if el.is_visible():
                txt = (el.inner_text() or "").strip()
                if _AUTH_ERROR_RE.search(txt):
                    return txt
    except PlaywrightError as e:
        # sahifa navigatsiyada (element ajralib ketdi) — xato matni o'qilmadi, chaqiruvchi boshqa signal bilan tekshiradi
        print(f"  [auth] login xato matni o'qilmadi: {e}")
    return None


# ======================================================================================================================
# QADAM-FUNKSIYALAR (granular)
# ======================================================================================================================

def login(page: Page, server: dict, email: str | None = None, password: str | None = None) -> tuple[str, str]:
    """
    Login sahifasini ochadi va berilgan (yoki default) login/parol bilan kiradi.
    email/password berilmasa — server["credentials"]["default"] ishlatiladi.
    Ishlatilgan (email, password) ni qaytaradi.
    """
    creds = server["credentials"]["default"]
    email = email or creds["email"]
    password = password or creds["password"]

    page.set_default_navigation_timeout(60_000)
    login_url = server["base_url"] + server.get("login_path", "/login.html")
    lp = LoginPage(page, login_url)
    lp.open()
    # CODE-057: «oq sahifa» — SPA ba'zan yuklanmay qoladi (input#login chiqmaydi). 60 s kutish o'rniga 30 s,
    # keyin sahifa 1 marta qayta ochiladi; baribir yo'q bo'lsa — muhit xatosi (RuntimeError, test assert'i emas).
    try:
        lp.element_visible(timeout=_LOGIN_FORM_TIMEOUT)
    except PlaywrightTimeout:
        print(f"  [auth] login formasi {_LOGIN_FORM_TIMEOUT // 1000} s da chiqmadi (URL: {page.url}) — sahifa qayta ochiladi")
        lp.open()
        try:
            lp.element_visible(timeout=_LOGIN_FORM_TIMEOUT)
        except PlaywrightTimeout as e:
            raise RuntimeError(f"login sahifasi yuklanmadi (muhit): input#login 2×{_LOGIN_FORM_TIMEOUT // 1000} s "
                               f"da chiqmadi, URL: {page.url}") from e
    lp.fill_form(email, password)
    _watch_log_in(page)
    lp.submit()
    page._qa_login = email          # CODE-066: xato xabarida qaysi user ekanini ko'rsatish uchun (parol saqlanmaydi)
    return email, password


def kill_active_session(page: Page, server: dict, timeout: int = 8_000) -> bool:
    """
    Active-session oynasi/sahifasi chiqqan-chiqmaganini tekshiradi.
    Chiqqan bo'lsa — BITTA sessiyani kill qiladi.

    Qaytaradi:
        True  — active-session bor edi, bitta sessiya kill qilindi
        False — chiqmadi (kill shart emas)
    """
    if _ui(server) == "new":
        # Yangi online: alohida sahifa /concurrent_session_list,
        # har sessiyada aria-label="Close session <id>" (trash) tugmasi.
        try:
            page.wait_for_url("**/concurrent_session_list**", timeout=timeout)
        except PlaywrightTimeout:
            return False  # active-session sahifasi chiqmadi — kill shart emas (hujjatlangan qaytish qiymati)
        close_btns = page.locator(_CLOSE_SESSION_NEW)
        if close_btns.count() == 0:
            return False
        close_btns.first.click()
        page.wait_for_timeout(2_000)
        return True

    # Eski UI (xtrade): "Активные сеансы" modal.
    try:
        page.get_by_text("Активные сеансы").wait_for(timeout=timeout)
    except PlaywrightTimeout:
        return False  # modal chiqmadi — kill shart emas (hujjatlangan qaytish qiymati)
    page.locator(".btn-danger, .fa-trash").first.click()
    page.wait_for_timeout(2_000)
    return True


def dashboard_opened(page: Page, server: dict) -> None:
    """Dashboard (asosiy ilova) ochilganini tekshiradi."""
    if _ui(server) == "new":
        # Login sahifasidan asosiy ilovaga o'tishni kutamiz. Parallel ravishda
        # login xatosini (noto'g'ri parol kabi) ham tekshiramiz — shunda test
        # 120s "url timeout" o'rniga aniq sabab bilan tez yiqiladi.
        deadline = time.time() + 60
        while time.time() < deadline:
            url = page.url
            _raise_if_log_in_failed(page)
            _raise_if_password_change(page)
            if "auth/login" not in url and "concurrent_session" not in url:
                break  # muvaffaqiyatli o'tdik
            err = _login_error_text(page)
            if err:
                raise LoginBlocked(f"Login muvaffaqiyatsiz — server xabari: «{err}»")
            page.wait_for_timeout(500)
        else:
            err = _login_error_text(page)
            if err:
                raise LoginBlocked(f"Login muvaffaqiyatsiz — server xabari: «{err}»")
            raise AssertionError(f"Dashboard ochilmadi — login'dan keyin URL hali: {page.url}")

        # CODE-066: «Пароль (изменение)» sahifasida ham header (org-switcher) bor va yo'naltirish dashboard'dan keyin
        # keladi — kutish davomida va oxirida tekshiriladi (aks holda keyingi sahifa 45 s timeout beradi).
        switcher = page.locator(_ORG_SWITCHER_NEW)
        deadline = time.time() + 60
        while not switcher.is_visible():
            _raise_if_password_change(page)
            if time.time() > deadline:
                switcher.wait_for(state="visible", timeout=1_000)   # aniq Playwright xatosi
            page.wait_for_timeout(500)
        _raise_if_password_change(page)
    else:
        page.get_by_role("heading", name="Trade").wait_for(state="visible", timeout=120_000)
        _raise_if_password_change(page)


def switch_filial(page: Page, server: dict, name: str) -> None:
    """
    Filial / tashkilot almashtiradi. Test ichida istalgancha chaqirish mumkin.
    """
    if _ui(server) == "new":
        page.locator(_ORG_SWITCHER_NEW).click()
        overlay = page.locator(".cdk-overlay-container")
        overlay.get_by_text(name, exact=True).first.click()
        page.wait_for_timeout(1_500)
        BasePage(page).wait_for_loader()
        return

    # Eski UI (xtrade)
    page.locator(".pt-3.px-2").click()
    link = page.get_by_role("link", name=name, exact=True)
    if not link.is_visible():
        search = page.get_by_role("textbox", name="Поиск организации")
        if search.count() > 0:
            search.fill(name)
    expect(link).to_be_visible()
    link.click()
    BasePage(page).wait_for_loader()
    expect(page.get_by_role("paragraph").filter(has_text=name)).to_be_visible()


def logout(page: Page, server: dict) -> None:
    """Tizimdan chiqadi."""
    if _ui(server) == "new":
        page.locator(_AVATAR_NEW).or_(page.locator(_AVATAR_NEW_INITIAL)).or_(page.locator(_AVATAR_NEW_OLD)).first.click()
        # CODE-074: ba'zan (s0, 22.11 — yozuv yaratuvchi client_bugs testlaridan keyin) menyu tarjimasiz chiqadi:
        # «Выйти» o'rniga i18n kaliti «logout» (yonida «profile», «quick_panel») — ikkalasi ham qabul qilinadi.
        exit_item = page.locator("[role=menu]:visible").get_by_text(re.compile(r"^\s*(Выйти|logout)\s*$")).first
        expect(exit_item).to_be_visible(timeout=10_000)   # menyu mazmuni — to'g'ri tugma ochilganini tasdiqlaydi
        exit_item.click()
        page.wait_for_url("**/auth/login**", timeout=30_000)
        return

    # Eski UI (xtrade): profil → Выйти → да → login.html
    profile = page.locator("#kt_header").get_by_text(
        re.compile(r"^[A-Za-zА-Яа-яЁё]$"), exact=True
    ).first
    if not profile.is_visible():
        profile = page.locator("#kt_header .topbar-item").last
    profile.click()

    logout_btn = page.get_by_role("link", name=" Выйти").first
    logout_btn.wait_for(state="visible", timeout=5_000)
    logout_btn.click()

    yes_btn = page.get_by_role("button", name="да", exact=True)
    yes_btn.wait_for(state="visible", timeout=5_000)
    yes_btn.click()

    page.wait_for_url("**/login.html**")
    page.wait_for_load_state("domcontentloaded")


# ======================================================================================================================
# YUQORI DARAJADAGI YORDAMCHILAR
# ======================================================================================================================

def authorize(page: Page, server: dict, email: str | None = None, password: str | None = None) -> None:
    """To'liq kirish: login → active-session kill (agar bo'lsa) → dashboard tekshirish."""
    login(page, server, email=email, password=password)
    kill_active_session(page, server)
    dashboard_opened(page, server)


class Session:
    """
    `auth` fixture qaytaradigan obyekt — test tanasi login va logout ICHIDA ishlaydi.
    Test ichida filial switch va login/parol o'zgartirish imkonini beradi.
    """

    def __init__(self, page: Page, server: dict):
        self.page = page
        self.server = server

    def switch_filial(self, name: str) -> None:
        switch_filial(self.page, self.server, name)

    def relogin(self, email: str | None = None, password: str | None = None) -> None:
        """Joriy seansdan chiqib, boshqa login/parol bilan qayta kiradi."""
        guard = getattr(self.page, "_qa_guard", None)     # CODE-060: ataylab chiqish — uzilish deb hisoblanmaydi
        if guard is not None:
            guard.active = False
        try:
            logout(self.page, self.server)
            authorize(self.page, self.server, email=email, password=password)
        finally:
            if guard is not None:
                guard.lost, guard.active = None, True

    def logout(self) -> None:
        guard = getattr(self.page, "_qa_guard", None)     # CODE-060: test ataylab chiqdi — nazorat o'chadi
        if guard is not None:
            guard.detach()
        logout(self.page, self.server)
