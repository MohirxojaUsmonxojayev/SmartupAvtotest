"""client_bugs — a2 «Заказ» wizard yordamchisi (CODE-074). e2e `SaleOrderPage` ustiga: qator/ИТОГО o'qish,
qo'lda chegirma, «Завершение» maydonlari, ro'yxatdan ТТН bo'yicha zakaz, ko'rish/tahrir.

Jonli (s0, 22.11.2026):
  - 2-qadam qatori: data-smt-col-key = product_name(input) / price / avail_quant / quantity(input) / margin(input) /
    amount / margin_amount / sold_amount; pastda «SKU: … Сумма: … Сумма скидки/наценки: … ИТОГО: …».
  - «Скидка/наценка»: % rejimi — `-10` yozilsa ro'yxatda «-10» varianti chiqadi (tanlanadi); rejim tugmasi
    (aria-label «Скидка/наценка», ikonka percent-01 ↔ bank-note-01) — summa rejimi, qiymat Tab bilan.
  - «Номер товарно-транспортной накладной» maxlength=20; ro'yxat qidiruvi ТТН bo'yicha qidirmaydi — ro'yxat
    (yangisi tepada) `delivery_number` ustuni bo'yicha o'qiladi.
"""
import re
import time

import allure
from playwright.sync_api import Page, expect

from tests.xtrade.client_bugs.pages.cb_select import TIMEOUT, CbSaleOrderPage, open_and_search, option_row, watch
from tests.xtrade.e2e_xarid_sotuv.pages._grid import click_row_button
from tests.xtrade.e2e_xarid_sotuv.pages.sale_order_page import SaleOrderPage
from utils.base_page import BasePage

ADD_PATH = "/a2/anor/mdeal/order/order+add"
ARCHIVE_PATH = SaleOrderPage.ARCHIVE_PATH
VIEW_PATH = "/a2/trade/tdeal/order/order_view?deal_id={}"
LIST_PATH = SaleOrderPage.LIST_PATH

_ROW_JS = ("r=>Object.fromEntries([...r.querySelectorAll('[data-smt-col-key]')].map(c=>[c.getAttribute('data-smt-col-key'),"
           "(c.querySelector('input')?c.querySelector('input').value:c.textContent).trim()]))")


def num(s: str) -> float:
    """«1 100», «-24.75», «1 718 / 1 723» (birinchisi) → float."""
    s = (s or "").replace(" ", " ").split("/")[0]
    s = re.sub(r"[^\d.,\-]", "", s).replace(",", ".")
    return float(s) if s not in ("", "-", ".") else 0.0


def require_option(b: BasePage, label: str, text: str, profile: str) -> None:
    """Select'da `text` varianti borligini tekshiradi; yo'q bo'lsa RuntimeError (muhit: profil user'iga zona/ombor
    biriktirilmagan — S3 22.11.2026 holati). Test assert'i emas: bug emas, muhit.
    CODE-119: «yo'q» xulosasi faqat qidiruv javobi kelgach (javob kelmasa — alohida «javob bermadi» xatosi)."""
    page = b.page
    pane = open_and_search(b, label, text)
    try:
        expect(option_row(pane, text, exact=False)).to_be_visible(timeout=TIMEOUT)
    except AssertionError as e:
        shown = [t.strip().replace("\n", " ") for t in pane.locator("li").all_inner_texts()][:10]
        raise RuntimeError(f"Muhit: profil {profile} — «{label}» qidiruv javobi keldi, ro'yxatda «{text}» yo'q "
                           f"(user Штат'iga zona/ombor biriktirilmagan bo'lishi mumkin); ro'yxatda: {shown}") from e
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    watch(page).settle()


