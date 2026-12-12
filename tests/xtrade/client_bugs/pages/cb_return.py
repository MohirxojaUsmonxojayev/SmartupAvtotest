"""client_bugs — a2 «Возврат (создание)» wizard (`return+add`) va «Возвраты» ro'yxati (CODE-075).

Jonli (s0, 24.11.2026):
  - 1 «Основная информация»: «ИД заказа» (faqat arxivlangan zakaz; tanlansa Рабочая зона / Штат / Клиент / Валюта
    to'ladi), «Склад *», «Дата *» (hozir, sekundigacha), «Дата отгрузки *» (default +2 kun — «Архив» da A02-02-039,
    shuning uchun bugun yoziladi), «Валюта для учета остатков» / «Курс валют», «Частичный возврат» checkbox'i.
  - 2 «ТМЦ»: qator kalitlari product_name / order_quantity / quantity (Кол-во возврата) / price (Цена возврата —
    tannarx hujjat valyutasida) / choose_price (Цены продажи) / margin (Скидка/наценка) / amount_with_margin
    (Сумма к оплате).
  - 3 «Дополнительная информация»: Экспедитор, ТТН, Тип оплаты, Причина возврата, Примечание …
  - 4 «Завершение»: «Статус *» (Черновик …), «Сумма возврата», «Итоговая сумма возврата …» → «Сохранить» → «Да»
    (forma yopiladi, dashboard'ga o'tadi).
  - Ro'yxat `/a2/anor/mdeal/return/return_list` — ИД ustuni yo'q: qator «Дата» (deal_time, sekundigacha) bo'yicha
    topiladi; «Статус» katagi — dropdown (Архив / Отправлено / Отменено) → «Изменить на …?» → «Да».
"""
import datetime
import re

from playwright.sync_api import Page, expect

from tests.xtrade.client_bugs.pages.cb_order import _ROW_JS, num
from tests.xtrade.e2e_xarid_sotuv.pages.sale_order_page import SaleOrderPage
from utils.base_page import BasePage

ADD_PATH = "/a2/anor/mdeal/return/return+add"
LIST_PATH = "/a2/anor/mdeal/return/return_list"


