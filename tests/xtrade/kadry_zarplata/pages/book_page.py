"""
Расчеты зарплаты — a2 (TC-KDR-BOK-*). Ro'yxat: /a2/anor/mpr/book_list, title «Расчеты зарплаты».

Jonli tasdiqlangan (mohir@xan, Toshkent, 10.11.2026):
  Create: /a2/anor/mpr/book%2Badd?oper_type_id=<ИД> (DIQQAT: «+» → %2B; xom «+» bilan sahifa bo'sh qoladi),
    title «<Вид начисления> (создание)». Shapka: Месяц (picker: «янв.»…«дек.»; default — o'tgan oy),
    Дата*, Номер, Название, Отдел, Валюта; o'qiladigan: Начислено, Удержано, НДФЛ, ИНПС, ЕСП.
    Jadval (smt-table): «+» = main button[smtlefticon=plus]; qator inputlari tartibi:
    0 Сотрудник (data-select), 1 Начисление (readonly), 2 Начислено, 3 К выплате, 4 НДФЛ, 5 ИНПС, 6 ЕСП.
    Tablar: Начисления / Удержания (qator: Сотрудник, Удержание, Удержано).
  «Сохранить» → «Сохранить расчет зарплаты?» → «Да»; «Провести» → «Провести?» → «Да»; ikkalasidan keyin
    forma yopiladi (dashboard'ga o'tadi). O'tkazilgan hujjat tahririda qo'shimcha «Отменить» tugmasi bor.
  Edit: /a2/anor/mpr/book%2Bedit?book_id=<ИД>, title «<Вид> (изменение)».
  View: /a2/anor/mpr/book_view?book_id=<ИД>, title «Расчет зарплаты (просмотр)»; tablar Основная информация /
    Операции (jadval: Сотрудник, Тип операции, Сумма, Сумма в базовой валюте, Вид операции) / История изменений.
  Ro'yxat qatori amallari: Просмотр / Изменить / Провести / Удалить. Ro'yxat ustunlarida «ИД» bor.
  O'chirish (CODE-010): «Удалить» → «Удалить расчет зарплаты <Номер>?» → «Да» (faqat Проведено = Нет).
"""
import contextlib
import datetime
import re

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import expect

from .kz_base_page import KzListPage, num, OWN_PREFIX
from ..data import SMOKE

MONTHS = ["янв.", "февр.", "март", "апр.", "май", "июнь", "июль", "авг.", "сент.", "окт.", "нояб.", "дек."]
ROW_FIELDS = 7  # bitta qatordagi input soni
MAX_YEAR_STEPS = 10  # picker'da yil strelkasini bosish chegarasi


def pick_month(page, box, month: int, year: int | None = None) -> None:
    """«Месяц» smt-date-picker (hisob formasi va REP hisobot, CODE-016): `month` 1..12, `year` (default — joriy yil).
    Jonli (14.11.2026): picker TANLANGAN qiymat yilida ochiladi (hisob formasida default — o'tgan oy, yanvarda —
    o'tgan yil dekabri), shuning uchun yil har doim strelka (chevron-left/right) bilan aniq o'rnatiladi."""
    year = year or datetime.date.today().year
    box.click()
    ov = page.locator("[data-testid=smt-date-picker-overlay]").last
    expect(ov).to_be_visible(timeout=10_000)
    for _ in range(MAX_YEAR_STEPS):
        shown = int(ov.locator("span").first.inner_text().strip())
        if shown == year:
            break
        side = "left" if shown > year else "right"
        ov.locator(f"smt-icon[key=chevron-{side}]").locator("xpath=ancestor::button[1]").click()
        page.wait_for_timeout(300)
    else:
        raise RuntimeError(f"Месяц picker: {year} yiliga o'tib bo'lmadi (ko'rinayotgani {shown})")
    ov.locator("[data-testid=smt-month-picker-cell]").get_by_text(MONTHS[month - 1], exact=True).click()
    for _ in range(60):      # CODE-043: 0,5 s o'rniga — tanlangan oy maydonga yozilishi (≤ 3 s)
        if str(year) in box.input_value():
            break
        page.wait_for_timeout(50)
    value = box.input_value()
    if str(year) not in value:
        raise RuntimeError(f"Месяц: {MONTHS[month - 1]} {year} tanlandi, maydonda {value!r}")


