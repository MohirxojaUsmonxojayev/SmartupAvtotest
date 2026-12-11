"""
КПЭ по штатам — a2 (Торговый маркетинг, BUG-196). Ro'yxat: /a2/anor/mkpi/robot_plan_list, title «КПЭ по штатам».

Jonli tasdiqlangan (mohir@xan, Toshkent, 11.11.2026):
  Create: /a2/anor/mkpi/robot_plan%2Badd, title «Общие КПЭ по штатам (создание)».
    Тип КПЭ* (smt-select: «Сумма заказов» …), Месяц* (smt-select: «Ноябрь 2026», «Декабрь 2026» …),
    Название*, Роли* (multi-select). Rol tanlanganda shu roldagi BARCHA shtatlar jadvalga qo'shiladi.
    Jadval (smt-table): qator = smt-table-row.smt-data-row; 1-input = Штат; ustun «Цель» (input, «1 000 000»
    deb formatlaydi); oxirgi katakda o'chirish (trash) tugmasi. Oxirida bo'sh qator (Штат = "").
  «Сохранить» → «Сохранить?» → «Да». Edit: /a2/anor/mkpi/robot_plan%2Bedit?plan_id=<ИД>.
  View: /a2/anor/mkpi/robot_plan_view?plan_id=<ИД>, tab «Штаты»: Штат, Пользователь, Роль, Цель, ….
  Ro'yxat qatori amallari: Просмотр / Изменить / Неактивный / Удалить.
"""
import re
import time

from playwright.sync_api import expect

from .kz_base_page import KzListPage, num

MONTHS_RU = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август", "Сентябрь", "Октябрь",
             "Ноябрь", "Декабрь"]


def month_label(year: int, month: int) -> str:
    return f"{MONTHS_RU[month - 1]} {year}"


