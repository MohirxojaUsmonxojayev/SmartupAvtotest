"""
H — jihozlar va qolgan export'lar (CODE-048): Equipment request / movement (import, export, change_status), Equipment Balance,
Workspaces, Persons group export — avtotest + UI. User — admin@xan, Toshkent (001).
Har xatti-harakat avval tekshirilgan: test-results/api_topilmalar/CODE-048_tekshiruv.json.
Jonli kuzatuvlar (18.11.2026):
  - jihoz = inventory_kind «E» bo'lgan TMS (hujjatda E yo'q); xarid/kirimda seriya raqami majburiy va OLDINDAN mavjud bo'lishi
    kerak («Серийный номер не найден»), API seriya yarata olmaydi (API-S-23);
  - Equipment request/movement importi: mijoz ish zonasiga biriktirilgan bo'lishi kerak («клиент не найден в рабочей зоне»);
    Legal entity importidagi room_code bog'lamaydi — biriktirish faqat UI'da (API-S-22). MOKHIR-024 (1-b): o'z zonamiz
    QA-API-ROOM, unga o'z shtat/mijoz/omborlarimiz biriktirilgan (refs.EQ_*, CODE-058);
  - Equipment request/movement export'lari: limits.has_limit=Y (500/kun, 7 kun oralig'i, API-S-02); 8+ kunlik oraliq → 400 matn;
  - mqpf so'rovlari tez ketma-ketlikda 429 (API-M-03) — api_client sekinlashtiradi va 429 da kutib qayta yuboradi.
To'liq zanjir (CODE-058): test_api_608 (Монтаж) → 609 (ko'chirish) → 610 (Демонтаж); tekshiruv:
test-results/api_topilmalar/CODE-058_tekshiruv.json.
"""
from datetime import datetime, timedelta

import allure
import pytest

from tests.xtrade.api_tests import created, refs, spec
from tests.xtrade.api_tests.known_bug import known_bug

NO_CODE = "QA-API-YOQ"
ROOM, ROBOT = "1000001", "100"
STATE_UI = {"A": "Активный", "P": "Пассивный"}


def _post(api, name: str, body: dict):
    return api.post(spec.endpoint(name).path, body)


def _rows(api, name: str, body: dict, key: str) -> tuple[list, dict]:
    resp = _post(api, name, body)
    assert resp.status == 200, f"{name}: 200 kutilgan, keldi {resp.status}: {resp.text[:1500]}"
    assert isinstance(resp.data, dict) and isinstance(resp.data.get(key), list), f"{name}: «{key}» massiv kutilgan: {resp.text[:500]}"
    return resp.data[key], resp.data


# ----------------------------------------------------------------------------------------------------------------------
# CODE-058: to'liq zanjir — o'z seriyamiz (refs.EQ_SERIAL) har run'da aylanadi:
#   608 Монтаж (I): ombor QA-API-WH1 → mijoz 1;  609 ko'chirish: mijoz 1 → mijoz 2 (CODE-078);
#   610 Демонтаж (U): seriya turgan mijoz → ombor.
# Statuslar hujjatda yo'q — jonli (22.11.2026, UI ro'yxati bilan): N Новый, F Подтвержден, P В процессе, C Завершен;
# C da Equipment Balance o'zgaradi; C uchun shartnoma maydonlari va seriya majburiy (A02-23-036, A02-23-029).
REQUEST_UI = {"N": "Новый", "F": "Подтвержден", "P": "В процессе", "C": "Завершен"}
KIND_UI = {"I": "Монтаж", "U": "Демонтаж"}
CONTRACT_END = "31.12.2027"
AT_WAREHOUSE, AT_CLIENT = "На складе", "Передано клиенту"


def _one(api, name: str, key: str, flt: dict) -> dict:
    rows, _ = _rows(api, name, {"filial_codes": [{"filial_code": "001"}], **flt}, key)
    assert len(rows) == 1, f"{name} {flt}: 1 ta yozuv kutilgan, keldi {len(rows)}: {rows[:2]}"
    return rows[0]


