"""
Выплаты — a2 (TC-KDR-PAY-*). Ro'yxat: /a2/anor/mpr/payment_list, title «Выплаты».

Jonli tasdiqlangan (mohir@xan, Toshkent, 11.11.2026):
  Выплата create: /a2/anor/mpr/payment%2Badd?oper_type_id=<Вид выплаты ИД>, title «<Вид> (создание)».
  Аванс create:   /a2/anor/mpr/payment_advance%2Badd ( = ro'yxatdagi «Добавить аванс»), title «Авансовый расчет (создание)».
  Shapka: Номер, Дата выдачи*, Дата брони*, Отдел, Примечание, Валюта, Тип выплаты, Касса* (data-select), Округление.
  Tugmalar: Сохранить / (Выплата: Забронировать) / Завершить / Закрыть, Рассчитать, Заполнить|Подбор.
  Jadval (smt-table): «+» = main button[smtlefticon=plus]; qator = smt-table-row.smt-data-row, katak = div.smt-cell.
    Ustunlar: №, Сотрудник, Задолженность (Аванс: «Начислено аванса») — inputsiz katak, Сумма, Примечание,
    Расчетный счет, Дата выдачи, Выдано (checkbox).
    `smt-table input` tartibi: 0 «Выдано» sarlavha checkbox'i, keyin qator: 1 Сотрудник, 2 Сумма, 3 Примечание,
    4 Расчетный счет, 5 Дата выдачи, 6 Выдано.
  «Сохранить» → «Сохранить выплата?»; «Завершить» → «Завершить выплата?»; «Да» dan keyin forma yopiladi.
  Сумма > Задолженность: faqat qizil ramka; «Сохранить» → «Ошибка … check violated[amount > 0] amount=0» (BUG-194).
  Ro'yxat qatori amallari: Просмотреть / Статус / Проводки.
  View: /a2/anor/mpr/payment_view?payment_id=<ИД>; «Изменить статус» → menyu (Завершена uchun: Черновик /
    Забронировано / Архив) → «В черновик выплата<Номер>» → «Да».
"""
import contextlib
import re

import allure
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import expect

from .kz_base_page import KassaBudget, KzListPage, num
from ..data import SMOKE

_EMP, _SUM, _NOTE, _ACC, _DATE, _ISSUED = 1, 2, 3, 4, 5, 6


