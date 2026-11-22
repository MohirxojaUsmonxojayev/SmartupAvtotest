"""
Sessiya nazorati (CODE-060) — server qayta ishga tushsa (502 → hamma sessiya 401) run soatlab cho'zilmasin.

Belgilar (biri yetarli):
  - sahifa `/xtrade/b/` so'roviga **401** javob oldi (listener, guard ulangandan keyin);
  - sahifa login oynasida (`/auth/login`, `login.html`) — test davomida tizimdan chiqarib yuborilgan.

Qaror (`SessionGuard.recover`):
  - 1-uzilish → cookie'lar tozalanadi, **1 marta** qayta login (profil user'i, `flows.auth_flow`) + filial;
    joriy test muhit xatosi bilan tugaydi: `SessionLost` (RuntimeError) «sessiya uzildi — qayta kirildi», keyingi
    testlar davom etadi. Function-scoped `auth` sahifasida qayta login shart emas (keyingi test yangi sahifa ochadi).
  - Oldingi uzilishdan `WINDOW_S` (5 daqiqa) ichida yana uzilish yoki qayta login o'tmasa → run to'xtaydi
    (`session.shouldstop`, sabab «server/sessiya: …» — pytest.log «Interrupted:», run_suite summary «Eslatma»).
    `pytest.exit` o'rniga shouldstop: xdist worker'ida ham controller hamma worker'ni to'xtatadi (CODE-066 usuli).

Ulanish: root conftest (`_session_guard` autouse fixture, `pytest_runtest_call` wrapper, `auth` fixture),
`e2e_page` (xs) va `kz_page` (kz) fixture'lari `SessionGuard(...)` ni yaratadi. Parol hech qayerga yozilmaydi.
"""
from __future__ import annotations

import time
from typing import Callable

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page

WINDOW_S = 300                      # shu oraliqda 2-uzilish → run to'xtaydi
STOP_PREFIX = "server/sessiya"
_LOGIN_MARKS = ("/auth/login", "login.html")

_last_loss: float | None = None     # jarayon bo'yicha oxirgi uzilish (time.monotonic) — hamma guard'lar uchun umumiy


class SessionLost(RuntimeError):
    """Test sessiya uzilgani sabab tugadi (muhit xatosi, test assert'i emas)."""


def _reset_window() -> None:
    """Faqat unit testlar uchun."""
    global _last_loss
    _last_loss = None


class SessionGuard:
    def __init__(self, page: Page, server: dict, relogin: Callable[[], None] | None = None, label: str = ""):
        self.page = page
        self.server = server
        self.label = label or "page"
        self._relogin = relogin
        self.lost: str | None = None
        self.active = True
        page._qa_guard = self
        self._handler = self._on_response       # bitta obyekt — remove_listener aynan shuni oladi
        page.on("response", self._handler)

    # ---- belgilar ----------------------------------------------------------------------------------------------------
    def _on_response(self, resp) -> None:
        if self.active and self.lost is None and resp.status == 401 and "/b/" in resp.url:
            self.lost = f"401 {resp.url.split('?')[0].split('/xtrade')[-1]}"

    def reason(self) -> str | None:
        """Uzilish sababi yoki None (sessiya joyida / guard o'chirilgan / sahifa yopilgan)."""
        if not self.active or self.page.is_closed():
            return None
        if self.lost:
            return self.lost
        url = self.page.url
        if any(m in url for m in _LOGIN_MARKS):
            return f"login sahifasi ({url.split('?')[0]})"
        return None

    def detach(self) -> None:
        """Ataylab chiqishdan oldin (auth teardown logout) — keyingi login sahifasi uzilish deb hisoblanmaydi."""
        self.active = False
        if not self.page.is_closed():
            self.page.remove_listener("response", self._handler)

    # ---- qaror -------------------------------------------------------------------------------------------------------
    def recover(self, reason: str, session) -> SessionLost:
        """Uzilishni qayd etadi, kerak bo'lsa qayta kiradi. Qaytaradi: joriy testda ko'tariladigan xato.
        2-uzilish (WINDOW_S ichida) yoki qayta login o'tmasa — `session.shouldstop` qo'yiladi."""
        global _last_loss
        now = time.monotonic()
        prev, _last_loss = _last_loss, now
        self.lost = None
        if prev is not None and now - prev < WINDOW_S:
            return self._stop(session, f"sessiya {int(now - prev)} s ichida 2-marta uzildi ({reason})")
        print(f"\n[sessiya] {self.label}: uzildi ({reason})"
              + (" — qayta kirilmoqda" if self._relogin else " — keyingi test yangi login bilan"))
        if self._relogin is None:
            return SessionLost(f"sessiya uzildi ({reason}) — keyingi test yangi login bilan")
        self.active = False         # qayta login paytidagi 401 / login sahifasi hisobga olinmaydi
        try:
            self._relogin()
        except (PlaywrightError, RuntimeError, AssertionError) as e:     # LoginBlocked — AssertionError
            return self._stop(session, f"sessiya uzildi ({reason}), qayta kirish o'tmadi: {type(e).__name__}: "
                                       f"{str(e).splitlines()[0][:200]}")
        finally:
            self.lost = None
            self.active = True
        print(f"[sessiya] {self.label}: qayta kirildi")
        return SessionLost(f"sessiya uzildi ({reason}) — qayta kirildi")

    def _stop(self, session, why: str) -> SessionLost:
        msg = f"{STOP_PREFIX}: {why} — run to'xtatildi"
        print(f"\n[sessiya] {self.label}: {msg}")
        session.shouldstop = msg
        return SessionLost(msg)


def make_relogin(page: Page, server: dict, filial: str | None) -> Callable[[], None]:
    """Session-scoped sahifa uchun qayta kirish: cookie tozalash → login → active-session kill → dashboard → filial."""
    from flows.auth_flow import dashboard_opened, kill_active_session, login, switch_filial

    def _relogin() -> None:
        page.context.clear_cookies()
        login(page, server)
        kill_active_session(page, server)
        dashboard_opened(page, server)
        if filial:
            switch_filial(page, server, filial)

    return _relogin


def of(obj) -> SessionGuard | None:
    """Page yoki Session (auth fixture) dan guard."""
    page = getattr(obj, "page", obj)
    return getattr(page, "_qa_guard", None)


def for_item(item) -> SessionGuard | None:
    for name in ("kz_page", "e2e_page", "auth"):
        obj = item.funcargs.get(name)
        if obj is not None and of(obj) is not None:
            return of(obj)
    return None