def _balance(api) -> dict:
    """Equipment Balance / Export dagi o'z seriyamiz qatori."""
    rows, _ = _rows(api, "Equipment Balance / Export", {"filial_code": "001", "limit": "50", "offset": "0"}, "data")
    found = [r for r in rows if r.get("serial_number") == refs.EQ_SERIAL]
    assert len(found) == 1, f"Equipment Balance: {refs.EQ_SERIAL} seriyasi 1 marta kutilgan, keldi {len(found)}"
    return found[0]


def _assert_place(api, client: tuple[str, str] | None, what: str) -> None:
    """Seriya joyi: client=None → QA-API-WH1 omborida; aks holda (kod, nom) mijozda, QA-API-ROOM zonasida."""
    row = _balance(api)
    if client is None:
        expected = {"equipment_status_name": AT_WAREHOUSE, "warehouse_name": refs.WAREHOUSE_1_NAME, "person_code": ""}
    else:
        expected = {"equipment_status_name": AT_CLIENT, "warehouse_name": "", "person_code": client[0],
                    "person_name": client[1], "room_name": refs.EQ_ROOM_NAME}
    diff = {k: (v, row.get(k)) for k, v in expected.items() if row.get(k) != v}
    assert not diff, f"Equipment Balance {what}: {{maydon: (kutilgan, export)}} farq: {diff}"


def _eq_request(kind: str, person: str, suffix: str) -> dict:
    return {"filial_code": "001", "external_id": refs.code(suffix), "request_time": f"{refs.TODAY} 11:00:00",
            "request_kind": kind, "person_code": person, "room_code": refs.EQ_ROOM, "robot_code": refs.EQ_ROBOT,
            "warehouse_code": refs.WAREHOUSE_1, "status": "N", "note": f"QA-API CODE-058 {kind}",
            "contract_number": refs.code(suffix + "-CT"), "contract_begin_date": refs.TODAY, "contract_end_date": CONTRACT_END,
            "items": [{"equipment_code": refs.EQUIPMENT, "serial_number": refs.EQ_SERIAL}]}


def _request_import(api, rec: dict, person_name: str) -> dict:
    """Request import → export: sarlavha (barcha yuborilgan maydonlar + nomlar) va jihoz qatori solishtiriladi."""
    refs.assert_import_ok(_post(api, "Request import", {"equipment_request": [rec]}), rec["external_id"])
    got = _one(api, "Request export", "equipment_request", {"external_id": rec["external_id"]})
    created.record("equipment_request", external_id=rec["external_id"], request_id=got.get("request_id"))
    expected = {**{k: v for k, v in rec.items() if k not in ("contract_begin_date", "contract_end_date")},
                "contract_begin_date": f"{refs.TODAY} 00:00:00", "contract_end_date": f"{CONTRACT_END} 00:00:00",
                "request_date": refs.TODAY, "person_name": person_name, "room_name": refs.EQ_ROOM_NAME,
                "robot_name": refs.EQ_ROBOT_NAME}
    refs.assert_fields(got, expected, "Equipment request")
    assert len(got["items"]) == 1, f"Equipment request: 1 ta jihoz kutilgan: {got['items']}"
    refs.assert_fields(got["items"][0], rec["items"][0], "Equipment request jihozi")
    return got


def _request_status(api, request_id: str, status: str) -> None:
    refs.assert_import_ok(_post(api, "Request change", {"equipment_request": [{"request_id": request_id, "status": status}]}),
                          request_id)
    got = _one(api, "Request export", "equipment_request", {"request_id": request_id})["status"]
    assert got == status, f"Request change {request_id} → {status}: export'da status {got}"


