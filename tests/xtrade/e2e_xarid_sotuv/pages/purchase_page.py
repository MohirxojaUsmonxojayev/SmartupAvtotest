"""
Закупка (xarid, zakazdan) — a2 3-qadamli WIZARD page object (TC-E2E-10).
Ro'yxat: /a2/anor/mkw/purchase/purchase_list (create tugma «Создать закуп…»); create: purchase+add.

Jonli tasdiqlangan (mohir@xan, 2026-11-03):
  Step1: Дата закупки* (default), Дата поступления на склад, «Заказ на закупку» (smt-data-select —
    ПРИНЯТО buyurtmani QA-E2E-ZZ-<d> raqami bo'yicha qidirib tanlash → Поставщик/Валюта/ТМЦ/Шаблон
    auto-to'ladi), Шаблон операции* (auto/first), Договор/Тип оплаты/Проект, Валюта* (default),
    Номер счет-фактуры (input), Дата счет-фактуры (date). Switch: «С поступлением на склад» /
    «Внести дополнительные расходы» (o'chiq qoldiriladi — поступление alohida TC-11). → «Далее».
  Step2: ТМЦ grid (zakazdan to'la, faqat o'qish) — Сумма/ИТОГО = Кол-во×Цена = 1 000 000. → «Далее».
  Step3: Статус* (default «Завершено»), Поставщик/Договор/ИТОГО/Примечание. Tugmalar «Провести»/«Сохранить».
    «Провести» → Завершено + ta'minotchi qarzi +1 000 000.
"""
import datetime
import re

from playwright.sync_api import expect

from utils.base_page import BasePage


class PurchasePage:
    LIST_PATH = "/a2/anor/mkw/purchase/purchase_list"
    SECTION = "Основная информация"

    def __init__(self, page, base_url: str):
        self.page = page
        self.base_url = base_url
        self.b = BasePage(page)

    # ---- navigatsiya ----------------------------------------------------------------------------
    def open_list(self):
        # CODE-050: oq sahifa → 1 marta qayta ochish, keyin RuntimeError
        self.b.open_list_page(self.base_url + self.LIST_PATH, "Создать закуп", exact=False)
        self.page.wait_for_timeout(800)

    def open_create(self):
        self.page.get_by_role("button", name="Создать закуп", exact=False).first.click()
        self.b.expect_form_open("создани")
        self.page.wait_for_timeout(2_000)

    def _next(self):
        self.page.get_by_role("button", name="Далее", exact=False).first.click()
        self.page.wait_for_timeout(2_800)

    def _confirm_yes_if_any(self):
        self.b.confirm_yes_if_any()

    def _date_main(self, label: str, value: str):
        el = self.b.control(label).locator("input").first
        el.click(); el.press("ControlOrMeta+A"); el.press("Backspace"); el.fill(value)
        self.page.wait_for_timeout(200)
        self.page.locator("main").get_by_text("Дата закупки", exact=False).first.click()  # kalendar yopish
        self.page.wait_for_timeout(200)

    # ---- Step 1 ---------------------------------------------------------------------------------
    def _order_field(self):
        """«Заказ на закупку» maydoni. CODE-061: server UI (19.11.2026 kech, i18n v19112026174) — label o'rniga
        «Основание · Заказ на закупку» menyu tugmasi (asos turi tanlanadi), yonida label'siz smt-control. Eski UI ham qoladi."""
        menu = self.page.locator("main button").filter(has_text=re.compile(r"Основание\s*·\s*Заказ на закупку"))
        new = menu.locator("xpath=following-sibling::smt-control[1]")
        return new.or_(self.b.control("Заказ на закупку")).first

    def step1_from_order(self, order_number: str, invoice_no: str):
        """«Заказ на закупку» = order_number (ПРИНЯТО) tanlaydi; Шаблон/Номер СФ/Дата СФ to'ldiradi. → Далее."""
        self.b.select_field(self._order_field(), option=order_number, search=order_number, exact=False, timeout=15_000)
        self.page.wait_for_timeout(2_500)
        if not self.b.control("Шаблон операции").locator("input").first.input_value().strip():
            self.b.select_first("Шаблон операции")
            self.page.wait_for_timeout(400)
        # qat'iy (CODE-022; TC-10 3-qadam; jonli 15.11.2026: maydon bor, tahrirlanadi)
        self.b.input(label="Номер счет-фактуры", value=invoice_no, expect_value=invoice_no)
        self._date_main("Дата счет-фактуры", datetime.date.today().strftime("%d.%m.%Y"))
        self._next()

    # ---- Step 2 (Сумма) -------------------------------------------------------------------------
    def step2_expect_sum(self, total: int):
        """ТМЦ grid'ida ИТОГО/Сумма = total ekanini tasdiqlaydi. → Далее."""
        formatted = f"{total:,}".replace(",", " ")   # 1000000 -> «1 000 000»
        expect(self.page.get_by_text(formatted, exact=False).first).to_be_visible(timeout=10_000)
        self._next()

    # ---- Step 3 (Статус/Провести) ---------------------------------------------------------------
    def step3_finish(self, status: str = "Завершено"):
        """Статус = Завершено (default) → «Провести» (yoki «Сохранить»+«Провести»)."""
        # Статус — smt-select (Черновик/Новый/На таможне/В пути/Завершено; default «Завершено»), qat'iy (CODE-017)
        if self.b.select_value("Статус") != status:
            self.b.pick_select("Статус", status)
        expect(self.b.control("Статус").locator("smt-select-trigger").first).to_have_text(status)
        # «Провести» — yakunlaydi (Завершено + qarz)
        provesti = self.page.get_by_role("button", name="Провести", exact=False)
        if provesti.count() > 0 and provesti.first.is_visible():
            provesti.first.click()
        else:
            self.page.get_by_role("button", name="Сохранить", exact=False).first.click()
        self.page.wait_for_timeout(800)
        self._confirm_yes_if_any()
        self.page.wait_for_timeout(2_500)

    # ---- tekshirish -----------------------------------------------------------------------------
    def expect_in_list(self, supplier: str, total: int, status: str = "Завершено"):
        self.open_list()
        self.b.search_list_row(supplier)   # CODE-034: javobga bog'langan (≤ 30 s, 1 qayta qidiruv)
        table = self.page.locator("smt-data-table")
        expect(table.get_by_text(supplier, exact=False).first).to_be_visible(timeout=10_000)
        formatted = f"{total:,}".replace(",", " ")
        expect(table.get_by_text(formatted, exact=False).first).to_be_visible(timeout=10_000)
        self.b.expect_row_status(supplier, status)