class CbOrder:
    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url
        self.b = BasePage(page)
        self.so = CbSaleOrderPage(page, base_url)

    # ---- ochish ----------------------------------------------------------------------------------------------------
    def open_create(self):
        self.b.goto_retry(self.base_url + ADD_PATH)
        self.b.expect_form_open("создани")
        expect(self.page.get_by_role("button", name="Далее", exact=True).first).to_be_visible(timeout=30_000)
        self.page.wait_for_timeout(1_500)

    def open_view(self, deal_id: str):
        self.b.goto_retry(self.base_url + VIEW_PATH.format(deal_id))
        self.b.expect_form_open("Просмотр")
        expect(self.page.locator("main")).to_contain_text("Итого:", timeout=30_000)

    # ---- 1-2 qadam -------------------------------------------------------------------------------------------------
    def step1(self, zona: str, shtat: str, client: str):
        self.so.step1_main(zona, shtat, client)
        expect(self.page.get_by_role("button", name="Подбор", exact=False).first).to_be_visible(timeout=30_000)

    def add(self, sklad: str, price_type: str, product: str, qty: int):
        self.so.step2_podbor(sklad, price_type, product, qty)
        self.row(product)   # qator qo'shilmagan bo'lsa AssertionError

    def row_loc(self, product: str):
        """Qator (Locator): product_name — input (qiymati «TMS-1 / TMS maker / Toshkent»), CSS bilan filtrlanmaydi."""
        rows = self._product_rows()
        for i, r in enumerate(self.rows()):
            if r.get("product_name", "").startswith(f"{product} /"):
                return rows.nth(i)
        raise AssertionError(f"«{product}» qatori yo'q; qatorlar: {self.rows()}")

    def _product_rows(self):
        return self.page.locator("main .smt-data-row").filter(has=self.page.locator("[data-smt-col-key=product_name]"))

    def rows(self) -> list[dict]:
        return [r.evaluate(_ROW_JS) for r in self._product_rows().all()]

    def row(self, product: str) -> dict:
        for r in self.rows():
            if r.get("product_name", "").startswith(f"{product} /"):
                return r
        raise AssertionError(f"«{product}» qatori yo'q; qatorlar: {self.rows()}")

    def footer(self) -> dict:
        """2-qadam pastki qatori: SKU / Сумма / Сумма скидки/наценки / ИТОГО → float."""
        t = self.page.locator("main").inner_text().replace(" ", " ")
        out = {}
        for key in ("SKU", "Кол-во", "Сумма", "Сумма скидки/наценки", "ИТОГО"):
            m = re.search(rf"(?:^|\n){re.escape(key)}:\s*\n?\s*(-?[\d\s.,]+)", t)
            out[key] = num(m.group(1)) if m else None
        return out

    def set_qty(self, product: str, qty: int):
        inp = self.row_loc(product).locator("[data-smt-col-key=quantity] input").first
        inp.click(); inp.press("ControlOrMeta+A"); inp.press("Backspace"); inp.fill(str(qty)); inp.press("Tab")
        self.page.wait_for_timeout(2_500)

    def set_margin_percent(self, product: str, value: str):
        """% rejimi: `value` (masalan «-10») belgilab yoziladi → ro'yxatdagi aynan shu variant tanlanadi."""
        inp = self.row_loc(product).locator("[data-smt-col-key=margin] input").first
        inp.click(); inp.press_sequentially(value, delay=120)
        opt = self.page.locator(".cdk-overlay-pane").last.get_by_text(value, exact=True).first
        expect(opt).to_be_visible(timeout=10_000)
        opt.click()
        self.page.wait_for_timeout(2_000)

    def set_margin_sum(self, product: str, value: str):
        """Rejim tugmasi (%) → summa rejimi (ikonka bank-note), `value` → Tab."""
        cell = self.row_loc(product).locator("[data-smt-col-key=margin]")
        cell.get_by_role("button", name="Скидка/наценка").click()
        expect(cell.locator("svg-icon.svg-icon-bank-note-01, [class*=svg-icon-bank-note]").first).to_be_visible(timeout=5_000)
        inp = cell.locator("input").first
        inp.click(); inp.press_sequentially(value, delay=120); inp.press("Tab")
        self.page.wait_for_timeout(2_000)

    def tab(self, name: str):
        """2-qadam tablari (Товар / … / Акции / Промо / Обмен)."""
        self.page.locator("main").get_by_text(re.compile(rf"^\s*{re.escape(name)}\s*\d*\s*$")).first.click()
        self.page.wait_for_timeout(2_000)

    # ---- 3-qadam ---------------------------------------------------------------------------------------------------
    def to_finish(self):
        self.so._next()
        expect(self.page.get_by_role("button", name="Сохранить", exact=True).first).to_be_visible(timeout=30_000)

    def finish_value(self, label: str) -> str:
        c = self.b.control(label)
        return (c.locator("input").first.input_value() if c.locator("input").count() else c.inner_text()).strip()

    def set_order_margin_percent(self, value: str):
        inp = self.b.control("Скидка/наценка к заказу").locator("input").first
        inp.click(); inp.press_sequentially(value, delay=120)
        opt = self.page.locator(".cdk-overlay-pane").last.get_by_text(value, exact=True).first
        expect(opt).to_be_visible(timeout=10_000)
        opt.click()
        self.page.wait_for_timeout(2_000)

    def save(self, payment: str | None, ttn: str | None):
        """3-qadamda: Тип оплаты, ТТН → «Сохранить» (+«Да»), forma yopilishini kutadi (SaleOrderPage)."""
        if payment:
            self.so._pick("Тип оплаты", payment, exact=True)
        if ttn:
            assert len(ttn) <= 20, f"ТТН maxlength 20: {ttn}"
            self.b.input(label="Номер товарно-транспортной накладной", value=ttn, expect_value=ttn)
        self.so._save_and_wait()

    def close_without_save(self):
        """«Закрыть» faqat 1-qadamda — kerak bo'lsa «Назад» bilan qaytadi; «Все не сохраненные данные…» → «Да»."""
        close = self.page.get_by_role("button", name="Закрыть", exact=True).first
        for _ in range(3):
            if close.count() and close.is_visible():
                break
            self.page.get_by_role("button", name="Назад", exact=True).first.click()
            self.page.wait_for_timeout(1_500)
        close.click()
        self.b.confirm("Да")
        self.page.wait_for_timeout(1_500)

    # ---- ro'yxat / ko'rish -----------------------------------------------------------------------------------------
    def find_by_ttn(self, ttn: str, timeout_s: int = 45) -> dict:
        """«Заказы» ro'yxatida (yangisi tepada) `delivery_number` = ttn qatori → {deal_id, total_amount, status_name…}."""
        deadline = time.monotonic() + timeout_s
        while True:
            self.b.open_list_page(self.base_url + LIST_PATH)
            cell = self.page.locator("main [data-smt-col-key=delivery_number]").filter(
                has_text=re.compile(rf"^\s*{re.escape(ttn)}\s*$"))
            try:
                expect(cell.first).to_be_visible(timeout=10_000)
                row = cell.first.locator("xpath=ancestor::*[contains(@class,'smt-data-row')][1]")
                return row.evaluate(_ROW_JS)
            except AssertionError:
                if time.monotonic() > deadline:
                    raise AssertionError(f"«Заказы» ro'yxatida ТТН «{ttn}» qatori yo'q ({timeout_s} s)") from None

    def view_footer(self) -> dict:
        """Заказ / Просмотр pastki jami: Общее количество / Сумма / Итоговая сумма скидки/наценки / Итого."""
        t = self.page.locator("main").inner_text().replace(" ", " ")
        out = {}
        for key in ("Общее количество", "Сумма", "Итоговая сумма скидки/наценки", "Сумма скидки/наценки на заказ", "Итого"):
            m = re.search(rf"(?:^|\n){re.escape(key)}:\s*\n?\s*(-?[\d\s.,]+)", t)
            out[key] = num(m.group(1)) if m else None
        return out

    # ---- CODE-075: zakazni ИД bo'yicha topish, status, arxiv, bosma shakl -------------------------------------------
    def top_deal_id(self) -> int:
        """«Заказы» ro'yxatidagi eng katta «ИД заказа» (yangi zakazni ajratish uchun — saqlashdan OLDIN o'qiladi).
        Ro'yxat bo'sh bo'lsa 0 (S3: user zonasiz — keyingi require_option aniq «muhit» xatosini beradi)."""
        self.b.open_list_page(self.base_url + LIST_PATH)
        self.page.locator("main smt-data-table .smt-data-row").or_(
            self.page.get_by_text("Нет результатов")).first.wait_for(timeout=30_000)
        self.page.wait_for_timeout(1_500)
        ids = [int(x) for x in self.page.locator("main [data-smt-col-key=deal_id]").all_text_contents() if x.strip().isdigit()]
        return max(ids) if ids else 0

    def new_order(self, after_id: int, client: str, timeout_s: int = 45) -> dict:
        """Saqlangan yangi zakaz qatori: «ИД заказа» > after_id va mijoz `client` (eng kattasi)."""
        deadline = time.monotonic() + timeout_s
        while True:
            self.b.open_list_page(self.base_url + LIST_PATH)
            self.page.locator("main smt-data-table .smt-data-row").first.wait_for(timeout=30_000)
            self.page.wait_for_timeout(1_500)
            rows = [r.evaluate(_ROW_JS) for r in self.page.locator("main smt-data-table .smt-data-row").all()]
            mine = [r for r in rows if r.get("deal_id", "").isdigit() and int(r["deal_id"]) > after_id
                    and r.get("person_name", "").startswith(client)]
            if mine:
                return max(mine, key=lambda r: int(r["deal_id"]))
            if time.monotonic() > deadline:
                raise AssertionError(f"«Заказы» ro'yxatida ИД > {after_id} va mijoz «{client}» zakazi yo'q ({timeout_s} s)")

    def list_row(self, deal_id: str, client: str) -> dict:
        return self.so._find_row(client, str(deal_id)).evaluate(_ROW_JS)

    def set_status(self, deal_id: str, client: str, status: str):
        """Ro'yxat qatori «Статус» katagi → `status` → «Да»; so'ng qatorda (yoki Архив'da) yangi status tekshiriladi."""
        self.so.change_status(client, str(deal_id), status)
        errs = [t for t in self.page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t]
        assert not errs, f"zakaz {deal_id} «{status}» ga o'tmadi: {errs}"
        if status == "Архив":
            self.archive_row(deal_id, client)
        else:
            got = self.list_row(deal_id, client).get("status_name")
            assert got == status, f"zakaz {deal_id}: kutilgan status «{status}», ro'yxatda «{got}»"

    def _archive_cell(self, deal_id: str, client: str, attempts: int = 3, gap_ms: int = 5_000):
        """«Архив заказов» da zakaz katagi. Zakaz Архив'ga o'tgach ro'yxatda kechikib ko'rinishi mumkin (run #21, CODE-147:
        3904 da 15 s ichida chiqmadi) — ro'yxat qayta ochilib qidiruv `attempts` martagacha takrorlanadi (oraliq `gap_ms`).
        Assert o'zgarmagan: baribir yo'q bo'lsa — yiqiladi; Allure'ga ro'yxat birinchi sahifasi matni biriktiriladi."""
        cell = self.page.locator("main [data-smt-col-key=deal_id]").filter(
            has_text=re.compile(rf"^\s*{re.escape(str(deal_id))}\s*$")).first
        for attempt in range(1, attempts + 1):
            if attempt > 1:
                self.page.wait_for_timeout(gap_ms)
            self.b.goto_retry(self.base_url + ARCHIVE_PATH)
            self.page.wait_for_selector("smt-data-table", timeout=30_000)
            self.page.wait_for_timeout(1_500)
            self.b.search_list_row(client)
            try:
                expect(cell).to_be_visible(timeout=15_000)
                return cell
            except AssertionError:
                if attempt == attempts:
                    self._attach_archive_rows(deal_id, attempt)
                    raise
                print(f"[archive] zakaz {deal_id} «Архив заказов» da {attempt}-urinishda ko'rinmadi — qayta")

    def _attach_archive_rows(self, deal_id: str, attempts: int) -> None:
        try:
            rows = self.page.locator("main smt-data-table .smt-data-row").all_inner_texts()
            allure.attach(f"zakaz {deal_id}: {attempts} urinishdan keyin yo'q. Birinchi sahifa ({len(rows)} qator):\n"
                          + "\n".join(" ".join(r.split()) for r in rows), "arxiv ro'yxati (birinchi sahifa)",
                          allure.attachment_type.TEXT)
        except Exception as e:  # diagnostika asl xatoni bosmasin
            print(f"[archive] ro'yxat matnini biriktirib bo'lmadi: {type(e).__name__}")

    def archive_row(self, deal_id: str, client: str) -> dict:
        """«Архив заказов» qatori (ИД bo'yicha) → {deal_id, total_amount, payment_type_name …}."""
        return self._archive_cell(deal_id, client).locator(
            "xpath=ancestor::*[contains(@class,'smt-data-row')][1]").evaluate(_ROW_JS)

    def archive_button(self, deal_id: str, client: str, button: str):
        """«Архив заказов»: qator → toolbar tugmasi (Восстановить / Изменить тип оплаты / Проводки …)."""
        self._archive_cell(deal_id, client)
        click_row_button(self.b, str(deal_id), button, exact=True)

    def archive_transactions(self, deal_id: str, client: str) -> list[dict]:
        """«Архив заказов» → qator → «Проводки» (yangi oyna) → yozuvlar (cb_return.read_transactions)."""
        from tests.xtrade.client_bugs.pages.cb_return import read_transactions
        self._archive_cell(deal_id, client)
        with self.page.context.expect_page(timeout=60_000) as info:
            click_row_button(self.b, str(deal_id), "Проводки", exact=True)
        return read_transactions(info.value)

    def print_form(self, deal_id: str, client: str, name: str, ready: str = "Итого") -> Page:
        """Ro'yxat qatori → «Накладные» → `name` → yangi oyna (Easy Report HTML) — `ready` matni yuklangan holda
        (CODE-082: «Общая сумма возврата» da «Итого» yo'q)."""
        self.so._find_row(client, str(deal_id))
        click_row_button(self.b, str(deal_id), "Накладные", exact=True)
        pane = self.page.locator(".cdk-overlay-pane").last
        with self.page.context.expect_page(timeout=60_000) as info:
            pane.get_by_text(name, exact=True).first.click()
        rep = info.value
        rep.wait_for_load_state("load", timeout=60_000)
        expect(rep.locator("body")).to_contain_text(ready, timeout=60_000)
        return rep

    def open_edit(self, deal_id: str, client: str):
        """Ro'yxat qatori → «Редактировать» → 1-qadam → «Далее» (2-qadam «ТМЦ»)."""
        self.so._find_row(client, str(deal_id))
        click_row_button(self.b, str(deal_id), "Редактировать", exact=True)
        self.b.expect_form_open()
        self.page.get_by_role("button", name="Далее", exact=True).first.wait_for(timeout=30_000)
        self.page.wait_for_timeout(1_500)
        self.so._next()

    def view_tab(self, name: str):
        """Заказ / Просмотр yuqori tablari; ko'rinmasa — tablar «Ещё» menyusidan (masalan «История изменений»)."""
        main = self.page.locator("main")
        tab = main.locator("button").filter(has_text=re.compile(rf"^\s*{re.escape(name)}\s*$"))
        if not (tab.count() and tab.first.is_visible()):
            main.get_by_role("button", name="Ещё", exact=True).first.click()
            self.page.locator(".cdk-overlay-pane").last.get_by_text(name, exact=True).first.click()
        else:
            tab.first.click()
        self.page.wait_for_timeout(2_500)

    def pick_van(self, option: str):
        """«Автотранспорт» (smt-data-select smtkeyfield=van_id) — 3-qadamda va «Заказ (прикрепление)» da.
        Variantlarda xatolik oynasi chiqmasligi tekshiriladi (DEV-9159: «exact fetch returns more than requested…»)."""
        sel = self.page.locator("main smt-data-select[smtkeyfield=van_id]").first
        sel.click()
        self.page.wait_for_timeout(1_500)
        errs = [t for t in self.page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t or "ORA-" in t]
        assert not errs, f"«Автотранспорт» ro'yxati ochilganda xato: {errs}"
        self.page.locator(".cdk-overlay-pane").last.get_by_text(option, exact=True).first.click()
        self.page.wait_for_timeout(800)
        expect(sel.locator("input").first).to_have_value(option, timeout=10_000)

    def selected_liters(self, deal_id: str, client: str) -> float:
        """Ro'yxatda faqat shu zakaz belgilanadi → pastdagi «Литры (выбранных): N Литр»."""
        row = self.so._find_row(client, str(deal_id))
        row.get_by_role("checkbox").first.click()
        body = self.page.locator("body")
        expect(body).to_contain_text("Выбрано заказов:1", timeout=15_000)
        m = re.search(r"Литры \(выбранных\):\s*([\d\s.,]+)", body.inner_text().replace("\u00a0", " "))
        assert m, "«Литры (выбранных)» ko'rinmadi"
        return num(m.group(1))

    def open_attach(self, deal_id: str, client: str):
        """Ro'yxatda qator checkbox'i → «Прикрепить к заказам (1)» → «Заказ (прикрепление)»."""
        row = self.so._find_row(client, str(deal_id))
        row.get_by_role("checkbox").first.click()
        btn = self.page.get_by_role("button", name="Прикрепить к заказам (1)", exact=True)
        expect(btn).to_be_visible(timeout=15_000)
        btn.click()
        expect(self.page.locator("main")).to_contain_text("Заказ (прикрепление)", timeout=30_000)
        self.page.wait_for_timeout(1_500)

    def archive_change_payment(self, deal_id: str, client: str, payment: str):
        """«Архив заказов» → qator → «Изменить тип оплаты» → «Тип оплаты *» → «Сохранить»."""
        self.archive_button(deal_id, client, "Изменить тип оплаты")
        dlg = self.page.locator("[role=dialog]:visible").filter(has_text="Изменить тип оплаты").last
        expect(dlg).to_be_visible(timeout=15_000)
        dlg.locator("smt-data-select, smt-select-trigger, input").first.click()
        self.page.wait_for_timeout(1_500)
        self.page.locator(".cdk-overlay-pane").last.get_by_text(payment, exact=True).first.click()
        self.page.wait_for_timeout(800)
        dlg.get_by_role("button", name="Сохранить", exact=True).click()
        expect(dlg).to_have_count(0, timeout=20_000)

    def archive_restore(self, deal_id: str, client: str):
        """«Архив заказов» → qator → «Восстановить» → «Восстановить заказ?» → «Да»."""
        self.archive_button(deal_id, client, "Восстановить")
        expect(self.page.locator("[role=dialog]:visible").last).to_contain_text("Восстановить заказ?", timeout=15_000)
        self.b.confirm("Да")
        self.page.wait_for_timeout(2_500)
        errs = [t for t in self.page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t]
        assert not errs, f"zakaz {deal_id} tiklanmadi: {errs}"

    def view_field(self, label: str) -> str:
        """Заказ / Просмотр readonly maydoni (smt-input) qiymati."""
        c = self.page.locator("main").get_by_text(label, exact=True).first.locator(
            "xpath=ancestor::div[contains(@class,'flex-col')][1]")
        return c.locator("input").first.input_value().strip()

    def history(self, deal_id: str, sub: str = "Основное") -> list[dict]:
        """Заказ / Просмотр → «История изменений» → ichki tab `sub` (Основное / ТМЦ) → qatorlar (yangisi tepada)."""
        self.open_view(deal_id)
        self.view_tab("История изменений")
        if sub != "Основное":
            self.page.locator("main").get_by_text(sub, exact=True).last.click()
            self.page.wait_for_timeout(2_500)
        rows = self.page.locator("main .smt-data-row")
        expect(rows.first).to_be_visible(timeout=30_000)
        return [r.evaluate(_ROW_JS) for r in rows.all()]


def print_rows(rep: Page) -> list[list[str]]:
    """Bosma shakl jadvali: raqamli (№ 1, 2, …) mahsulot qatorlari — har biri katak matnlari ro'yxati."""
    rows = rep.locator("tr").evaluate_all("rs=>rs.map(r=>[...r.cells].map(c=>c.innerText.trim()))")
    return [r for r in rows if r and r[0].isdigit()]