def _request_ui(ui, rec: dict, got: dict, person_name: str) -> None:
    number = got["request_number"]
    ui.expect_row("equipment_request", number, KIND_UI[rec["request_kind"]], person_name, refs.EQ_ROOM_NAME,
                  refs.EQ_ROBOT_NAME, REQUEST_UI["C"])
    ui.expect_form("equipment_request", number,
                   {"Номер заявки": number, "Дата заявки": refs.TODAY, "Тип заявки": KIND_UI[rec["request_kind"]],
                    "Клиент": person_name, "Рабочая зона": refs.EQ_ROOM_NAME, "Штат": refs.EQ_ROBOT_NAME,
                    "Номер договора": rec["contract_number"], "Дата оформления": refs.TODAY, "Дата окончания": CONTRACT_END,
                    "Примечание": rec["note"]},
                   items=(refs.EQUIPMENT_NAME, refs.EQ_SERIAL), items_tab="Оборудования")


@pytest.fixture(scope="module")
def eq_at_warehouse(api):
    """Zanjir boshida seriya QA-API-WH1 omborida bo'lishi kerak. Oldingi run zanjiri yarim qolgan bo'lsa (seriya mijozda) —
    tayyorlov: o'sha mijozdan Демонтаж (U) N → P → C. Bu tiklash Allure'ga yoziladi."""
    row = _balance(api)
    if row.get("person_code"):
        allure.attach(str(row), name="tayyorlov: seriya mijozda — Демонтаж", attachment_type=allure.attachment_type.TEXT)
        rec = _eq_request("U", row["person_code"], "RQU0")
        refs.assert_import_ok(_post(api, "Request import", {"equipment_request": [rec]}), rec["external_id"])
        rid = _one(api, "Request export", "equipment_request", {"external_id": rec["external_id"]})["request_id"]
        created.record("equipment_request", external_id=rec["external_id"], request_id=rid)
        for status in ("P", "C"):
            _request_status(api, rid, status)
    _assert_place(api, None, "zanjir boshida")


def test_api_608_equipment_request_install(api, ui, eq_at_warehouse):
    """Request import (Монтаж, I; shartnoma, seriya) → Export (barcha maydonlar) → change_status N → P → C (export'da har
    status) → Equipment Balance: seriya mijoz 1 da («Передано клиенту», QA-API-ROOM) → UI ro'yxat (tur, mijoz, zona, shtat,
    «Завершен») va forma (Просмотр: sarlavha maydonlari + «Оборудования» tabida jihoz va seriya)."""
    rec = _eq_request("I", refs.EQ_CLIENT_1, "RQI")
    got = _request_import(api, rec, refs.EQ_CLIENT_1_NAME)
    for status in ("P", "C"):
        _request_status(api, got["request_id"], status)
    _assert_place(api, (refs.EQ_CLIENT_1, refs.EQ_CLIENT_1_NAME), "Монтаж (C) dan keyin")
    _request_ui(ui, rec, got, refs.EQ_CLIENT_1_NAME)


# ----------------------------------------------------------------------------------------------------------------------
# CODE-078: ko'chirish (mijoz → mijoz). API-S-25 yopildi — QA-API-ROBOT shtatida endi foydalanuvchi qa_api_robot@xan
# (COWORK-061). Jonli (26.11.2026):
#   - F (Подтвержден) da server ko'chirishga 2 ta zayavka yaratadi: Демонтаж (U) jo'natuvchi mijozdan va Монтаж (I)
#     qabul qiluvchi mijozga (external_id yo'q, izoh ko'chirishnikidan);
#   - P uchun shu zayavkalarda shartnoma majburiy (A02-23-036). Movement import'da shartnoma maydonlari yo'q, zayavkalar faqat
#     N da tahrirlanadi, N ga qaytarish ko'chirish bilan bog'lanishni buzadi (API-BUG-015) — shartnoma faqat UI'dagi
#     «Составить договор» orqali (API-S-26). Shu sabab zanjirda bitta UI tayyorlash qadami bor (o'z ko'chirishimizda);
#   - C da Equipment Balance: seriya qabul qiluvchi mijozda, contract_name = montaj shartnomasi raqami;
#   - import'dagi movement_number saqlanmaydi — server o'z raqamini beradi (API-BUG-014, test_api_611).
MOVEMENT_UI = {"N": "Новый", "F": "Подтвержден", "P": "В процессе", "C": "Завершен"}
CLIENTS = {refs.EQ_CLIENT_1: refs.EQ_CLIENT_1_NAME, refs.EQ_CLIENT_2: refs.EQ_CLIENT_2_NAME}
ROBOT_USER = "QA API Robot"     # qa_api_robot@xan (user 511049) — QA-API-ROBOT shtati foydalanuvchisi (COWORK-061)
MOVED: dict = {}      # test_api_609 import'i: yuborilgan yozuv va export (test_api_611 shu yozuvni tekshiradi)


