"""
Виды начислений / удержаний / выплат — bitta a2 forma, tur route suffix'i bilan (TC-KDR-ACC/DED/PYT-*).
  accrual   → /a2/anor/mpr/oper_type_list+accrual    «Виды начислений»   create «Виды начисления (создание)»
  deduction → /a2/anor/mpr/oper_type_list+deduction  «Виды удержаний»    create «Вид удержание (создание)»
  payout    → /a2/anor/mpr/oper_type_list+payout     «Виды выплат»       create «Виды выплат (создание)»
Brauzer URL'da «+» → «%2B». Jonli tasdiqlangan (11.11.2026):
  Create: /a2/anor/mpr/oper_type%2Badd_<tur>; tugmalar Сохранить / Закрыть; bo'sh saqlashda tasdiq yo'q, qizil ramka.
    accrual: radio «По настройкам должности» / «По виду начисления» (ikkinchisida Счёт дебет * / Счёт кредит * chiqadi).
    payout: «Счёт дебет *» (data-select). Create i18n: /a2/assets/i18n/modules/anor/ru/anor/mpr/oper_type+add_<tur>.json.
  Ro'yxat qatori amallari: Просмотр, Изменить, Неактивный, Удалить.
  View: /a2/anor/mpr/oper_type_view%2B<tur>?oper_type_id=<ИД> (sarlavha «Начисление/Удержание/Виды выплат (просмотр)»).
"""
import re

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import expect

from .kz_base_page import KzListPage
from ..data import SMOKE

_EXTRA_COLUMNS = {"accrual": ("Процент НДФЛ", "Процент ИНПС", "Процент ЕСП")}   # CODE-056: ACC-009 o'qiydi
_SMOKE_KEY = {"accrual": "acc", "deduction": "ded", "payout": "pyt"}   # CODE-056: tur → SMOKE ustunlari

KINDS = {
    "accrual":   "Виды начислений",
    "deduction": "Виды удержаний",
    "payout":    "Виды выплат",
}


