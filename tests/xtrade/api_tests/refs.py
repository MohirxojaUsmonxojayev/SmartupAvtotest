"""Ma'lumotnoma yozuvlari quruvchilari va import javobi tekshiruvlari (CODE-041).
Barcha yozuvlar `QA-API-<DDMM>-<HHMMSS>` prefiksi bilan (code, external_id, name) — har run o'z yozuvlarini yaratadi."""
import re
from datetime import datetime

from tests.xtrade.api_tests import coverage_rec

RUN = datetime.now().strftime("QA-API-%d%m-%H%M%S")
_STAMP = RUN.replace("QA-API-", "")     # email yagona bo'lishi shart (takror email → xom dup_val_on_index, API-BUG-004)
TODAY = datetime.now().strftime("%d.%m.%Y")
LONG_TEXT = "QA-API-" + "x" * 600

# Xom DB/PL-SQL matni belgilari. `ORA-20xxx:` prefiksi (ilova xatosi) o'zi xom hisoblanmaydi (API-S-07).
RAW_ERROR_RE = re.compile(r"#z:|ORA-(?!20\d{3})\d{5}|PL/SQL|check violated|null value|dup_val_on_index|no data found", re.I)

PRICE_TYPE_COLUMNS = ["code", "name", "short_name", "with_card", "state", "price_type_kind", "currency_code"]


def _phone(suffix: str) -> str:
    """Yagona telefon (faqat raqam): takror telefon bilan jismoniy shaxs importi rad etiladi."""
    return "9989" + RUN[-6:] + f"{sum(map(ord, suffix)) % 100:02d}"


def code(suffix: str) -> str:
    return f"{RUN}-{suffix}"


def return_reason(suffix="RR", **over) -> dict:
    return {"code": code(suffix), "name": f"{RUN} sabab", "state": "A", **over}


def product_group(suffix="PG", **over) -> dict:
    return {"code": code(suffix), "name": f"{RUN} tovar guruhi", "product_kind": "I", "state": "A",
            "product_group_types": [{"code": code(suffix + "T1"), "name": f"{RUN} tur 1", "state": "A", "order_no": "1"}],
            **over}


def person_group(suffix="PRG", **over) -> dict:
    return {"code": code(suffix), "name": f"{RUN} shaxs guruhi", "person_kind": "L", "state": "A",
            "person_group_types": [{"code": code(suffix + "T1"), "name": f"{RUN} tur 1", "state": "A", "order_no": "1"}],
            **over}


def price_type(suffix="PT", **over) -> dict:
    return {"name": f"{RUN} narx turi {suffix}", "code": code(suffix), "with_card": "N", "short_name": f"{RUN} {suffix}",
            "price_type_kind": "S", "currency_code": "860", "state": "A", **over}


def natural_person(suffix="NP", **over) -> dict:
    # main_phone faqat raqam: «+» bilan import rad etiladi (API-S-09)
    return {"first_name": f"{RUN} Ism", "last_name": "QA-API", "middle_name": "Testovich", "code": code(suffix),
            "birthday": "12.12.2000", "gender": "M", "address": "Toshkent, QA-API 1", "is_budgetarian": "N", "state": "A",
            "is_client": "Y", "is_supplier": "N", "main_phone": _phone(suffix), "email": f"qa.api.{suffix}.{_STAMP}@example.com".lower(), **over}


def legal_person(suffix="LP", **over) -> dict:
    return {"name": f"{RUN} Yuridik MChJ {suffix}", "code": code(suffix), "short_name": f"{RUN} {suffix}",
            "is_budgetarian": "N", "tin": "317110001", "state": "A", "main_phone": "+998711711001",
            "email": f"qa.api.{suffix}.{_STAMP}@example.com".lower(), "address": "Toshkent, QA-API 2", "is_client": "Y", "is_supplier": "Y", **over}