def _movement_status(api, movement_id: str, status: str) -> None:
    refs.assert_import_ok(_post(api, "Movement change", {"equipment_movement": [{"movement_id": movement_id, "status": status}]}),
                          movement_id)
    got = _one(api, "Movement export", "equipment_movement", {"movement_id": movement_id})["status"]
    assert got == status, f"Movement change {movement_id} → {status}: export'da status {got}"


def _contract(suffix: str) -> dict:
    return {"number": refs.code(suffix + "-CT"), "code": refs.code(suffix), "begin": refs.TODAY, "end": CONTRACT_END}


def _move(api, ui, src: str, dst: str, suffix: str, keep: dict | None = None) -> tuple[dict, dict, dict]:
    """Ko'chirish src → dst: import (N) → export (barcha yuborilgan maydonlar + nomlar, movement_number'dan tashqari —
    API-BUG-014) → F → UI «Составить договор» → server yaratgan 2 zayavka (U src dan, I dst ga; shartnoma bilan) → P → C
    (export'da har status). `keep` — import export'i darhol yoziladi (zanjir keyin yiqilsa ham test_api_611 uchun).
    Qaytaradi: (yuborilgan yozuv, export, montaj shartnomasi)."""
    ext = refs.code(suffix)
    rec = {"filial_code": "001", "external_id": ext, "movement_number": ext, "movement_time": f"{refs.TODAY} 11:00:00",
           "from_room_code": refs.EQ_ROOM, "from_person_code": src, "to_room_code": refs.EQ_ROOM, "to_person_code": dst,
           "robot_code": refs.EQ_ROBOT, "warehouse_code": refs.WAREHOUSE_1, "status": "N", "note": f"QA-API CODE-078 {ext}",
           "items": [{"equipment_code": refs.EQUIPMENT, "serial_number": refs.EQ_SERIAL}]}
    refs.assert_import_ok(_post(api, "Movement import", {"equipment_movement": [rec]}), ext)
    got = _one(api, "Movement export", "equipment_movement", {"external_id": ext})
    created.record("equipment_movement", external_id=ext, movement_id=got.get("movement_id"))
    if keep is not None:
        keep.update(rec=rec, got=got)
    expected = {**{k: v for k, v in rec.items() if k != "movement_number"}, "movement_date": refs.TODAY,
                "from_room_name": refs.EQ_ROOM_NAME, "to_room_name": refs.EQ_ROOM_NAME, "from_person_name": CLIENTS[src],
                "to_person_name": CLIENTS[dst], "robot_name": refs.EQ_ROBOT_NAME}
    refs.assert_fields(got, expected, "Equipment movement")
    assert len(got["items"]) == 1, f"Equipment movement: 1 ta jihoz kutilgan: {got['items']}"
    refs.assert_fields(got["items"][0], rec["items"][0], "Equipment movement jihozi")
    mid = got["movement_id"]
    _movement_status(api, mid, "F")
    uninstall, install = _contract(suffix + "-U"), _contract(suffix + "-I")
    ui.make_movement_contract(got["movement_number"], uninstall, install)
    rows, _ = _rows(api, "Request export", {"filial_codes": [{"filial_code": "001"}], "begin_modified_on": refs.TODAY,
                                            "end_modified_on": refs.TODAY}, "equipment_request")
    linked = sorted((r for r in rows if r.get("note") == rec["note"]), key=lambda r: r["request_kind"])
    assert [r["request_kind"] for r in linked] == ["I", "U"], \
        f"F dan keyin ko'chirishga 2 zayavka (I, U) kutilgan, keldi: {[(r['request_id'], r['request_kind']) for r in linked]}"
    for row, person, contract in ((linked[0], dst, install), (linked[1], src, uninstall)):
        created.record("equipment_request", request_id=row["request_id"], movement_id=mid)
        refs.assert_fields(row, {"status": "F", "person_code": person, "room_code": refs.EQ_ROOM, "robot_code": refs.EQ_ROBOT,
                                 "contract_number": contract["number"], "contract_code": contract["code"],
                                 "contract_begin_date": f"{refs.TODAY} 00:00:00",
                                 "contract_end_date": f"{CONTRACT_END} 00:00:00"}, f"ko'chirish zayavkasi {row['request_kind']}")
        assert [i["serial_number"] for i in row["items"]] == [refs.EQ_SERIAL], f"zayavka jihozi: {row['items']}"
    for status in ("P", "C"):
        _movement_status(api, mid, status)
    return rec, got, install


