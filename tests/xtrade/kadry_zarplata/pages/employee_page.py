"""
Сотрудники — a2 (TC-KDR-EMP-*). Ro'yxat: /a2/anor/mhr/employee_list, title «Сотрудники».

Jonli tasdiqlangan (mohir@xan, Toshkent, 10.11.2026):
  Create: «Создать» → /a2/anor/mhr/employee%2Badd, title «Сотрудник (создание)».
    Физическое лицо* — smt-data-select; yangi nom yozilsa overlay'da `Добавить "<nom>"` → shu sahifada
      Физ. лицо inline formasi ochiladi (Имя* nom bilan to'lgan; Группа*, Категория* majburiy;
      ikkinchi «Сохранить» → «Сохранить?» → «Да»). DIQQAT: Escape inline formani yopadi —
      shuning uchun BasePage.select (Escape bosadi) bu yerda ishlatilmaydi.
    Табельный номер (input), Отдел (TREE-select: [role=treeitem]), Должность (data-select qidiruv bilan),
    Статус (switch, default Активный). «Сохранить» → tasdiqsiz saqlanadi, forma yopiladi (dashboard'ga o'tadi).
  Ro'yxat qatori amallari (11.11.2026): Просмотреть / Изменить / Неактивный (faol uchun) / Удалить.
    DIQQAT BUG-199: ro'yxatdagi «Неактивный»/«Активный» Табельный номер ni o'chiradi; «Изменить» formasidagi
    Статус tumbleri (set_active) bilan xato yo'q.
  Ro'yxat ustunlari: Табельный номер, Ф.И.О., …, «ИД сотрудника», …, Статус.
  Edit: /a2/anor/mhr/employee%2Bedit?employee_id=<ИД>.
"""
import re

import allure
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import expect

from .kz_base_page import KzListPage, OWN_PREFIX
from ..data import ENV, SMOKE


