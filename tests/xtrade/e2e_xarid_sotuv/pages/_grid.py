"""Xarid-sotuv ro'yxatlari uchun umumiy yordamchi: «qator → toolbar tugmasi» (CODE-037).

BasePage'ga emas, shu papkaga qo'yilgan: hozircha faqat xarid-sotuv sahifalari ishlatadi (Кадры'da o'zining
KzListPage.row_actions bor); utils/ o'zgarishi boshqa to'plamlarning to'liq run'ini talab qiladi.
"""
import time

from utils.base_page import BasePage, warn

ROW_BUTTON_TIMEOUT_S = 15
_ROW_XPATH = "xpath=ancestor-or-self::*[contains(concat(' ', normalize-space(@class), ' '), ' smt-data-row ')][1]"


def click_row_button(b: BasePage, text: str, button: str, *, exact: bool = False,
                     timeout_s: int = ROW_BUTTON_TIMEOUT_S) -> None:
    """Ro'yxatda `text` qatorini bosib, chiqqan toolbar tugmasi `button` ni bosadi.

    Qator tanlangani (jonli, 17.11.2026 probe: qatorga `smt-expanded` klassi qo'shiladi, tugmalar ~0,1 s da chiqadi)
    va tugma ko'rinishi kutiladi — qat'iy sleep yoki 5 s lik expect emas. Vaqtning yarmida qator hali tanlanmagan
    bo'lsa (klik yutilgan) — qator 1 marta qayta bosiladi (tanlangan qator qayta bosilmaydi: ikkinchi klik tanlovni
    olib tashlardi). `timeout_s` ichida tugma chiqmasa — RuntimeError (muhit), AssertionError emas."""
    page = b.page
    cell = b.grid_row(text)
    row = cell.locator(_ROW_XPATH)
    btn = page.get_by_role("button", name=button, exact=exact).first

    def selected() -> bool:
        return row.count() > 0 and "smt-expanded" in (row.first.get_attribute("class") or "")

    cell.click()
    deadline = time.monotonic() + timeout_s
    reclicked = False
    while time.monotonic() < deadline:
        if btn.count() and btn.is_visible():
            btn.click()
            return
        if not reclicked and time.monotonic() > deadline - timeout_s / 2 and not selected():
            if not (cell.count() and cell.is_visible()):
                # qator ro'yxatdan yo'qolgan (ro'yxat qayta yuklangan) — 30 s lik Playwright kutishi emas, aniq xato
                raise RuntimeError(f"Muhit xatosi (ro'yxat): «{text}» qatori bosilgach ro'yxatdan yo'qoldi — «{button}» "
                                   f"bosilmadi (url={page.url})")
            warn(f"Ro'yxat: «{text}» qatori bosildi, lekin tanlanmadi — 1 marta qayta bosiladi")
            cell.click()
            reclicked = True
        page.wait_for_timeout(200)
    raise RuntimeError(f"Muhit xatosi (ro'yxat): «{text}» qatori bosilgach «{button}» tugmasi {timeout_s} s da chiqmadi "
                       f"(timeout; qator tanlangan={selected()}, qayta bosildi={reclicked}, url={page.url})")