def _finish_stuck_movements(api) -> None:
    """Oldingi run zanjiri P (В процессе) da uzilgan o'z ko'chirishimiz (external_id QA-API-…): demontaj bajarilgan, seriya
    omborda, lekin server yaratgan montaj zayavkasi seriyani band qilgan — yangi Монтаж importi A02-02-024 «Остаток» bilan
    yiqiladi (jonli, 26.11.2026: 1582 MV0). Tiklash: shu ko'chirish → C (Allure'ga yoziladi). F da qolganlarga tegilmaydi —
    shartnomasiz P/C ga o'tmaydi (API-S-26), 1561 esa API-BUG-015 bilan buzilgan. Export oralig'i — 2 kun: 7 kunlik oraliq
    server yuklangan paytda 120 s read timeout bilan yiqildi (run 20261126_1827_api)."""
    begin = (datetime.now() - timedelta(days=1)).strftime("%d.%m.%Y")
    rows, _ = _rows(api, "Movement export", {"filial_codes": [{"filial_code": "001"}], "begin_modified_on": begin,
                                             "end_modified_on": refs.TODAY}, "equipment_movement")
    for row in rows:
        if row.get("status") == "P" and str(row.get("external_id") or "").startswith("QA-API-"):
            allure.attach(str(row), name=f"tayyorlov: ko'chirish {row['movement_id']} P da qolgan — C",
                          attachment_type=allure.attachment_type.TEXT)
            _movement_status(api, row["movement_id"], "C")


