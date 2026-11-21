"""
Smartup YANGI /a2 UI uchun forma helperlari (jonli xtrade'da o'rganib yozilgan, 2026-10-30).

a2 forma strukturasi:
    <smt-control>
        <label>Фамилия</label>
        <smt-input><input></smt-input>   # yoki smt-data-select / smt-date-picker / smt-switch / smt-tree-select
    </smt-control>

Ishlatish:
    from utils.base_page import BasePage
    base = BasePage(page)
    base.input(label="Код", value="A123")
    base.select(label="Юридическое лицо", option="NovaTrade")
    base.save()

Komponentlar: smt-input (text), smt-data-select (dropdown), smt-date-picker (sana),
smt-switch (toggle), smt-tree-select (daraxt), smt-data-table (grid), smt-tab-button (tab).
Sahifa ochilgani signali: document.title "Smartup Online" (shell) dan forma nomiga aylanadi.

Eslatma: murakkab holatlar (tree-select, switch holati, confirm dialog) test yozishda
jonli tasdiqlanadi — pastdagi izohlarга qarang.
"""
import json
import re
import time

import allure
from playwright.sync_api import Locator, Page, expect
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import Error as PlaywrightError

# Playwright expect() xatosi (element yo'q/ko'rinmadi) — AssertionError matni shu bilan boshlanadi.
_PW_EXPECT = ("Locator expected", "Page expected")


def warn(msg: str) -> None:
    """Ixtiyoriy qadam o'tkazib yuborilganini konsol + Allure'ga yozadi (jim o'tmasligi uchun, CLAUDE.md 4)."""
    print(f"  [ogohlantirish] {msg}")
    allure.attach(msg, name="ogohlantirish", attachment_type=allure.attachment_type.TEXT)


def is_ui_absent(e: BaseException) -> bool:
    """Element/variant yo'qligi: Playwright timeout yoki expect() xatosi. Boshqa xatolar — haqiqiy xato."""
    if isinstance(e, PlaywrightTimeout):
        return True
    return isinstance(e, AssertionError) and str(e).startswith(_PW_EXPECT)