class PaymentPage(KzListPage):
    PATH = "/a2/anor/mpr/payment_list"
    TITLE = "Выплаты"
    COLUMNS = tuple(SMOKE["pay"]["columns"])                      # CODE-056
    ADD_PATH = "/a2/anor/mpr/payment%2Badd?oper_type_id={oper_type_id}"
    ADVANCE_PATH = "/a2/anor/mpr/payment_advance%2Badd"
    VIEW_PATH = "/a2/anor/mpr/payment_view?payment_id={payment_id}"

    # ---- forma ochish --------------------------------------------------------------------------
    def open_add(self, oper_type_id: int) -> None:
        def reopen() -> None:
            self.goto(self.ADD_PATH.format(oper_type_id=oper_type_id), "main button[smtlefticon=plus]")

        reopen()
        self.expect_form("создани", reopen=reopen)      # CODE-043: xom sarlavha (M-7) → 1 qayta ochish

    def open_advance(self) -> None:
        self.goto(self.ADVANCE_PATH, "main button[smtlefticon=plus]")
        self.b.expect_form_open("Авансовый расчет")

    # ---- shapka --------------------------------------------------------------------------------
    def set_number(self, nom: str) -> None:
        self.b.input(label="Номер", value=nom)

    def set_kassa(self, name: str, reopen=None) -> None:
        """Касса tanlash (CODE-011). Jonli trace (12.11.2026, E2E-B 04): variant bosilgach Касса control'i qayta
        chiziladi va ba'zan INPUT umuman yo'qoladi (faqat «Касса *» yorlig'i qoladi, «Округление» chiqadi) — shu
        holat blur'gacha davom etadi (probe: «Примечание» bosilsa input qiymat bilan qaytadi). Shuning uchun:
          1) input 30 s kutiladi; tanlangach input yo'q bo'lsa — blur; qiymat 30 s kutiladi;
          2) tiklanmasa — `reopen()` (formani qayta ochib, oldingi maydonlarni to'ldiradi; hali hech narsa
             saqlanmagan, takror yozuv bo'lmaydi) va 1 marta qayta urinadi. Har urinish print + Allure.
        Oxirida RuntimeError (tayyorlash xatosi, bug assert'i emas)."""
        attempts = 2 if reopen else 1
        for attempt in range(1, attempts + 1):
            box = self.b.control("Касса").locator("input").first
            try:
                box.click(timeout=30_000)
                box.fill(name)
                opt = self.page.locator(".cdk-overlay-pane").last.locator("li").filter(has_text=name).first
                expect(opt).to_be_visible(timeout=20_000)
                self.b.click_option(opt)
                self.page.wait_for_timeout(800)      # TODO: sabab — Касса inputi tanlovdan keyin qayta chiziladi (probe 12.11), hodisasi aniq emas
                if self.b.control("Касса").locator("input").count() == 0:
                    # Probe (12.11.2026, 4/4): tanlovdan keyin input fokus boshqa maydonga o'tmaguncha chizilmaydi —
                    # «Примечание» bosiladi (blur; qiymat o'zgarmaydi).
                    self.b.control("Примечание").locator("textarea, input").first.click()
                    self.page.wait_for_timeout(800)
                expect(box).to_have_value(name, timeout=30_000)
                return
            except (AssertionError, PlaywrightTimeout) as e:
                state = "input yo'q" if self.b.control("Касса").locator("input").count() == 0 else "input bor"
                msg = f"[kz] Касса «{name}»: {attempt}-urinish muvaffaqiyatsiz ({state}, url={self.page.url})"
                print(msg)
                allure.attach(f"{msg}\n{e}", name=f"Касса urinish {attempt}", attachment_type=allure.attachment_type.TEXT)
                if attempt == attempts:
                    raise RuntimeError(f"Tayyorlash: Касса «{name}» tanlanmadi ({attempts} urinish, {state}): {e}") from e
                reopen()

    def open_header(self, kassa: str, oper_type_id: int | None = None, nom: str | None = None,
                    advance: bool = False) -> None:
        """Forma ochish + Номер + Касса (CODE-011): Касса tiklanmasa forma qayta ochilib, Номер qayta yoziladi."""
        def reopen() -> None:
            self.open_advance() if advance else self.open_add(oper_type_id)
            if nom is not None:
                self.set_number(nom)
        reopen()
        self.set_kassa(kassa, reopen=reopen)

    # ---- qator ---------------------------------------------------------------------------------
    # Bir nechta qator (CODE-013, jonli 13.11.2026): har qatorda 6 input, 0-input — «Выдано» sarlavha checkbox'i.
    _ROW_INPUTS = 6

    def _input(self, field: int, row: int = 0):
        return self.page.locator("smt-table input").nth(1 + row * self._ROW_INPUTS + field - 1)

    def _row(self, row: int = 0):
        return self.page.locator("smt-table smt-table-row.smt-data-row").nth(row)

    def _cell_text(self, header: str, row: int = 0) -> str:
        headers = [h.strip() for h in self.page.locator("smt-table smt-cell-header").all_inner_texts()]
        return self._row(row).locator("div.smt-cell").nth(headers.index(header)).inner_text().strip()

    def add_row(self, employee: str, wait_debt: bool = True) -> int:
        """«+» → yangi qatorga xodim. Qaytaradi: qator indeksi (0 dan).
        wait_debt=False (CODE-025, BUG-213 sharti): Задолженность yuklanishini KUTMASDAN qaytadi."""
        # Bo'sh jadvalda ham smt-data-row bo'lishi mumkin (Расчет formasida bor) — qator soni inputlardan.
        row = max(self.page.locator("smt-table input").count() - 1, 0) // self._ROW_INPUTS
        self.page.locator("main button[smtlefticon=plus]").first.click()
        cell = self._input(_EMP, row)
        expect(cell).to_be_visible(timeout=10_000)
        cell.click()
        cell.fill(employee)
        opt = self.page.locator(".cdk-overlay-pane").last.locator("li").filter(has_text=employee).first
        expect(opt).to_be_visible(timeout=20_000)
        self.b.click_option(opt)
        expect(cell).to_have_value(employee, timeout=10_000)
        if wait_debt:
            self.settle()      # CODE-038: 2 s o'rniga — Задолженность so'rovi (get_employee) javobi
        return row

    @contextlib.contextmanager
    def debt_held(self):
        """BUG-213 sharti (CODE-032, COWORK-014): blok ichida xodim tanlansa, «Задолженность»ni olib keladigan
        `payment+add:get_employee` so'rovi USHLAB turiladi — Сумма Задолженность yuklanmasdan yoziladi. Blokdan chiqishda
        so'rov qo'yib yuboriladi (o'zgartirilmaydi). Beradi: ushlangan so'rovlar ro'yxati (bo'sh — shart bajarilmadi).
        Jonli (16.11.2026): so'rov xodim tanlangach ~0,3 s da javob beradi — ushlanmasa Сумма'dan oldin yetib kelishi mumkin."""
        held: list = []
        pattern = re.compile(r"payment\+add:get_employee")
        self.net.ignore.append(pattern)      # ushlab turilgan so'rov settle() ni to'xtatib qo'ymasin

        def hold(route) -> None:
            held.append(route)

        self.page.route(pattern, hold)
        try:
            yield held
        finally:
            for route in list(held):          # avval qo'yib yuboriladi: unroute ushlangan so'rovni o'zi yakunlaydi
                route.continue_()
            self.page.unroute(pattern, hold)
            self.net.ignore.remove(pattern)

    def debt(self, row: int = 0) -> float:
        """Qatordagi «Задолженность» (Выплата formasi)."""
        return num(self._cell_text("Задолженность", row))

    def set_amount(self, amount: int | float, row: int = 0, focus_pause_ms: int = 0) -> None:
        """focus_pause_ms (CODE-080, BUG-223): «Рассчитать» dan keyin katak fokusda qayta chiziladi va darhol yozilgan
        qiymat ustidan eski qiymat qaytadi (run 20261126-1436: 200 000 → 50 500); probe'da 300 ms pauza bilan to'g'ri."""
        cell = self._input(_SUM, row)
        cell.click()
        if focus_pause_ms:
            self.page.wait_for_timeout(focus_pause_ms)      # TODO: sabab — fokusdagi qayta chizish hodisasi topilmadi
        cell.press("ControlOrMeta+A")
        cell.fill(str(int(amount)))
        cell.press("Tab")
        self.settle(quiet_ms=200)      # CODE-038: 0,8 s o'rniga

    def amount_value(self, row: int = 0) -> float:
        return num(self._input(_SUM, row).input_value())

    def set_issued(self, date_str: str, row: int = 0) -> None:
        """«Выдано» ✓ + «Дата выдачи» (Выдано bo'lsa Дата выдачи majburiy — T18_javob_3 kuzatuvi).
        CODE-055: shard kassasi qoldig'i (KassaBudget, S0 da tekshirilmaydi) qatordagi Сумма uchun yetmasa — RuntimeError
        (hech narsa saqlanmagan, forma ochiq qoladi)."""
        KassaBudget.spend(self.amount_value(row))
        d = self._input(_DATE, row)
        d.click()
        d.fill(date_str)
        d.press("Tab")
        cb = self._input(_ISSUED, row)
        if not cb.is_checked():
            # yashirin (sr-only) input — «Выдано» katagidagi ko'rinadigan checkbox bosiladi
            headers = [h.strip() for h in self.page.locator("smt-table smt-cell-header").all_inner_texts()]
            cell = self._row(row).locator("div.smt-cell").nth(headers.index("Выдано"))
            cell.locator("[role=checkbox], label, span").first.click()      # CODE-043: 0,4 s olib tashlandi — expect kutadi
        expect(cb).to_be_checked(timeout=5_000)

    def calculate(self) -> str | None:
        """CODE-080 (BUG-223, BUG-213 varianti): toolbar «Рассчитать» (tasdiqsiz). Qaytaradi: xato oynasi matni yoki None."""
        self.b.click_button("Рассчитать")
        self.settle()
        return self.error_dialog_text()

    def set_rounding(self, option: str) -> None:
        """Shapka «Округление» (smt-select) → `option` (masalan «#000.000000»)."""
        self.b.select("Округление", option, exact=True)
        self.settle(quiet_ms=200)

    def rounding_options(self) -> list[str]:
        """«Округление» variantlari (tanlanmaydi, Escape bilan yopiladi)."""
        self.b.control("Округление").locator("smt-select-trigger").first.click()
        pane = self.page.locator(".cdk-overlay-pane").last
        expect(pane.locator("li, [role=option]").first).to_be_visible(timeout=10_000)
        out = [t.strip() for t in pane.locator("li, [role=option]").all_inner_texts() if t.strip()]
        self.page.keyboard.press("Escape")
        self.page.wait_for_timeout(300)
        return out

    def rounding(self) -> str:
        return " ".join(self.b.control("Округление").locator("smt-select-trigger").first.inner_text().split())

    def rounding_default(self, oper_type_id: int) -> str:
        """Yangi Выплата formasidagi standart «Округление» (forma saqlanmasdan yopiladi). Kashfiyot 22.11 (ux): standart
        oxirgi tanlovga o'zgarishi mumkin — CODE-080 testlari oxirida shu bilan tekshiriladi."""
        self.open_add(oper_type_id)
        value = self.rounding()
        self.b.click_button("Закрыть")
        self.settle()
        return value

    def amount_invalid(self, row: int = 0) -> bool:
        """Сумма katagi xato holatida (qizil ramka: ng-invalid / aria-invalid / *-error-* klassi)."""
        cell = self._input(_SUM, row)
        return bool(cell.evaluate(
            "e => { for (let n = e; n && n.tagName !== 'SMT-TABLE-ROW'; n = n.parentElement) {"
            " if (n.classList && (n.classList.contains('ng-invalid') || n.getAttribute('aria-invalid') === 'true' ||"
            " /(^|\\s)(border|outline)-error-\\d+/.test(n.className.toString()))) return true; } return false; }"))

    # ---- amallar -------------------------------------------------------------------------------
    def _act(self, button: str) -> str | None:
        form_url = self.page.url
        self.b.click_button(button)
        self.wait_dialog_or_left(form_url)      # CODE-038: 0,8 s o'rniga — tasdiq yoki xato oynasi
        err = self.error_dialog_text()
        if err:
            return err
        self.confirm("Да")
        return self.wait_left_form(form_url)

    def save(self) -> str | None:
        """«Сохранить» → «Да». Qaytaradi: xato matni yoki None (saqlandi, forma yopildi)."""
        return self._act("Сохранить")

    def reserve(self) -> str | None:
        """«Забронировать» → «Да» (faqat Выплата). Qaytaradi: xato matni yoki None."""
        return self._act("Забронировать")

    def complete(self) -> str | None:
        """«Завершить» → «Да». Qaytaradi: xato matni yoki None."""
        return self._act("Завершить")

    def find_id(self, nom: str) -> int:
        """Ro'yxatda Номер bo'yicha topib, «Просмотреть» orqali payment_id ni oladi."""
        self.open()
        self.select_list_row(nom)
        self.b.click_button("Просмотреть")
        self.page.wait_for_url(re.compile(r"payment_id=\d+"), timeout=30_000)
        return int(re.search(r"payment_id=(\d+)", self.page.url).group(1))

    def create(self, *, advance: bool, oper_type_id: int | None, nom: str, kassa: str, employee: str,
               amount: int, issued_date: str | None) -> int:
        """Аванс yoki Выплата: bitta qator → «Завершить». issued_date=None — Выдано qo'yilmaydi.
        Ko'rishda tekshiriladi: Статус = Завершена, Оплачено = summa (Выдано) yoki 0.
        Xato (masalan kassada mablag' yetishmasa) → RuntimeError (tayyorlash xatosi). Qaytaradi: payment_id."""
        self.open_header(kassa, oper_type_id, nom, advance)
        self.add_row(employee)
        self.set_amount(amount)
        if issued_date:
            self.set_issued(issued_date)
        err = self.complete()
        if err is not None:
            raise RuntimeError(f"Tayyorlash: {nom} «Завершить» xatosi: {err}")
        payment_id = self.find_id(nom)
        self.open_view(payment_id)
        paid, status = num(self.view_value("Оплачено")), self.view_value("Статус")
        want = amount if issued_date else 0
        if paid != want or status != "Завершена":
            raise RuntimeError(f"Tayyorlash: {nom} holati Статус={status!r}, Оплачено={paid:,.0f} (kutilgan Завершена, {want:,})")
        return payment_id

    def list_status(self, nom: str, status: str) -> str:
        """Ro'yxat: qator → «Статус» → `status` → tasdiq «Да» (TC-KDR-PAY-007). Qaytaradi: tasdiq matni.
        Xato oynasi → RuntimeError (tayyorlash/UI)."""
        self.list_actions(nom)
        self.b.click_button("Статус")
        self.page.get_by_role("menuitem", name=status, exact=True).click()
        text = self.confirm("Да")
        self.settle()      # CODE-038: 2 s o'rniga — holat so'rovi va ro'yxat yangilanishi
        err = self.error_dialog_text()
        if err:
            raise RuntimeError(f"«{nom}» status «{status}» xatosi: {err}")
        return text

    def list_status_result(self, nom: str, status: str) -> str | None:
        """Ro'yxat: qator → «Статус» → `status` → (tasdiq bo'lsa «Да»). Qaytaradi: xato oynasi matni yoki None
        (xatosiz o'tdi). CODE-018 (BUG-209): bloklanishi kutilgan holat uchun — xato RuntimeError emas, qiymat."""
        self.list_actions(nom)
        self.b.click_button("Статус")
        self.page.get_by_role("menuitem", name=status, exact=True).click()
        self.page.wait_for_timeout(1_000)
        err = self.error_dialog_text()
        if err:
            return err
        self.confirm("Да")
        for _ in range(10):
            self.page.wait_for_timeout(500)
            err = self.error_dialog_text()
            if err:
                return err
        return None

    # ---- CODE-023: tahrir / Задолженность ------------------------------------------------------
    def open_edit(self, nom: str) -> None:
        """Ro'yxat: qator → «Изменить» → payment%2Bedit (jonli 16.11.2026: Черновик uchun; title «<Вид> (изменение)»).
        Tugma yo'q → RuntimeError."""
        acts = self.list_actions(nom)
        if "Изменить" not in acts:
            raise RuntimeError(f"«{nom}»: «Изменить» yo'q, amallar {acts}")
        self.b.click_button("Изменить")
        # CODE-081: Аванс — payment_advance%2Bedit (TC-KDR-PAY-013)
        self.page.wait_for_url(re.compile(r"payment(_advance)?(%2B|\+)edit"), timeout=30_000)
        self.b.expect_form_open("изменени")
        expect(self.page.locator("smt-table input").nth(1)).to_be_visible(timeout=30_000)
        self.settle()      # CODE-038: 1,5 s o'rniga

    EDIT_PATH = "/a2/anor/mpr/payment%2Bedit?payment_id={payment_id}"

    def open_edit_id(self, payment_id: int) -> None:
        """Tahrir formasi ИД bo'yicha. Jonli (16.11.2026): Забронирована to'lovda ro'yxatda ham, ko'rishda ham «Изменить»
        yo'q (Просмотреть/Статус/Проводки; «Изменить статус» → Черновик/Завершено), lekin forma URL bilan ochiladi
        («<Вид> (изменение)», Сохранить/Забронировать/Завершить) — QAERR-006 Выплата varianti shu yo'ldan."""
        def reopen() -> None:
            self.goto(self.EDIT_PATH.format(payment_id=payment_id), "main button[smtlefticon=plus]")

        reopen()
        self.expect_form("изменени", reopen=reopen)      # CODE-043: xom sarlavha (M-7) → 1 qayta ochish
        expect(self.page.locator("smt-table input").nth(1)).to_be_visible(timeout=30_000)
        self.settle()      # CODE-038: 1,5 s o'rniga

    def set_note(self, text: str) -> None:
        """Shapka «Примечание» (jadvaldagi Примечание ustuni emas)."""
        box = self.b.control("Примечание").locator("textarea, input").first
        box.click()
        box.fill(text)
        box.press("Tab")
        self.page.wait_for_timeout(500)

    def save_answer(self, answer: str) -> tuple[str, str | None]:
        """«Сохранить» → tasdiq oynasi matni → `answer` («Да»/«Нет»). Qaytaradi: (tasdiq matni, xato yoki None).
        «Да» bo'lsa forma yopilishi kutiladi."""
        form_url = self.page.url
        self.b.click_button("Сохранить")
        self.page.wait_for_timeout(800)
        err = self.error_dialog_text()
        if err:
            return "", err
        text = self.confirm(answer)
        if answer != "Да":
            return text, None
        return text, self.wait_left_form(form_url)

    def status_menu(self, nom: str) -> list[str]:
        """Ro'yxat: qator → «Статус» → menyu bandlari (hech biri bosilmaydi, Escape bilan yopiladi)."""
        acts = self.list_actions(nom)
        if "Статус" not in acts:
            raise RuntimeError(f"«{nom}»: «Статус» yo'q, amallar {acts}")
        self.b.click_button("Статус")
        items = self.page.get_by_role("menuitem")
        expect(items.first).to_be_visible(timeout=10_000)
        out = [t.strip() for t in items.all_inner_texts() if t.strip()]
        self.page.keyboard.press("Escape")
        self.page.wait_for_timeout(500)
        return out

    def read_debt(self, oper_type_id: int, employee: str) -> float:
        """Yangi Выплата formasida xodim «Задолженность»'ini o'qiydi va formani SAQLAMASDAN yopadi (PAY-008 5-qadam)."""
        self.open_add(oper_type_id)
        self.add_row(employee)
        value = self.debt()
        self.b.click_button("Закрыть")
        self.settle()      # CODE-038: 1 s o'rniga
        return value

    # ---- ko'rish -------------------------------------------------------------------------------
    def open_view(self, payment_id: int) -> None:
        self.goto(self.VIEW_PATH.format(payment_id=payment_id), "main button:has-text('Изменить статус')")

    def view_value(self, label: str) -> str:
        return self.b.control(label).locator("input").first.input_value().strip()

    def change_status(self, payment_id: int, status: str) -> str:
        """Ko'rish → «Изменить статус» → status → tasdiq «Да». Qaytaradi: tasdiq oynasi matni."""
        self.open_view(payment_id)
        self.b.click_button("Изменить статус")
        self.page.get_by_role("menuitem", name=status, exact=True).click()
        text = self.confirm("Да")
        self.settle()      # CODE-038: 2 s o'rniga
        err = self.error_dialog_text()
        if err:
            raise RuntimeError(f"Tayyorlash: status «{status}» xatosi: {err}")
        return text