@pytest.fixture(scope="module")
def eq_at_client_1(api, ui):
    """609 boshida seriya mijoz 1 da bo'lishi kerak (fayl tartibida — 608 dan keyin). Aks holda tayyorlov (Allure'ga yoziladi):
    P da uzilgan o'z ko'chirishimiz — C ga (_finish_stuck_movements); seriya mijoz 2 da (oldingi run'da 610 o'tmagan) —
    mijoz 2 → mijoz 1 ko'chirish (shu zanjir); omborda (609 alohida yurganda yoki 610 dan keyin) — Монтаж (I) mijoz 1 ga N → P → C."""
    _finish_stuck_movements(api)
    row = _balance(api)
    person = row.get("person_code")
    if person == refs.EQ_CLIENT_2:
        allure.attach(str(row), name="tayyorlov: seriya mijoz 2 da — mijoz 1 ga ko'chirish", attachment_type=allure.attachment_type.TEXT)
        _move(api, ui, refs.EQ_CLIENT_2, refs.EQ_CLIENT_1, "MV0")
    elif not person:
        allure.attach(str(row), name="tayyorlov: seriya omborda — mijoz 1 ga Монтаж", attachment_type=allure.attachment_type.TEXT)
        rec = _eq_request("I", refs.EQ_CLIENT_1, "RQI0")
        refs.assert_import_ok(_post(api, "Request import", {"equipment_request": [rec]}), rec["external_id"])
        rid = _one(api, "Request export", "equipment_request", {"external_id": rec["external_id"]})["request_id"]
        created.record("equipment_request", external_id=rec["external_id"], request_id=rid)
        for status in ("P", "C"):
            _request_status(api, rid, status)
    _assert_place(api, (refs.EQ_CLIENT_1, refs.EQ_CLIENT_1_NAME), "ko'chirish boshida")


def test_api_609_equipment_movement(api, ui, eq_at_client_1):
    """Movement import (mijoz 1 → mijoz 2, QA-API-ROOM, shtat QA-API-ROBOT / qa_api_robot@xan) → Export (barcha maydonlar)
    → change_status N → F → [UI «Составить договор» — API-S-26] → 2 zayavka (U/I, shartnoma) → P → C (export'da har status)
    → Equipment Balance: seriya mijoz 2 da, montaj shartnomasi bilan → UI ro'yxat (raqam, mijozlar, zona, shtat, foydalanuvchi,
    «Завершен») va forma (Просмотр: sarlavha + «Оборудования» tabida jihoz va seriya)."""
    rec, got, install = _move(api, ui, refs.EQ_CLIENT_1, refs.EQ_CLIENT_2, "MV", keep=MOVED)
    _assert_place(api, (refs.EQ_CLIENT_2, refs.EQ_CLIENT_2_NAME), "ko'chirish (C) dan keyin")
    contract = _balance(api).get("contract_name")
    assert contract == install["number"], f"Equipment Balance: contract_name {install['number']!r} kutilgan, keldi {contract!r}"
    number = got["movement_number"]
    ui.expect_row("equipment_movement", number, refs.EQ_CLIENT_1_NAME, refs.EQ_CLIENT_2_NAME, refs.EQ_ROOM_NAME,
                  refs.EQ_ROBOT_NAME, ROBOT_USER, MOVEMENT_UI["C"])
    ui.expect_form("equipment_movement", number,
                   {"Номер перемещения": number, "Дата перемещения": refs.TODAY, "ID": got["movement_id"],
                    "Статус": MOVEMENT_UI["C"], "Клиент отправитель": refs.EQ_CLIENT_1_NAME,
                    "Рабочая зона отправителя": refs.EQ_ROOM_NAME, "Клиент получатель": refs.EQ_CLIENT_2_NAME,
                    "Рабочая зона получателя": refs.EQ_ROOM_NAME, "Штат": refs.EQ_ROBOT_NAME,
                    "Пользователь": ROBOT_USER, "Примечание": rec["note"]},
                   items=(refs.EQUIPMENT_NAME, refs.EQ_SERIAL), items_tab="Оборудования")


def test_api_610_equipment_request_uninstall(api, ui):
    """Request import (Демонтаж, U) seriya turgan mijozdan (609 dan keyin — mijoz 2) → Export → change_status
    N → F → N → P → C (Подтвержден, qaytish Новый, В процессе, Завершен; export'da har status) → Equipment Balance: seriya
    yana QA-API-WH1 omborida → UI ro'yxat va forma."""
    person = _balance(api).get("person_code")
    if person not in CLIENTS:
        pytest.skip(f"zanjirning oldingi qadami (608) o'tmadi — seriya o'z mijozlarimizda emas (person_code={person!r})")
    rec = _eq_request("U", person, "RQU")
    got = _request_import(api, rec, CLIENTS[person])
    for status in ("F", "N", "P", "C"):
        _request_status(api, got["request_id"], status)
    _assert_place(api, None, "Демонтаж (C) dan keyin")
    _request_ui(ui, rec, got, CLIENTS[person])


