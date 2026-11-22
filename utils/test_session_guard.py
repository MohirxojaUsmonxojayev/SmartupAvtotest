"""utils/session_guard.py — brauzersiz unit testlar (CODE-060). Yugurish: pytest utils/test_session_guard.py"""
from types import SimpleNamespace

import pytest

from utils import session_guard as sg


class FakePage:
    def __init__(self, url="https://x/xtrade/a2/anor/mpr/book"):
        self.url = url
        self.handlers = {}
        self.closed = False
        self.context = SimpleNamespace(clear_cookies=lambda: None)

    def on(self, ev, fn):
        self.handlers[ev] = fn

    def remove_listener(self, ev, fn):
        assert self.handlers.pop(ev) is fn

    def is_closed(self):
        return self.closed

    def respond(self, status, url="https://x/xtrade/b/anor/mpr/book+edit:model"):
        self.handlers["response"](SimpleNamespace(status=status, url=url))


@pytest.fixture(autouse=True)
def _window():
    sg._reset_window()
    yield
    sg._reset_window()


def _guard(relogin=None, page=None):
    page = page or FakePage()
    return sg.SessionGuard(page, {}, relogin=relogin, label="t"), page


def test_401_on_b_detected_other_ignored():
    g, p = _guard()
    p.respond(500)
    p.respond(401, "https://x/xtrade/assets/i18n/ru.json")
    assert g.reason() is None
    p.respond(401)
    assert g.reason() == "401 /b/anor/mpr/book+edit:model"


def test_login_page_detected():
    g, p = _guard()
    p.url = "https://x/xtrade/a2/auth/login?next=1"
    assert g.reason().startswith("login sahifasi")


def test_first_loss_relogins_second_stops():
    calls = []
    g, p = _guard(relogin=lambda: calls.append(1))
    sess = SimpleNamespace(shouldstop=False)
    p.respond(401)
    exc = g.recover(g.reason(), sess)
    assert isinstance(exc, RuntimeError) and "qayta kirildi" in str(exc)
    assert calls == [1] and not sess.shouldstop and g.reason() is None
    p.respond(401)
    exc = g.recover(g.reason(), sess)
    assert calls == [1], "2-uzilishda qayta login qilinmaydi"
    assert str(sess.shouldstop).startswith("server/sessiya:") and "2-marta" in str(exc)


def test_second_loss_after_window_relogins_again(monkeypatch):
    calls = []
    g, p = _guard(relogin=lambda: calls.append(1))
    sess = SimpleNamespace(shouldstop=False)
    t = [1000.0]
    monkeypatch.setattr(sg.time, "monotonic", lambda: t[0])
    g.recover("401 a", sess)
    t[0] += sg.WINDOW_S + 1
    g.recover("401 b", sess)
    assert calls == [1, 1] and not sess.shouldstop


def test_relogin_failure_stops():
    def boom():
        raise RuntimeError("login sahifasi yuklanmadi (muhit)")
    g, _ = _guard(relogin=boom)
    sess = SimpleNamespace(shouldstop=False)
    exc = g.recover("401 a", sess)
    assert "qayta kirish o'tmadi" in str(exc) and str(sess.shouldstop).startswith("server/sessiya:")
    assert g.active


def test_401_during_relogin_ignored():
    holder = {}

    def relogin():
        holder["p"].respond(401)        # login paytidagi 401 — hisobga olinmaydi
    g, p = _guard(relogin=relogin)
    holder["p"] = p
    g.recover("401 a", SimpleNamespace(shouldstop=False))
    assert g.reason() is None


def test_detach_and_closed_page():
    g, p = _guard()
    p.respond(401)
    g.detach()
    assert g.reason() is None and "response" not in p.handlers
    g2, p2 = _guard()
    p2.respond(401)
    p2.closed = True
    assert g2.reason() is None


def test_auth_guard_counts_without_relogin():
    g, _ = _guard(relogin=None)
    sess = SimpleNamespace(shouldstop=False)
    assert "yangi login" in str(g.recover("401 a", sess)) and not sess.shouldstop
    assert "2-marta" in str(g.recover("401 b", sess)) and sess.shouldstop


def test_stop_reason_parsed(tmp_path):
    from scripts.run_suite import stop_reason
    log = tmp_path / "pytest.log"
    log.write_text("x\n!!!!!!!!!! Interrupted: server/sessiya: sessiya 12 s ichida 2-marta uzildi (401 /b/x) — run "
                   "to'xtatildi !!!!!!!!!!\n", encoding="utf-8")
    assert stop_reason(str(log)).startswith("server/sessiya: sessiya 12 s")
    log.write_text("== 3 passed in 1.0s ==\n", encoding="utf-8")
    assert stop_reason(str(log)) == ""
