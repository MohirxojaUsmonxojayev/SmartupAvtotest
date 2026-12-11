"""
Отделы — a2 (CODE-023, QAERR-T18-029). Ro'yxat: /a2/anor/mhr/division_list, title «Отделы».

Jonli tasdiqlangan (mohir@xan, Toshkent, 16.11.2026, saqlamasdan):
  Create: «Создать» → /a2/anor/mhr/division%2Badd, title «Отдел (создание)».
    Maydonlar: Код, Название *, Группа отделов, Родительский отдел, Дата открытия *, Дата закрытия.
    Tugmalar: Сохранить / Закрыть.
  Ro'yxat ustunlari: Код, Название, Группа отделов, …, Статус, …, ИД, …
  Xodim formasida Отдел — tree-select (ildiz bo'limlar: ERP, QA-DIV-1, QA_T18_Otdel).

Qoida: faqat O'Z «QA-KZ-» bo'limi yaratiladi (doimiy, run'lar o'rtasida qayta ishlatiladi — yig'ilmaydi);
begona bo'lim o'zgartirilmaydi, o'chirilmaydi.
"""
import datetime

from .kz_base_page import KzListPage, OWN_PREFIX


class DivisionPage(KzListPage):
    PATH = "/a2/anor/mhr/division_list"
    TITLE = "Отделы"
    ADD_PATH = "/a2/anor/mhr/division%2Badd"

    def exists(self, name: str) -> bool:
        self.open()
        self.search(name)      # CODE-043: javobga bog'langan
        rows = self.page.locator("smt-data-table .smt-data-row").filter(has_text=name)
        return any(name in [c.strip() for c in r.locator("div.smt-cell").all_inner_texts()] for r in rows.all())

    def ensure(self, name: str, code: str, prefix: str = OWN_PREFIX) -> bool:
        """O'z bo'limi bo'lmasa yaratadi. Qaytaradi: True — yangi yaratildi, False — avvaldan bor.
        Xato → RuntimeError (tayyorlash)."""
        if not name.startswith(prefix):
            raise PermissionError(f"Faqat «{prefix}» bo'lim yaratiladi: {name!r}")
        if self.exists(name):
            return False
        self.goto(self.ADD_PATH, "smt-control label:has-text('Название')")
        self.b.input(label="Код", value=code)
        self.b.input(label="Название", value=name)
        opened = self.b.control("Дата открытия").locator("input").first
        if not opened.input_value().strip():
            opened.click()
            opened.fill(f"{datetime.date.today():%d.%m.%Y}")
            opened.press("Tab")
        err = self.submit("Сохранить")
        if err is not None:
            raise RuntimeError(f"Tayyorlash: bo'lim «{name}» saqlanmadi: {err}")
        for attempt in range(1, 4):
            if self.exists(name):
                return True
            self.page.wait_for_timeout(1_500 * attempt)
        raise RuntimeError(f"Tayyorlash: bo'lim «{name}» saqlangach ro'yxatda yo'q")