def _request(suffix: str, **over) -> dict:
    return {"filial_code": "001", "external_id": refs.code("N-" + suffix), "request_time": f"{refs.TODAY} 11:00:00",
            "request_kind": "I", "person_code": NO_CODE, "room_code": ROOM, "robot_code": ROBOT,
            "warehouse_code": refs.WAREHOUSE_1, "status": "N", "items": [{"equipment_code": NO_CODE}], **over}


def _movement(suffix: str, **over) -> dict:
    return {"filial_code": "001", "external_id": refs.code("N-" + suffix), "movement_number": f"QA-{refs._STAMP}-{suffix}",
            "movement_time": f"{refs.TODAY} 11:00:00", "from_room_code": ROOM, "from_person_code": NO_CODE, "to_room_code": ROOM,
            "to_person_code": NO_CODE, "robot_code": ROBOT, "warehouse_code": refs.WAREHOUSE_1, "status": "N",
            "items": [{"equipment_code": NO_CODE, "serial_number": NO_CODE}], **over}


@pytest.mark.parametrize("name, key, record", [
    pytest.param("Request import", "equipment_request", _request("RQ1"), id="request-mijoz_yoq_kod"),
    pytest.param("Request import", "equipment_request", _request("RQ2", room_code=NO_CODE), id="request-room_yoq_kod"),
    pytest.param("Request import", "equipment_request", _request("RQ3", warehouse_code=NO_CODE, person_code="10001"),
                 id="request-ombor_yoq_kod"),
    pytest.param("Movement import", "equipment_movement", _movement("MV1"), id="movement-mijoz_yoq_kod"),
    pytest.param("Movement import", "equipment_movement", _movement("MV2", from_room_code=NO_CODE), id="movement-room_yoq_kod"),
])
def test_api_602_equipment_import_rejected(api, name, key, record):
    """Equipment request / movement importi — daraja D. Yo'q kod → successes bo'sh, errors[0] tushunarli (xom emas).
    Hech qaysi holat yozuv yaratmaydi (bog'liq kod topilmaydi)."""
    refs.assert_import_rejected(_post(api, name, {key: [record]}), record["external_id"])


@pytest.mark.parametrize("name, key, date_key, old_range", [
    ("Request export", "equipment_request", "request_date", ("01.09.2026", "07.09.2026")),
    ("Movement export", "equipment_movement", "movement_date", ("14.12.2025", "20.12.2025")),
])
def test_api_604_equipment_export_limits(api, name, key, date_key, old_range):
    """Equipment request/movement export — limits bloki (has_limit=Y, 500/kun, day_range_limit 7) va eski hujjat sanasi
    oralig'i → 400 «В запросе указан большой период. Разрешённое количество дней = 7» (oraliq uzunligi 7 kun bo'lsa ham;
    oxirgi 7 kun ichida — 200). Jonli: created_on/modified_on oraliqlariga limit qo'llanmaydi.
    So'rovlar soni (request_quant / left_limit_quant) Allure'ga yoziladi (API-S-02 kuzatuvi)."""
    _, data = _rows(api, name, {"filial_codes": [{"filial_code": "001"}], "begin_modified_on": refs.TODAY,
                                "end_modified_on": refs.TODAY}, key)
    limits = data.get("limits") or {}
    allure.attach(str(limits), name=f"{name}: limits", attachment_type=allure.attachment_type.TEXT)
    assert limits.get("has_limit") == "Y" and limits.get("limit_quant") == "500" and limits.get("day_range_limit") == "7", \
        f"{name}: limits kutilgandek emas: {limits}"
    assert int(limits["left_limit_quant"]) + int(limits["request_quant"]) == 500, f"{name}: limit hisobi: {limits}"
    resp = _post(api, name, {"filial_codes": [{"filial_code": "001"}], f"begin_{date_key}": old_range[0],
                             f"end_{date_key}": old_range[1]})
    assert resp.status == 400 and "Разрешённое количество дней = 7" in resp.text, \
        f"{name}: {old_range} → 400 «Разрешённое количество дней = 7» kutilgan: {resp.status} {resp.text[:300]}"


