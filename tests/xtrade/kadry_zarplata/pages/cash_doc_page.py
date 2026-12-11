"""
Кассовые документы — a2 ro'yxat, FAQAT O'QISH (T18: to'lov/avans avtomatik yaratgan kassa hujjatini tekshirish).
Route: /a2/anor/mkcs/cash/operation_list, title «Кассовые документы».
Ustunlar: ИНН, Дата, Номер, Касса, Сумма поступления, Сумма выдачи, Валюта, Вид операции, Контрагент,
Материально ответственное лицо, Проведено.

Qoida (CLAUDE.md 2): bu sahifada yaratish/o'zgartirish/o'chirish metodlari YO'Q va qo'shilmaydi.
To'lov orqali yaratilgan hujjatni ИЗМЕНИТЬ → A02-10-119 (T18 K31). Ruxsat etilgan yagona amal — «Просмотр».
"""
import json
import re

from .kz_base_page import KzListPage, num


class CashDocPage(KzListPage):
    PATH = "/a2/anor/mkcs/cash/operation_list"
    TITLE = "Кассовые документы"
    COLUMNS = ("Номер", "Касса", "Сумма поступления", "Сумма выдачи", "Вид операции", "Контрагент", "Проведено")  # CODE-056: docs()

    def open_create(self) -> None:  # noqa: D401 — ataylab taqiqlangan
        raise PermissionError("CashDocPage faqat o'qish uchun: kassa hujjati yaratilmaydi.")

    CASHBOX_PATH = "/a2/anor/mkcs/cashbox_list"

    def balance(self, kassa_id: int) -> tuple[float | None, str]:
        """FAQAT O'QISH (CODE-056): Кассы ro'yxatidagi «Баланс» (kassaning to'liq qoldig'i — boshqa user hujjatlari ham).
        CODE-055 dagi kassa hujjatlari yig'indisi o'rniga: shard user'i boshqalar yaratgan kirim hujjatini ro'yxatda
        ko'rmaydi (jonli 18.11.2026: S1 da qa_cowork kirimi bor, ro'yxat 0 ta) — yig'indi 0 chiqib, aldardi.
        Qaytaradi (сум qoldig'i, izoh). «Баланс» bo'sh (user'ga qoldiq ko'rinmaydi) yoki so'mda yo'q — (None, sabab).
        Javob kelmasa / 200 emas / kassa ro'yxatda yo'q — RuntimeError."""
        pattern = re.compile(r"/mkcs/cashbox_list:table")
        with self.page.expect_response(lambda r: pattern.search(r.url) is not None, timeout=60_000) as info:
            self.goto(self.CASHBOX_PATH, "smt-cell-header >> nth=1")
        if info.value.status != 200:
            raise RuntimeError(f"Kassa qoldig'i o'qilmadi: cashbox_list:table → {info.value.status}")
        cols = json.loads(info.value.request.post_data or "{}").get("p", {}).get("column", [])
        if not all(c in cols for c in ("cashbox_id", "balance")):
            raise RuntimeError(f"Kassa qoldig'i o'qilmadi: kutilgan ustunlar yo'q ({cols})")
        rows = [r for r in info.value.json().get("data") or [] if str(r[cols.index("cashbox_id")]) == str(kassa_id)]
        if len(rows) != 1:
            raise RuntimeError(f"Kassa qoldig'i o'qilmadi: kassa {kassa_id} Кассы ro'yxatida {len(rows)} ta (1 kutilgan)")
        text = (rows[0][cols.index("balance")] or "").strip()
        if not text:
            return None, "Кассы «Баланс» bo'sh — user'ga kassa qoldig'i ko'rinmaydi (huquq/muhit)"
        som = [part for part in text.split(", ") if part.endswith("сум")]
        if len(som) != 1:
            return None, f"Кассы «Баланс» da so'm qoldig'i yo'q: {text!r}"
        return num(som[0].removesuffix("сум")), text

    def row_action(self, name: str) -> None:
        if name.strip().lower() != "просмотр":
            raise PermissionError(f"CashDocPage faqat o'qish uchun: «{name}» amali taqiqlangan.")
        super().row_action(name)

    def docs(self, counterparty: str) -> list[dict]:
        """FAQAT O'QISH: Контрагент bo'yicha qidirib, qatorlar [{Номер, Сумма выдачи, Вид операции, Проведено, …}]."""
        self.open()
        self.search(counterparty)      # CODE-038: 1,5 + 2,5 s o'rniga — qidiruv javobi
        headers = [h.strip() for h in self.page.locator("smt-data-table smt-cell-header").all_inner_texts()]
        if headers and headers[0] == "":
            headers = headers[1:]
        out = []
        for r in self.page.locator("smt-data-table .smt-data-row").all():
            cells = [c.strip() for c in r.locator("div.smt-cell").all_inner_texts()]
            if len(cells) != len(headers):
                raise RuntimeError(f"Kassa ro'yxati ustunlari mos emas: {headers} / {cells}")
            row = dict(zip(headers, cells))
            if row.get("Контрагент") == counterparty:
                out.append(row)
        return out

    def new_doc(self, counterparty: str, known: set[str], amount: float, account_prefix: str) -> dict:
        """`known` Номер'lardan keyin paydo bo'lgan, summa va «Вид операции» (masalan «4210») mos YAGONA hujjat."""
        new = [d for d in self.docs(counterparty) if d["Номер"] not in known
               and num(d["Сумма выдачи"]) == amount and d["Вид операции"].startswith(account_prefix)]
        if len(new) != 1:
            raise AssertionError(f"Kassa hujjati ({account_prefix}, {amount:,.0f}) topilmadi yoki ko'p: {new}")
        return new[0]
