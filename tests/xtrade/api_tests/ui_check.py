"""UI tekshiruvi (CODE-041): API yaratgan yozuv xtrade UI ro'yxatida ko'rinadimi.
User — admin@xan (API_UI_LOGIN), tashkilot Toshkent (filial_id 159720). Login'dan keyin admin@xan «Администрирование»
tashkilotida bo'ladi — Toshkent'ga o'tiladi. Jonli kuzatuv (17.11.2026): UI ochiq paytda Basic API so'rovi sessiyani uzmaydi."""
import json
import re
import time

from playwright.sync_api import Page, expect
from playwright.sync_api import TimeoutError as PlaywrightTimeout

from flows.auth_flow import authorize, logout, switch_filial
from tests.xtrade.api_tests import coverage_rec

ROUTES = {
    "return_reason": "/a2/anor/mdeal/return/return_reason_list",
    "product_group": "/a2/anor/mr/product/inventory_group_list",
    "price_type": "/a2/anor/mkr/price_type_list",
    "natural_person": "/a2/anor/mr/person/natural_person_list",
    "legal_person": "/a2/anor/mr/person/legal_person_list",
    "contract": "/a2/anor/mkf/contract_list",
    # CODE-042: hujjatlar (qidiruv — mijoz nomi yoki to'lov raqami bo'yicha; deal_id/external_id bo'yicha topilmaydi)
    "order": "/a2/trade/tdeal/order/order_list",
    "cashin": "/a2/trade/tcs/cashin_list",
    "return": "/a2/anor/mdeal/return/return_list",
    # CODE-044
    "inventory": "/a2/anor/mr/product/inventory_list",
    "service": "/a2/anor/mr/product/service_list",
    "producer": "/a2/anor/mr/product/producer_list",
    "purchase": "/a2/anor/mkw/purchase/purchase_list",
    "input": "/a2/anor/mkw/input/input_list",
    "balance": "/a2/anor/mkw/balance/balance_list",
    # CODE-046: ombor hujjatlari (qidiruv — hujjat raqami; cross-org — movement_id)
    "movement": "/a2/anor/mkw/movement/movement_list",
    "stocktaking": "/a2/anor/mkw/stocktaking/stocktaking_list",
    "writeoff": "/a2/anor/mkw/writeoff/writeoff_list",
    "supplier_return": "/a2/anor/mkw/return/return_list",
    "cross_movement": "/a2/anor/mfm/from_movement_list",
    "cross_movement_to": "/a2/anor/mfm/to_movement_list",
    # CODE-047: moliya / logistika / vizit
    "cash_operation": "/a2/anor/mkcs/cash/operation_list",
    "bank_operation": "/a2/anor/mkcs/bank/operation_list",
    "logistics": "/a2/trade/tdeal/logistics_list",
    "visit": "/a2/trade/tvt/visit_list",
    # CODE-048: jihozlar va export-only ma'lumotnomalar
    "equipment_balance": "/a2/anor/mqpf/equipment_balance_list",
    "room": "/a2/anor/mrf/room_list",
    "person_group_N": "/a2/anor/mr/person/natural_person_group_list",
    "person_group_L": "/a2/anor/mr/person/legal_person_group_list",
    # CODE-058: Оборудование → Заявки на оборудование / Заявки на перемещения
    "equipment_request": "/a2/anor/mqpf/request_list",
    "equipment_movement": "/a2/anor/mqpf/movement_list",
}
ACTIVE = "Активный"
EMPTY = "Нет результатов"
FILIAL_NAME = "Toshkent"
_ORG_SWITCHER = "header button[data-project-filial-trigger]"


