"""
ТМЦ (Товарно-материальные ценности) — a2 forma page object (TC-E2E-01).
Route: /a2/anor/mr/product/inventory_list

Jonli tasdiqlangan struktura (mohir@xan, 2026-10-30):
  Main: Статус (smt-switch), Название* (smt-input), Ед. изм.* (smt-data-select),
    Альтернативное название, Производители (select), Наборы ТМЦ* (multi-select),
    Типы ТМЦ (chip: Товар/Продукция/Сырье/...), Тип кейса 1/2 (select) + Кол-во в кейсе 1/2,
    Штрих-коды, Код, Порядковый номер, IKPU, Артикул код, ТН ВЭД, Вес нетто/брутто, Литр.
  Tablar: ВГХ, Характеристики, Штрих-коды (Добавить+grid), Файлы (Добавить+grid),
    Ед. изм. маркированных товаров, GTIN.
"""
import os

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import expect

from utils.base_page import BasePage, warn

from ..data import ENV
from ._grid import click_row_button

FILES_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "files")


class TmcPage:
    LIST_PATH = "/a2/anor/mr/product/inventory_list"

    def __init__(self, page, base_url: str):
        self.page = page
        self.base_url = base_url
        self.b = BasePage(page)

    # ---- navigatsiya ----------------------------------------------------------------------------
    def open_list(self):
        self.page.goto(self.base_url + self.LIST_PATH, wait_until="commit", timeout=60_000)
        self.b.expect_form_open("ТМЦ")

    def open_create(self):
        # a2 list kontenti async yuklanadi — «Создать» tugmasini kutamiz
        self.page.get_by_role("button", name="Создать", exact=True).first.wait_for(state="visible", timeout=30_000)
        self.b.click_button("Создать", exact=True)
        self.b.expect_form_open("создани")

    # ---- UMUMIY tekshiruvlar --------------------------------------------------------------------
    def check_empty_save_blocked(self):
        """UMUMIY 1: bo'sh forma «Сохранить» → saqlanmaydi (create formada qoladi)."""
        self.b.save()
        self.page.wait_for_timeout(1_000)
        # Saqlanmagan bo'lsa URL hali «add» da yoki title «создание» (ro'yxatga ketmaydi)
        assert "add" in self.page.url or "создани" in self.page.title().lower(), \
            f"Bo'sh forma saqlandi? URL={self.page.url}, title={self.page.title()}"

    def check_case2_disabled_before_case1(self):
        """UMUMIY/3: «Кол-во в кейсе (2 уровень)» 1-daraja tanlanmasdan nofaol (readonly)."""
        self.b.expect_field_locked("Кол-во в кейсе (2 уровень)")

    # ---- to'ldirish -----------------------------------------------------------------------------
    def fill_main(self, d: dict):
        """Asosiy maydonlarni to'ldiradi (majburiy* + ishonchli optional)."""
        self.b.input(label="Название", value=d["name"])          # *
        self.b.select(label="Ед. изм.", option=d["unit"])         # *
        # * CODE-050: nomi bo'yicha (zona to'plami) — birinchi variant boshqa QA to'plami bo'lib qolishi mumkin (COWORK-040)
        self.b.multiselect("Наборы ТМЦ", d.get("tmc_set") or ENV["tmc_set"])
        self.b.input(label="Альтернативное название", value=d["alt_name"])
        self.b.input(label="Штрих-коды", value=d["barcode1"])
        self.b.input(label="Код", value=d["code"])
        self.b.input(label="Порядковый номер", value=d["order_no"])
        self.b.input(label="IKPU", value=d["ikpu"])
        self.b.input(label="Артикул код", value=d["article"])
        self.b.input(label="ТН ВЭД", value=d["tnved"])
        self.b.input(label="Вес нетто (кг)", value=d["weight_net"])
        self.b.input(label="Вес брутто (кг)", value=d["weight_gross"])
        self.b.input(label="Литр/Дециметр куб.", value=d["liter"])
        # dropdownlar — Товар reflow'idan OLDIN
        self.b.select_first("Производители")
        self.b.select_first("Тип кейса (1 уровень)")
        self.b.input(label="Кол-во в кейсе (1 уровень)", value=d["case1_qty"])
        self.b.select_first("Тип кейса (2 уровень)")
        self.b.input(label="Кол-во в кейсе (2 уровень)", value=d["case2_qty"])
        self.b.chip(d["tip"])                                     # Типы ТМЦ → Товар (OXIRGI — reflow qiladi)
        # qolgan: _
        #   Товар tanlangach reflow bo'ladi, dropdown trigger'i o'zgaradi.

    def add_image(self):
        """ТМЦ rasmini yuklaydi: file input → cropper oynasida «Сохранить»."""
        inp = self.page.locator("main input[type=file][accept*=image]").first
        inp.set_input_files(os.path.join(FILES_DIR, "qa.png"))
        self.page.wait_for_timeout(1_500)
        # cropper overlay (ichida «Сменить изображение») → «Сохранить» (faol bo'lsa)
        cropper = self.page.locator(".cdk-overlay-pane").filter(has_text="Сменить изображение")
        save = cropper.get_by_role("button", name="Сохранить").first
        if save.is_enabled():
            save.click()
        else:
            print("  [rasm] cropper «Сохранить» nofaol — «Закрыть» bilan yopiladi")
            cropper.get_by_role("button", name="Закрыть").first.click()
        self.page.wait_for_timeout(1_000)

    def fill_characteristics(self):
        """Tab «Характеристики»: dropdownlarda birinchi qiymatlarni tanlaydi (TC-01: har biridan birinchi qiymat).
        CODE-022 (jonli 15.11.2026, saqlamasdan): Категория/My_Type/PG6–PG13 da variant bor → qat'iy.
        «Торговая марка» ma'lumotnomasi BO'SH («Ничего не найдено») → optional; «Добавить» bilan umumiy
        ma'lumotnomaga yozuv qo'shilmaydi (CLAUDE.md: begona sozlama o'zgartirilmaydi)."""
        self.b.open_tab("Характеристики")
        self.page.wait_for_timeout(1_000)
        for lbl in ["Категория", "My_Type", "PG6", "PG7", "PG8", "PG9", "PG10", "PG11", "PG12", "PG13"]:
            self.b.select_first(lbl, timeout=10_000)
        self.b.optional("[характеристики] «Торговая марка» varianti (ma'lumotnoma bo'sh)",
                        lambda: self.b.select_first("Торговая марка", timeout=4_000),
                        on_skip=self.b._close_overlay)

    # ---- tablar (dialog/upload — jonli aniqlangan) ----------------------------------------------
    def add_second_barcode(self, code: str):
        """Tab «Штрих-коды» → «Добавить» → dialog «Добавление штрих-кода» → kod → «Сохранить и закрыть»."""
        self.b.open_tab("Штрих-коды")
        self.page.wait_for_timeout(500)
        self.page.locator("main").get_by_role("button", name="Добавить").last.click()
        dlg = self.page.locator("[role=dialog][aria-modal]").first
        dlg.locator("input[type=text]").first.fill(code)
        dlg.get_by_role("button", name="Сохранить и закрыть", exact=False).click()
        self._wait_dialog_closed()

    def add_file(self, note: str = "QA fayl"):
        """Tab «Файлы» → «Добавить» → dialog: .pdf yuklab, MAJBURIY «Название *» + «Примечание» → «Сохранить и закрыть».

        Jonli aniqlangan (2026-11-02): dialogda majburiy «Название *» (birinchi text input) bor;
        u bo'sh bo'lsa dialog yopilmaydi — PDF/fayl o'zi muammo emas (208 B qa.pdf 100% yuklanadi).
        Maydonlar: «Название *» (text), «Примечание» (textarea), «Статус» (checkbox, default faol)."""
        self.b.open_tab("Файлы")
        self.page.wait_for_timeout(500)
        self.page.locator("main").get_by_role("button", name="Добавить").last.click()
        dlg = self.page.locator("[role=dialog][aria-modal]").first
        dlg.wait_for(state="visible", timeout=10_000)
        dlg.locator("input[type=file]").first.set_input_files(os.path.join(FILES_DIR, "qa.pdf"))
        self.page.wait_for_timeout(1_500)  # upload 100% bo'lishini kutamiz
        file_title = "QA-E2E fayl"
        dlg.locator("input[type=text]").first.fill(file_title)  # «Название *» (majburiy)
        ta = dlg.locator("textarea")
        if ta.count() > 0:
            ta.first.fill(note)  # «Примечание»
        self.page.wait_for_timeout(300)
        dlg.get_by_role("button", name="Сохранить и закрыть", exact=False).click()
        self._wait_dialog_closed()
        # dialog hali ochiq bo'lsa — majburiy maydon/validatsiya sababli yopilmagan → xatoni ko'rsatib yiqilamiz
        open_dlg = self.page.locator("[role=dialog][aria-modal]")
        if open_dlg.count() > 0 and open_dlg.first.is_visible():
            errs = open_dlg.first.locator("[class*=error],[class*=invalid],.text-red-500").all_inner_texts()
            raise AssertionError(f"Файлы dialogi «Сохранить и закрыть» bilan yopilmadi (errs={errs})")
        # muvaffaqiyat tekshiruvi: Файлы grid'ida qo'shilgan fayl qatori ko'rinadi
        expect(self.page.locator("main").get_by_text(file_title, exact=False).first).to_be_visible(timeout=10_000)

    def _wait_dialog_closed(self, timeout: int = 10_000):
        """Modal dialog yopilishini kutadi (keyingi forma save'i to'silmasligi uchun)."""
        try:
            self.page.locator("[role=dialog][aria-modal]").first.wait_for(state="hidden", timeout=timeout)
        except PlaywrightTimeout:
            warn(f"[тмц] modal dialog {timeout} ms da yopilmadi")
        self.page.wait_for_timeout(500)

    def open_tabs_smoke(self):
        """Har tabni ochib ko'rish (xatosiz ochilishini tekshirish)."""
        for t in ["ВГХ", "Характеристики", "Штрих-коды", "Файлы",
                  "Ед. изм. маркированных товаров", "GTIN"]:
            self.b.open_tab(t)
            self.page.wait_for_timeout(300)

    # ---- saqlash / tekshirish -------------------------------------------------------------------
    def save(self):
        # ochiq modal dialog qolsa yopamiz (forma «Сохранить»ini to'smasligi uchun)
        dlg = self.page.locator("[role=dialog][aria-modal]")
        if dlg.count() > 0 and dlg.first.is_visible():
            try:
                dlg.first.get_by_role("button", name="Закрыть").first.click(timeout=3_000)
            except PlaywrightTimeout:
                warn("[тмц] ochiq dialogda «Закрыть» 3 s da bosilmadi")
            self.page.wait_for_timeout(500)
        # Qat'iy kutish yetmaydi: fayl yuklash + saqlash 3 s dan oshishi mumkin, shu payt qilingan goto
        # ilovaning o'z navigatsiyasi bilan to'qnashib ERR_ABORTED beradi. Javob va ro'yxatni kutamiz.
        with self.page.expect_response(
            lambda r: r.request.method == "POST" and "/product/inventory+" in r.url and "$save" in r.url,
            timeout=60_000,
        ) as save_info:
            self.b.save()
        response = save_info.value
        assert response.ok, f"ТМЦ saqlanmadi: HTTP {response.status} ({response.url})"
        self.page.get_by_role("button", name="Создать", exact=True).first.wait_for(state="visible", timeout=30_000)

    def find_in_list(self, name: str):
        self.open_list()
        # grid toolbar yuklanishini kutamiz (async)
        self.page.get_by_role("button", name="Создать", exact=True).first.wait_for(state="visible", timeout=30_000)
        # CODE-024: javobga bog'langan (≤ 30 s, reload + 1 qayta qidiruv). Jonli 16.11: yangi ТМЦ qidiruvda (esearch)
        # yaratilgandan keyin kechikib chiqadi — 2 run'da 7/9-qadam 5 s da yiqildi, bir necha daqiqadan so'ng 1,2 s da topildi.
        self.b.search_list_row(name)

    def open_view(self, name: str):
        """Ro'yxatda qatorni ochib «Просмотр» ga o'tadi."""
        self.find_in_list(name)
        # CODE-037: qator tanlanishi va «Просмотр» tugmasi kutiladi (≤ 15 s, 1 qayta bosish) — 5 s lik expect emas
        click_row_button(self.b, name, "Просмотр")
        self.page.wait_for_timeout(2_000)
        # Просмотр ochilganini tekshiramiz: nom ko'rinadi YOKI list'dan ketdik (view URL)
        name_visible = self.page.get_by_text(name, exact=False).first.is_visible()
        assert name_visible or "inventory_list" not in self.page.url, \
            f"Просмотр ochilmadi (nom ko'rinmadi, URL={self.page.url})"

    def _confirm_yes(self):
        """«Подтверждение — Изменить статус … Да/Нет» dialogida «Да» bosadi.
        Status o'zgartirish har doim shu tasdiq oynasini chiqaradi (jonli, 2026-11-02)."""
        self.b.confirm_yes_if_any(timeout=8_000)   # chiqmasa — warn (CODE-015)

    def _show_all_in_list(self):
        """Ro'yxat filtri: «Показать все» → nofaol yozuvlar ham ko'rinadi.
        Jonli (2026-11-02): smt-data-table-filter funnel → panelda «Показать все» BITTA bosish bilan
        qo'llanadi («Применить» shart emas).

        CODE-108: «Создать» grid yuklanishidan OLDIN chiqadi — filtr grid skeleton paytida bosilsa, jadval keyin
        default `state = A` bilan qayta yuklanib filtrni bekor qiladi (S0 11.12 11:09 trace: «Показать все» bosildi,
        lekin `:table` so'rovi `state=A` bilan ketdi → nofaol ТМЦ topilmadi). Shuning uchun: (1) grid qatorlari
        yuklanishini kutamiz; (2) bosgach `state=A`SIZ `:table` javobi kelganini tekshiramiz; kelmasa — 1 marta takror."""
        self.page.locator("smt-data-table").get_by_text("Активный", exact=True).first.wait_for(state="visible", timeout=30_000)

        def _without_state_filter(r) -> bool:
            body = r.request.post_data or ""
            return "inventory_list:table" in r.url and '"state","=","A"' not in body

        for attempt in (1, 2):
            try:
                with self.page.expect_response(_without_state_filter, timeout=10_000):
                    self.page.locator("smt-data-table-filter button").first.click()
                    self.page.wait_for_timeout(1_000)
                    self.page.get_by_role("button", name="Показать все", exact=False).first.click()
                self.page.wait_for_timeout(1_500)
                return
            except PlaywrightTimeout:
                if attempt == 2:
                    raise AssertionError("«Показать все» filtri qo'llanmadi: `state=A` siz ТМЦ ro'yxat so'rovi 2 urinishda ham kelmadi")
                warn("«Показать все» qo'llanmadi (state=A siz so'rov kelmadi) — filtr paneli yopilib, 1 marta qayta bosiladi")
                self.page.keyboard.press("Escape")
                self.page.wait_for_timeout(1_000)

    def _change_state(self, name: str, button: str):
        """Qator tugmasi («Активный»/«Неактивный») + «Да» → `inventory_list$change_state` JAVOBINI kutadi (CODE-137).
        Run #18 (CI): status o'zgartirish jim bajarilmadi — ТМЦ «Неактивный» qoldi, oxirgi find_in_list «Нет результатов».
        Javobsiz keyingi goto (open_list) so'rovni bekor qilishi yoki bosish yutilishi mumkin edi; endi aniq xato."""
        try:
            with self.page.expect_response(lambda r: "$change_state" in r.url, timeout=20_000) as info:
                click_row_button(self.b, name, button)      # CODE-043: qator tanlanishi + tugma (≤ 15 s)
                self._confirm_yes()
        except PlaywrightTimeout as e:
            raise AssertionError(f"«{name}» → «{button}»: 20 s ichida `$change_state` so'rovi/javobi kelmadi "
                                 f"(«Да» bosilmadi yoki so'rov bekor bo'ldi), url={self.page.url}") from e
        assert info.value.ok, f"«{name}» → «{button}»: `$change_state` HTTP {info.value.status}"
        self.page.wait_for_timeout(1_000)   # ro'yxat o'z `:table` yangilanishini boshlashi uchun

    def toggle_status_in_list(self, name: str):
        """Ro'yxatda: «Неактивный» → («Показать все» filtri) → «Активный». Oxiri Активный — zanjir uchun SHART.

        Jonli aniqlangan oqim (2026-11-02):
          - qator tanlangach amal tugmalari: «Неактивный»/«Активный» (bevosita tugma);
          - har o'zgartirish «Подтверждение … Да/Нет» tasdiq oynasini chiqaradi → «Да»;
          - «Неактивный» qilingach qator faol (default) ro'yxatdan DARHOL filtrlanadi → qayta aktivlash
            uchun «Показать все» filtri yoqilib, qidirib topiladi."""
        # --- Неактивный (qator hozircha faol, default ro'yxatda) ---
        self.find_in_list(name)
        self._change_state(name, "Неактивный")
        # --- qayta Активный: «Показать все» bilan nofaolni topib ---
        self.open_list()
        self.page.get_by_role("button", name="Создать", exact=True).first.wait_for(state="visible", timeout=30_000)
        self._show_all_in_list()
        self.b.search_list(name)
        self.page.wait_for_timeout(1_500)
        self._change_state(name, "Активный")
        # tasdiq: endi aktiv → DEFAULT (faol) ro'yxatda qayta ko'rinadi (zanjir uchun SHART)
        self.find_in_list(name)

    def edit_order_no(self, name: str, new_value: str):
        """«Изменить» → Порядковый номер o'zgartirib saqlaydi."""
        self.find_in_list(name)
        click_row_button(self.b, name, "Изменить")      # CODE-043: qator tanlanishi + tugma (≤ 15 s)
        self.b.expect_form_open()
        self.b.input(label="Порядковый номер", value=new_value)
        self.save()
