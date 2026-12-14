"""client_bugs — a2 «Акции» (Справочники) yordamchisi (CODE-074).

Jonli (s0, 22.11.2026):
  - Ro'yxat `/a2/anor/mcg/action_list` (default — faqat «Активный»); «Создать» → `action+add` («Главное» / «Условия»).
  - «Главное»: Название, Рабочие зоны (multiselect), Бонусный склад*, Обязательная (Нет/Да), Тип акции (Кол-во),
    Статус (Активный) → «Далее».
  - «Условия»: «Условие 1» va «Бонус 1» — har birida «Поиск...» (0 — shart, 1 — bonus). Qidiruv ro'yxati 10 ta
    variant (Название / Тип ТМЦ / Код); nom bo'yicha qidiruv «TMS-1» uchun QA-E2E-TMS-… bilan to'lib ketadi —
    shuning uchun kod bo'yicha qidirib, aynan nom tanlanadi. Qator kalitlari: shart — product / main_value (Мин.
    значение); bonus — name / value (Значение). «Показать все» → «Акция (подбор)» (Доступные / Выбранные, «+»,
    «Строк на странице» 50/100/500/1000; «Закрыть» tanlovni QO'LLAYDI).
  - «Завершить» → «Да» → ro'yxat. Nofaol: qator → «Изменить статус на» → «Неактивный» → «Да».
"""
import re

from playwright.sync_api import Page, expect

from tests.xtrade.e2e_xarid_sotuv.pages._grid import click_row_button
from config.shards import active_profile
from tests.xtrade.client_bugs.pages.cb_order import require_option
from tests.xtrade.client_bugs.pages.cb_select import pick, watch
from utils.base_page import BasePage

LIST_PATH = "/a2/anor/mcg/action_list"
ADD_PATH = "/a2/anor/mcg/action+add"
COND, BONUS = 0, 1


