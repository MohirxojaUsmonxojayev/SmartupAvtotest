"""
Бонусная система — a2 (TC-KDR-BON-*, CODE-007 E2E). Route: /a2/anor/mpr/bonus_system, title «Бонусная система».
Tablar: «Настройка бонусной системы» (ro'yxat, «Создать») / «Результат бонусной системы».

Jonli tasdiqlangan (mohir@xan, Toshkent, 11.11.2026; faqat o'qish/saqlamasdan sinov):
  Настройка ro'yxati ustunlari: Название, Роль, Дата плана, …, ИД настройки, ИД расчёта, ИД роли, …, Планы.
  Create: /a2/anor/mkpi/robot_bonus_setting%2Badd, title «Настройка бонусной системы по штатам (создание)».
    Shapka: Название*, Месяц* (default joriy oy), Роль* (smt-select, qidiruvli). Роль tanlanmaguncha «Добавить» disabled.
    «Добавить» → overlay «Добавление показателей КПЭ в бонусную систему»: smt-table (Название КПЭ, Тип КПЭ,
      Пользователи), qator checkbox'i (label.smt-checkbox, sr-only input) → tugma «Добавить 1».
    KPI qatori (smt-table): 0 Название КПЭ, 1 Описание, 2 Сумма бонуса (input + «сум»), 3 Максимальный бонус,
      4 Методика расчёта, 5 Настройки (⚙ tugma), 6 o'chirish. Qatordagi tugmalar: [0] summa yonidagi ikonka,
      [1] ⚙ «Настройка метода расчёта», [2] o'chirish.
    ⚙ overlay: radio «Линейная расчёт» / «Пропорциональный рост» / «Ступенчатая шкала»; maydonlar «Бонус при 100%
      выполнении *», «Максимальный бонус», «Минимальный порог (%) *», «Максимальный порог (%) *»; Закрыть/Сохранить.
    «МАТРИЦА ШТАТОВ» overlay: oddiy <table>: Штат | Пользователь | har KPI uchun checkbox (label.smt-checkbox);
      Закрыть/Сохранить.
    Saqlash xatolari (T18_javob_4): H02-ANOR1481-006 (metod yo'q), H02-ANOR1481-002 (shtat tanlanmagan).
  Результат ro'yxati: Штат, Пользователь, Роль, Месяц, Сумма бонуса при 100% выполнении, Максимальная сумма бонуса,
    Сумма бонуса к оплате, Количество показателей, Дата последнего изменения, Является сотрудником.
    Qator belgilansa (qulflanmagan): «Обновить расчёт N бонусов штата» (+ to'lov > 0 bo'lsa «Утвердить N бонус(ы)»).
    «Утвердить» → /a2/anor/mpr/book%2Badd?oper_type_id=…&robot_id=…&user_id=…&plan_date=…&bonus_amount=…
    Tasdiqlangan qator qulflanadi: «Просмотр», «Экспорт начисленных бонусов», «Просмотр расчеты зарплаты».
  Natija ko'rish (qator dblclick): /a2/anor/mpr/bonus_system_result_view?robot_id=&role_id=&user_id=&plan_date=01.MM.YYYY;
    qulflanmagan qatorda «Обновить» tugmasi. Jadval: Название КПЭ, Описание, Методика расчёта, Сумма бонуса при 100%,
    Цель, Факт, Выполнение (%), Сумма бонуса к оплате — qiymatlar readonly input'larda.
"""
import re

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import expect

from .kz_base_page import KzListPage, num
from ..data import SMOKE


def _wait_visible(loc, timeout: int, what: str) -> None:
    try:
        loc.wait_for(state="visible", timeout=timeout)
    except PlaywrightTimeout as e:
        raise RuntimeError(f"Tayyorlash: {what}") from e