class BookPage(KzListPage):
    PATH = "/a2/anor/mpr/book_list"
    TITLE = "Расчеты зарплаты"
    COLUMNS = tuple(SMOKE["bok"]["columns"])                      # CODE-056: list_row ready="Валюта"
    ADD_PATH = "/a2/anor/mpr/book%2Badd?oper_type_id={oper_type_id}"
    EDIT_PATH = "/a2/anor/mpr/book%2Bedit?book_id={book_id}"
    VIEW_PATH = "/a2/anor/mpr/book_view?book_id={book_id}"

    # ---- forma ---------------------------------------------------------------------------------
    def _tab_ready(self, timeout: int) -> bool:
        """«Начисления» tab'i ko'rindimi (forma to'liq chizilgani belgisi)."""
        try:
            self.page.get_by_role("tab", name="Начисления").first.wait_for(state="visible", timeout=timeout)
        except PlaywrightTimeout:
            return False
        return True

    def open_add(self, oper_type_id: int) -> None:
        """Yaratish formasi. CODE-031: forma «Начисления» tab'i chiqqanda tayyor hisoblanadi; chiqmasa forma 1 marta
        qayta ochiladi (hali hech narsa kiritilmagan), baribir yo'q — RuntimeError (muhit, bug emas)."""
        for attempt in (1, 2):
            def reopen() -> None:
                self.goto(self.ADD_PATH.format(oper_type_id=oper_type_id), "main button[smtlefticon=plus]")

            reopen()
            self.expect_form("создани", reopen=reopen)      # CODE-043: xom sarlavha (M-7) → 1 qayta ochish
            if self._tab_ready(20_000):
                return
            print(f"[kz] Расчет formasi: «Начисления» tab'i 20 s da chiqmadi ({attempt}-ochish)")
        raise RuntimeError("Muhit xatosi (Расчет зарплаты formasi): «Начисления» tab'i 2 ochishda ham chiqmadi (timeout)")

    def open_edit(self, book_id: int) -> None:
        """Tahrir formasi. CODE-043 (M-7, e2e_02_oklad 17.11.2026): sarlavha tarjimasiz («… (edit)») chiqsa forma
        1 marta qayta ochiladi; baribir xom — RuntimeError «M-7: i18n yuklanmadi»."""
        def reopen() -> None:
            self.goto(self.EDIT_PATH.format(book_id=book_id), "smt-table input")

        reopen()
        self.expect_form("изменени", reopen=reopen)

    def set_month(self, month: int, year: int | None = None) -> None:
        """Месяц picker: `month` 1..12, `year` (default — joriy yil)."""
        pick_month(self.page, self.b.control("Месяц").locator("input").first, month, year)

    def fill_header(self, month: int, name: str, year: int | None = None) -> None:
        self.set_month(month, year)
        self.b.input(label="Номер", value=name)
        self.b.input(label="Название", value=name)

    def _cell(self, field: int, row: int = 0):
        return self.page.locator("smt-table input").nth(row * ROW_FIELDS + field)

    def add_row(self) -> None:
        # Tab elementiga bog'langan kutish (CODE-031): yo'q bo'lsa Playwright 30 s Timeout emas — aniq muhit xatosi.
        if not self._tab_ready(20_000):
            raise RuntimeError("Muhit xatosi (Расчет зарплаты formasi): «Начисления» tab'i chiqmadi (timeout) — "
                               f"qator qo'shib bo'lmadi, URL {self.page.url}")
        self.page.get_by_role("tab", name="Начисления").click()
        self.page.locator("main button[smtlefticon=plus]").first.click()
        expect(self._cell(0)).to_be_visible(timeout=10_000)

    def set_employee(self, name: str, row: int = 0) -> None:
        cell = self._cell(0, row)
        cell.click()
        cell.fill(name)
        opt = self.page.locator(".cdk-overlay-pane").last.locator("li").filter(has_text=name).first
        expect(opt).to_be_visible(timeout=20_000)
        self.b.click_option(opt)
        expect(cell).to_have_value(name, timeout=10_000)
        self.settle()      # CODE-038: 1 s o'rniga

    def set_accrued(self, amount: int, row: int = 0) -> None:
        cell = self._cell(2, row)
        cell.click()
        cell.press("ControlOrMeta+A")
        cell.fill(str(amount))
        cell.press("Tab")
        self.settle()      # CODE-038: 1,5 s o'rniga — qayta hisob (calc_amount) javoblari

    @contextlib.contextmanager
    def calc_held(self):
        """BUG-212 sharti (CODE-034): blok ichida Начислено o'zgarsa, qayta hisoblash so'rovlari
        (`book+add:calc_amount` / `book+edit:calc_amount`) USHLAB turiladi — «Сохранить» qayta hisob tugamasdan
        bosiladi. Blokdan chiqishda so'rovlar qo'yib yuboriladi (o'zgartirilmaydi). Beradi: ushlangan so'rovlar.
        Jonli (16.11.2026 probe): Tab'dan keyin 2 ta so'rov ketadi (amount=<yangi>, net_amount=<eski К выплате>),
        javoblari ~0,3 s da — ushlanmasa natija ularning kelish tartibiga bog'liq (poyga)."""
        held: list = []
        pattern = re.compile(r"book\+(add|edit):calc_amount")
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

    def set_accrued_fast(self, amount: int, row: int = 0) -> None:
        """BUG-212 sharti (CODE-025): Начислено → Tab, so'ng KUTMASDAN qaytadi (keyingi tugma darhol bosiladi).
        BUG-195 dan farqi: u yerda katakdan chiqilmaydi (type_accrued_no_blur), bu yerda Tab bilan chiqiladi."""
        cell = self._cell(2, row)
        cell.click()
        cell.press("ControlOrMeta+A")
        cell.fill(str(amount))
        cell.press("Tab")

    def add_line(self, employee: str, amount: int) -> int:
        """«+» → yangi qator: xodim, keyin Начислено (Tab bilan — BUG-191/195 chetlab). Qaytaradi: qator indeksi."""
        # Bo'sh jadvalda ham bitta smt-data-row bor (jonli, 13.11.2026) — qator soni inputlardan olinadi.
        row = self._stable_inputs() // ROW_FIELDS
        self.page.locator("main button[smtlefticon=plus]").first.click()
        expect(self._cell(0, row)).to_be_visible(timeout=10_000)
        self.set_employee(employee, row)
        self.set_accrued(amount, row)
        return row

    def delete_line(self, row: int) -> None:
        """Начисления qatorini o'ng tomondagi savatcha bilan o'chiradi (jonli, 13.11.2026: col-key «_remove»)."""
        before = self._stable_inputs()
        self.page.locator("smt-table div.smt-cell[data-smt-col-key=_remove] button").nth(row).click()
        self.page.wait_for_timeout(800)
        if self.page.locator("[role=dialog]:visible").count():
            self.confirm("Да")
        expect(self.page.locator("smt-table input")).to_have_count(before - ROW_FIELDS, timeout=10_000)
        self.page.wait_for_timeout(1_000)

    def _stable_inputs(self) -> int:
        """Начисления tabiga o'tib, jadval inputlari soni barqarorlashguncha kutadi (tab almashganda jadval qismlab
        chiziladi — jonli, 13.11.2026: 21 o'rniga 9 o'qildi)."""
        self.page.get_by_role("tab", name="Начисления").click()
        prev = -1
        for _ in range(20):
            self.page.wait_for_timeout(500)
            cur = self.page.locator("smt-table input").count()
            if cur == prev and cur % ROW_FIELDS == 0:
                return cur
            prev = cur
        raise RuntimeError(f"Начисления jadvali barqarorlashmadi (input soni {prev})")

    def lines(self, full: bool = False) -> list[dict]:
        """Начисления qatorlari: [{employee, accrued, to_pay, ndfl}] (+ inps, esp — full=True)."""
        self._stable_inputs()
        vals = [i.input_value() for i in self.page.locator("smt-table input").all()]
        out = []
        for i in range(0, len(vals) - ROW_FIELDS + 1, ROW_FIELDS):
            line = {"employee": vals[i], "accrued": num(vals[i + 2]), "to_pay": num(vals[i + 3]), "ndfl": num(vals[i + 4])}
            if full:
                line.update(inps=num(vals[i + 5]), esp=num(vals[i + 6]))
            out.append(line)
        return out

    def list_post_action(self, name: str, action: str) -> tuple[list[str], str]:
        """Ro'yxat: qator → «Провести» / «Отменить» → tasdiq «Да». Qaytaradi: (bosishdan oldingi qator amallari,
        tasdiq matni). Tugma yo'q yoki xato oynasi → RuntimeError."""
        acts = self.list_actions(name)
        if action not in acts:
            raise RuntimeError(f"«{name}»: «{action}» tugmasi yo'q, amallar {acts}")
        self.b.click_button(action)
        text = self.confirm("Да")
        self.settle()      # CODE-038: 2 s o'rniga — o'tkazish so'rovi va ro'yxat yangilanishi
        err = self.error_dialog_text()
        if err:
            raise RuntimeError(f"«{name}» «{action}» xatosi: {err}")
        return acts, text

    def type_accrued_no_blur(self, amount: int, row: int = 0) -> None:
        """BUG-195 sharti: Начислено ni klaviaturada harfma-harf yozadi (`press_sequentially`), Tab/blur YO'Q —
        katakdan chiqmasdan keyingi tugma («Сохранить»/«Провести») bosiladi. `fill()` ishlatilmaydi."""
        cell = self._cell(2, row)
        cell.click()
        cell.press("ControlOrMeta+A")
        cell.press("Backspace")
        cell.press_sequentially(str(amount), delay=60)

    def header_value(self, label: str) -> float:
        """Shapka o'qiladigan maydoni (Начислено / Удержано / НДФЛ …)."""
        return num(self.b.control(label).locator("input").first.input_value())

    _DED_FIELDS = 3      # «Удержания» qatori: Сотрудник, Удержание, Удержано (jonli, 26.11.2026)

    def _deduction_inputs(self) -> int:
        """«Удержания» tabiga o'tib, jadval inputlari soni barqarorlashguncha kutadi (tab almashganda qismlab chiziladi)."""
        self.page.get_by_role("tab", name="Удержания").click()
        prev = -1
        for _ in range(20):
            self.page.wait_for_timeout(500)
            cur = self.page.locator("smt-table input").count()
            if cur == prev and cur % self._DED_FIELDS == 0:
                return cur
            prev = cur
        raise RuntimeError(f"Удержания jadvali barqarorlashmadi (input soni {prev})")

    def add_deduction(self, employee: str, deduction: str, amount: int) -> int:
        """CODE-080 (BUG-222): «Удержания» → «+» → Сотрудник, Удержание (data-select), Удержано → Tab; so'ng
        «Начисления» tabiga qaytadi. Jonli (26.11.2026): Удержания tabida faqat shu tab jadvali chiziladi, qatorda 3 input.
        Qaytaradi: qator indeksi."""
        row = self._deduction_inputs() // self._DED_FIELDS
        self.page.locator("main button[smtlefticon=plus]").first.click()
        cell = lambda f: self.page.locator("smt-table input").nth(row * self._DED_FIELDS + f)   # noqa: E731
        expect(cell(0)).to_be_visible(timeout=10_000)
        for field, text in ((0, employee), (1, deduction)):
            box = cell(field)
            box.click()
            box.fill(text)
            opt = self.page.locator(".cdk-overlay-pane").last.locator("li").filter(has_text=text).first
            expect(opt).to_be_visible(timeout=20_000)
            self.b.click_option(opt)
            expect(box).to_have_value(text, timeout=10_000)
            self.settle()
        box = cell(2)
        box.click()
        box.press("ControlOrMeta+A")
        box.fill(str(amount))
        box.press("Tab")
        self.settle()      # qayta hisob javoblari (shapka «Удержано»)
        self.page.get_by_role("tab", name="Начисления").click()
        self.settle(quiet_ms=200)
        return row

    def deductions(self) -> list[dict]:
        """«Удержания» tabi qatorlari: [{employee, type, amount}]."""
        self.page.get_by_role("tab", name="Удержания").click()
        self.settle(quiet_ms=200)      # CODE-043: 1 s o'rniga (quyidagi sikl jadval barqarorligini kutadi)
        prev = -1
        for _ in range(10):   # CODE-013: tab almashganda jadval qismlab chiziladi — soni barqarorlashguncha
            cur = self.page.locator("smt-table input").count()
            if cur == prev:
                break
            prev = cur
            self.page.wait_for_timeout(500)
        vals = [i.input_value() for i in self.page.locator("smt-table input").all()]
        self.page.get_by_role("tab", name="Начисления").click()
        return [{"employee": vals[i], "type": vals[i + 1], "amount": num(vals[i + 2])}
                for i in range(0, len(vals) - 2, 3)]

    # ---- amallar -------------------------------------------------------------------------------
    def save(self) -> str:
        """«Сохранить» → tasdiq → «Да». Qaytaradi: tasdiq oynasi matni. Xato bo'lsa — RuntimeError."""
        form_url = self.page.url
        self.b.click_button("Сохранить")
        text = self.confirm("Да")
        err = self.wait_left_form(form_url)
        if err is not None:
            raise RuntimeError(f"Расчет зарплаты saqlanmadi: {err}")
        return text

    def post(self) -> str | None:
        """Ochiq formadan «Провести» → «Провести?» → «Да». Qaytaradi: xato matni yoki None (o'tkazildi)."""
        form_url = self.page.url
        # CODE-060 (REP-004, 18.11 S1): «Провести» qat'iy 5 s (click_button expect) da chiqmadi — forma tayyor bo'lishini
        # kutish (CODE-038 usuli): server so'rovlari tinchishi + tugma ko'rinishi 30 s gacha; chiqmasa — RuntimeError.
        self.settle()
        btn = self.page.get_by_role("button", name="Провести", exact=True).first
        try:
            btn.wait_for(state="visible", timeout=30_000)
        except PlaywrightTimeout as e:
            raise RuntimeError(f"Tayyorlash: forma tayyor emas — «Провести» tugmasi 30 s da chiqmadi "
                               f"(url={self.page.url})") from e
        self.b.click_button("Провести")
        self.confirm("Да")
        return self.wait_left_form(form_url)

    def find_id(self, name: str) -> int:
        """Ro'yxatda nom bo'yicha topib, «Просмотр» orqali book_id ni oladi."""
        self.open()
        self.select_list_row(name)
        self.b.click_button("Просмотр")
        self.page.wait_for_url(re.compile(r"book_id=\d+"), timeout=30_000)
        return int(re.search(r"book_id=(\d+)", self.page.url).group(1))

    def create_saved(self, oper_type_id: int, month: int, name: str, employee: str, amount: int,
                     employee_first: bool = True, year: int | None = None) -> int:
        """Bitta qatorli hisob yaratib saqlaydi (o'tkazmaydi). Qaytaradi: book_id."""
        self.open_add(oper_type_id)
        self.fill_header(month, name, year)
        self.add_row()
        if employee_first:
            self.set_employee(employee)
            self.set_accrued(amount)
        else:
            self.set_accrued(amount)
            self.set_employee(employee)
        self.save()
        return self.find_id(name)

    def create_posted(self, oper_type_id: int, month: int, name: str, employee: str, amount: int,
                      year: int | None = None) -> int:
        """Hisob yaratib saqlaydi va o'tkazadi. Xato → RuntimeError (tayyorlash). Qaytaradi: book_id."""
        book_id = self.create_saved(oper_type_id, month, name, employee, amount, year=year)
        self.open_edit(book_id)
        err = self.post()
        if err is not None:
            raise RuntimeError(f"Tayyorlash: {name} Provesti xatosi: {err}")
        return book_id

    def create_posted_lines(self, oper_type_id: int, month: int, name: str, lines: list[tuple[str, int]]) -> int:
        """Bir nechta qatorli hisob (xodim, Начислено — Tab bilan) → Сохранить → Провести. Xato → RuntimeError."""
        self.open_add(oper_type_id)
        self.fill_header(month, name)
        for employee, amount in lines:
            self.add_line(employee, amount)
        self.save()
        book_id = self.find_id(name)
        self.open_edit(book_id)
        err = self.post()
        if err is not None:
            raise RuntimeError(f"Tayyorlash: {name} Provesti xatosi: {err}")
        return book_id

    def delete_own(self, book_id: int, prefix: str = OWN_PREFIX) -> str:
        """O'z hisobini ИД bo'yicha o'chiradi (CODE-010, K-3): ko'rish → Номер `prefix` bilan boshlanishi shart →
        ro'yxatda Номер bo'yicha YAGONA qator → «Просмотр» bilan book_id tekshiruvi → «Удалить» → «Да» →
        qator yo'qolgani. Qaytaradi: Номер. Begona/topilmasa — PermissionError/RuntimeError."""
        self.open_view(book_id)
        nomer = self.view_value("Номер")
        if not nomer.startswith(prefix):
            raise PermissionError(f"book_id={book_id} Номер={nomer!r} — «{prefix}» emas, o'chirilmaydi")

        def pick() -> None:
            # CODE-021: ro'yxat kech chiziladi (E2E-07 da 1,5 s da 0 qator) — 3 marta, kutish ortib boradi.
            for attempt in range(1, 4):
                self.open()
                self.search(nomer)      # CODE-038: javobga bog'langan
                rows = self.page.locator("smt-data-table .smt-data-row").filter(has_text=nomer)
                if rows.count() == 1:
                    break
                print(f"[kz] hisob {book_id} «{nomer}»: tanlashda {rows.count()} qator ({attempt}-urinish)")
                self.page.wait_for_timeout(1_500 * attempt)   # faqat topilmasa — qayta urinish oralig'i
            if rows.count() != 1:
                raise RuntimeError(f"Ro'yxatda «{nomer}» qatori {rows.count()} ta (1 kutilgan, 3 urinish)")
            rows.first.get_by_text(nomer, exact=True).first.click()
            self.wait_row_selected(rows.first)      # CODE-038: 0,8 s o'rniga

        pick()
        self.b.click_button("Просмотр")
        self.page.wait_for_url(re.compile(r"book_id=\d+"), timeout=30_000)
        got = int(re.search(r"book_id=(\d+)", self.page.url).group(1))
        if got != book_id:
            raise RuntimeError(f"«{nomer}» qatori book_id={got}, kutilgan {book_id} — o'chirilmaydi")
        pick()
        self.b.click_button("Удалить")
        text = self.confirm("Да")
        self.settle()      # CODE-038: 1,5 s o'rniga
        err = self.error_dialog_text()
        if err:
            raise RuntimeError(f"Hisob {book_id} «{nomer}» o'chirilmadi: {err} (dialog: {text!r})")
        # CODE-011: ro'yxat o'chirishdan keyin kech yangilanadi (run'da 1,5 s yetmadi) — 3 marta qayta ochib tekshiriladi.
        for attempt in range(1, 4):
            self.open()
            self.search(nomer)      # CODE-038: javobga bog'langan
            left = self.page.locator("smt-data-table .smt-data-row").filter(has_text=nomer).count()
            if not left:
                return nomer
            print(f"[kz] hisob {book_id} «{nomer}»: {attempt}-tekshiruvda hali ro'yxatda — qayta ochiladi")
            self.page.wait_for_timeout(1_500 * attempt)   # faqat hali ko'rinsa — qayta urinish oralig'i
        raise RuntimeError(f"Hisob {book_id} «{nomer}» o'chirilgach ham ro'yxatda ({left}, 3 tekshiruv)")

    # ---- ko'rish -------------------------------------------------------------------------------
    def open_view(self, book_id: int) -> None:
        self.goto(self.VIEW_PATH.format(book_id=book_id), "main [role=tab]")
        expect(self.page).to_have_title(re.compile("просмотр"), timeout=30_000)

    def view_value(self, label: str) -> str:
        return self.b.control(label).locator("input").first.input_value().strip()

    def operations(self) -> list[dict]:
        """«Операции» tabi: [{employee, op_type, amount, kind}]."""
        self.page.get_by_role("tab", name="Операции").click()
        rows = self.page.locator("smt-data-table .smt-data-row")
        expect(rows.first).to_be_visible(timeout=20_000)
        self.settle(quiet_ms=200)      # CODE-043: 0,8 s o'rniga
        out = []
        for r in rows.all():
            # DIQQAT: smt-cell-content faqat oxirgi ustunni (Вид операции) o'raydi — qator matni
            # ustunlar bo'yicha qatorlarga bo'linadi (jonli, 10.11.2026: «Xodim | Вид | 150 000 | 150 000 | Начисление»).
            cells = [c.strip() for c in r.inner_text().split("\n") if c.strip()]
            if len(cells) != 5:
                raise RuntimeError(f"Операции qatori kutilmagan formatda ({len(cells)} ustun): {cells}")
            out.append({"employee": cells[0], "op_type": cells[1], "amount": num(cells[2]), "kind": cells[4]})
        return out