# MOKHIR-017 (a), CODE-044: admin@xan bilan UI'da bir marta yaratilgan o'z yozuvlarimiz (kod bilan).
# Birlik kodi ≤10 belgi: 11+ belgili measure_code → HTTP 500 (API-BUG-009), shuning uchun QA-API-UNIT emas.
MEASURE_GOODS = "QA-API-U1"        # «QA-API birlik», Тип ТМЦ  (Администрирование → Единицы измерения)
MEASURE_SERVICE = "QA-API-U2"      # «QA-API birlik xizmat», Тип Услуга
REGION = "QA-API-REG"              # «QA-API region» (Администрирование → Регионы)
REGION_NAME = "QA-API region"
PURCHASE_STATUS = "QA-API-PST"     # «QA-API xarid statusi» (Toshkent → Закупки → Статус закупок)
PURCHASE_STATUS_NAME = "QA-API xarid statusi"
SECTOR = "002"
WAREHOUSE_1, WAREHOUSE_1_NAME = "QA-API-WH1", "QA-API ombor 1"   # CODE-046: Toshkent → Склады (UI'da yaratilgan)
WAREHOUSE_2, WAREHOUSE_2_NAME = "QA-API-WH2", "QA-API ombor 2"                     # mavjud sektor (Inventory export'dan)

# CODE-058 (MOKHIR-024: 1-b): jihoz zanjiri uchun bir marta yaratilgan o'z yozuvlarimiz (22.11.2026).
#   - ish zonasi QA-API-ROOM (room_id 19449) va shtat QA-API-ROBOT — admin@xan, UI (Справочники → Рабочие зоны / Штат);
#     zonaga biriktirilgan: shtat, mijozlar QA-API-CLI1/CLI2 (Legal entity API importi), omborlar QA-API-WH1/WH2;
#   - jihoz TMS (inventory_kind E, API importi) yetkazib beruvchi QA-API-2211-084128-EQS ga biriktirilgan (UI «Прикрепление ТМЦ»);
#   - seriya QA-API-SER-2211-1114 — Закупка 0000000111 (purchase_id 121245, ombor QA-API-WH1, mohir@xan, ESKI interfeys:
#     yangi UI'da jihoz qatorining «Серийный номер» maydoni readonly, admin@xan faqat «Черновик» saqlaydi). API seriya
#     yarata olmaydi (API-S-23). Zanjir seriyani har run'da ombor → mijoz 1 → mijoz 2 → ombor aylantiradi.
EQ_ROOM, EQ_ROOM_NAME = "QA-API-ROOM", "QA-API ish zonasi"
EQ_ROBOT, EQ_ROBOT_NAME = "QA-API-ROBOT", "QA-API shtat"
EQ_CLIENT_1, EQ_CLIENT_1_NAME = "QA-API-CLI1", "QA-API jihoz mijozi"
EQ_CLIENT_2, EQ_CLIENT_2_NAME = "QA-API-CLI2", "QA-API jihoz mijozi 2"
EQUIPMENT, EQUIPMENT_NAME = "QA-API-EQ-2211-084128", "QA-API jihoz 2211-084128"
EQ_SERIAL = "QA-API-SER-2211-1114"

# CODE-083: Service va Persons group importi YANGI yozuv yaratmaydi (API-BUG-010, API-BUG-001), lekin MAVJUD yozuvni yangilaydi
# (jonli, 25.11.2026). O'z yozuvlarimiz UI'da bir marta yaratilgan (admin@xan); yo'q bo'lsa test fixture'i UI yordamchisi bilan
# qayta yaratadi (ui_check.create_service / create_person_group):
#   - xizmat QA-API-SV1 (service_id 219527) — Toshkent → Справочники → Услуги, birlik QA-API-U2, «Наборы ТМЦ» = TMS (majburiy);
#   - yuridik shaxs xarakteristikasi QA-API-PRG (person_group_id 79126) + subtip QA-API-PRGT1 — faqat «Администрирование»
#     tashkilotida yaratiladi (Toshkent'da forma «exact fetch returns more than requested number of rows»).
#     «Обязательное заполнение» = Нет (aks holda har yuridik shaxs formasida majburiy maydon bo'lib qoladi).
OWN_SERVICE = {"code": "QA-API-SV1", "name": "QA-API xizmat", "short_name": "QA-API xizmat qisqa", "measure_code": MEASURE_SERVICE,
               "measure_name": "QA-API birlik xizmat", "order_no": "1", "product_set": "TMS"}
OWN_PERSON_GROUP = {"code": "QA-API-PRG", "name": "QA-API shaxs guruhi", "order_no": "1",
                    "type_code": "QA-API-PRGT1", "type_name": "QA-API tur 1", "type_order_no": "1"}