class CbAction:
    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url
        self.b = BasePage(page)
        watch(page)

    # ---- «Главное» -------------------------------------------------------------------------------------------------
    def open_create(self):
        self.b.goto_retry(self.base_url + ADD_PATH)
        self.b.expect_form_open("создани")
        expect(self.page.get_by_role("button", name="Далее", exact=True).first).to_be_visible(timeout=30_000)
        self.page.wait_for_timeout(1_500)

    def fill_main(self, name: str, zona: str, sklad: str, *, mandatory: bool, payment_types: tuple[str, ...] = ()):
        self.b.input(label="Название", value=name, expect_value=name)
        self.b.multiselect("Рабочие зоны", zona)
        if payment_types:   # CODE-075 (TC-CB-6979): «Типы оплат» — aksiya faqat shu to'lov turidagi zakazga
            self.b.multiselect("Типы оплат", *payment_types)
            self.page.wait_for_timeout(500)
        self.page.wait_for_timeout(800)
        # «Бонусный склад» varianti zona tanlangach chiqadi; S3 (22.11) — bo'sh: muhit xatosi
        require_option(self.b, "Бонусный склад", sklad, active_profile())
        pick(self.b, "Бонусный склад", sklad, exact=True)
        self.page.wait_for_timeout(800)
        self.b.pick_select("Обязательная", "Да" if mandatory else "Нет")
        assert self.b.select_value("Тип акции").startswith("Кол-во"), self.b.select_value("Тип акции")
        assert self.b.select_value("Статус").startswith("Активный"), self.b.select_value("Статус")

    def to_conditions(self):
        self.page.get_by_role("button", name="Далее", exact=True).first.click()
        expect(self.page.locator("main h3", has_text="Бонус 1")).to_be_visible(timeout=30_000)
        self.page.wait_for_timeout(1_000)

    # ---- «Условия» -------------------------------------------------------------------------------------------------
    def search_box(self, which: int):
        return self.page.locator("main").get_by_placeholder("Поиск...").nth(which)

    def search_options(self, which: int, text: str) -> list[dict]:
        """Qidiruv ro'yxati: [{name, kind, code}] (ochiq qoladi)."""
        box = self.search_box(which)
        box.click(); box.fill(text)
        pane = self.page.locator(".cdk-overlay-pane").last
        opts = pane.locator("li[data-testid=smt-select-option]")
        expect(opts.first).to_be_visible(timeout=15_000)
        self.page.wait_for_timeout(1_500)
        return opts.evaluate_all(
            "ls=>ls.map(l=>{const c=[...(l.querySelector('.grid')?.children||[])].map(x=>x.textContent.trim());"
            "return {name:c[0], kind:c[1], code:c[2]}})")

    def pick_tmc(self, which: int, name: str, search: str):
        opts = self.search_options(which, search)
        names = [o["name"] for o in opts]
        assert name in names, f"«{search}» qidiruvida «{name}» yo'q: {names}"
        self.page.locator(".cdk-overlay-pane").last.locator("li[data-testid=smt-select-option]").nth(names.index(name)).click()
        self.page.wait_for_timeout(1_500)

    def _rows_with(self, key: str):
        return self.page.locator("main .smt-data-row").filter(has=self.page.locator(f"[data-smt-col-key={key}] input"))

    def set_condition(self, name: str, code: str, min_value: int):
        self.pick_tmc(COND, name, code)
        inp = self._rows_with("main_value").filter(has_text=name).first.locator("[data-smt-col-key=main_value] input")
        inp.fill(str(min_value)); inp.press("Tab")

    def set_bonus(self, name: str, code: str, value: int):
        self.pick_tmc(BONUS, name, code)
        inp = self._rows_with("value").filter(has_text=name).first.locator("[data-smt-col-key=value] input")
        inp.fill(str(value)); inp.press("Tab")
        self.page.wait_for_timeout(800)

    def table_names(self, key: str) -> list[str]:
        """Shart (key='main_value') yoki bonus (key='value') jadvalidagi TMC nomlari."""
        col = "product" if key == "main_value" else "name"
        return [t.replace("Товар", "").strip() for t in
                self._rows_with(key).locator(f"[data-smt-col-key={col}]").all_text_contents()]

    # ---- «Акция (подбор)» ------------------------------------------------------------------------------------------
    def open_podbor(self, which: int):
        box = self.search_box(which)
        box.click()
        pane = self.page.locator(".cdk-overlay-pane").last
        show = pane.get_by_text("Показать все").first
        expect(show).to_be_visible(timeout=15_000)
        show.click()
        dlg = self.podbor()
        expect(dlg.locator(".smt-data-row").first).to_be_visible(timeout=30_000)
        self.page.wait_for_timeout(1_500)
        return dlg

    def podbor(self):
        return self.page.locator(".cdk-overlay-pane").filter(has_text="Акция (подбор)").last

    def podbor_total(self) -> int:
        """«50/183» → 183."""
        m = re.search(r"\d+\s*/\s*(\d+)", self.podbor().get_by_role("button", name="Строк на странице").inner_text())
        assert m, "«Строк на странице» hisoblagichi o'qilmadi"
        return int(m.group(1))

    def podbor_page_size(self, size: int):
        self.podbor().get_by_role("button", name="Строк на странице").click()
        self.page.locator(".cdk-overlay-pane").last.get_by_text(str(size), exact=True).click()
        self.page.wait_for_timeout(3_000)

    def podbor_rows(self) -> list[dict]:
        return self.podbor().locator(".smt-data-row").evaluate_all(
            "rs=>rs.map(r=>({code:r.querySelector('[data-smt-col-key=code]')?.textContent.trim(),"
            "name:r.querySelector('[data-smt-col-key=name]')?.textContent.trim(),"
            "producer:r.querySelector('[data-smt-col-key=producer_name]')?.textContent.trim(),"
            "kind:r.querySelector('[data-smt-col-key=inventory_kind_name]')?.textContent.trim()}))")

    def podbor_tab(self, name: str):
        self.podbor().get_by_role("tab", name=name).click()
        self.page.wait_for_timeout(2_500)

    def podbor_add(self, name: str):
        dlg = self.podbor()
        row = dlg.locator(".smt-data-row").filter(
            has=self.page.locator("[data-smt-col-key=name]", has_text=re.compile(rf"^\s*{re.escape(name)}\s*$"))).first
        expect(row).to_be_visible(timeout=15_000)
        row.locator("[class*=svg-icon-plus]").click()
        self.page.wait_for_timeout(1_500)

    def podbor_close(self):
        self.podbor().get_by_role("button", name="Закрыть", exact=True).click()
        expect(self.podbor()).to_have_count(0, timeout=10_000)
        self.page.wait_for_timeout(1_000)

    # ---- saqlash / ro'yxat -----------------------------------------------------------------------------------------
    def finish(self):
        self.page.get_by_role("button", name="Завершить", exact=True).first.click()
        self.b.confirm_yes_if_any(timeout=10_000)
        expect(self.page.get_by_role("button", name="Завершить", exact=True)).to_have_count(0, timeout=60_000)
        errs = [t for t in self.page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t]
        assert not errs, f"aksiya saqlanmadi: {errs}"

    def close_without_save(self):
        if self.page.get_by_role("button", name="Назад", exact=True).count():
            self.page.get_by_role("button", name="Назад", exact=True).first.click()
            self.page.wait_for_timeout(1_000)
        self.page.get_by_role("button", name="Закрыть", exact=True).first.click()
        self.b.confirm_yes_if_any(timeout=5_000)
        self.page.wait_for_timeout(1_000)

    def list_row(self, name: str) -> str:
        self.b.open_list_page(self.base_url + LIST_PATH)
        cell = self.b.grid_row(name, timeout=30_000)
        self.page.wait_for_timeout(1_500)   # jonli: darhol o'qilsa qator matni bo'sh keldi
        return cell.evaluate("e=>e.closest('.smt-data-row')?.innerText || ''")

    def deactivate(self, name: str):
        """Qator → «Изменить статус на» → «Неактивный» → «Да» → «Активный» ro'yxatidan chiqadi."""
        self.b.open_list_page(self.base_url + LIST_PATH)
        click_row_button(self.b, name, "Изменить статус на")
        opt = self.page.locator(".cdk-overlay-pane").last.get_by_text("Неактивный", exact=True)
        expect(opt).to_be_visible(timeout=10_000)
        opt.click()
        expect(self.page.locator("[role=dialog]").last).to_contain_text(f"Изменить статус {name} на Неактивный",
                                                                        timeout=10_000)
        self.b.confirm("Да")
        expect(self.page.locator("smt-data-table").get_by_text(name, exact=True)).to_have_count(0, timeout=20_000)
