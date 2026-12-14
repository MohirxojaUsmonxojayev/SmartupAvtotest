"""CODE-120: login xato tashxisi (`flows.auth_flow`) — oflayn mini-testlar. Serverga so'rov ketmaydi (hamma URL route'da).

Fixture'lar app3 login DOM'idan (14.12.2026): bezak sahnasi — `app-auth-stage` … `span.pv-toast`; server xatosi —
forma ichidagi `app-auth-alert` → `.wl-al`; maydon xatosi — `p.wl-err.auth-alert[role=alert]`.
"""
import pytest
from playwright.sync_api import Page

from flows import auth_flow
from flows.auth_flow import LoginBlocked, LoginServerError, dashboard_opened

BASE = "http://qa.local/xtrade"
SERVER = {"ui": "new", "base_url": BASE, "login_path": "/a2/auth/login",
          "credentials": {"default": {"email": "fixture@qa", "password": "fixture"}}}

DECOR = ('<app-auth-stage><span class="pv-toast dang late"><span>Новый заказ заблокирован: превышен лимит'
         '</span></span></app-auth-stage>')
FORM = ('<form class="auth-form">{alert}<input id="login"><input id="password" type="password">'
        '<button type="submit">Войти</button></form>')


def _html(alert: str = "") -> str:
    return f"<meta charset=utf-8><app-auth>{DECOR}{FORM.format(alert=alert)}</app-auth>"


def _serve(page: Page, html: str, log_in_status: int = 200):
    def handle(route):
        if route.request.url.endswith("s$log_in"):
            route.fulfill(status=log_in_status, content_type="text/plain",
                          body="UCP-29: Failed to get a connection" if log_in_status >= 500 else "{}")
        else:
            route.fulfill(status=200, content_type="text/html", body=html)
    page.route("http://qa.local/**", handle)


def test_auth_decor_text_is_not_a_login_error(page: Page):
    _serve(page, _html())
    page.goto(BASE + "/a2/auth/login")
    assert auth_flow._login_error_text(page) is None


@pytest.mark.parametrize("alert", [
    # `display:block` — haqiqiy komponentning hostAttrs'i (usiz inline host «ko'rinmas» bo'lib qoladi)
    '<app-auth-alert class="auth-alert" style="display:block"><div class="wl-al" role="alert"><div class="auth-alert-body">'
    'Неверный пароль</div></div></app-auth-alert>',
    '<p role="alert" class="wl-err auth-alert">Неправильный логин или пароль</p>',
])
def test_auth_wrong_password_is_still_caught(page: Page, alert: str):
    _serve(page, _html(alert))
    page.goto(BASE + "/a2/auth/login")
    with pytest.raises(LoginBlocked, match="Невер|Неправильн"):
        dashboard_opened(page, SERVER)


def test_auth_log_in_5xx_raises_server_error(page: Page):
    html = _html() + ("<script>document.querySelector('form').onsubmit=e=>{e.preventDefault();"
                      "fetch('/xtrade/b/biruni/s$log_in',{method:'POST'})}</script>")
    _serve(page, html, log_in_status=500)
    auth_flow.login(page, SERVER)
    with pytest.raises(LoginServerError, match=r"HTTP 500.*s\$log_in") as info:
        dashboard_opened(page, SERVER)
    assert not isinstance(info.value, (LoginBlocked, AssertionError)), "server xatosi run'ni «login bloklandi» demasin"