class RefListUi:
    def __init__(self, page: Page, server: dict, login: str, password: str, filial_id: str):
        self.page, self.server = page, server
        authorize(page, server, email=login, password=password)
        switch_filial(page, server, FILIAL_NAME)
        expect(page.locator(_ORG_SWITCHER).first).to_have_attribute("data-current-filial-id", filial_id, timeout=30_000)

    def search(self, ref: str, text: str) -> str:
        """Ro'yxatni ochib `text` bo'yicha qidiradi (qidiruv javobi `…:table` kutiladi). Qaytaradi: grid matni."""
        needle = json.dumps(text)[1:-1]

        def is_search(resp) -> bool:
            body = resp.request.post_data or ""
            return resp.request.method == "POST" and resp.url.split("?")[0].endswith(":table") and needle in body

        self.page.goto(self.server["base_url"] + ROUTES[ref], wait_until="commit", timeout=60_000)
        box = self.page.get_by_placeholder("Поиск...").first
        expect(box).to_be_visible(timeout=60_000)
        self.page.wait_for_timeout(1_000)     # boshlang'ich yuklanish qidiruv javobini bosib ketmasin
        try:
            with self.page.expect_response(is_search, timeout=30_000) as info:
                box.fill(text)
                box.press("Enter")
        except PlaywrightTimeout as e:
            raise RuntimeError(f"UI {ref}: «{text}» qidiruviga 30 s ichida «:table» javobi kelmadi") from e
        if info.value.status != 200:
            raise RuntimeError(f"UI {ref}: qidiruv javobi {info.value.status}")
        return self._settled_grid(text)

    def _settled_grid(self, text: str, timeout_s: int = 20) -> str:
        """Qidiruv javobidan keyin grid chizilishini kutadi. Jonli (17.11.2026): hisoblagich («1/1») darhol chiqadi,
        qator matni esa bir necha soniya kechikishi mumkin — shuning uchun matn poll qilinadi:
        `text` ko'rinsa yoki «Нет результатов» ketma-ket 2 marta o'qilsa — tayyor."""
        table = self.page.locator("smt-data-table").first
        deadline = time.monotonic() + timeout_s
        empty_seen = 0
        grid = ""
        while time.monotonic() < deadline:
            grid = " | ".join(line.strip() for line in table.inner_text().splitlines() if line.strip())
            if text in grid:
                return grid
            empty_seen = empty_seen + 1 if EMPTY in grid else 0
            if empty_seen >= 2:
                return grid
            self.page.wait_for_timeout(700)
        return grid

    def expect_row(self, ref: str, search: str, *cells: str) -> None:
        """Qidiruvda yozuv topiladi va grid matnida barcha `cells` (nom, kod, holat) bor.
        Yangi yaratilgan/yangilangan yozuv ro'yxatda kechikib ko'rinishi mumkin — qidiruv 3 martagacha takrorlanadi."""
        coverage_rec.ui("ro'yxat")
        grid, missing = "", list(cells)
        for attempt in range(3):
            if attempt:
                self.page.wait_for_timeout(5_000)
            try:
                grid = self.search(ref, search)
            except RuntimeError as e:   # «:table» javobi kelmadi (S0 sekin, run #21 api_105) — qayta qidiruv (CODE-148)
                if attempt == 2:
                    raise
                print(f"[ui_check] {e} — {attempt + 1}-urinish, qayta")
                continue
            missing = [c for c in cells if c not in grid]
            if not missing:
                return
        raise AssertionError(f"UI {ref}: «{search}» qidiruvida {missing} topilmadi (3 urinish). Grid: {grid[:600]}")

    def expect_absent(self, ref: str, search: str) -> None:
        grid = self.search(ref, search)
        assert EMPTY in grid and search not in grid, f"UI {ref}: «{search}» ro'yxatda ko'rinmasligi kerak. Grid: {grid[:600]}"

    def expect_price(self, price_type_name: str, inventory_code: str, price_text: str) -> None:
        """Narx turi → «Установка цен» (faqat ko'rish, saqlanmaydi): TMS qatoridagi narx inputi = `price_text`.
        Jonli (17.11.2026): narx — input qiymati (matn emas); sahifa qidiruvi `:table` so'rovini yubormaydi."""
        coverage_rec.ui("forma")
        self.expect_row("price_type", price_type_name, price_type_name)
        table = self.page.locator("smt-data-table").first
        table.get_by_text(price_type_name, exact=True).first.click()
        self.page.get_by_role("button", name="Установка цен", exact=True).first.click()
        expect(self.page).to_have_url(re.compile(r"/mkf/product_price\?price_type_id=\d+"), timeout=30_000)
        box = self.page.get_by_placeholder("Поиск...").first
        expect(box).to_be_visible(timeout=60_000)
        box.fill(inventory_code)
        box.press("Enter")
        # Jonli: grid qatorlari <tr> emas; qidiruv inputi ham smt-data-table ichida — narx = qolgan yagona input qiymati
        table = self.page.locator("smt-data-table").first
        deadline, prices, text = time.monotonic() + 30, [], ""
        while time.monotonic() < deadline:
            text = table.inner_text()
            prices = [v for v in table.locator("input").evaluate_all("els => els.map(e => e.value)") if v != inventory_code]
            if inventory_code in text and len(prices) == 1:
                break
            self.page.wait_for_timeout(700)
        assert inventory_code in text and prices == [price_text], \
            f"UI «Установка цен»: {inventory_code} qatorida narx «{price_text}» kutilgan, inputlar {prices}; grid: {text[:400]}"
        self.page.goto(self.server["base_url"] + "/a2/main", wait_until="commit", timeout=60_000)  # forma saqlanmaydi

    def _expect_fields(self, ref: str, what: str, fields: dict[str, str], timeout_s: int = 20) -> None:
        """Ochiq kartada har yorliq ostidagi readonly input qiymati = kutilgan (qiymatlar kechikib to'ldiriladi — 20 s poll)."""
        norm = lambda v: " ".join((v or "").split())                                       # noqa: E731
        actual: dict[str, str] = {}
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:     # qiymatlar kechikib to'ldiriladi
            for label in fields:
                # header (yuqori menyu: «Склад», «Продажа»…) dagi bir xil matn hisobga olinmaydi
                field = self.page.locator(f"xpath=(//*[normalize-space(text())='{label}'][not(ancestor::header)])[1]"
                                          "/following::input[1]").first
                actual[label] = norm(field.input_value()) if field.count() else "<yorliq yo'q>"
            if all(actual[k] == norm(v) for k, v in fields.items()):
                break
            self.page.wait_for_timeout(700)
        diff = {k: (norm(v), actual.get(k)) for k, v in fields.items() if actual.get(k) != norm(v)}
        assert not diff, f"UI {ref} formasi «{what}»: {{yorliq: (kutilgan, UI)}} farq: {diff}"

    def expect_view(self, ref: str, path: str, fields: dict[str, str], filial_name: str | None = None) -> None:
        """Karta to'g'ridan-to'g'ri URL bilan (ro'yxatda topilmaydigan yozuv uchun, masalan qabul qiluvchi tashkilot).
        `filial_name` berilsa — avval o'sha tashkilotga o'tiladi, oxirida Toshkent'ga qaytiladi. Faqat ko'rish."""
        coverage_rec.ui("forma")
        if filial_name:
            switch_filial(self.page, self.server, filial_name)
        try:
            self.page.goto(self.server["base_url"] + path, wait_until="commit", timeout=60_000)
            self._expect_fields(ref, path, fields, timeout_s=40)     # ba'zi kartalarda «Закрыть» yo'q (Визит)
        finally:
            if filial_name:
                switch_filial(self.page, self.server, FILIAL_NAME)

    def list_text(self, ref: str, expect_rows: int, must: tuple[str, ...] = ()) -> str:
        """Ro'yxatni qidiruvsiz ochadi (kichik ma'lumotnomalar — hamma qator bitta sahifada) va grid matnini qaytaradi
        («a | b | c»). Hisoblagich «N/N» va `must` dagi har bir matn chiqguncha (40 s) kutadi — jonli (18.11.2026):
        sarlavha va hisoblagich qatorlardan oldin chiziladi."""
        coverage_rec.ui("ro'yxat")
        self.page.goto(self.server["base_url"] + ROUTES[ref], wait_until="commit", timeout=60_000)
        table = self.page.locator("smt-data-table").first
        deadline, grid = time.monotonic() + 40, ""
        while time.monotonic() < deadline:
            if table.count():
                grid = " | ".join(x.strip() for x in table.inner_text().splitlines() if x.strip())
                if f"{expect_rows}/{expect_rows}" in grid and all(m in grid for m in must):
                    break
            self.page.wait_for_timeout(700)
        return grid

    def expect_view_text(self, ref: str, path: str, texts: tuple[str, ...]) -> None:
        """Karta (URL bilan) matnida har `texts` bor — qiymatlari input emas, matn bo'lgan kartalar uchun (masalan Логистика).
        Faqat ko'rish."""
        coverage_rec.ui("forma")
        self.page.goto(self.server["base_url"] + path, wait_until="commit", timeout=60_000)
        deadline, text = time.monotonic() + 30, ""
        while time.monotonic() < deadline:
            text = " ".join(self.page.locator("body").inner_text().split())
            if all(t in text for t in texts):
                break
            self.page.wait_for_timeout(700)
        missing = [t for t in texts if t not in text]
        assert not missing, f"UI {ref} kartasi {path}: {missing} topilmadi. Matn: {text[:600]}"
        self.page.goto(self.server["base_url"] + "/a2/main", wait_until="commit", timeout=60_000)

    def expect_form(self, ref: str, search: str, fields: dict[str, str], items: tuple[str, ...] = (),
                    row_text: str | None = None, button: str = "^Просмотр", items_tab: str = "ТМЦ") -> None:
        """FORMA darajasi (CODE-046): ro'yxatda `search` → qator (`row_text`, standart `search`) → «Просмотр…» →
        karta (faqat ko'rish, saqlanmaydi): har `fields` yorlig'i ostidagi readonly input qiymati = kutilgan;
        `items` berilsa — `items_tab` («ТМЦ»; jihoz kartalarida «Оборудования») tab matnida har biri bor (kod, miqdor, narx...).
        Oxirida forma yopilmaydi — /a2/main ga o'tiladi.
        Jonli (17.11.2026): karta qiymatlari — yorliq (label) dan keyingi readonly <input>."""
        coverage_rec.ui("forma")
        self.expect_row(ref, search, row_text or search)
        self.page.locator("smt-data-table").first.get_by_text(row_text or search).first.click()
        # «Просмотр…» karta; ba'zi ma'lumotnomalarda (Причина возврата, Производитель) faqat «Изменить» — forma ochiladi,
        # qiymatlar o'qiladi va SAQLANMAYDI (/a2/main ga o'tiladi)
        self.page.get_by_role("button", name=re.compile(button)).first.click()
        try:
            expect(self.page).to_have_url(re.compile(r"(_view|%2Bedit)\?"), timeout=45_000)
        except AssertionError:
            # forma 45 s da ochilmadi (run #21 api_115: «Открываем раздел» yuklanmoqda) — tugma 1 marta qayta bosiladi (CODE-148)
            print(f"[ui_check] {ref}: forma ochilmadi ({self.page.url}) — «{button}» qayta bosiladi")
            self.page.get_by_role("button", name=re.compile(button)).first.click()
            expect(self.page).to_have_url(re.compile(r"(_view|%2Bedit)\?"), timeout=45_000)
        expect(self.page.get_by_role("button", name="Закрыть").first).to_be_visible(timeout=30_000)
        self._expect_fields(ref, search, fields)
        if items:
            self.page.get_by_text(items_tab, exact=True).first.click()
            table = self.page.locator("smt-data-table").first
            deadline, text = time.monotonic() + 20, ""
            while time.monotonic() < deadline:
                text = " | ".join(x.strip() for x in table.inner_text().splitlines() if x.strip())
                if all(i in text for i in items):
                    break
                self.page.wait_for_timeout(700)
            missing = [i for i in items if i not in text]
            assert not missing, f"UI {ref} formasi «{search}» → ТМЦ: {missing} topilmadi. Grid: {text[:600]}"
        self.page.goto(self.server["base_url"] + "/a2/main", wait_until="commit", timeout=60_000)  # forma saqlanmaydi

    # ------------------------------------------------------------------------------------------------------------------
    # CODE-083: UI tayyorlash yordamchilari — API importi yangi yozuv yarata olmaydigan ma'lumotnomalar (API-BUG-001/010)
    # uchun o'z QA yozuvimizni bir marta yaratadi. Faqat fixture chaqiradi, agar export'da yozuv yo'q bo'lsa.
    # ------------------------------------------------------------------------------------------------------------------
    def _input(self, label: str):
        return self.page.locator(f"xpath=(//label[normalize-space(.)='{label}'] | "
                                 f"//*[normalize-space(text())='{label}'][not(ancestor::header)])[1]/following::input[1]").first

    def _save(self, what: str) -> None:
        self.page.get_by_role("button", name="Сохранить").first.click()
        # saqlangach forma yopiladi (ro'yxat yoki bosh sahifaga o'tiladi); xato bo'lsa forma ochiq qoladi va xabar chiqadi
        try:
            expect(self.page.get_by_role("button", name="Сохранить")).to_have_count(0, timeout=30_000)
        except AssertionError as e:
            body = " ".join(self.page.locator("body").inner_text().split())
            raise AssertionError(f"UI tayyorlash: {what} saqlanmadi. Sahifa: {body[-600:]}") from e

    def create_service(self, rec: dict) -> None:
        """Toshkent → «Услуга (создание)»: Название, Ед. изм., Рабочее название, Код, Порядковый номер, Наборы ТМЦ (majburiy)."""
        self.page.goto(self.server["base_url"] + "/a2/anor/mr/product/service+add", wait_until="commit", timeout=60_000)
        self._input("Название *").wait_for(timeout=60_000)
        self.page.wait_for_timeout(1_500)
        self._input("Название *").fill(rec["name"])
        self._input("Рабочее название").fill(rec["short_name"])
        self._input("Код").fill(rec["code"])
        self._input("Порядковый номер").fill(rec["order_no"])
        overlay = self.page.locator(".cdk-overlay-container")
        for label, option, needle in (("Ед. изм. *", rec["measure_name"], "QA-API"), ("Наборы ТМЦ", rec["product_set"], None)):
            box = self._input(label)
            box.click()
            if needle:
                box.fill(needle)
            overlay.get_by_text(option, exact=True).first.click()
            self.page.keyboard.press("Escape")
        self._save(f"xizmat {rec['code']}")

    def create_person_group(self, rec: dict, group_id_of) -> None:
        """«Администрирование» → yuridik shaxs xarakteristikasi (Код, Название, Порядковый номер; Обязательное заполнение — Нет)
        → subtip (Название, Код, Порядковый номер). `group_id_of()` — yaratilgan guruh ID'si (API export'dan).
        Oxirida Toshkent'ga qaytiladi."""
        base = self.server["base_url"]
        switch_filial(self.page, self.server, "Администрирование")
        try:
            self.page.goto(base + "/a2/anor/mr/person/person_group+add_legal?person_kind=L", wait_until="commit", timeout=60_000)
            self._input("Название").wait_for(timeout=60_000)
            self.page.wait_for_timeout(1_500)
            self._input("Код").fill(rec["code"])
            self._input("Название").fill(rec["name"])
            self._input("Порядковый номер").fill(rec["order_no"])
            self._save(f"xarakteristika {rec['code']}")
            self.page.goto(base + f"/a2/anor/mr/person/person_type+add?person_group_id={group_id_of()}", wait_until="commit",
                           timeout=60_000)
            self._input("Название").wait_for(timeout=60_000)
            self.page.wait_for_timeout(1_500)
            self._input("Название").fill(rec["type_name"])
            self._input("Код").fill(rec["type_code"])
            self._input("Порядковый номер").fill(rec["type_order_no"])
            self._save(f"subtip {rec['type_code']}")
        finally:
            switch_filial(self.page, self.server, FILIAL_NAME)

    def make_movement_contract(self, number: str, uninstall: dict, install: dict) -> None:
        """CODE-078: «Заявки на перемещения» → qator `number` (status «Подтвержден») → «Составить договор» → modal:
        «Договор на демонтаж» va «Договор на монтаж» (har biri: number, code, begin, end — dd.mm.yyyy) → Сохранить.
        API'da ekvivalent yo'q (Movement import'da shartnoma maydonlari yo'q, avtomatik zayavkalar faqat N da tahrirlanadi —
        API-S-26); faqat o'z QA ko'chirishimiz uchun chaqiriladi. Jonli (26.11.2026): modal inputlari tartibi — demontaj
        (Номер, Дата оформления, Код, Дата окончания, Склад), montaj (Номер, Дата оформления, Код, Дата окончания)."""
        self.expect_row("equipment_movement", number, number, "Подтвержден")
        self.page.locator("smt-data-table").first.get_by_text(number).first.click()
        self.page.get_by_role("button", name="Составить договор").first.click()
        dialog = self.page.locator("xpath=//*[normalize-space(text())='Договор на демонтаж']"
                                   "/ancestor::*[.//button[normalize-space(.)='Сохранить']][1]").first
        expect(dialog).to_be_visible(timeout=30_000)
        self.page.wait_for_timeout(1_000)
        for section, rec in (("Договор на демонтаж", uninstall), ("Договор на монтаж", install)):
            head = f"xpath=//*[normalize-space(text())='{section}']"
            for label, key in (("Номер контракта", "number"), ("Код договора", "code"),
                               ("Дата оформления договора", "begin"), ("Дата окончания договора", "end")):
                box = dialog.locator(f"{head}/following::*[normalize-space(text())='{label}'][1]/following::input[1]").first
                box.click()
                box.fill(rec[key])
                if key in ("begin", "end"):
                    box.press("Enter")     # sana tanlagich yopiladi (jonli: Enter qiymatni qabul qiladi)
                got = box.input_value()
                assert got == rec[key], f"UI tayyorlash: «{section} / {label}» = {got!r}, kiritilgan {rec[key]!r}"
        self._save(f"ko'chirish {number} shartnomasi")
        self.page.goto(self.server["base_url"] + "/a2/main", wait_until="commit", timeout=60_000)

    def close(self) -> None:
        logout(self.page, self.server)