def inventory(suffix="INV", **over) -> dict:
    return {"code": code(suffix), "name": f"{RUN} TMC {suffix}", "short_name": f"{RUN} {suffix}",
            "measure_code": MEASURE_GOODS, "state": "A", "weight_netto": "1", "weight_brutto": "1.2",
            "article_code": code(suffix + "-ART"), "inventory_kinds": [{"inventory_kind": "G"}],
            "sector_codes": [{"sector_code": SECTOR}], **over}


def service(suffix="SV", **over) -> dict:
    return {"code": code(suffix), "name": f"{RUN} xizmat {suffix}", "short_name": f"{RUN} {suffix}",
            "measure_code": MEASURE_SERVICE, "state": "A", **over}


def contract(person_code: str, filial_code: str, suffix="CT", **over) -> dict:
    return {"filial_code": filial_code, "external_id": code(suffix), "code": code(suffix), "contract_date": TODAY,
            "contract_number": code(suffix), "name": f"{RUN} shartnoma", "person_code": person_code,
            "currency_code": "860", "note": "QA-API", "initial_amount": "1000000", "state": "A", "is_main": "N", **over}


def without(record: dict, *keys: str) -> dict:
    return {k: v for k, v in record.items() if k not in keys}


# ----------------------------------------------------------------------------------------------------------------------
# Import javobi
# ----------------------------------------------------------------------------------------------------------------------
def assert_import_ok(resp, expected_code: str) -> None:
    """Import muvaffaqiyatli: 200, successes da aynan shu code, errors bo'sh."""
    assert resp.status == 200, f"import: 200 kutilgan, keldi {resp.status}: {resp.text[:1500]}"
    assert isinstance(resp.data, dict), f"import: JSON obyekt kutilgan: {resp.text[:500]}"
    assert resp.data.get("errors") == [], f"import errors bo'sh emas: {resp.data.get('errors')}"
    assert resp.data.get("successes") == [{"code": expected_code}], \
        f"successes da «{expected_code}» kutilgan, keldi: {resp.data.get('successes')}"


def assert_import_rejected(resp, expected_code: str) -> str:
    """Import rad etildi (negativ): 200, successes bo'sh, errors[0] = {code, message}; message tushunarli —
    xom ORA-/PL-SQL/DB cheklovi matni EMAS. Qaytaradi: message."""
    assert resp.status == 200, f"negativ import: 200 + errors[] kutilgan, keldi {resp.status}: {resp.text[:1500]}"
    assert isinstance(resp.data, dict), f"negativ import: JSON obyekt kutilgan: {resp.text[:500]}"
    assert resp.data.get("successes") == [], f"negativ import qabul qilindi: successes={resp.data.get('successes')}"
    errors = resp.data.get("errors") or []
    assert len(errors) == 1, f"errors da 1 ta yozuv kutilgan: {errors}"
    assert errors[0].get("code") == expected_code, f"errors[0].code «{expected_code}» kutilgan: {errors[0]}"
    message = errors[0].get("message") or ""
    assert message.strip(), f"errors[0].message bo'sh: {errors[0]}"
    assert not RAW_ERROR_RE.search(message), f"errors[0].message — xom DB/PL-SQL matni: {message}"
    return message


def assert_error_400(resp) -> str:
    """So'rov butunlay rad etildi: 400 va {error_code, message} (xom matn emas). Qaytaradi: message."""
    assert resp.status == 400, f"400 kutilgan, keldi {resp.status}: {resp.text[:1500]}"
    assert isinstance(resp.data, dict) and resp.data.get("error_code"), f"error_code kutilgan: {resp.text[:500]}"
    message = resp.data.get("message") or ""
    assert message.strip() and not RAW_ERROR_RE.search(message), f"message bo'sh yoki xom: {resp.text[:500]}"
    return message


def by_code(records: list, value: str, key: str = "code") -> list:
    return [r for r in records or [] if r.get(key) == value]


def assert_fields(actual: dict, expected: dict, what: str) -> None:
    """Export yozuvi kiritilgan qiymatlarga teng (faqat `expected` dagi kalitlar; ichki massivlar alohida tekshiriladi)."""
    scalars = {k: v for k, v in expected.items() if not isinstance(v, (list, dict))}
    coverage_rec.fields(len(scalars))
    diff = {k: (v, actual.get(k)) for k, v in scalars.items() if actual.get(k) != v}
    assert not diff, f"{what}: export qiymati importdagidan farq qiladi {{maydon: (import, export)}}: {diff}"
