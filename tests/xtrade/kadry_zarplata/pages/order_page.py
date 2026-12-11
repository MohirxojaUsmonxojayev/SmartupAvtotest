"""
Заказ (sotuv buyurtmasi) — T18 E2E uchun minimal (CODE-007). Asos: e2e_xarid_sotuv/pages/sale_order_page.py
(wizard 1–2 qadami qayta ishlatiladi); 3-qadam va status o'zgartirish bu yerda XATONI YUTMASDAN yozilgan
(CLAUDE.md 4 — asl klassdagi `except: pass` lar meros olinmaydi).

Jonli tasdiqlangan (11.11.2026, saqlamasdan): Create /a2/anor/mdeal/order/order%2Badd «Заказ (создание)».
  Step1: Дата отгрузки (bugun — A02-16-049 chetlab), Рабочая зона, Штат → «Торговый представитель» avtomatik
  to'ladi (QA_T18_a2_Shtat → QA_T18_a2_Xodim5), Клиент. Step2 Подбор: Склад WH-Yashnobod, Тип цены Sotish sum.
  Ko'rish: /a2/anor/mdeal/order/order_view?deal_id=<ИД заказа> (623056: TMS-1, WH-Yashnobod, Sotish sum, 10 000).
Arxiv: Статус ustuni dropdown → «Архив» → «Да» (T18_javob_4: Тип оплаты yo'q → A02-16-047; tashqi tizimga yuborish yo'q).
"""
import re
import time

from playwright.sync_api import expect

from tests.xtrade.e2e_xarid_sotuv.pages.sale_order_page import SaleOrderPage

from .kz_base_page import KzListPage


class KzOrderPage(SaleOrderPage):
    def __init__(self, page, base_url: str):
        super().__init__(page, base_url)
        self._kz = KzListPage(page, base_url)

    def tp_value(self) -> str:
        return self.b.control("Торговый представитель").locator("input").first.input_value().strip()

    def create(self, zona: str, shtat: str, client: str, sklad: str, price_type: str, product: str, qty: int,
               payment_type: str, note: str) -> tuple[str, str]:
        """Buyurtma (Статус Новый). Qaytaradi (ИТОГО raqamlari, ТП). Xato → RuntimeError."""
        self.open_list()
        self.open_create()
        today = __import__("datetime").date.today().strftime("%d.%m.%Y")
        el = self.b.control("Дата отгрузки").locator("input").first
        el.click(); el.press("ControlOrMeta+A"); el.press("Backspace"); el.fill(today)
        self.page.locator("main").get_by_text("Дата заказа", exact=False).first.click()
        self._pick("Рабочая зона", zona)
        self.page.wait_for_timeout(1_500)
        self._pick("Штат", shtat)
        self.page.wait_for_timeout(1_500)
        tp = self.tp_value()
        self._pick("Клиент", client)
        self.page.wait_for_timeout(1_000)
        self._next()
        itogo = self.step2_podbor(sklad, price_type, product, qty)
        self._next()   # ТМЦ → Завершение
        self._pick("Тип оплаты", payment_type)
        if self.page.locator("smt-control").filter(has_text="Примечание").count():
            self.b.input(label="Примечание", value=note)
        form_url = self.page.url
        self.b.save()
        self.page.wait_for_timeout(1_000)
        if self.page.locator("[role=dialog]:visible").count():
            err = self._kz.error_dialog_text()
            if err:
                raise RuntimeError(f"Buyurtma saqlanmadi: {err}")
            self._kz.confirm("Да")
        err = self._kz.wait_left_form(form_url)
        if err is not None:
            raise RuntimeError(f"Buyurtma saqlanmadi: {err}")
        return itogo, tp

    def new_order_id(self, client: str, known: set[str]) -> str:
        """Klient bo'yicha ro'yxatdagi ИД'lardan `known` da yo'q bittasi (yangi buyurtma)."""
        # CODE-011: saqlangan buyurtma ro'yxatda kech chiqdi (yangi=[]) — 3 marta qayta o'qiladi (faqat o'qish,
        # buyurtma qayta yaratilmaydi).
        for attempt in range(1, 4):
            self.open_list()
            self._kz.search(client)      # CODE-043: javobga bog'langan
            ids = self.order_ids(client, reopen=False)
            new = sorted(set(ids) - known)
            if len(new) == 1:
                return new[0]
            print(f"[kz] yangi buyurtma ИД: {attempt}-o'qishda yangi={new}")
            if len(new) > 1:
                break
        raise RuntimeError(f"Yangi buyurtma ИД aniqlanmadi: yangi={new}")

    def order_ids(self, client: str, reopen: bool = True) -> list[str]:
        """Klient qatorlaridagi ИД'lar. CODE-112: `search()` har `:table` javobini qidiruv deb qabul qiladi — saqlashdan
        keyin ro'yxatning FILTRLANMAGAN (kech kelgan) javobi o'qilib, boshqa mijozlar ИД'lari «yangi» bo'lib chiqqan
        (S0 11.12 16:16, e2e_03: yangi=47 ta). Shuning uchun: (1) qatorlar FAQAT shu mijoznikiga aylanishi kutiladi (15 s);
        (2) baribir faqat mijoz nomi bor qatorlardan ИД olinadi."""
        if reopen:
            self.open_list()
            self._kz.search(client)      # CODE-043: javobga bog'langan
        rows_sel = "smt-data-table .smt-data-row"
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            texts = [r.inner_text() or "" for r in self.page.locator(rows_sel).all()]
            if texts and all(client in t for t in texts):
                break
            self.page.wait_for_timeout(500)
        out = []
        for r in self.page.locator(rows_sel).all():
            text = r.inner_text() or ""
            if client not in text:
                continue
            m = re.search(r"(?<!\d)\d{5,7}(?!\d)", text)
            if m:
                out.append(m.group(0))
        return out

    def archive(self, client: str, order_id: str) -> None:
        """Статус → «Архив» → «Да». Xato oynasi → RuntimeError (matni bilan)."""
        row = self._find_row(client, order_id)
        cur = self._row_status(row)
        if not cur:
            raise RuntimeError(f"Buyurtma {order_id} holati o'qilmadi")
        row.get_by_text(cur, exact=True).first.click()
        self.page.wait_for_timeout(1_200)
        opt = self.page.locator(".cdk-overlay-pane").get_by_text("Архив", exact=True).first
        expect(opt).to_be_visible(timeout=10_000)
        opt.click()
        self.page.wait_for_timeout(1_200)
        err = self._kz.error_dialog_text()
        if err:
            raise RuntimeError(f"Архив xatosi: {err}")
        self._kz.confirm("Да")
        self._kz.settle()      # CODE-043: 2,5 s o'rniga — arxivlash so'rovi
        err = self._kz.error_dialog_text()
        if err:
            raise RuntimeError(f"Архив xatosi: {err}")

    def view_values(self, order_id: str) -> dict:
        """Ko'rish: Статус, Сумма заказа, Штат, Торговый представитель."""
        self._kz.goto(f"/a2/anor/mdeal/order/order_view?deal_id={order_id}", "smt-control label")
        return {k: self.b.control(k).locator("input").first.input_value().strip()
                for k in ("Статус", "Сумма заказа", "Штат", "Торговый представитель")}