class KpiPlanPage(KzListPage):
    PATH = "/a2/anor/mkpi/robot_plan_list"
    TITLE = "КПЭ по штатам"
    ADD_PATH = "/a2/anor/mkpi/robot_plan%2Badd"
    EDIT_PATH = "/a2/anor/mkpi/robot_plan%2Bedit?plan_id={plan_id}"
    VIEW_PATH = "/a2/anor/mkpi/robot_plan_view?plan_id={plan_id}"

    def _select(self, label: str, option: str) -> None:
        self.b.control(label).locator("smt-select-trigger").first.click()
        opt = self.page.locator(".cdk-overlay-pane").last.get_by_text(option, exact=True)
        expect(opt).to_be_visible(timeout=15_000)
        opt.click()
        self.settle(quiet_ms=200)      # CODE-043: 0,6 s o'rniga

    def _rows(self):
        return self.page.locator("smt-table smt-table-row.smt-data-row")

    def _staff_row(self, shtat: str):
        rows = self._rows()
        values = [r.locator("input").first.input_value() for r in rows.all()]
        if shtat not in values:
            raise RuntimeError(f"Tayyorlash: jadvalda «{shtat}» shtati yo'q: {values}")
        return rows.nth(values.index(shtat))

    def keep_only(self, shtat: str) -> None:
        """Rol bilan avtomatik qo'shilgan boshqa shtatlarni o'chiradi (faqat FORMA qatorlari, saqlashdan oldin)."""
        for _ in range(50):
            rows = self._rows()
            values = [r.locator("input").first.input_value() for r in rows.all()]
            extra = [i for i, v in enumerate(values) if v and v != shtat]
            if not extra:
                return
            before = rows.count()
            rows.nth(extra[0]).locator("button").last.click()
            for _ in range(60):      # CODE-043: 0,6 s o'rniga — qator o'chishi (≤ 3 s)
                if rows.count() < before:
                    break
                self.page.wait_for_timeout(50)
        raise RuntimeError("Tayyorlash: ortiqcha shtatlar o'chmadi")

    def _goal_input(self, shtat: str):
        headers = [h.strip() for h in self.page.locator("smt-table smt-cell-header").all_inner_texts()]
        return self._staff_row(shtat).locator("div.smt-cell").nth(headers.index("Цель")).locator("input").first

    INPUT_MODES = ("insert_text", "tez_terish", "sekin")

    def type_goal(self, shtat: str, goal: int, mode: str = "sekin") -> None:
        """Цель ni kiritadi, so'ng Tab. BUG-196 sharti (COWORK-004): raqamlar PAUZASIZ kiritilsa xato chiqadi.
        mode: «insert_text» — page.keyboard.insert_text (bitta input hodisasi); «tez_terish» — press_sequentially(delay=0);
        «sekin» — press_sequentially(delay=60) (bug chiqmaydi)."""
        if mode not in self.INPUT_MODES:
            raise ValueError(f"Noma'lum kiritish usuli: {mode}")
        box = self._goal_input(shtat)
        box.click()
        box.press("ControlOrMeta+A")
        box.press("Backspace")
        if mode == "insert_text":
            self.page.keyboard.insert_text(str(goal))
        else:
            box.press_sequentially(str(goal), delay=0 if mode == "tez_terish" else 60)
        box.press("Tab")
        self.page.wait_for_timeout(500)      # TODO: sabab — BUG-196 (QAERR-011) terish/blur vaqtlamasiga bog'liq, tegilmadi

    def _save(self) -> str | None:
        form_url = self.page.url
        self.b.click_button("Сохранить")
        self.wait_dialog_or_left(form_url)      # CODE-043: 0,8 s o'rniga
        err = self.error_dialog_text()
        if err:
            return err
        self.confirm("Да")
        return self.wait_left_form(form_url)

    def create(self, name: str, kpi_type: str, months: list[str], role: str, shtat: str, goal: int,
               mode: str = "sekin") -> tuple[int, str]:
        """Yangi КПЭ. `months` — tartib bilan sinaladi (to'qnashuv xatosida keyingisi). Qaytaradi (plan_id, oy)."""
        errors = []
        for month in months:
            self.goto(self.ADD_PATH, "smt-control label:has-text('Тип КПЭ')")
            self._select("Тип КПЭ", kpi_type)
            self._select("Месяц", month)
            self.b.input(label="Название", value=name)
            self.b.multiselect("Роли", role)
            expect(self._rows().first).to_be_visible(timeout=20_000)
            self.settle()      # CODE-043: 1,5 s o'rniga — shtatlar ro'yxati so'rovi
            self.keep_only(shtat)
            self.type_goal(shtat, goal, mode)
            err = self._save()
            if err is None:
                return self.find_id(name), month
            errors.append(f"{month}: {err}")
            self.page.locator("[role=dialog]:visible").last.get_by_role("button", name="Закрыть").click()
        raise RuntimeError(f"Tayyorlash: КПЭ saqlanmadi: {errors}")

    def find_id(self, name: str) -> int:
        self.open()
        self.select_list_row(name)
        self.b.click_button("Просмотр")
        self.page.wait_for_url(re.compile(r"plan_id=\d+"), timeout=30_000)
        return int(re.search(r"plan_id=(\d+)", self.page.url).group(1))

    def view_goal(self, plan_id: int, shtat: str, timeout_s: float = 20) -> float:
        """Ko'rish → «Штаты» tabi → shtat qatoridagi Цель.

        Jadval bosqichma-bosqich chiziladi (jonli, 16.11.2026 probe): sarlavhalar → bo'sh skelet qatorlar → haqiqiy
        qator, kataklari birin-ketin to'ladi. Shuning uchun (CODE-034) «Цель» ustuni indeks bo'yicha o'qiladi va
        sarlavha + qator + katak to'lguncha kutiladi (qat'iy sleep emas). `timeout_s` ichida tayyor bo'lmasa —
        RuntimeError (muhit), KeyError emas."""
        self.goto(self.VIEW_PATH.format(plan_id=plan_id), "main [role=tab]")
        self.page.get_by_role("tab", name="Штаты").click()
        headers_loc = self.page.locator("smt-data-table smt-cell-header")
        rows = self.page.locator("smt-data-table .smt-data-row").filter(has_text=shtat)
        deadline = time.monotonic() + timeout_s
        headers: list[str] = []
        cells: list[str] = []
        while True:
            headers = [h.strip() for h in headers_loc.all_inner_texts()]
            if "Цель" in headers and rows.count() >= 1:
                cells = [c.strip() for c in rows.first.locator("div.smt-cell").all_inner_texts()]
                # sarlavhalar va kataklar soni mos (checkbox ustuni bo'lsa ikkalasida ham bor) va Цель to'lgan
                idx = headers.index("Цель")
                if len(cells) == len(headers) and cells[idx]:
                    return num(cells[idx])
            if time.monotonic() >= deadline:
                raise RuntimeError(f"Muhit xatosi (КПЭ ko'rish, plan_id={plan_id}): «Штаты» jadvali {timeout_s:.0f} s da "
                                   f"tayyor bo'lmadi (timeout) — sarlavhalar {headers}, «{shtat}» qatori {rows.count()} ta, "
                                   f"kataklar {cells}")
            self.page.wait_for_timeout(200)

    def edit_goal(self, plan_id: int, shtat: str, goal: int, mode: str = "sekin") -> None:
        self.goto(self.EDIT_PATH.format(plan_id=plan_id), "smt-table smt-table-row")
        self.type_goal(shtat, goal, mode)
        err = self._save()
        if err is not None:
            raise RuntimeError(f"Tayyorlash: КПЭ tahriri saqlanmadi: {err}")
