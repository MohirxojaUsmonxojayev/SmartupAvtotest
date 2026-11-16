"""
Заказ на закупку (xarid buyurtmasi) — a2 4-qadamli WIZARD page object (TC-E2E-09).
Ro'yxat: /a2/anor/mkw/purchase/order_list ; create: order_add (title «Заказ на закупку (создание)»).
DIQQAT: bu a2 (smt-*), ESKI UI EMAS. «Старый интерфейс» tugmasiga TEGILMAYDI.

Jonli tasdiqlangan (mohir@xan, 2026-11-03) — 4 qadam stepper (Основное/ТМЦ/Поставщик/Завершение):
  Step1 «Основное»: Дата заказа* (default bugun), Дата поставки (date), Валюта* (default «Узбекский сум»). → «Далее».
  Step2 «ТМЦ»: «Поиск запроса на закупку» (placeholder search) → ZR tanlansa Дата запроса/Крайний срок/
    Примечание to'ladi va grid'ga zapros qatorlari (ТМЦ×Кол-во) tushadi. Qatorda smt-data-select:
    nth(0)=Название/ТМЦ (to'la), nth(1)=Поставщик, nth(2)=Договор → to'ldiriladi. «Дополнительный подбор
    ТМЦ» (Поиск ТМЦ) — ixtiyoriy. → «Далее».
  Step3 «Поставщик»: grid ustunlar Название/Ед.изм/Номер карточки/Кол-во/Цена/Скидка/НДС/ИТОГО.
    Цена kiritilsa ИТОГО = Кол-во×Цена avto. → «Далее».
  Step4 «Завершение»: Номер заказа, Статус (smt-select: Черновик/Новый/Принят/Завершен/Отклонен; default «Новый») → «Завершить».
"""
import datetime
import re

from playwright.sync_api import expect

from utils.base_page import BasePage