class BasePage:
    # ==================================================================================================================
    # Ixtiyoriy qadam / tasdiq oynasi (CODE-015: jim `except Exception: pass` o'rniga)
    # ==================================================================================================================
    def optional(self, what: str, fn, *, on_skip=None) -> bool:
        """Ixtiyoriy UI qadami (variant yo'q bo'lishi mumkin bo'lgan select, readonly maydon va h.k.).
        Faqat «element/variant yo'q» (Playwright timeout yoki expect xatosi) ushlanadi → warn + on_skip, False.
        Boshqa har qanday xato yuqoriga ko'tariladi."""
        try:
            fn()
            return True
        except (PlaywrightTimeout, AssertionError) as e:
            if not is_ui_absent(e):
                raise
            warn(f"{what} — o'tkazildi ({type(e).__name__}: {str(e).splitlines()[0][:160]})")
        if on_skip is not None:
            on_skip()
        return False

    def confirm_yes_if_any(self, timeout: int = 0) -> bool:
        """Oxirgi dialogda «Да» bo'lsa bosadi. timeout>0 — shuncha kutadi; chiqmasa warn, False.
        Bosishdagi xato (PlaywrightError) yutilmaydi."""
        dlg = self.page.locator("[role=dialog], .cdk-dialog-container").last
        btn = dlg.get_by_role("button", name="Да", exact=False).first
        if timeout:
            try:
                btn.wait_for(state="visible", timeout=timeout)
            except PlaywrightTimeout:
                warn(f"«Да» tasdiq oynasi {timeout} ms ichida chiqmadi")
                return False
        elif not (btn.count() > 0 and btn.is_visible()):
            return False
        btn.click()
        self.page.wait_for_timeout(600)
        return True

    def __init__(self, page: Page):
        self.page = page

    # ==================================================================================================================
    # Navigatsiya / sahifa holati
    # ==================================================================================================================
    def open_form(self, url: str) -> None:
        """a2 formani to'liq URL bilan ochadi va yuklanishini kutadi."""
        self.page.goto(url, wait_until="commit", timeout=60_000)
        self.expect_form_open()

    def expect_form_open(self, title: str | None = None, timeout: int = 60_000) -> None:
        """Forma ochilganini tekshiradi — title 'Smartup Online' (shell) dan forma nomiga aylanadi."""
        expect(self.page).not_to_have_title("Smartup Online", timeout=timeout)
        if title:
            expect(self.page).to_have_title(re.compile(re.escape(title)), timeout=timeout)

    # ==================================================================================================================
    # Maydonni label orqali topish
    # ==================================================================================================================
    def _label_re(self, label: str):
        # " Фамилия ", "Имя *", "Код" — oldi/keyin probel va majburiy '*' hisobga olinadi
        return re.compile(rf"^\s*{re.escape(label)}\s*\*?\s*$", re.IGNORECASE)

    def control(self, label: str) -> Locator:
        """Label matni bo'yicha smt-control konteynerini qaytaradi (ichida input/select/...)."""
        lab = self.page.locator("smt-control label").filter(has_text=self._label_re(label))
        return lab.locator("xpath=ancestor::smt-control[1]").first

    # ==================================================================================================================
    # Text input (smt-input)
    # ==================================================================================================================
    def input(
        self,
        value=None,
        *,
        label: str | None = None,
        placeholder: str | None = None,
        locator=None,
        expect_value=None,
        return_value: bool = False,
        clear: bool = True,
        press_tab: bool = False,
        index: int = 0,
    ):
        """Text input bilan ishlash. Topish (bittasini bering): label / placeholder / locator."""
        if label is not None:
            el = self.control(label).locator("input, textarea").first
        elif placeholder is not None:
            el = self.page.get_by_placeholder(placeholder).nth(index)
        elif locator is not None:
            el = self.page.locator(locator).nth(index) if isinstance(locator, str) else locator
        else:
            raise ValueError("input(): label, placeholder yoki locator dan bittasini bering")

        expect(el).to_be_visible()
        if value is not None:
            el.click()
            if clear:
                el.press("ControlOrMeta+A")
                el.press("Backspace")
            el.fill(str(value))
            if press_tab:
                el.press("Tab")
        if expect_value is not None:
            expect(el).to_have_value(str(expect_value))
        if return_value:
            return el.input_value()
        return el

    # ==================================================================================================================
    # Dropdown (smt-data-select)
    # ==================================================================================================================
    def _close_overlay(self):
        """Ochiq cdk dropdown overlay'ni yopadi. a2 multi-select Escape bilan yopilmaydi —
        neytral joyga (forma sarlavha qatori) bosish ishonchli yopadi."""
        pane = self.page.locator(".cdk-overlay-pane")
        if pane.count() == 0:
            return
        # Escape + Tab (xavfsiz: navigatsiya yo'q). a2 multi-select ba'zan faqat Tab bilan yopiladi.
        self.page.keyboard.press("Escape")
        self.page.wait_for_timeout(150)
        for _ in range(3):
            if not pane.first.is_visible():
                break
            self.page.keyboard.press("Tab")
            self.page.wait_for_timeout(200)

    # a2 smt-data-select variantlari <ul><li data-option-index> ichida; ustun sarlavhalari
    # («Название»/«Код») alohida <div>/<span> — shuning uchun generic `span` KIRMAYDI, aks holda
    # `.first` sarlavhani bosib qoladi (grid-dropdown: qa xyu/Банк/Группа va h.k.).
    _OPTION = "[role=option], .cdk-overlay-pane li[data-option-index], .cdk-overlay-pane ul li, .cdk-overlay-pane li"

    def _open_select(self, label: str):
        """Dropdown trigger'ni ochadi: oldingi overlay'ni tozalab, trigger'ni ko'rinishga keltirib bosadi."""
        self._close_overlay()
        trigger = self.control(label).locator("smt-select-trigger, smt-data-select, input").first
        trigger.scroll_into_view_if_needed()
        trigger.click()

    def filter_dropdown(self, field: Locator, text: str, wait_ms: int = 1_300):
        """Ochiq dropdown ro'yxatini qidiruv bilan toraytiradi.
        a2'da qidiruv input'i overlay'da emas, maydonning o'zida; faqat overlay'ni tekshirsak
        qidiruv jim o'tib ketadi va variant to'la ro'yxatdan (10 tadan sahifalangan) izlanadi."""
        box = field.locator("input").first
        if box.count() == 0:
            box = self.page.locator(".cdk-overlay-pane").last.locator("input").first
        if box.count() > 0 and box.is_editable():
            box.fill(text)
            self.page.wait_for_timeout(wait_ms)

    def _settle_options(self, timeout_ms: int = 5_000):
        """Ochiq ro'yxat o'zgarishdan to'xtaguncha kutadi: keyingi sahifa kelib qator qayta chizilayotgan
        paytdagi bosish xatosiz o'tadi-yu, tanlovni yozmaydi."""
        items = self.page.locator(".cdk-overlay-pane li")
        last, stable = None, 0
        deadline = time.monotonic() + timeout_ms / 1000
        while stable < 3 and time.monotonic() < deadline:
            cur = items.evaluate_all("els => els.map(e => e.textContent).join('|')")
            stable = stable + 1 if cur == last else 0
            last = cur
            self.page.wait_for_timeout(150)

    def click_option(self, option: Locator):
        """Dropdown variantini xavfsiz bosadi: ro'yxat tingach aylantiradi, yana tingach bosadi."""
        self._settle_options()
        option.scroll_into_view_if_needed()
        self._settle_options()
        option.click()

    def expect_selected(self, field: Locator, text: str | None = None, timeout: int = 10_000):
        """Tanlov formaga haqiqatan yozilganini tasdiqlaydi. Input qiymati yetarli emas: tanlanmagan
        qidiruv matni ham unda qoladi. Multi-select'da smt-tag, oddiy select'da tozalash («x») ikonkasi chiqadi."""
        if field.locator("smt-multi-data-select").count() > 0:
            tag = field.locator("smt-tag")
            expect((tag.filter(has_text=text) if text else tag).first).to_be_visible(timeout=timeout)
            return
        expect(field.locator('svg-icon[aria-label="x-01-icon"], svg-icon[class*="x-01"]').first
               ).to_be_visible(timeout=timeout)
        if text:
            # Tanlangan matn ba'zi maydonda input'da, ba'zisida (masalan «Статус») alohida elementda turadi.
            wanted = text.casefold()
            shown = ""
            inputs = field.locator("input")
            deadline = time.monotonic() + timeout / 1000
            while time.monotonic() < deadline:
                value = inputs.first.input_value() if inputs.count() > 0 else ""
                shown = f"{value} {field.inner_text()}"
                if wanted in shown.casefold():
                    return
                self.page.wait_for_timeout(200)
            raise AssertionError(f"Tanlovda «{text}» ko'rinmadi, maydonda: {shown!r}")

    def select(self, label: str, option: str, *, search: str | None = None, exact: bool = True, timeout: int = 30_000):
        """smt-data-select dropdown'dan variant tanlaydi (trigger → qidiruv → variant → tekshiruv).
        Qidiruv doim ishlaydi: yangi yozuv to'la ro'yxatda pastda yoki keyingi sahifada bo'lishi mumkin."""
        self._open_select(label)
        self._select_in(self.control(label), option, search=search, exact=exact, timeout=timeout)

    def select_named(self, label: str, option: str, *, exact: bool = True, timeout: int = 30_000):
        """`select` — «birinchi variant» o'rniga (CODE-057): muhit ma'lumoti nomi bilan tanlanadi. Variant ro'yxatda
        chiqmasa — RuntimeError (muhitda ma'lumot yo'q, test assert'i emas); tanlov yozilgani `expect_selected` bilan."""
        field = self.control(label)
        self._open_select(label)
        self.filter_dropdown(field, option)
        pane = self.page.locator(".cdk-overlay-pane")
        option_el = pane.get_by_text(option, exact=exact).first
        try:
            option_el.wait_for(state="visible", timeout=timeout)
        except PlaywrightTimeout as e:
            shown = [t.strip().replace("\n", " ") for t in pane.locator("li").all_inner_texts()][:10]
            self._close_overlay()
            raise RuntimeError(f"«{label}»: «{option}» varianti {timeout // 1000} s da chiqmadi — muhitda ma'lumot "
                               f"yo'q; ro'yxatda: {shown}") from e
        self.click_option(option_el)
        self.expect_selected(field, option)
        self._close_overlay()

    def select_field(self, field: Locator, option: str, *, search: str | None = None, exact: bool = True,
                     timeout: int = 30_000):
        """`select` — label o'rniga tayyor smt-control locator'i bilan (CODE-061: label'siz maydon, masalan
        Закупка «Основание · Заказ на закупку» menyu tugmasi yonidagi select)."""
        self._close_overlay()
        trigger = field.locator("smt-select-trigger, smt-data-select, input").first
        trigger.scroll_into_view_if_needed()
        trigger.click()
        self._select_in(field, option, search=search, exact=exact, timeout=timeout)

    def _select_in(self, field: Locator, option: str, *, search: str | None, exact: bool, timeout: int):
        self.filter_dropdown(field, search or option)
        # variant FAQAT ko'rinadigan dropdown'dan (.cdk-overlay-pane) — container'da trigger qiymati
        # yoki boshqa pane'lar ham bo'lishi mumkin, .first ko'rinmas elementga tushib qoladi.
        option_el = self.page.locator(".cdk-overlay-pane").get_by_text(option, exact=exact).first
        expect(option_el).to_be_visible(timeout=timeout)
        self.click_option(option_el)
        self.expect_selected(field, option)
        self._close_overlay()

    def pick_select(self, label: str, option: str, *, timeout: int = 10_000):
        """smt-select (qidiruvsiz, input YO'Q — masalan wizard «Статус»): trigger → ENG YANGI pane'dan aniq variant →
        trigger matni = variant (qat'iy, CODE-017). Jonli (14.11.2026): qiymat smt-select-trigger ichidagi span'da."""
        self._close_overlay()
        trigger = self.control(label).locator("smt-select-trigger").first
        expect(trigger).to_be_visible(timeout=timeout)
        trigger.scroll_into_view_if_needed()
        trigger.click()
        option_el = self.page.locator(".cdk-overlay-pane").last.get_by_text(option, exact=True).first
        expect(option_el).to_be_visible(timeout=timeout)
        option_el.click()
        expect(trigger).to_have_text(re.compile(rf"^\s*{re.escape(option)}\s*$"), timeout=timeout)
        self._close_overlay()

    def select_value(self, label: str) -> str:
        """smt-select trigger'dagi joriy qiymat matni."""
        return self.control(label).locator("smt-select-trigger").first.inner_text().strip()

    def expect_row_status(self, row_text: str, status: str, *, timeout: int = 10_000):
        """Ro'yxatda `row_text` li qatorning o'z katagida aynan `status` turadi (boshqa qator emas)."""
        row = self.page.locator("smt-data-table .smt-data-row").filter(has_text=row_text)
        expect(row.first).to_be_visible(timeout=timeout)
        cell = row.first.locator("div.smt-cell").filter(has_text=re.compile(rf"^\s*{re.escape(status)}\s*$"))
        try:
            expect(cell.first).to_be_visible(timeout=timeout)
        except AssertionError as e:
            cells = [c.strip() for c in row.first.locator("div.smt-cell").all_inner_texts()]
            raise AssertionError(f"«{row_text}» qatorida Статус «{status}» yo'q; qator: {cells}") from e

    def select_change(self, label: str, option: str, *, search: str | None = None,
                      exact: bool = True, timeout: int = 30_000):
        """To'la smt-data-select'ni (default qiymatli) o'zgartiradi: avval «×» bilan tozalab, keyin tanlaydi.
        To'la select trigger'i oddiy klik bilan OCHILMAYDI — avval tozalash kerak. «×» ba'zan dropdown'ni
        o'zi ochadi, shuning uchun ochilishini inline boshqaramiz."""
        ctrl = self.control(label)
        if (ctrl.locator("input").first.input_value() or "").strip():
            clr = ctrl.locator("svg-icon[class*=x], [aria-label*=clear], [aria-label*=close]")
            try:
                clr.last.click(timeout=3_000)
                self.page.wait_for_timeout(500)
            except PlaywrightTimeout:
                warn(f"«{label}»: tozalash «×» 3 s da bosilmadi — trigger bilan davom etiladi")
        if self.page.locator(".cdk-overlay-pane").count() == 0:
            ctrl.locator("smt-data-select, input").first.click()
            self.page.wait_for_timeout(600)
        overlay = self.page.locator(".cdk-overlay-container")
        self.filter_dropdown(ctrl, search or option)
        opt = overlay.get_by_text(option, exact=exact).first
        expect(opt).to_be_visible(timeout=timeout)
        self.click_option(opt)
        self.expect_selected(ctrl, option)
        self._close_overlay()

    def multiselect(self, label: str, *options: str, exact: bool = True, timeout: int = 30_000):
        """smt-multi-data-select: bir yoki bir nechta variant tanlaydi, oxirida yopadi.
        CODE-061: forma yagona variantni O'ZI tanlab qo'yadi (S2 «Наборы ТМЦ» — bitta to'plam), keyin qidiruv tanlanganni
        chiqarib tashlaydi (`<> id`) → dropdown bo'sh. Variant allaqachon smt-tag bo'lib tanlangan bo'lsa — qayta tanlanmaydi."""
        field = self.control(label)
        tags = field.locator("smt-tag")
        options = tuple(o for o in options if tags.get_by_text(o, exact=exact).count() == 0)
        if not options:
            return
        self._open_select(label)
        pane = self.page.locator(".cdk-overlay-pane")   # faqat ko'rinadigan dropdown
        for opt in options:
            self.filter_dropdown(field, opt)
            el = pane.get_by_text(opt, exact=exact).first
            expect(el).to_be_visible(timeout=timeout)
            self.click_option(el)
            self.expect_selected(field, opt)
        self._close_overlay()

    def multiselect_first(self, label: str, *, timeout: int = 30_000):
        """smt-multi-data-select: BIRINCHI variantni tanlaydi (matn noma'lum)."""
        self._open_select(label)
        opt = self.page.locator(".cdk-overlay-container").locator(self._OPTION).first
        expect(opt).to_be_visible(timeout=timeout)
        self.click_option(opt)
        self.expect_selected(self.control(label))
        self._close_overlay()

    def chip(self, text: str, *, exact: bool = True):
        """Belgilanadigan chip/checkbox'ni matn bo'yicha bosadi (masalan «Типы ТМЦ» → «Товар»).
        Clickable element — matnli span'ning `cursor-pointer` o'rovchi div'i."""
        self._close_overlay()
        span = self.page.locator("main").get_by_text(text, exact=exact).first
        wrapper = span.locator("xpath=ancestor::div[contains(@class,'cursor-pointer')][1]")
        (wrapper.first if wrapper.count() > 0 else span).click()

    def expect_field_locked(self, label: str):
        """Label'li maydon nofaol ekanini tekshiradi (a2'da ko'pincha readonly, ba'zan disabled)."""
        expect(self.control(label).locator("input").first).not_to_be_editable()

    def select_first(self, label: str, *, timeout: int = 30_000):
        """smt-data-select dropdown'dan BIRINCHI variantni tanlaydi (matn noma'lum bo'lganda)."""
        self._open_select(label)
        opt = self.page.locator(".cdk-overlay-container").locator(self._OPTION).first
        expect(opt).to_be_visible(timeout=timeout)
        self.click_option(opt)
        self.expect_selected(self.control(label))
        self._close_overlay()

    def tree_select(self, label: str, option: str, *, exact: bool = True, timeout: int = 30_000):
        """smt-tree-select (masalan «Регион»): trigger'ni ochib overlay'dan variantni tanlaydi.
        DIQQAT: variant matni tizimdagi yozuvga mos bo'lsin (masalan «Toshkent» LOTIN, «Тошкент» EMAS)."""
        self._close_overlay()
        self.control(label).locator("smt-tree-select").first.click()
        opt = self.page.locator(".cdk-overlay-pane").get_by_text(option, exact=exact).first
        expect(opt).to_be_visible(timeout=timeout)
        self.click_option(opt)
        self.page.wait_for_timeout(300)
        self._close_overlay()

    def checkbox(self, text: str, checked: bool = True, *, exact: bool = True):
        """a2 smt-checkbox (`<label smt-checkbox>` + yashirin input + `span[aria-checked]`) ni
        istalgan holatga keltiradi. Clickable = yonidagi matn (`<p>`); holat `aria-labelledby`
        orqali bog'langan span'dan o'qiladi. Allaqachon kerakli holatda bo'lsa — bosmaydi."""
        txt = self.page.get_by_text(text, exact=exact).first
        txt.wait_for(state="visible", timeout=10_000)
        state = self.page.evaluate(
            """(t) => {
                const lab=[...document.querySelectorAll('p,span,label')].find(
                    e => e.children.length===0 && (e.innerText||'').trim()===t);
                if(!lab) return null;
                let box = lab.id ? document.querySelector(`[aria-labelledby="${lab.id}"]`) : null;
                if(!box){ const r=lab.closest('div'); box = r ? r.parentElement.querySelector('[aria-checked]') : null; }
                return box ? box.getAttribute('aria-checked') : null;
            }""", text)
        if (state == "true") != checked:
            txt.click()
            self.page.wait_for_timeout(300)

    # ==================================================================================================================
    # Sana (smt-date-picker)
    # ==================================================================================================================
    def date(self, label: str, value: str):
        """smt-date-picker ichidagi inputga sana (DD.MM.YYYY) yozadi."""
        el = self.control(label).locator("input").first
        expect(el).to_be_visible()
        el.click()
        el.press("ControlOrMeta+A")
        el.press("Backspace")
        el.fill(value)
        el.press("Escape")

    # ==================================================================================================================
    # Switch (smt-switch) — IZOH: holatni o'qish aniq emas, hozircha bosadi (test yozishda tasdiqlang)
    # ==================================================================================================================
    def switch(self, label: str):
        """smt-switch toggle'ini bosadi (holatni o'zgartiradi)."""
        self.control(label).locator("smt-switch").first.click()

    def switch_state(self, label: str) -> bool:
        """smt-switch holati (True=yoqilgan). `<div role=switch aria-checked>` dan o'qiladi."""
        return self.control(label).locator("[role=switch]").first.get_attribute("aria-checked") == "true"

    def switch_set(self, label: str, on: bool = True):
        """smt-switch'ni istalgan holatga keltiradi (allaqachon shunday bo'lsa bosmaydi)."""
        if self.switch_state(label) != on:
            self.control(label).locator("smt-switch").first.click()
            self.page.wait_for_timeout(300)

    # ==================================================================================================================
    # Tugmalar / saqlash
    # ==================================================================================================================
    def click_button(self, name: str, *, exact: bool = True):
        btn = self.page.get_by_role("button", name=name, exact=exact).first
        expect(btn).to_be_visible()
        btn.click()

    def save(self):
        """"Сохранить" (ba'zan ikonка bilan, shuning uchun exact=False)."""
        self.click_button("Сохранить", exact=False)

    def close(self):
        self.click_button("Закрыть", exact=False)

    # ==================================================================================================================
    # Tab (smt-tab-button) — forma ichidagi bo'limlar
    # ==================================================================================================================
    def open_tab(self, name: str):
        self.page.locator("smt-tab-button, smt-tab-bar button").filter(has_text=name).first.click()

    # ==================================================================================================================
    # List / grid (smt-data-table)
    # ==================================================================================================================
    def search_list(self, text: str):
        """List tepasidagi "Поиск..." maydoniga yozib Enter bosadi."""
        box = self.page.get_by_placeholder("Поиск...").first
        expect(box).to_be_visible()
        box.fill(text)
        box.press("Enter")
        self.page.wait_for_timeout(1_500)

    def goto_retry(self, url: str, *, timeout: int = 60_000) -> None:
        """page.goto (wait_until=commit); faqat «net::ERR_ABORTED» (oldingi forma yopilib, navigatsiya ustma-ust tushganda —
        CODE-022 1-run, TC-03) bo'lsa ogohlantirish bilan 1 marta qayta ochadi. Boshqa xatolar yuqoriga ko'tariladi."""
        try:
            self.page.goto(url, wait_until="commit", timeout=timeout)
        except PlaywrightError as e:
            if "ERR_ABORTED" not in str(e):
                raise
            warn(f"goto {url.split('/xtrade')[-1]}: net::ERR_ABORTED — 1 marta qayta ochiladi")
            self.page.wait_for_timeout(2_000)
            self.page.goto(url, wait_until="commit", timeout=timeout)

    SEARCH_TIMEOUT_S = 30

    def open_list_page(self, url: str, button: str = "Создать", *, exact: bool = True,
                       ready_timeout_ms: int = 30_000, attempts: int = 2) -> None:
        """Ro'yxat sahifasini ochadi va toolbar tugmasi `button` chiqishini kutadi (CODE-050; Кадры `KzListPage.goto`
        dagidek). Jonli (17.11.2026, xs TC-11): sahifa ba'zan oq qoladi — «Создать» 30 s da chiqmaydi. Shunda sahifa
        `attempts` marta qayta ochiladi (faqat navigatsiya, yozuv yaratmaydi); baribir yo'q — RuntimeError (muhit)."""
        btn = self.page.get_by_role("button", name=button, exact=exact).first
        for attempt in range(1, attempts + 1):
            self.goto_retry(url)
            try:
                btn.wait_for(state="visible", timeout=ready_timeout_ms)
                return
            except PlaywrightTimeout:
                if attempt == attempts:
                    raise RuntimeError(f"Muhit xatosi: {url.split('/xtrade')[-1]} — «{button}» {ready_timeout_ms // 1000} s da "
                                       f"chiqmadi ({attempts} ochish, sahifa yuklanmadi)") from None
                warn(f"{url.split('/xtrade')[-1]}: «{button}» {ready_timeout_ms // 1000} s da chiqmadi — sahifa qayta ochiladi")
    SEARCH_RENDER_MS = 10_000

    def search_list_row(self, text: str, *, timeout_s: int = SEARCH_TIMEOUT_S) -> Locator:
        """Qidiruv JAVOBGA bog'langan (CODE-024): «Поиск...» → Enter → `POST …<ro'yxat>:table` (so'rov tanasida `text`)
        javobini kutadi, so'ng grid'da `text` qatori chizilishini. Jonli (16.11.2026): javob ~0,3 s, qator ~0,5 s.
          - javob kelmadi / 200 emas            → RuntimeError (muhit);
          - qator chiqib yana yo'qoldi (kechikkan filtrsiz javob natijani bosdi — `_row_stays`, CODE-043)
                                                → xuddi «qator chiqmadi» kabi: reload + 1 qayta qidiruv;
          - javob keldi, qator chiqmadi         → sahifa yangilanib (reload) qidiruv 1 marta qayta yuboriladi
                                                  (ogohlantirish bilan; jonli: bir xil matn bilan Enter qayta so'rov
                                                  yubormaydi);
          - qayta qidiruvda ham yo'q            → AssertionError (yozuv ro'yxatda yo'q).
        Umumiy vaqt ≤ timeout_s. Global rerun emas. Qaytaradi: topilgan qator (Locator)."""
        needle = json.dumps(text)[1:-1]   # so'rov tanasida JSON-escape ko'rinishi

        def is_search(resp) -> bool:
            req = resp.request
            body = req.post_data or ""
            return req.method == "POST" and resp.url.split("?")[0].endswith(":table") and (text in body or needle in body)

        deadline = time.monotonic() + timeout_s
        box = self.page.get_by_placeholder("Поиск...").first
        row = self.page.locator("smt-data-table").get_by_text(text, exact=False).first
        for attempt in (1, 2):
            left_ms = max(int((deadline - time.monotonic()) * 1000), 1_000)
            expect(box).to_be_visible(timeout=left_ms)
            self.page.wait_for_timeout(500)   # ro'yxatning boshlang'ich yuklanishi qidiruv javobini bosib ketmasin
            left_ms = max(int((deadline - time.monotonic()) * 1000), 1_000)
            try:
                with self.page.expect_response(is_search, timeout=left_ms) as info:
                    box.fill(text)
                    box.press("Enter")
            except PlaywrightTimeout as e:
                raise RuntimeError(f"Ro'yxat qidiruvi «{text}»: {left_ms // 1000} s ichida «:table» javobi kelmadi "
                                   f"({attempt}-urinish, url={self.page.url})") from e
            resp = info.value
            if resp.status != 200:
                raise RuntimeError(f"Ro'yxat qidiruvi «{text}»: {resp.url.split('/xtrade')[-1]} → {resp.status}")
            left_ms = max(int((deadline - time.monotonic()) * 1000), 1_000)
            try:
                expect(row).to_be_visible(timeout=min(self.SEARCH_RENDER_MS, left_ms))
                if self._row_stays(row):
                    return row
                why = "qator chiqib, yana yo'qoldi (ro'yxatning kechikkan filtrsiz javobi qidiruv natijasini bosib ketdi)"
            except AssertionError:
                why = "javob 200, lekin qator chiqmadi"
            if attempt == 2:
                break
            warn(f"Ro'yxat qidiruvi «{text}»: {why} — sahifa yangilanib qayta qidiriladi")
            self.page.reload(wait_until="commit", timeout=60_000)
        raise AssertionError(f"«{text}» ro'yxatda yo'q: 2 ta qidiruv javobi (200) keldi, qator chiqmadi (url={self.page.url})")

    SEARCH_STABLE_CHECKS = 3
    SEARCH_STABLE_STEP_MS = 250

    def _row_stays(self, row: Locator) -> bool:
        """Topilgan qator ro'yxatda QOLADIMI (CODE-043). Jonli (17.11.2026, xs TC-01 trace): ro'yxatning boshlang'ich
        (filtrsiz) `:table` so'rovi sekin (933 ms) bo'lib, qidiruv javobidan KEYIN kelgan va natijani bosib ketgan —
        qator ko'rinib, so'ng yo'qolgan; keyingi «qator → tugma» qadami yiqilgan. Shuning uchun qator
        `SEARCH_STABLE_CHECKS` marta ketma-ket (har `SEARCH_STABLE_STEP_MS`) ko'rinib turishi tekshiriladi."""
        for _ in range(self.SEARCH_STABLE_CHECKS):
            self.page.wait_for_timeout(self.SEARCH_STABLE_STEP_MS)     # poll qadami
            if not (row.count() and row.is_visible()):
                return False
        return True

    def grid_row(self, text: str, timeout: int = 15_000) -> Locator:
        """smt-data-table ichida `text` ni o'z ichiga olgan qatorni (cell) qaytaradi.
        CODE-061: 15 s (avval default 5 s) — qidiruvdan keyingi `:table` javobi server sekinlashganda 5 s dan kechikdi
        (20.11 12:44 TC-01 «Показать все» → qidiruv: so'rov javobsiz qoldi). Tekshiruv o'zgarmaydi."""
        row = self.page.locator("smt-data-table").get_by_text(text, exact=False).first
        expect(row).to_be_visible(timeout=timeout)
        return row

    def open_row(self, text: str):
        """`text` bo'yicha qidirib, birinchi qatorni ochadi (double-click — edit/view formasi)."""
        self.search_list(text)
        self.grid_row(text).dblclick()

    # ==================================================================================================================
    # Confirm dialog (cdk) — IZOH: tugma nomi (Да/Сохранить/Удалить) formaga qarab farq qiladi
    # ==================================================================================================================
    def confirm(self, name: str = "Да", *, exact: bool = False):
        """cdk confirm dialog'ida tugmani bosadi. Tugma nomini amal turiga qarab bering."""
        dialog = self.page.locator("[role=dialog], .cdk-dialog-container").last
        btn = dialog.get_by_role("button", name=name, exact=exact).first
        expect(btn).to_be_visible()
        btn.click()
