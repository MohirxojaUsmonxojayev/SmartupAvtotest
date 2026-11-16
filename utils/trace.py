"""
Playwright trace — faqat yiqilgan/error test uchun saqlanadi (CODE-026).

- Funksiya-scoped kontekst (root `context`): `begin(ctx)` … `finish(ctx, item)`.
- Sessiya-scoped kontekst (kz_page, e2e_page): `begin(ctx, session=True)` — root autouse fixture har test uchun
  alohida chunk ochadi/yopadi (`chunks_start()` / `chunks_finish(item)`); sessiya oxirida `end(ctx)`.
Fayl: <TRACE_DIR>/<nodeid>.zip (TRACE_DIR = env QA_TRACE_DIR yoki test-results/traces).
Test holati: root conftest `pytest_runtest_makereport` item'ga `_qa_failed` qo'yadi (setup/call yiqilishi yoki error).
"""
import os

from playwright.sync_api import BrowserContext
from playwright.sync_api import Error as PlaywrightError

_session_ctxs: list[BrowserContext] = []
_open: set[int] = set()          # chunk'i ochiq kontekstlar (id)


def trace_dir() -> str:
    return os.getenv("QA_TRACE_DIR", "").strip() or "test-results/traces"


def _path(item, suffix: str = "") -> str:
    safe = (item.nodeid.replace("/", "_").replace("\\", "_")
            .replace("::", "__").replace("[", "_").replace("]", "_"))
    os.makedirs(trace_dir(), exist_ok=True)
    return os.path.join(trace_dir(), f"{safe}{suffix}.zip")


def failed(item) -> bool:
    return bool(getattr(item, "_qa_failed", False))


def begin(ctx: BrowserContext, session: bool = False) -> None:
    """Tracing boshlanadi (birinchi chunk shu yerda ochiladi — sessiya fixture'idagi login ham 1-test trace'ida)."""
    ctx.tracing.start(screenshots=True, snapshots=True, sources=True)
    _open.add(id(ctx))
    if session:
        _session_ctxs.append(ctx)


def _stop_chunk(ctx: BrowserContext, item, suffix: str = "") -> None:
    if id(ctx) not in _open:
        return
    _open.discard(id(ctx))
    try:
        if failed(item):
            path = _path(item, suffix)
            ctx.tracing.stop_chunk(path=path)
            print(f"\n[trace] saqlandi: {path}")
        else:
            ctx.tracing.stop_chunk()
    except PlaywrightError as e:
        print(f"[trace] chunk yopilmadi ({item.nodeid}): {e}")


def finish(ctx: BrowserContext, item) -> None:
    """Funksiya-scoped kontekst: chunk yopiladi (yiqilgan bo'lsa saqlanadi), tracing to'xtaydi."""
    _stop_chunk(ctx, item)
    end(ctx)


def chunks_start() -> None:
    """Har test boshida: sessiya kontekstlarida chunk ochiq bo'lmasa — ochiladi."""
    for ctx in _session_ctxs:
        if id(ctx) not in _open:
            ctx.tracing.start_chunk()
            _open.add(id(ctx))


def chunks_finish(item) -> None:
    """Har test oxirida: sessiya kontekstlari chunk'i yopiladi; faqat yiqilgan testniki faylga yoziladi."""
    many = len(_session_ctxs) > 1
    for i, ctx in enumerate(_session_ctxs):
        _stop_chunk(ctx, item, f"__ctx{i}" if many else "")


def end(ctx: BrowserContext) -> None:
    """Sessiya/kontekst oxiri: tracing to'xtaydi (fayl yozilmaydi)."""
    _open.discard(id(ctx))
    if ctx in _session_ctxs:
        _session_ctxs.remove(ctx)
    try:
        ctx.tracing.stop()
    except PlaywrightError as e:
        print(f"[trace] tracing to'xtamadi: {e}")
