"""client_bugs — vozvrat testlari uchun umumiy qadamlar (TC-CB-6986 / 3904 / 7242 / 9687 / 6913). CODE-075."""
from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import start_order_with
from tests.xtrade.client_bugs.pages.cb_order import CbOrder, num


def archived_order(o: CbOrder, ttn: str, *, qty: int, price_type: str = D.PRICE_TYPE_SUM,
                   margin_percent: str | None = None, client: str = D.CLIENT_A,
                   client_full: str = D.CLIENT_A_FULL) -> dict:
    """QA zakaz (TMS-1 × qty, `price_type`, ixtiyoriy % chegirma, Наличные деньги, ТТН) → Доставлен → Архив.
    `client` — tanlash/qidiruv nomi, `client_full` — ro'yxatdagi to'liq nom boshi (CODE-075-fix: 5980 o'z mijozi).
    Qaytaradi: «Архив заказов» qatori (deal_id, total_amount, …)."""
    before = o.top_deal_id()
    start_order_with(o, D.TMS1, qty, price_type, client=client)
    if margin_percent:
        o.set_margin_percent(D.TMS1, margin_percent)
    o.to_finish()
    o.save(D.PAYMENT_CASH, ttn)
    row = o.new_order(before, client_full)
    assert row["delivery_number"] == ttn, row
    o.set_status(row["deal_id"], client, "Доставлен")
    o.set_status(row["deal_id"], client, "Архив")
    arch = o.archive_row(row["deal_id"], client)
    assert num(arch["total_amount"]) == num(row["total_amount"]), (row, arch)
    return arch


def by_cost(lots: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """[(dona, summa)] → [(dona tannarxi, dona)], tannarx bo'yicha; bir xil tannarxli partiyalar birlashtiriladi."""
    merged: dict[float, float] = {}
    for qty, amount in lots:
        cost = round(amount / qty, 2)
        merged[cost] = merged.get(cost, 0) + qty
    return sorted(merged.items())


def _stock(entries: list[dict], debit: str, credit: str, where: str) -> dict:
    """Ombor проводкаlari partiya (lot) bo'yicha yoziladi: bitta tovar bir nechta partiyadan chiqsa, har biriga
    alohida yozuv (CODE-126, jonli 14.12: 3 × 8 000 + 2 × 5 530). Shuning uchun yozuvlar soni tekshirilmaydi —
    qty va amount jamlanadi; partiyama-partiya solishtirish uchun `lots`."""
    rows = [e for e in entries if e["debit"] == debit and e["credit"] == credit]
    assert rows, f"{where} проводкаlarida Дт {debit} / Кт {credit} yozuvi yo'q: {entries}"
    return {"qty": sum(e["qty"] for e in rows), "amount": sum(e["amount"] for e in rows),
            "lots": [(e["qty"], e["amount"]) for e in rows]}


def stock_out(entries: list[dict]) -> dict:
    """Sotuvdagi ombor chiqimi: Дт 9120 / Кт 2910 (tannarx)."""
    return _stock(entries, "9120", "2910", "zakaz")


def stock_in(entries: list[dict]) -> dict:
    """Vozvratdagi ombor kirimi: Дт 2910 / Кт 9120."""
    return _stock(entries, "2910", "9120", "vozvrat")