class PurchaseOrderPage:
    LIST_PATH = "/a2/anor/mkw/purchase/order_list"
    SECTION = "Основное"

    def __init__(self, page, base_url: str):
        self.page = page
        self.base_url = base_url
        self.b = BasePage(page)

    # ---- navigatsiya ----------------------------------------------------------------------------
    def open_list(self):
        self.page.goto(self.base_url + self.LIST_PATH, wait_until="commit", timeout=60_000)
        self.page.get_by_role("button", name="Создать", exact=True).first.wait_for(state="visible", timeout=30_000)
        self.page.wait_for_timeout(800)

    def open_create(self):
        self.page.get_by_role("button", name="Создать", exact=True).first.click()
        self.b.expect_form_open("создани")
        self.page.wait_for_timeout(1_500)

    def _next(self):
        self.page.get_by_role("button", name="Далее", exact=False).first.click()
        self.page.wait_for_timeout(2_500)

    def _confirm_yes_if_any(self):
        self.b.confirm_yes_if_any()

    # ---- Step 1 «Основное» ----------------------------------------------------------------------
    def step1_main(self):
        """Дата поставки = +7 kun (Дата заказа/Валюта default). → Далее."""
        due = (datetime.date.today() + datetime.timedelta(days=7)).strftime("%d.%m.%Y")
        el = self.b.control("Дата поставки").locator("input").first
        el.click(); el.press("ControlOrMeta+A"); el.press("Backspace"); el.fill(due)
        self.page.wait_for_timeout(200)
        self.page.locator("main").get_by_text("Дата заказа", exact=False).first.click()  # kalendar yopish
        self.page.wait_for_timeout(300)
        self._next()

    # ---- Step 2 «ТМЦ» ---------------------------------------------------------------------------
    def _cell_select(self, grid, idx: int, value: str = None):
        """Grid-row smt-data-select (nth idx) ni value bo'yicha (yoki birinchi) tanlaydi."""
        sel = grid.locator("smt-data-select").nth(idx)
        sel.scroll_into_view_if_needed()
        sel.click()
        self.page.wait_for_timeout(900)
        ov = self.page.locator(".cdk-overlay-container")
        if value:
            self.b.filter_dropdown(sel, value)
        self.b.click_option(ov.get_by_text(value, exact=False).first if value
                            else ov.locator("li[data-option-index], ul li, li").first)
        self.b.expect_selected(sel, value)
        self.b._close_overlay()

    def step2_select_request(self, zr: str, supplier: str):
        """«Поиск запроса на закупку» → ZR tanlash; qatorda Поставщик + Договор. → Далее."""
        sb = self.page.get_by_placeholder("Поиск запроса на закупку").first
        sb.click(); sb.fill(zr)
        self.page.wait_for_timeout(2_000)
        self.page.locator(".cdk-overlay-pane").get_by_text(zr, exact=False).first.click()
        self.page.wait_for_timeout(2_500)
        # zapros grid'ga tushgani: Дата запроса to'ldi
        expect(self.b.control("Дата запроса").locator("input").first).not_to_have_value("")
        grid = self.page.locator("smt-data-table").first
        self._cell_select(grid, 1, supplier)   # Поставщик
        self._cell_select(grid, 2, None)       # Договор = birinchi variant
        self._next()

    # ---- Step 3 «Поставщик» (narx) --------------------------------------------------------------
    def step3_price(self, price: int, qty: int) -> str:
        """Цена kiritadi (Кол-во'dan keyingi input), ИТОГО avto-hisobini qaytaradi. → Далее."""
        grid = self.page.locator("smt-data-table").first
        texts = grid.locator("input[type=text]:not([placeholder='Тип цены'])")
        # Кол-во = value == qty; Цена = keyingi input
        n = texts.count()
        price_inp = None
        for i in range(n):
            v = (texts.nth(i).input_value() or "").strip()
            if v == str(qty):
                price_inp = texts.nth(i + 1)
                break
        assert price_inp is not None, "Кол-во input topilmadi (Цena pozitsiyasi aniqlanmadi)"
        price_inp.click()
        price_inp.press("ControlOrMeta+A"); price_inp.press("Backspace")
        price_inp.fill(str(price))
        price_inp.press("Tab")
        self.page.wait_for_timeout(1_000)
        # ИТОГО qiymati (grid row oxirgi hujayra) — qat'iy (CODE-022): topilmasa expect yiqiladi;
        # qiymat test_09 da TC-09 6-qadam (1 000 000) bilan solishtiriladi.
        cell = grid.get_by_text(re.compile(r"[\d\s ]{5,}")).last
        expect(cell).to_be_visible(timeout=10_000)
        itogo = re.sub(r"\D", "", cell.inner_text() or "")
        assert itogo, f"[order] ИТОГО bo'sh: {cell.inner_text()!r}"
        self._next()
        return itogo

    # ---- Step 4 «Завершение» --------------------------------------------------------------------
    def step4_finish(self, number: str, status: str = "Принят"):
        """Номер заказа, Статус; «Завершить»/«Сохранить»."""
        # «Номер заказа» — qat'iy (CODE-022; TC-09 9-qadam): kiritiladi va qiymati tekshiriladi
        self.b.input(label="Номер заказа", value=number, expect_value=number)
        # Статус — smt-select (Черновик/Новый/Принят/Завершен/Отклонен; default «Новый»), qat'iy (CODE-017)
        self.b.pick_select("Статус", status)
        # yakuniy tugma
        for name in ["Завершить", "Сохранить", "Далее"]:
            btn = self.page.get_by_role("button", name=name, exact=False)
            if btn.count() > 0 and btn.first.is_visible():
                btn.first.click()
                break
        self.page.wait_for_timeout(1_500)
        self._confirm_yes_if_any()
        self.page.wait_for_timeout(2_500)

    # ---- tekshirish -----------------------------------------------------------------------------
    def expect_in_list(self, number: str, supplier: str, total: int, status: str = "Принято"):
        """Ro'yxatda o'z qatori (Номер): Поставщик, Сумма, Статус (TC-09 10-qadam)."""
        self.open_list()
        self.b.search_list_row(number)   # CODE-034: javobga bog'langan (≤ 30 s, 1 qayta qidiruv)
        row = self.page.locator("smt-data-table .smt-data-row").filter(has_text=number).first
        expect(row).to_be_visible(timeout=10_000)
        expect(row).to_contain_text(supplier, timeout=10_000)
        expect(row).to_contain_text(f"{total:,}".replace(",", " "), timeout=10_000)
        self.b.expect_row_status(number, status)