class EmployeePage(KzListPage):
    PATH = "/a2/anor/mhr/employee_list"
    TITLE = "Сотрудники"
    COLUMNS = (*SMOKE["emp"]["columns"], "ИД сотрудника")       # CODE-056: list_row_values / employee_id
    ADD_PATH = "/a2/anor/mhr/employee%2Badd"
    EDIT_PATH = "/a2/anor/mhr/employee%2Bedit?employee_id={employee_id}"

    # ---- yordamchi: Escape'siz tanlash ---------------------------------------------------------
    def _pick(self, label: str, text: str | None = None) -> None:
        """smt-data-select: trigger → (qidiruv) → variant. text=None — birinchi variant."""
        ctrl = self.b.control(label)
        ctrl.locator("smt-select-trigger").first.click()
        pane = self.page.locator(".cdk-overlay-pane").last
        expect(pane).to_be_visible(timeout=15_000)      # CODE-038: 0,6 s o'rniga — ro'yxat oynasi ochilishi
        self.settle(quiet_ms=200)
        if text:
            box = ctrl.locator("input")
            if box.count():
                box.first.fill(text)
                self.settle()      # CODE-038: 1,5 s o'rniga — variantlar qidiruvi javobi
            opt = pane.locator("li").filter(has_text=text).first
        else:
            opt = pane.locator("li").first
        expect(opt).to_be_visible(timeout=15_000)
        self.b.click_option(opt)
        self.settle(quiet_ms=200)      # CODE-038: 0,5 s o'rniga

    def _pick_named(self, label: str, text: str) -> None:
        """CODE-057: `_pick` — aynan `text` nomli variant (Escape'siz, inline forma yopilmaydi). Variant chiqmasa
        RuntimeError (muhitda ma'lumot yo'q, test assert'i emas). Tanlov yozilgani `expect_selected` bilan."""
        ctrl = self.b.control(label)
        ctrl.locator("smt-select-trigger").first.click()
        pane = self.page.locator(".cdk-overlay-pane").last
        expect(pane).to_be_visible(timeout=15_000)
        self.settle(quiet_ms=200)
        box = ctrl.locator("input")
        if box.count():
            box.first.fill(text)
            self.settle()
        opt = pane.get_by_text(text, exact=True).first
        try:
            opt.wait_for(state="visible", timeout=15_000)
        except PlaywrightTimeout as e:
            shown = [t.strip().replace("\n", " ") for t in pane.locator("li").all_inner_texts()][:10]
            raise RuntimeError(f"Tayyorlash: Физ. лицо «{label}» — «{text}» varianti 15 s da chiqmadi (muhitda "
                               f"ma'lumot yo'q); ro'yxatda: {shown}") from e
        self.b.click_option(opt)
        self.settle(quiet_ms=200)
        self.b.expect_selected(ctrl, text)

    def _pick_tree(self, label: str, text: str) -> None:
        self.b.control(label).locator("smt-select-trigger, smt-tree-select").first.click()
        item = self.page.get_by_role("treeitem", name=text, exact=True)
        expect(item).to_be_visible(timeout=15_000)
        item.click()
        self.settle(quiet_ms=200)      # CODE-038: 0,5 s o'rniga

    # ---- yaratish ------------------------------------------------------------------------------
    def create(self, name: str, otdel: str, lavozim: str | None, tabel: str | None = None,
               person_exists: bool = False) -> None:
        """Физ. лицо (inline «Добавить») + Сотрудник: Табельный = tabel (default name), Отдел, Должность (None — tanlanmaydi);
        Статус Активный. person_exists=True (CODE-054): Физ. лицо `name` oldindan (API) yaratilgan — inline forma
        ochilmaydi, ro'yxatdan aynan shu nom tanlanadi (topilmasa RuntimeError)."""
        self.goto(self.ADD_PATH, "smt-control label:has-text('Табельный номер')")
        np_input = self.b.control("Физическое лицо").locator("input").first
        if person_exists:
            self._select_person(np_input, name, wait_ms=15_000)
        else:
            self._add_person_inline(np_input, name)

        self.b.input(label="Табельный номер", value=tabel or name)
        self._pick_tree("Отдел", otdel)
        if lavozim is not None:
            self._pick("Должность", lavozim)
        form_url = self.page.url
        self.b.click_button("Сохранить")
        err = self.wait_left_form(form_url)
        if err is not None:
            raise RuntimeError(f"Сотрудник «{name}» saqlanmadi: {err}")
        # CODE-006: bir run'da Должность saqlanmay qoldi → Провести «К сотруднику не привязана ни одна должность».
        # Ro'yxatda tekshiriladi — tayyorlash xatosi bo'lsa RuntimeError (keyingi qadamda chalg'ituvchi xato emas).
        # CODE-011: ro'yxat saqlashdan keyin kech yangilanadi (qator yo'q / ustunlar to'liq emas) — 3 marta o'qiladi.
        for attempt in range(1, 4):
            try:
                row = self.list_row_values(name)
            except (AssertionError, RuntimeError) as e:
                row = {}
                self._log_retry(f"xodim «{name}» ro'yxatda {attempt}-o'qishda topilmadi: {str(e)[:120]}")
            if row.get("Отдел") == otdel and (lavozim is None or row.get("Должность") == lavozim):
                break
            if row:
                self._log_retry(f"xodim «{name}» {attempt}-o'qish: Отдел={row.get('Отдел')!r}, Должность={row.get('Должность')!r}")
            self.page.wait_for_timeout(2_000 * attempt)
        if (lavozim is not None and row.get("Должность") != lavozim) or row.get("Отдел") != otdel:
            raise RuntimeError(f"Tayyorlash: xodim «{name}» Отдел/Должность saqlanmadi: "
                               f"Отдел={row.get('Отдел')!r}, Должность={row.get('Должность')!r}")

    def _add_person_inline(self, np_input, name: str) -> None:
        """Физ. лицо inline «Добавить» → Группа/Категория → «Сохранить» → «Да» → forma yopiladi, input = name.
        CODE-011 (to'liq run'da 2 marta): (a) «Добавить» bosilgach inline forma 20 s da ochilmadi; (b) saqlangach
        inline forma 20 s da yopilmadi. Tiklash:
          (a) hali hech narsa yaratilmagan — «Добавить» 1 marta qayta bosiladi;
          (b) Физ. лицо yaratilgan bo'lishi mumkin — QAYTA YARATILMAYDI: xato oynasi bo'lsa RuntimeError; aks holda
              Escape (inline forma yopiladi) va input qiymati tekshiriladi; bo'sh bo'lsa shu nom qidiruvdan
              tanlanadi (data-select'da mavjud bo'lsa), yo'q bo'lsa RuntimeError. Har tiklash print + Allure."""
        group = self.b.control("Группа")
        skeleton = self.page.locator(".cdk-overlay-container .smt-skeleton")
        for attempt in (1, 2):
            # CODE-011: yuklanayotgan ro'yxat skeleton'i (cdk-overlay) bosishni to'sadi — yo'qolishi kutiladi
            if skeleton.count():
                skeleton.first.wait_for(state="hidden", timeout=30_000)
            np_input.click()
            np_input.fill(name)
            add = self.page.locator(".cdk-overlay-pane").last.get_by_text(f'Добавить "{name}"', exact=True)
            expect(add).to_be_visible(timeout=30_000)
            add.click()
            try:
                group.wait_for(state="visible", timeout=20_000)
                break
            except PlaywrightTimeout:
                self._log_retry(f"Физ. лицо «{name}»: inline forma {attempt}-urinishda ochilmadi")
                if attempt == 2:
                    raise RuntimeError(f"Tayyorlash: Физ. лицо «{name}» inline formasi ochilmadi (2 urinish)")
                self.page.keyboard.press("Escape")
                self.page.wait_for_timeout(2_000)
        self._pick_named("Группа", ENV["np_group"])          # CODE-057: nom bo'yicha (birinchi variant emas)
        self._pick_named("Категория", ENV["np_category"])
        # 1-«Сохранить» — Сотрудник formasi, 2-chisi (oxirgi) — inline Физ. лицо formasi
        self.page.get_by_role("button", name="Сохранить", exact=True).last.click()
        self.confirm("Да")
        try:
            group.wait_for(state="hidden", timeout=30_000)
        except PlaywrightTimeout:
            err = self.error_dialog_text()
            if err:
                raise RuntimeError(f"Tayyorlash: Физ. лицо «{name}» saqlanmadi: {err}")
            self._log_retry(f"Физ. лицо «{name}»: inline forma 30 s da yopilmadi — Escape, qayta yaratilmaydi")
            self.page.keyboard.press("Escape")
            self.page.wait_for_timeout(1_500)
            if group.is_visible():
                raise RuntimeError(f"Tayyorlash: Физ. лицо «{name}» inline formasi Escape'dan keyin ham ochiq")
        try:
            expect(np_input).to_have_value(name, timeout=10_000)
            return
        except AssertionError:
            self._log_retry(f"Физ. лицо «{name}»: input bo'sh — mavjud yozuv qidiruvdan tanlanadi")
        self._select_person(np_input, name)

    def _select_person(self, np_input, name: str, wait_ms: int = 0) -> None:
        """Mavjud Физ. лицо: input'ga nom → overlay'da AYNAN shu nomli bitta variant → tanlash → input = name.
        wait_ms > 0 — variant chiqishi shuncha kutiladi (CODE-054: API yaratgan shaxs); 0 — 1,5 s dan keyin sanaladi
        (inline saqlangandan keyingi tiklash, CODE-011). 1 ta bo'lmasa RuntimeError."""
        np_input.click()
        np_input.fill(name)
        opt = self.page.locator(".cdk-overlay-pane").last.locator("li").filter(
            has_text=re.compile(rf"^\s*{re.escape(name)}\s*$"))
        if wait_ms:
            try:
                opt.first.wait_for(state="visible", timeout=wait_ms)
            except PlaywrightTimeout as e:
                raise RuntimeError(f"Tayyorlash: Физ. лицо «{name}» xodim formasi ro'yxatida {wait_ms // 1000} s da "
                                   f"chiqmadi (API yaratgan shaxs boshqa filialdami?)") from e
            self.settle(quiet_ms=200)
        else:
            self.page.wait_for_timeout(1_500)
        if opt.count() != 1:
            raise RuntimeError(f"Tayyorlash: Физ. лицо «{name}» xodim formasida tanlanmadi (ro'yxatda {opt.count()} ta)")
        self.b.click_option(opt.first)
        expect(np_input).to_have_value(name, timeout=10_000)

    def _log_retry(self, msg: str) -> None:
        print(f"[kz] {msg}")
        allure.attach(msg, name="tayyorlash qayta urinish", attachment_type=allure.attachment_type.TEXT)

    def set_position(self, name: str, lavozim: str) -> None:
        """Ro'yxat → qator → «Изменить» → Должность → «Сохранить» (faqat test o'zi yaratgan xodim)."""
        self.open_edit(name)
        self._pick("Должность", lavozim)
        err = self.submit("Сохранить")
        if err is not None:
            raise AssertionError(f"Сотрудник «{name}» tahriri saqlanmadi: {err}")

    def set_department(self, name: str, otdel: str, lavozim: str | None = None, prefix: str = OWN_PREFIX) -> dict:
        """CODE-023 (QAERR-029): o'z xodimi «Изменить» → Отдел (tree) → (Должность) → «Сохранить».
        Jonli (kashfiyot 13.11/15.11): Отдел o'zgarsa Должность jim tozalanadi (lavozim bo'limga bog'langan) —
        shuning uchun lavozim Отдел'dan KEYIN tanlanadi. Ro'yxatda tekshiriladi. Xato → RuntimeError."""
        if not name.startswith(prefix):
            raise PermissionError(f"«{name}» — o'z xodimi emas, bo'limi o'zgartirilmaydi")
        self.open_edit(name)
        self._pick_tree("Отдел", otdel)
        if lavozim is not None:
            self._pick("Должность", lavozim)
        err = self.submit("Сохранить")
        if err is not None:
            raise RuntimeError(f"Сотрудник «{name}» Отдел «{otdel}» saqlanmadi: {err}")
        row = {}
        for attempt in range(1, 4):
            row = self.list_row_values(name)
            if row.get("Отдел") == otdel and (lavozim is None or row.get("Должность") == lavozim):
                return row
            self._log_retry(f"xodim «{name}» {attempt}-o'qish: Отдел={row.get('Отдел')!r}, Должность={row.get('Должность')!r}")
            self.page.wait_for_timeout(2_000 * attempt)
        raise RuntimeError(f"Сотрудник «{name}»: Отдел/Должность saqlanmadi: {row}")

    def delete(self, name: str) -> str:
        """Ro'yxat → qator → «Удалить» → tasdiq matni → «Да». FAQAT QA- xodim. Qator yo'qolmasa — RuntimeError."""
        if not name.startswith("QA-"):
            raise PermissionError(f"Faqat QA- xodim o'chiriladi: {name!r}")
        self.open()
        self.show_all_statuses()
        self.select_list_row(name)
        self.b.click_button("Удалить")
        text = self.confirm("Да")
        self.settle()      # CODE-043: 1,5 s o'rniga
        err = self.error_dialog_text()
        if err:
            raise RuntimeError(f"Xodim «{name}» o'chirilmadi: {err}")
        self.open()
        self.show_all_statuses()
        self.search(name)      # CODE-038: javobga bog'langan
        if self.row(name).count() and self.row(name).is_visible():
            raise RuntimeError(f"Xodim «{name}» o'chirilgach ham ro'yxatda")
        return text

    # ---- holat ---------------------------------------------------------------------------------
    def open_edit(self, name: str) -> None:
        self.open()
        self.select_list_row(name)
        self.b.click_button("Изменить")
        expect(self.b.control("Табельный номер")).to_be_visible(timeout=30_000)

    def open_edit_id(self, employee_id: int) -> None:
        """Edit formasi ИД bo'yicha (nofaol xodim ro'yxatning standart filtrida ko'rinmaydi)."""
        self.goto(self.EDIT_PATH.format(employee_id=employee_id), "smt-control label:has-text('Табельный номер')")
        expect(self.b.control("Табельный номер").locator("input").first).to_be_visible(timeout=20_000)
        self.settle()      # CODE-038: 1 s o'rniga

    def edit_values(self, employee_id: int) -> dict:
        """Edit formasidan (saqlamaydi): Табельный номер, Отдел, Должность (control matni), Статус (switch)."""
        self.open_edit_id(employee_id)
        sw = self.page.locator("main [role=switch]").first
        return {
            "Табельный номер": self.b.control("Табельный номер").locator("input").first.input_value().strip(),
            "Отдел": self._control_value("Отдел"),
            "Должность": self._control_value("Должность"),
            "active": sw.get_attribute("aria-checked") == "true",
        }

    def _control_value(self, label: str) -> str:
        """Select control qiymati: inputlar qiymati + ko'rinadigan matn (yorliqsiz)."""
        ctrl = self.b.control(label)
        vals = [i.input_value().strip() for i in ctrl.locator("input").all()]
        text = " ".join(ctrl.inner_text().split()).removeprefix(label).strip()
        return " | ".join(v for v in vals + [text] if v)

    def set_active_id(self, employee_id: int, active: bool, prefix: str = OWN_PREFIX) -> None:
        """TC-KDR-PAY-009: tahrir formasi Статус tumbleri (BUG-199 chetlab) → «Сохранить». Faqat o'z xodimi
        (Табельный номер `prefix` bilan). Xato → RuntimeError."""
        self.open_edit_id(employee_id)
        tabel = self.b.control("Табельный номер").locator("input").first.input_value().strip()
        if not tabel.startswith(prefix):
            raise PermissionError(f"employee_id={employee_id} Табельный={tabel!r} — o'z xodimi emas")
        self._toggle_and_save(tabel, active)

    def _toggle_and_save(self, name: str, active: bool) -> None:
        sw = self.page.locator("main [role=switch]").first
        if (sw.get_attribute("aria-checked") == "true") != active:
            sw.click()      # CODE-043: 0,4 s olib tashlandi — quyidagi expect holat o'zgarishini kutadi
        expect(sw).to_have_attribute("aria-checked", "true" if active else "false")
        form_url = self.page.url
        self.b.click_button("Сохранить")
        if self.page.locator("[role=dialog]:visible").count():
            self.confirm("Да")
        err = self.wait_left_form(form_url)
        if err is not None:
            raise RuntimeError(f"Сотрудник «{name}» holati saqlanmadi: {err}")

    def set_active(self, name: str, active: bool) -> None:
        """Faqat test o'zi yaratgan xodim uchun: Статус switch → «Сохранить»."""
        self.open_edit(name)
        self._toggle_and_save(name, active)

    # ---- ro'yxat: ИД, tabel, status tugmalari --------------------------------------------------
    def show_all_statuses(self) -> None:
        """Ro'yxat filtri (qidiruv yonidagi ikonka-tugma) → Статус: Активный ✓ + Неактивный ✓ → «Применить».
        Standart filtr faqat Активный — nofaol xodim ro'yxatda ko'rinmaydi (11.11.2026)."""
        btn = self.page.locator("main button[class*='rounded-s-none']")
        if btn.count() != 1:
            raise RuntimeError(f"Filtr tugmasi topilmadi/ko'p: {btn.count()}")
        btn.click()
        pane = self.page.locator(".cdk-overlay-pane").last
        expect(pane.get_by_role("button", name="Применить")).to_be_visible(timeout=10_000)
        for status in ("Активный", "Неактивный"):
            label = pane.get_by_text(status, exact=True).first
            if self._filter_state(label) != "true":
                label.click()
                for _ in range(40):      # CODE-043: 0,3 s o'rniga — belgi qo'yilishi (≤ 2 s)
                    if self._filter_state(label) == "true":
                        break
                    self.page.wait_for_timeout(50)
            if self._filter_state(label) != "true":
                raise RuntimeError(f"Filtr «{status}» belgilanmadi")
        pane.get_by_role("button", name="Применить").click()
        self.settle()      # CODE-038: 1,5 s o'rniga — filtrlangan ro'yxat so'rovi

    @staticmethod
    def _filter_state(label) -> str | None:
        """Matn elementidan yuqoriga: aynan BITTA [aria-checked] bor eng yaqin ota-element — shu checkbox holati."""
        return label.evaluate("""e => { let n = e;
            while (n && n.querySelectorAll('[aria-checked]').length === 0) n = n.parentElement;
            if (!n || n.querySelectorAll('[aria-checked]').length !== 1) return null;
            return n.querySelector('[aria-checked]').getAttribute('aria-checked'); }""")

    def list_row_values(self, name: str) -> dict:
        """Ro'yxatda (Активный + Неактивный) `name` qatori: {ustun: qiymat}."""
        row = self.row(name)
        for attempt in range(1, 4):
            self.open()
            self.show_all_statuses()
            self.search(name)
            try:
                # CODE-011: qidiruv ro'yxat yuklanib bo'lmasdan ketsa qator chiqmaydi — 3 marta (faqat o'qish)
                row.wait_for(state="visible", timeout=20_000)
                break
            except PlaywrightTimeout:
                self._log_retry(f"ro'yxat: «{name}» {attempt}-qidiruvda chiqmadi")
                if attempt == 3:
                    raise RuntimeError(f"Ro'yxatda «{name}» qatori 3 qidiruvda chiqmadi")
        self.settle(quiet_ms=200)      # CODE-043: 0,8 s o'rniga
        headers = [h.strip() for h in self.page.locator("smt-data-table smt-cell-header").all_inner_texts()]
        if headers and headers[0] == "":   # checkbox ustuni — div.smt-cell emas (smt-grid-checkbox-cell)
            headers = headers[1:]
        cells = [c.strip() for c in row.locator("div.smt-cell").all_inner_texts()]
        if len(cells) != len(headers):
            raise RuntimeError(f"Ro'yxat ustunlari mos emas: {len(headers)} sarlavha, {len(cells)} katak")
        return dict(zip(headers, cells))

    def employee_id(self, name: str) -> int:
        return int(self.list_row_values(name)["ИД сотрудника"])

    def tabel_number(self, employee_id: int) -> str:
        """Edit formasidan Табельный номер ni o'qiydi (saqlamaydi)."""
        self.goto(self.EDIT_PATH.format(employee_id=employee_id), "smt-control label:has-text('Табельный номер')")
        box = self.b.control("Табельный номер").locator("input").first
        expect(box).to_be_visible(timeout=20_000)
        self.settle()      # CODE-043: 1 s o'rniga
        return box.input_value().strip()

    def list_status_button(self, name: str, button: str) -> str:
        """Ro'yxatda qatorni tanlab «Неактивный»/«Активный» → «Да». Qaytaradi: tasdiq matni."""
        self.open()
        self.show_all_statuses()
        self.select_list_row(name)
        self.b.click_button(button)
        text = self.confirm("Да")
        self.settle()      # CODE-043: 1,5 s o'rniga
        err = self.error_dialog_text()
        if err:
            raise RuntimeError(f"Tayyorlash: «{button}» xatosi: {err}")
        return text