class CbReturn:
    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url
        self.b = BasePage(page)
        self.so = SaleOrderPage(page, base_url)
        self.deal_time = ""

    # ---- 1-qadam ---------------------------------------------------------------------------------------------------
    def open_create(self):
        self.b.goto_retry(self.base_url + ADD_PATH)
        self.b.expect_form_open("создани")
        expect(self.next_btn()).to_be_visible(timeout=30_000)
        self.page.wait_for_timeout(1_500)

    def next_btn(self):
        return self.page.get_by_role("button", name=re.compile(r"^\s*Далее")).first

    def value(self, label: str) -> str:
        return self.b.control(label).locator("input").first.input_value().strip()

    def pick_order(self, deal_id: str):
        """«ИД заказа» → variant (ИД | zona | mijoz | sana) → maydon «<ИД> / zona / mijoz / sana», Клиент to'ladi."""
        self.b._open_select("ИД заказа")
        self.page.wait_for_timeout(800)
        self.b.filter_dropdown(self.b.control("ИД заказа"), str(deal_id), wait_ms=1_800)
        opt = self.page.locator(".cdk-overlay-container li").filter(has_text=str(deal_id)).first   # variant — jadval qatori (ИД / zona / mijoz / sana)
        expect(opt).to_be_visible(timeout=15_000)
        opt.click()
        expect(self.b.control("ИД заказа").locator("input").first).to_have_value(re.compile(rf"^{deal_id}\s*/"),
                                                                                    timeout=15_000)
        expect(self.b.control("Клиент").locator("input").first).not_to_have_value("", timeout=15_000)
        self.page.wait_for_timeout(1_000)

    def main_info(self, deal_id: str, sklad: str, *, partial: bool = False):
        self.pick_order(deal_id)
        self.fill_main(sklad, partial=partial)

    def fill_main(self, sklad: str, *, partial: bool = False):
        """«ИД заказа» tanlangach: Склад, «Дата отгрузки» = bugun, (ixtiyoriy) «Частичный возврат» ✓."""
        self.so._pick("Склад", sklad, exact=True)
        el = self.b.control("Дата отгрузки").locator("input").first
        today = datetime.date.today().strftime("%d.%m.%Y")
        el.click(); el.press("ControlOrMeta+A"); el.press("Backspace"); el.fill(today)
        self.page.locator("main").get_by_text("Клиент", exact=False).first.click()
        expect(el).to_have_value(today)
        if partial:
            self.b.checkbox("Частичный возврат", True)
        self.deal_time = self.value("Дата")

    def next(self):
        self.next_btn().click()
        self.page.wait_for_timeout(3_000)

    # ---- 2-qadam ---------------------------------------------------------------------------------------------------
    def rows(self) -> list[dict]:
        return [r.evaluate(_ROW_JS) for r in self.page.locator("main .smt-data-row").all()]

    def row(self, product: str) -> dict:
        for r in self.rows():
            if r.get("product_name", r.get("name", "")).startswith(f"{product} /"):
                return r
        raise AssertionError(f"vozvratda «{product}» qatori yo'q: {self.rows()}")

    # ---- 3-qadam ---------------------------------------------------------------------------------------------------
    def extra_info(self, *, payment: str | None, reason: str | None, ttn: str | None = None, note: str | None = None):
        if payment:
            self.so._pick("Тип оплаты", payment, exact=True)
        if reason:
            self.so._pick("Причина возврата", reason, exact=True)
        if ttn:
            self.b.input(label="Номер товарно-транспортной накладной", value=ttn, expect_value=ttn)
        if note:
            self.b.input(label="Примечание", value=note, expect_value=note)

    # ---- 4-qadam ---------------------------------------------------------------------------------------------------
    def finish_amount(self, label: str) -> float:
        t = self.page.locator("main").inner_text().replace(" ", " ")
        m = re.search(rf"{re.escape(label)}\s*\n+\s*(-?\d[\d .,]*)", t)
        assert m, f"«{label}» 4-qadamda topilmadi"
        return num(m.group(1))

    def save(self, status: str | None = None):
        if status:
            self.b.pick_select("Статус", status)
        form_url = self.page.url
        self.page.get_by_role("button", name="Сохранить", exact=True).first.click()
        self.b.confirm_yes_if_any(timeout=10_000)
        for _ in range(60):
            self.page.wait_for_timeout(500)
            errs = [t for t in self.page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t]
            assert not errs, f"vozvrat saqlanmadi: {errs}"
            if self.page.url != form_url:
                return
        raise RuntimeError(f"vozvrat «Сохранить» dan keyin 30 s da forma yopilmadi: {self.page.url}")

    # ---- ro'yxat ---------------------------------------------------------------------------------------------------
    def list_row_loc(self, deal_time: str | None = None):
        dt = deal_time or self.deal_time
        self.b.open_list_page(self.base_url + LIST_PATH)
        cell = self.page.locator("main [data-smt-col-key=deal_time]").filter(
            has_text=re.compile(rf"^\s*{re.escape(dt)}\s*$")).first
        expect(cell).to_be_visible(timeout=30_000)
        return cell.locator("xpath=ancestor::*[contains(@class,'smt-data-row')][1]")

    def list_row(self, deal_time: str | None = None) -> dict:
        return self.list_row_loc(deal_time).evaluate(_ROW_JS)

    def transactions(self, deal_time: str | None = None) -> list[dict]:
        """Ro'yxat qatori → «Проводки» (yangi oyna) → yozuvlar (transactions())."""
        self.list_row_loc(deal_time).locator("[data-smt-col-key=deal_time]").click()
        btn = self.page.get_by_role("button", name="Проводки", exact=True).first
        expect(btn).to_be_visible(timeout=15_000)
        with self.page.context.expect_page(timeout=60_000) as info:
            btn.click()
        return read_transactions(info.value)

    def set_status(self, status: str, deal_time: str | None = None):
        row = self.list_row_loc(deal_time)
        row.locator("[data-smt-col-key=status_name] button").first.click()
        self.page.locator(".cdk-overlay-pane").last.get_by_text(status, exact=True).first.click()
        dlg = self.page.locator("[role=dialog]:visible").last
        expect(dlg).to_contain_text(f"Изменить на {status}?", timeout=10_000)
        self.b.confirm("Да")
        self.page.wait_for_timeout(3_000)
        errs = [t for t in self.page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t]
        assert not errs, f"vozvrat «{status}» ga o'tmadi: {errs}"


def read_transactions(rep: Page) -> list[dict]:
    """«Журнал документов» (Проводки) oynasi → [{debit, debit_sub, credit, credit_sub, qty, amount, currency_amount}];
    oyna yopiladi. Yozuv qatori — 8 katak (Дата создания … Сумма), keyingi qator — valyuta / kurs / summa valyutada."""
    rep.wait_for_load_state("load", timeout=60_000)
    expect(rep.locator("body")).to_contain_text("Журнал документов", timeout=60_000)
    rows = rep.locator("tr").evaluate_all("rs=>rs.map(r=>[...r.cells].map(c=>c.innerText.trim()))")
    rep.close()
    out = []
    for i, r in enumerate(rows):
        if len(r) == 8 and re.fullmatch(r"\d{4}", r[2] or "") and re.fullmatch(r"\d{4}", r[4] or ""):
            nxt = rows[i + 1] if i + 1 < len(rows) else []
            out.append({"debit": r[2], "debit_sub": r[3], "credit": r[4], "credit_sub": r[5],
                        "qty": num(r[6]), "amount": num(r[7]), "next": nxt})
    return out