class OperTypePage(KzListPage):
    def __init__(self, page, base_url: str, kind: str):
        if kind not in KINDS:
            raise ValueError(f"OperTypePage: noma'lum tur {kind!r}; mumkin: {', '.join(KINDS)}")
        super().__init__(page, base_url)
        self.kind = kind
        self.PATH = f"/a2/anor/mpr/oper_type_list+{kind}"
        self.TITLE = KINDS[kind]
        self.COLUMNS = tuple(SMOKE[_SMOKE_KEY[kind]]["columns"]) + _EXTRA_COLUMNS.get(kind, ())
        self.ADD_PATH = f"/a2/anor/mpr/oper_type%2Badd_{kind}"
        self.VIEW_PATH = f"/a2/anor/mpr/oper_type_view%2B{kind}?oper_type_id={{id}}"

    # ---- forma ---------------------------------------------------------------------------------
    def open_create(self) -> None:
        """Ro'yxat → «Создать» (TC 2-qadam)."""
        for attempt in (1, 2):
            self.open()
            self.b.click_button("Создать")
            try:
                # CODE-011: sekin serverda «Создать» dan keyin forma 30 s da ochilmadi — 1 marta qayta (faqat navigatsiya)
                self.page.locator("smt-control label").first.wait_for(state="visible", timeout=30_000)
                break
            except PlaywrightTimeout:
                print(f"[kz] {self.PATH}: «Создать» {attempt}-urinishda forma ochilmadi")
                if attempt == 2:
                    raise RuntimeError(f"Tayyorlash: «Создать» formasi ochilmadi (2 urinish, url={self.page.url})")
        self.b.expect_form_open("создани")
        self.settle()      # CODE-043: 1,5 s o'rniga

    def fill(self, name: str | None = None, code: str | None = None, debit: str | None = None) -> None:
        if name is not None:
            self.b.input(label="Название", value=name)
        if code is not None:
            self.b.input(label="Код", value=code)
        if debit is not None:
            self.b.select("Счёт дебет", debit, exact=False)

    def value(self, label: str) -> str:
        return self.b.control(label).locator("input").first.input_value().strip()

    # ---- ro'yxat amallari ----------------------------------------------------------------------
    def first_row(self, has_text: str | None = None):
        rows = self.page.locator("smt-data-table .smt-data-row")
        if has_text:
            rows = rows.filter(has_text=has_text)
        expect(rows.first).to_be_visible(timeout=20_000)
        return rows.first

    def find_row(self, name: str):
        self.open()
        self.search(name)      # CODE-043: javobga bog'langan (1,5 + 1,5 s o'rniga)
        rows = self.page.locator("smt-data-table .smt-data-row").filter(
            has=self.page.get_by_text(name, exact=True))
        return rows

    def open_view(self, name: str) -> int:
        """Ro'yxatda nom → «Просмотр». Qaytaradi oper_type_id."""
        rows = self.find_row(name)
        expect(rows.first).to_be_visible(timeout=20_000)
        self.row_actions(rows.first)
        self.b.click_button("Просмотр")
        self.page.wait_for_url(re.compile(r"oper_type_id=\d+"), timeout=30_000)
        expect(self.page.locator("smt-control label").first).to_be_visible(timeout=30_000)
        self.settle()      # CODE-043: 1 s o'rniga
        return int(re.search(r"oper_type_id=(\d+)", self.page.url).group(1))

    def open_view_id(self, oper_type_id: int) -> None:
        self.goto(self.VIEW_PATH.format(id=oper_type_id), "smt-control label")

    def open_edit_from_list(self, name: str) -> None:
        rows = self.find_row(name)
        expect(rows.first).to_be_visible(timeout=20_000)
        self.row_actions(rows.first)
        self.b.click_button("Изменить")
        self.b.expect_form_open("изменени")
        self.settle()      # CODE-043: 1,5 s o'rniga

    def delete(self, name: str) -> str:
        """Ro'yxatda nom → «Удалить» → tasdiq matnini qaytaradi va «Да» bosadi; qator yo'qolishi tekshiriladi
        (yo'qolmasa — RuntimeError). FAQAT test o'zi yaratgan yozuv uchun."""
        if not name.startswith("QA-"):
            raise PermissionError(f"Faqat QA- yozuv o'chiriladi: {name!r}")
        rows = self.find_row(name)
        expect(rows.first).to_be_visible(timeout=20_000)
        self.row_actions(rows.first)
        self.b.click_button("Удалить")
        text = self.confirm("Да")
        self.settle()      # CODE-043: 1,5 s o'rniga — o'chirish so'rovi
        err = self.error_dialog_text()
        if err:
            raise RuntimeError(f"«{name}» o'chirilmadi: {err}")
        if self.find_row(name).count():
            raise RuntimeError(f"«{name}» o'chirilgach ham ro'yxatda")
        return text

    def create(self, name: str, code: str | None = None, debit: str | None = None) -> str | None:
        """Create → maydonlar → Сохранить. Qaytaradi xato matni yoki None (saqlandi)."""
        self.open_create()
        self.fill(name, code, debit)
        return self.submit("Сохранить")

    def create_accrual_rates(self, name: str, code: str, ndfl: int, inps: int, esp: int) -> int:
        """CODE-014 (TC-KDR-ACC-009, BUG-206): o'z вид начисления — «Облагается НДФЛ/ИНПС/ЕСП» ✓ + Ставка (%),
        «По настройкам должности» → Сохранить. Jonli (13.11.2026): har ✓ dan keyin «Ставка (%) *» chiqadi, uchala
        maydon bir xil yorliqli — tartibi НДФЛ, ИНПС, ЕСП. Qaytaradi: oper_type_id. Xato → RuntimeError (tayyorlash)."""
        if self.kind != "accrual":
            raise ValueError("create_accrual_rates faqat accrual uchun")
        if not name.startswith("QA-"):
            raise PermissionError(f"Faqat QA- yozuv yaratiladi: {name!r}")
        self.open_create()
        self.fill(name, code)
        for lab in ("Облагается НДФЛ", "Облагается ИНПС", "Облагается ЕСП"):
            box = self.page.locator("main label").filter(has_text=lab).first
            if box.locator("[aria-checked]").first.get_attribute("aria-checked") != "true":
                box.click()
                self.settle(quiet_ms=200)      # CODE-043: 0,6 s o'rniga
        rates = self.page.locator("main smt-control").filter(has=self.page.locator("label", has_text="Ставка (%)"))
        expect(rates).to_have_count(3, timeout=10_000)
        for i, val in enumerate((ndfl, inps, esp)):
            inp = rates.nth(i).locator("input").first
            inp.click()
            inp.fill(str(val))
            inp.press("Tab")
        self.page.locator("main label").filter(has_text="По настройкам должности").first.click()
        self.settle(quiet_ms=200)      # CODE-043: 0,5 s o'rniga
        err = self.submit("Сохранить")
        if err is not None:
            raise RuntimeError(f"Tayyorlash: вид начисления «{name}» saqlanmadi: {err}")
        return self.open_view(name)
