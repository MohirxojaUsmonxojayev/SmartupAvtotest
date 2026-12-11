"""
CODE-018: KPI bonus chegarasi (TC-KDR-BON-005, QAERR-T18-026 / BUG-208) uchun umumiy yordamchi.

O'z QA-KZ КПЭ (Сумма заказов, joriy oy, faqat QA-KZ-AT-Shtat) + o'z bonus sozlamasi (Линейная 50–100 %) yaratiladi;
Цель SEKIN kiritiladi (BUG-196 chetlab, saqlangan Цель ko'rishda tekshiriladi) → Результат → «Обновить»
(Утвердить QILINMAYDI — K-3 qulfi). Факт — shtatning shu oydagi buyurtmalari (E2E-A 03 har run 10 000 qo'shadi),
shuning uchun Цель Факт'dan hisoblanadi: ulush p % uchun Цель = ceil(Факт·100/p) (Cowork: 1 000 000 → 1 333 334 /
2 040 817).
CODE-020 (Lead qarori): oxirida `cleanup()` — o'z bonus sozlamasi, keyin o'z КПЭ o'chiriladi (jonli 14.11.2026: Утвердить
qilinmagan sozlama/КПЭ ro'yxatdan «Удалить» → «Да» bilan o'chadi) — AT shtatda yozuvlar yig'ilmaydi. O'chirib bo'lmasa —
ogohlantirish (warnings + Allure) va `park()` (Цель juda katta → bonus 0); RuntimeError emas.
Факт = 0 (oy boshi, E2E-A 03 buyurtmasi hali yo'q) — pytest.skip (shart yo'q, muhit xatosi emas).
"""
import datetime
import math
import warnings

import allure
import pytest
from playwright.sync_api import TimeoutError as PlaywrightTimeout

from .data import AT, B05, KPI, names
from .pages.bonus_page import BonusPage
from .pages.kpi_plan_page import KpiPlanPage, month_label
from .pages.kz_base_page import num


class KpiBonus:
    def __init__(self, page, base: str, d: str, tag: str):
        self.kpi, self.bonus = KpiPlanPage(page, base), BonusPage(page, base)
        n = names(d, tag)
        self.kpi_name, self.bonus_name = n["kpi"], n["bonus"]
        t = datetime.date.today()
        self.month = month_label(t.year, t.month)
        self.plan_id: int | None = None
        self.setting_created = False

    def setup(self) -> None:
        """КПЭ (Цель B05.cel0) + bonus sozlamasi. Xato → RuntimeError/AssertionError create_setting'dan — tayyorlash."""
        self.plan_id, used = self.kpi.create(self.kpi_name, KPI["type"], [self.month], KPI["role"], AT["shtat"],
                                             B05["cel0"], "sekin")
        try:
            self.bonus.create_setting(self.bonus_name, KPI["role"], self.kpi_name, AT["shtat"], B05["bonus"],
                                      B05["min"], B05["max"])
        except AssertionError as e:   # create_setting E2E uchun AssertionError beradi — bu yerda tayyorlash
            raise RuntimeError(f"Tayyorlash: {e}") from e
        self.setting_created = True

    def measure(self, goal: int | None = None) -> dict:
        """(Цель = goal, sekin, ko'rishda tekshiriladi) → Результат → «Обновить» → KPI qatori sonlari:
        {cel, fact, pct (ekrandagi), pay, raw}."""
        if goal is not None:
            self.kpi.edit_goal(self.plan_id, AT["shtat"], goal, "sekin")
            saved = self.kpi.view_goal(self.plan_id, AT["shtat"])
            if saved != goal:   # BUG-196 tayyorlashga aralashmasin
                raise RuntimeError(f"Tayyorlash: Цель {goal:,} kiritildi, saqlangani {saved:,.0f}")
        d = self.bonus.result_detail(AT["shtat"], self.month, self.kpi_name, refresh=True)
        out = {"cel": num(d["Цель"]), "fact": num(d["Факт"]), "pct_text": d["Выполнение (%)"],
               "pct": num(d["Выполнение (%)"].replace("%", "")), "pay": num(d["Сумма бонуса к оплате"])}
        if goal is not None and out["cel"] != goal:
            raise RuntimeError(f"Tayyorlash: Результат «Обновить»dan keyin Цель {out['cel']:,.0f}, kutilgan {goal:,}")
        allure.attach(str({**out, "raw": d}), name=f"Результат (Цель {goal})", attachment_type=allure.attachment_type.TEXT)
        print(f"[KPI-bonus] Цель={out['cel']:,.0f} Факт={out['fact']:,.0f} Выполнение={out['pct_text']!r} "
              f"к оплате={out['pay']:,.0f}")
        return out

    def fact(self) -> float:
        f = self.measure()["fact"]
        if f <= 0:
            pytest.skip(f"Факт = 0 — oyning birinchi run'i ({AT['shtat']} {self.month}), E2E-A 03 dan keyin")
        return f

    @staticmethod
    def goal_for(fact: float, pct: float) -> int:
        """Ulush `pct` % uchun Цель: ceil(Факт·100/pct) — aniq ulush ≤ pct (Cowork usuli)."""
        return math.ceil(fact * 100 / pct)

    def park(self) -> None:
        """Цель juda katta → bajarilish ≈ 0 % → bonus 0 (Результат keyingi «Обновить»da E2E-A jamiga qo'shilmaydi)."""
        if self.plan_id is not None:
            self.kpi.edit_goal(self.plan_id, AT["shtat"], B05["park"], "sekin")

    @staticmethod
    def _warn(msg: str) -> None:
        print(f"[KPI-bonus] OGOHLANTIRISH: {msg}")
        allure.attach(msg, name="tozalash ogohlantirishi", attachment_type=allure.attachment_type.TEXT)
        warnings.warn(msg, stacklevel=3)

    def _delete(self, page, name: str) -> str | None:
        """O'z yozuvini o'chirish; muvaffaqiyatsiz bo'lsa sabab matni (xato oynasi / UI timeout / qator soni)."""
        try:
            return page.delete_own_row(name)
        except (RuntimeError, AssertionError, PlaywrightTimeout) as e:
            return f"{type(e).__name__}: {e}"

    def cleanup(self) -> None:
        """`finally` uchun: o'z bonus sozlamasi → o'z КПЭ o'chiriladi. Sozlama o'chmasa — КПЭ «park» (bonus 0) va
        o'chirilmaydi (sozlama unga bog'liq); har muvaffaqiyatsizlik — ogohlantirish, test natijasini almashtirmaydi."""
        if self.setting_created:
            err = self._delete(self.bonus, self.bonus_name)
            if err is not None:
                self._warn(f"Bonus sozlamasi «{self.bonus_name}» o'chirilmadi: {err} — КПЭ park qilinadi")
                self._park_or_warn()
                return
        if self.plan_id is None:
            return
        err = self._delete(self.kpi, self.kpi_name)
        if err is not None:
            self._warn(f"КПЭ «{self.kpi_name}» (plan {self.plan_id}) o'chirilmadi: {err} — park qilinadi")
            self._park_or_warn()

    def _park_or_warn(self) -> None:
        try:
            self.park()
        except (RuntimeError, AssertionError, PlaywrightTimeout) as e:
            self._warn(f"КПЭ «{self.kpi_name}» park ham bo'lmadi: {type(e).__name__}: {e}")
