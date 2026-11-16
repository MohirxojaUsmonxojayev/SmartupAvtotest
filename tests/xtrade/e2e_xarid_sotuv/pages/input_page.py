"""
Поступление ТМЦ на склад (goods receipt) — a2 3-qadamli WIZARD page object (TC-E2E-11).
Ro'yxat: /a2/anor/mkw/input/input_list («Создать»); create: input+add.

Jonli tasdiqlangan (mohir@xan, 2026-11-03):
  Step1 «Основное»: Номер (input), Дата* (default), Склад* (data-select — DEFAULT «WH-Yashnobod»
    bilan to'la, × bilan tozalab QA-E2E Sklad tanlanadi), Валюта для учета остатков* (default
    «Доллар США» → «Узбекский сум»). Switch «Внести дополнительные расходы». → «Далее».
  Step2 «Закупки»: «Поиск закупки» (placeholder search) — YOZIB qidirish FILTRLAMAYDI; to'liq ro'yxatdan
    invoice/supplier matnli variantni tanlanadi → grid'ga ТМЦ qatori (Кол-во input placeholder «100 / 100»
    = max). Кол-во = 100. → «Далее».
  Step3 «Завершение»: Статус (default «Новое») → «Завершено» → «Завершить» → «Да».
  Natija: Остатки ТМЦ (QA-E2E Sklad) da QA-E2E-TMS = 100.
"""
import datetime

from playwright.sync_api import expect

from utils.base_page import BasePage


class InputPage:
    LIST_PATH = "/a2/anor/mkw/input/input_list"

    def __init__(self, page, base_url: str):
        self.page = page
        self.base_url = base_url
        self.b = BasePage(page)

    def open_list(self):
        self.page.goto(self.base_url + self.LIST_PATH, wait_until="commit", timeout=60_000)
        self.page.get_by_role("button", name="Создать", exact=True).first.wait_for(state="visible", timeout=30_000)
        self.page.wait_for_timeout(800)

    def open_create(self):
        self.page.get_by_role("button", name="Создать", exact=True).first.click()
        self.b.expect_form_open("создани")
        self.page.wait_for_timeout(2_000)

    def _next(self):
        self.page.get_by_role("button", name="Далее", exact=False).first.click()
        self.page.wait_for_timeout(2_800)

    def _confirm_yes_if_any(self):
        self.b.confirm_yes_if_any()

    # ---- Step 1 ---------------------------------------------------------------------------------
    def step1_main(self, number: str, warehouse: str):
        # qat'iy (CODE-022; TC-11 2-qadam; jonli 15.11.2026: maydon bor, bo'sh, tahrirlanadi)
        self.b.input(label="Номер", value=number, expect_value=number)
        # To'liq nom bilan qidiramiz: umumiy prefiks ro'yxatni toraytirmaydi, pastdagi variant esa
        # aylantirib bosilganda tanlanmay qoladi (maydonda yozilgan matn qolib ketadi).
        self.b.select_change("Склад", warehouse, search=warehouse, exact=False)
        self.page.wait_for_timeout(500)
        self.b.select_change("Валюта для учета остатков", "Узбекский сум", exact=False)
        self.page.wait_for_timeout(500)
        self._next()

    # ---- Step 2 ---------------------------------------------------------------------------------
    def step2_from_purchase(self, invoice: str, qty: int):
        """«Поиск закупки» ro'yxatidan invoice matnli zakupkani tanlab, Кол-во = qty. → Далее."""
        sb = self.page.get_by_placeholder("Поиск закупки").first
        sb.click()
        self.page.wait_for_timeout(2_000)  # yozmaymiz — qidiruv filtrlamaydi
        self.b.click_option(self.page.locator(".cdk-overlay-pane").get_by_text(invoice, exact=False).first)
        self.page.wait_for_timeout(3_000)
        # Кол-во = grid birinchi text input (placeholder «100 / 100» = max)
        qinp = self.page.locator("smt-data-table input[type=text]").first
        qinp.click()
        qinp.press("ControlOrMeta+A"); qinp.press("Backspace")
        qinp.fill(str(qty))
        qinp.press("Tab")
        self.page.wait_for_timeout(800)
        self._next()

    # ---- Step 3 ---------------------------------------------------------------------------------
    def step3_finish(self, status: str = "Завершено"):
        # Статус — smt-select (Черновик/Новое/Принято/Завершено; default «Новое»), qat'iy (CODE-017)
        self.b.pick_select("Статус", status)
        for name in ["Завершить", "Провести", "Сохранить"]:
            btn = self.page.get_by_role("button", name=name, exact=False)
            if btn.count() > 0 and btn.first.is_visible():
                btn.first.click()
                break
        self.page.wait_for_timeout(800)
        self._confirm_yes_if_any()
        self.page.wait_for_timeout(2_500)

    # ---- tekshirish -----------------------------------------------------------------------------
    def expect_in_list(self, number: str, status: str = "Завершено"):
        self.open_list()
        self.b.search_list_row(number)   # CODE-034: javobga bog'langan (≤ 30 s, 1 qayta qidiruv)
        table = self.page.locator("smt-data-table")
        expect(table.get_by_text(number, exact=False).first).to_be_visible(timeout=10_000)
        self.b.expect_row_status(number, status)