class BonusPage(KzListPage):
    PATH = "/a2/anor/mpr/bonus_system"
    TITLE = "Бонусная система"
    COLUMNS = (*SMOKE["bon"]["columns"], "ИД настройки")        # CODE-056
    ADD_PATH = "/a2/anor/mkpi/robot_bonus_setting%2Badd"

    # ---- Настройка ----------------------------------------------------------------------------
    def _pane(self):
        return self.page.locator(".cdk-overlay-pane:visible").last

    def _kpi_row(self, kpi: str):
        return self.page.locator("main smt-table smt-table-row.smt-data-row").filter(has_text=kpi).first

    def _pick_role(self, role: str) -> None:
        ctrl = self.b.control("Роль")
        ctrl.locator("smt-select-trigger, input").first.click()
        self.page.wait_for_timeout(800)
        self.page.keyboard.type(role.split()[0])
        opt = self.page.locator(".cdk-overlay-pane").last.get_by_text(role, exact=True).first
        expect(opt).to_be_visible(timeout=15_000)
        self.b.click_option(opt)
        self.settle(quiet_ms=200)      # CODE-043: 1 s o'rniga
        if role not in ctrl.locator("input").first.input_value():
            raise RuntimeError(f"Tayyorlash: Роль «{role}» tanlanmadi")

    def _add_kpi(self, kpi: str) -> None:
        self.page.get_by_role("button", name="Добавить", exact=True).click()
        pane = self._pane()
        row = pane.locator("smt-table-row.smt-data-row").filter(has_text=kpi).first
        _wait_visible(row, 15_000, f"«Добавление показателей КПЭ» oynasida «{kpi}» yo'q (oy/rol mos emasmi?)")
        row.locator("label.smt-checkbox, [role=checkbox]").first.click()
        self.page.wait_for_timeout(500)
        pane.get_by_role("button", name=re.compile(r"^Добавить 1$")).click()      # CODE-043: 1,5 s olib tashlandi — expect kutadi
        expect(self._kpi_row(kpi)).to_be_visible(timeout=10_000)

    def _set_method_linear(self, kpi: str, bonus: int, min_pct: int, max_pct: int) -> None:
        row = self._kpi_row(kpi)
        box = row.locator("input").first
        box.click()
        box.fill(str(bonus))
        box.press("Tab")
        self.page.wait_for_timeout(600)
        row.locator("button").nth(1).click()   # ⚙ «Настройка метода расчёта»
        pane = self._pane()
        expect(pane.get_by_text("Настройка метода расчёта")).to_be_visible(timeout=10_000)
        pane.locator("label").filter(has_text="Линейная расчёт").first.click()

        def field(label: str):
            return pane.locator("label").filter(has_text=label).first.locator(
                "xpath=ancestor::*[.//input[not(@type='radio')]][1]").locator("input:not([type=radio])").first

        for label, value in (("Минимальный порог", min_pct), ("Максимальный порог", max_pct)):
            f = field(label)
            f.click()
            f.fill(str(value))
            f.press("Tab")
            self.page.wait_for_timeout(300)
        shown = num(field("Бонус при 100%").input_value())
        if shown != bonus:
            raise RuntimeError(f"Tayyorlash: metod oynasida Бонус при 100% = {shown}, kutilgan {bonus}")
        pane.get_by_role("button", name="Сохранить", exact=True).click()
        self.settle()      # CODE-043: 1 s o'rniga
        err = self.error_dialog_text()
        if err:
            raise RuntimeError(f"Tayyorlash: metod saqlanmadi: {err}")

    def _matrix_check(self, shtat: str) -> None:
        self.page.get_by_role("button", name="МАТРИЦА ШТАТОВ").click()
        pane = self._pane()
        tr = pane.locator("tr").filter(has=self.page.locator("td", has_text=re.compile(rf"^\s*{re.escape(shtat)}\s*$"))).first
        _wait_visible(tr, 15_000, f"Матрица штатов'da «{shtat}» yo'q")
        cb = tr.locator("input[type=checkbox]").first
        if not cb.is_checked():
            tr.locator("label.smt-checkbox").first.click()
            self.page.wait_for_timeout(400)
        if not cb.is_checked():
            raise RuntimeError(f"Tayyorlash: Матрица штатов'da «{shtat}» belgilanmadi")
        pane.locator("button").filter(has_text=re.compile(r"^\s*Сохранить\s*$")).last.click()
        self.settle()      # CODE-043: 1 s o'rniga

    def create_setting(self, name: str, role: str, kpi: str, shtat: str, bonus: int, min_pct: int, max_pct: int) -> int:
        """Yangi Настройка: rol → KPI qo'shish → summa + Линейная (min/max) → Матрица штатов: faqat `shtat` →
        Сохранить. Saqlash xatosi → AssertionError (E2E qadami yiqiladi). Qaytaradi: ИД настройки."""
        self.goto(self.ADD_PATH, "smt-control label:has-text('Роль')")
        self.b.input(label="Название", value=name)
        self._pick_role(role)
        self._add_kpi(kpi)
        self._set_method_linear(kpi, bonus, min_pct, max_pct)
        self._matrix_check(shtat)
        form_url = self.page.url
        self.b.click_button("Сохранить")
        self.wait_dialog_or_left(form_url)      # CODE-043: 0,8 s o'rniga
        err = self.error_dialog_text()
        if err is None and self.page.locator("[role=dialog]:visible").count():
            self.confirm("Да")
            err = self.wait_left_form(form_url)
        elif err is None:
            err = self.wait_left_form(form_url)
        if err is not None:
            raise AssertionError(f"Bonus sozlamasi «{name}» saqlanmadi: {err}")
        return self.setting_id(name)

    def setting_id(self, name: str) -> int:
        self.open()
        self.search(name)
        row = self.row(name)
        expect(row).to_be_visible(timeout=20_000)
        return int(self._row_values(row)["ИД настройки"])

    # ---- Результат ----------------------------------------------------------------------------
    def _row_values(self, row) -> dict:
        headers = [h.strip() for h in self.page.locator("smt-data-table smt-cell-header:visible").all_inner_texts()]
        if headers and headers[0] == "":
            headers = headers[1:]
        cells = [c.strip() for c in row.locator("div.smt-cell").all_inner_texts()]
        if len(cells) != len(headers):
            raise RuntimeError(f"Ro'yxat ustunlari mos emas: {headers} / {cells}")
        return dict(zip(headers, cells))

    def open_results(self) -> None:
        self.open()
        self.page.get_by_role("tab", name="Результат бонусной системы").click()
        self.settle()      # CODE-038: 3 s o'rniga — natijalar ro'yxati so'rovi
        expect(self.page.locator("smt-data-table smt-cell-header").nth(1)).to_be_visible(timeout=30_000)

    def result_row(self, shtat: str, month: str):
        """Результат ro'yxatida shtat + oy qatori (locator). Yo'q bo'lsa — RuntimeError."""
        self.open_results()
        self.search(shtat)      # CODE-038: javobga bog'langan
        rows = self.page.locator("smt-data-table .smt-data-row").filter(has_text=shtat).filter(has_text=month)
        if rows.count() == 0:
            raise RuntimeError(f"Результат'da «{shtat}» / {month} qatori yo'q")
        return rows.first

    def result_list_values(self, shtat: str, month: str) -> dict:
        return self._row_values(self.result_row(shtat, month))

    def result_detail(self, shtat: str, month: str, kpi: str, refresh: bool) -> dict:
        """Qatorni ochadi (dblclick → result_view); refresh=True — «Обновить» (qulflangan qatorda tugma yo'q →
        RuntimeError). Qaytaradi KPI qatori: {Цель, Факт, Выполнение (%), Сумма бонуса к оплате, …} + `url`."""
        row = self.result_row(shtat, month)
        row.get_by_text(shtat, exact=True).first.dblclick()
        self.page.wait_for_url(re.compile(r"bonus_system_result_view"), timeout=30_000)
        expect(self.page.locator("main smt-cell-header").first).to_be_visible(timeout=30_000)
        if refresh:
            btn = self.page.locator("main").get_by_role("button", name="Обновить", exact=True)
            if btn.count() == 0:
                raise RuntimeError("Natija ko'rishida «Обновить» yo'q — qator qulflangan (Утвердить qilingan)")
            view_url = self.page.url
            btn.click()
            self.wait_dialog_or_left(view_url)      # CODE-038: 1 s o'rniga — tasdiq yoki xato oynasi
            err = self.error_dialog_text()
            if err:
                raise RuntimeError(f"«Обновить» xatosi: {err}")
            self._confirm_refresh()
        headers = [h.strip() for h in self.page.locator("main smt-cell-header").all_inner_texts()]
        krow = self.page.locator("main .smt-data-row").filter(has_text=kpi).first
        expect(krow).to_be_visible(timeout=20_000)
        out = {"url": self.page.url}
        cells = krow.locator("div.smt-cell")
        for i, h in enumerate(headers):
            cell = cells.nth(i)
            inp = cell.locator("input")
            out[h] = inp.first.input_value().strip() if inp.count() else cell.inner_text().strip()
        return out

    REFRESH_CALC = "bonus_system_result_view$update_calc"
    REFRESH_MODEL = "bonus_system_result_view:model"

    def _confirm_refresh(self) -> None:
        """«Обновить расчёт бонусов штата?» → «Да» va serverdan javob kelganini tekshiradi (CODE-020; jonli 14.11.2026:
        POST …$update_calc → POST …:model). Javob kelmasa / 200 emas / xato oynasi — RuntimeError (muhit): eski
        summa o'qilmaydi (CODE-018 da tarmoq uzilganda 49 % → eski 750 o'qilgan)."""
        try:
            with self.page.expect_response(lambda r: self.REFRESH_MODEL in r.url, timeout=60_000) as model:
                with self.page.expect_response(lambda r: self.REFRESH_CALC in r.url, timeout=60_000) as calc:
                    self.confirm("Да")
        except PlaywrightTimeout as e:
            raise RuntimeError(f"«Обновить»: server javobi 60 s ichida kelmadi ({self.REFRESH_CALC} / :model)") from e
        bad = {r.url.rsplit("/", 1)[-1]: r.status for r in (calc.value, model.value) if r.status != 200}
        if bad:
            raise RuntimeError(f"«Обновить»: javob statusi {bad}")
        self.settle()      # CODE-038: 1,5 s o'rniga — :model javobidan keyin jadval chizilishi
        err = self.error_dialog_text()
        if err:
            raise RuntimeError(f"«Обновить»dan keyin xato: {err}")

    def approve(self, shtat: str, month: str) -> str:
        """Результат → qatorni belgilash → «Утвердить N бонус(ы)» → ochilgan Расчет зарплаты formasi URL'i."""
        row = self.result_row(shtat, month)
        row.locator("[role=checkbox], label.smt-checkbox").first.click()
        self.page.wait_for_timeout(1_200)
        btn = self.page.locator("main button").filter(has_text=re.compile(r"^\s*Утвердить"))
        if btn.count() == 0:
            raise RuntimeError("«Утвердить» tugmasi yo'q (Сумма к оплате 0 yoki qator qulflangan)")
        btn.first.click()
        self.page.wait_for_timeout(1_000)
        if self.page.locator("[role=dialog]:visible").count():
            err = self.error_dialog_text()
            if err:
                raise RuntimeError(f"«Утвердить» xatosi: {err}")
            self.confirm("Да")
        self.page.wait_for_url(re.compile(r"book%2Badd|book\+add"), timeout=30_000)
        expect(self.page.locator("smt-table input").first).to_be_visible(timeout=30_000)
        self.page.wait_for_timeout(1_500)
        return self.page.url

    def result_state(self, shtat: str, month: str) -> str:
        """Результат qatori holati (faqat o'qish): «yo'q» | «qulflangan» | «ochiq».
        Jonli (11.11.2026): ochiq qatorda checkbox → «Обновить расчёт N бонусов штата» (+ «Утвердить …»);
        qulflangan qatorda checkbox tugma bermaydi, qator matni bosilsa → «Просмотр», «Экспорт начисленных бонусов»,
        «Просмотр расчеты зарплаты» («Утвердить»dan keyin, K-3).
        Belgilash olib tashlanadi; hech narsa saqlanmaydi."""
        self.open_results()
        self.search(shtat)      # CODE-038: javobga bog'langan
        rows = self.page.locator("smt-data-table .smt-data-row").filter(has_text=shtat).filter(has_text=month)
        if rows.count() == 0:
            return "yo'q"
        row = rows.first
        cb = row.locator("[role=checkbox]").first
        cb.click()
        self.page.wait_for_timeout(1_200)
        on_check = [t.strip() for t in self.page.locator("main button:visible").all_inner_texts() if t.strip()]
        cb.click()
        self.page.wait_for_timeout(500)
        if any(t.startswith("Обновить расчёт") for t in on_check):
            return "ochiq"
        # qulflangan qatorda checkbox tugma bermaydi; qator matni bosilsa amal tugmalari chiqadi
        row.get_by_text(shtat, exact=True).first.click()
        self.page.wait_for_timeout(1_200)
        on_row = [t.strip() for t in self.page.locator("main button:visible").all_inner_texts() if t.strip()]
        if "Просмотр расчеты зарплаты" in on_row:
            return "qulflangan"
        raise RuntimeError(f"Результат qatori holati aniqlanmadi: checkbox → {on_check}; qator → {on_row}")

    def locked_book_id(self, shtat: str, month: str) -> int:
        """Qulflangan Результат qatori → «Просмотр расчеты зарплаты» → bog'liq hisob book_id (faqat o'qish).
        Jonli (12.11.2026): /a2/anor/mpr/book_view?book_id=<ИД>."""
        row = self.result_row(shtat, month)
        row.get_by_text(shtat, exact=True).first.click()
        self.page.wait_for_timeout(1_200)
        btn = self.page.locator("main button").filter(has_text="Просмотр расчеты зарплаты")
        if btn.count() == 0:
            raise RuntimeError(f"«{shtat}» / {month}: «Просмотр расчеты зарплаты» yo'q — qator qulflanmagan")
        btn.first.click()
        self.page.wait_for_url(re.compile(r"book_view\?book_id=\d+"), timeout=30_000)
        return int(re.search(r"book_id=(\d+)", self.page.url).group(1))