def test_api_605_equipment_balance_export_ui(api, ui):
    """Equipment Balance / Export (export-only) ↔ UI «Остатки по рекламному оборудованию»: har yozuv — jihoz nomi, seriya
    raqami, ombor yoki mijoz (UI qatorida shu tartibda)."""
    rows, data = _rows(api, "Equipment Balance / Export", {"filial_code": "001", "limit": "50", "offset": "0"}, "data")
    if not rows:
        pytest.skip("ma'lumot yo'q: Equipment Balance bo'sh — serverda jihoz qoldig'i yo'q")
    assert data.get("count") == str(len(rows)), f"count={data.get('count')} va data uzunligi {len(rows)} farq qiladi"
    expected = {r["serial_number"]: f"{r['equipment_name']} | {r['serial_number']} | {r['warehouse_name'] or r['person_name']}"
                for r in rows}
    grid = ui.list_text("equipment_balance", len(rows), must=tuple(expected.values()))
    missing = [r for r in rows if expected[r["serial_number"]] not in grid]
    assert not missing, f"UI'da topilmadi: {[(m['equipment_name'], m['serial_number']) for m in missing]}. Grid: {grid[:800]}"


def test_api_606_workspaces_export_ui(api, ui):
    """Workspaces / Export (export-only) ↔ UI «Рабочие зоны»: har zona — nom, kod, tartib raqami, holat (ro'yxat) va
    birinchi QA zonasining kartasi (Код, Название, Статус). Faqat ko'rish."""
    rows, _ = _rows(api, "Workspaces / Export", {}, "room")
    assert len(rows) >= 3, f"Workspaces: kamida 3 zona kutilgan, keldi {len(rows)}"
    expected = [" | ".join([r["room_name"], r["room_code"], *([r["order_no"]] if r.get("order_no") else []), STATE_UI[r["state"]]])
                for r in rows]
    grid = ui.list_text("room", len(rows), must=tuple(expected))
    missing = [e for e in expected if e not in grid]
    assert not missing, f"UI «Рабочие зоны»: {missing} qatori topilmadi. Grid: {grid[:800]}"
    qa = next(r for r in rows if r["room_code"].startswith("QA"))
    ui.expect_view("room", f"/a2/anor/mrf/room_view?room_id={qa['room_id']}",
                   {"Код": qa["room_code"], "Название": qa["room_name"], "Статус": STATE_UI[qa["state"]]})


def test_api_607_persons_group_export_ui(api, ui):
    """Persons group / Export ↔ UI «Характеристики физических / юридических лиц»: faol guruhlar — nom, subtiplar soni, holat.
    Import — API-BUG-001 (test_api_103), shu sabab round-trip yo'q."""
    rows, _ = _rows(api, "Persons group / Export", {}, "person_group")
    active = [r for r in rows if r["state"] == "A"]
    assert active, "Persons group: faol guruh yo'q"
    for kind in ("N", "L"):
        group = [r for r in active if r["person_kind"] == kind]
        expected = [f"{r['name']} | {len(r['person_group_types'])} | {STATE_UI[r['state']]}" for r in group]
        grid = ui.list_text(f"person_group_{kind}", len(group), must=tuple(expected))
        missing = [e for e in expected if e not in grid]
        assert not missing, f"UI person_group_{kind}: {missing} topilmadi. Grid: {grid[:800]}"
