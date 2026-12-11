"""
T18 «Кадры и зарплата» test ma'lumotlari (e2e_xarid_sotuv/data.py uslubida).

Nomlash: <PREFIX><DDMM><HHMM>-<tur>  (s0: QA-KZ-10111730-Xodim004, s1: QA-S1-…). d = kz_date fixture — run belgisi,
session boshida BIR MARTA hisoblanadi; bir kunda qayta yurgizilsa nomlar takrorlanmaydi.
Bitta run ichida har test o'z yozuvini yaratadi — `tag` (masalan QAERR raqami «004») nomga qo'shiladi.
Mavjud QA_T18_ spravochniklar — FAQAT tanlash/o'qish uchun (o'zgartirilmaydi, o'chirilmaydi).
Manba: SmartUp_QA/_reja/_reja_javob/T18_javob_2.json, T18_javob_3.json.

Shard profili (CODE-055): `--profile` / QA_PROFILE (config/shards.py). Filialga xos qiymatlar — `_PROFILES`:
  s0 (mohir@xan, Toshkent, QA-KZ-) — avvalgidek; s1 (qa_s1_kz@xan, Buxoro, QA-S1-) — COWORK-039 yozuvlari.
Виды (QA_T18_Oklad/Ushlash/Oylik) — umumiy, ikkala filialda bir xil ИД (COWORK-019).
"""
from config.shards import active_profile, base_profile, shard

# Filialga xos ma'lumot. Отдел/Должность ИД'lari — jonli ro'yxatdan (s1: qa_s1_kz@xan, Buxoro, 17.11.2026 o'qildi).
# api_filial_id (CODE-054): API `filial_id` header'i — Физ. лицо shu filialga biriktiriladi (boshqa filialda xodim
# formasida ko'rinmaydi). UI so'rovlari header'idan o'qildi (21.11.2026): Toshkent 159720, Buxoro 159721.
_PROFILES = {
    "s0": {"otdel": {"id": 1781, "name": "QA_T18_Otdel"}, "lavozim": {"id": 1981, "name": "QA_T18_Lavozim"},
           "kassa_id": 2002, "bonus": True, "api_filial_id": "159720"},
    "s1": {"otdel": {"id": 1961, "name": "QA_S1_Otdel"}, "lavozim": {"id": 2241, "name": "QA_S1_Lavozim"},
           "kassa_id": 2003, "bonus": False, "api_filial_id": "159721"},
}
PROFILE = active_profile()
# CODE-053: xdist pool profili (s1b, s1c — s1 ning qo'shimcha worker user'lari) — filial ma'lumoti base profilniki
BASE_PROFILE = base_profile(PROFILE)
if BASE_PROFILE not in _PROFILES:
    raise RuntimeError(f"Кадры testlari «{PROFILE}» profili uchun sozlanmagan (mavjud: {', '.join(_PROFILES)}) — "
                       "tests/xtrade/kadry_zarplata/data.py _PROFILES")
PROFILE_KZ = _PROFILES[BASE_PROFILE]
PREFIX = shard(PROFILE)["prefix"]     # o'z yozuvlari prefiksi (s0 «QA-KZ-», s1 «QA-S1-»)
# S1 da yo'q narsalar (yaratilmaydi): ТП shtat (E2E-A, qa_kz_at@xan — Toshkent), КПЭ / Настройка бонуса — shularga bog'liq
# testlar S1 da skip (conftest), S0 da o'zgarishsiz.
NO_BONUS_REASON = (f"{PROFILE.upper()} da ТП shtat / КПЭ / bonus sozlamasi yo'q (Buxoro'da yaratilmaydi) — S0 da yuradi")


def names(d: str, tag: str = "") -> dict:
    """Testlar yaratadigan yozuvlar nomi (d = <DDMM><HHMM>, tag = test belgisi, masalan «004»)."""
    p = f"{PREFIX}{d}"
    return {
        "xodim":      f"{p}-Xodim{tag}",    # Сотрудник (Физ. лицо inline), Табельный номер = shu nom (K22)
        "hisob":      f"{p}-Hisob{tag}",    # Расчет зарплаты (K23/K24)
        "avans":      f"{p}-Avans{tag}",    # Выплата: Аванс (K25)
        "tolov1":     f"{p}-Tolov1{tag}",   # Выплата, Выдано = Да (K27)
        "tolov2":     f"{p}-Tolov2{tag}",   # Выплата, Выдано = Нет (K28)
        "bonus":      f"{p}-Bonus{tag}",
        "oper_type":  f"{p}-Vid{tag}",      # smoke CRUD: Вид начисления/удержания/выплаты
        "kpi":        f"{p}-KPI{tag}",      # КПЭ по штатам (BUG-196)
    }


# Mavjud spravochniklar (ИД — jonli muhitda, T18_javob_2). Faqat tanlanadi.
SPR = {
    "oklad":   {"id": 202721, "name": "QA_T18_Oklad"},    # Вид начисления (НДФЛ 12%, ИНПС/ЕСП Нет)
    "ushlash": {"id": 202722, "name": "QA_T18_Ushlash"},  # Вид удержания
    "oylik":   {"id": 202723, "name": "QA_T18_Oylik"},    # Вид выплаты (Счет дебет 6710)
    "otdel":   PROFILE_KZ["otdel"],      # Отдел (filialga xos: s0 QA_T18_Otdel 1781, s1 QA_S1_Otdel 1961)
    "lavozim": PROFILE_KZ["lavozim"],    # Должность (s0 QA_T18_Lavozim 1981, s1 QA_S1_Lavozim 2241)
}

ENV = {
    "kassa":    "Основная касса",            # ikkala filialda shu nom (s0 ИД 2002, s1 ИД 2003 — PROFILE_KZ)
    "currency": "Узбекский сум",
    # CODE-057: Физ. лицо inline (xodim formasi) — «birinchi variant» o'rniga nom. Jonli (21.11.2026, S0/S1/S2 bir xil,
    # kompaniya bo'yicha): Группа yagona «A»; Категория A/B/C → «A».
    "np_group":    "A",
    "np_category": "A",
}

# КПЭ по штатам (BUG-196): mavjud shtat — FAQAT KPI qatorida tanlanadi (T18_javob_4 → kpi_zanjir).
KPI = {
    "type":  "Сумма заказов",
    "role":  "Торговый представитель",
    "shtat": "QA_T18_a2_Shtat",   # ИД 449962
}

# Summalar (so'm)
SUM = {
    # CODE-006 (Mokhir qarori, variant b): Основная касса sarfi run'iga ≈ 20 000 (002: avans; 003: avans + tolov1).
    "oklad":     30_000,   # начислено (НДФЛ 12% = 3 600, К выплате 26 400)
    "tolov1":    10_000,   # выплата, Выдано = Да
    "avans":      5_000,
    "tolov2":     2_000,   # выплата, Выдано = Нет
    "kichik":   100_000,   # bug-variantlar (K23 A–G)
    "tahrir":   150_000,   # BUG-193/195: tahrirdagi yangi Начислено
    "kpi_cel1": 1_000_000,  # BUG-196: КПЭ Цель
    "kpi_cel2":   500_000,
}

NDFL_RATE = 0.12  # QA_T18_Oklad: НДФЛ 12%


# Smoke: TC-KDR-*-001 dan kutilgan ustunlar/tugmalar (SmartUp_QA/Test_caselar_json_hammasi.json).
# Test case o'zgarsa — shu yerda yangilanadi; natijaga moslab o'zgartirilmaydi (CLAUDE.md 3).
# 10.11.2026 (COWORK-002): EMP/PAY/REP-001 dan «Закрыть» olib tashlandi — umumiy a2 UI o'zgarishi.
SMOKE = {
    "emp": {
        "tc": "TC-KDR-EMP-001",
        "columns": ["Табельный номер", "Ф.И.О.", "ПИНФЛ", "Руководитель", "Отдел", "Должность", "Разряд", "Статус"],
        "buttons": ["Создать"],
    },
    "bok": {
        "tc": "TC-KDR-BOK-001",
        "columns": ["Месяц", "Номер", "Дата", "Название", "Начислено в базовой валюте",
                    "Удержано в базовой валюте", "Примечание", "Проведено", "Валюта"],
        "buttons": ["Создать"],
    },
    "pay": {
        "tc": "TC-KDR-PAY-001",
        "columns": ["Номер", "Дата выдачи", "Тип выплаты", "Сумма", "Примечание", "Статус", "Валюта",
                    "Выдано", "Осталось", "Касса", "Расчетный счет"],
        "buttons": ["Создать", "Добавить аванс"],
    },
    "bon": {
        "tc": "TC-KDR-BON-001",
        "columns": ["Название", "Роль", "Дата плана", "Дата изменения", "Дата создания", "Изменил",
                    "Планы", "Создал"],
        "buttons": ["Настройка бонусной системы", "Результат бонусной системы", "Создать"],
    },
    "acc": {
        "tc": "TC-KDR-ACC-001",
        "columns": ["Код", "Название", "Альтернативное название", "Примечание", "Бухгалтерский учет",
                    "Наличие НДФЛ", "Наличие ИНПС", "Наличие ЕСП", "Статус"],
        "buttons": ["Создать", "Закрыть"],
    },
    "ded": {
        "tc": "TC-KDR-DED-001",
        "columns": ["Код", "Название", "Альтернативное название", "Примечание", "Бухгалтерский учет",
                    "Статус", "Счет (дебет)", "Счет (кредит)"],
        "buttons": ["Создать", "Закрыть"],
    },
    "pyt": {
        "tc": "TC-KDR-PYT-001",
        "columns": ["Код", "Название", "Альтернативное название", "Примечание", "Бухгалтерский учет",
                    "Статус", "Счет (дебет)", "Счет (кредит)"],
        "buttons": ["Создать", "Закрыть"],
    },
    "rep": {
        "tc": "TC-KDR-REP-001",
        "labels": ["Тип даты", "Месяц", "Период", "Отделы", "Должности", "Сотрудники",
                   "Всегда отображать знаки после запятой"],
        "buttons": ["Сформировать", "Скачать Excel"],
    },
}


# ======================================================================================================================
# E2E zanjiri (CODE-007): KPI → buyurtma → bonus → oylik → avans → to'lov → hisobot
# ======================================================================================================================
# Avtotest shtati/useri/xodimi — COWORK-005 1-qism yaratadi (SmartUp_QA/_reja/_reja_javob/T18_javob_5.json → at_shtat).
# FAQAT tanlanadi (o'zgartirilmaydi). ИД'lar kelguncha None — e2e/conftest.py zanjirni RuntimeError bilan to'xtatadi.
AT = {
    "shtat":    "QA-KZ-AT-Shtat",
    "xodim":    "QA-KZ-AT-Xodim",          # Сотрудник / Физ. лицо = Пользователь Ф.И.О.
    "user":     "qa_kz_at@xan",            # faqat ma'lumot: E2E bu user bilan login QILMAYDI (admin mohir@xan)
    "robot_id": 449980,                    # Штат ИД (T18_javob_5 → at_shtat, 11.11.2026)
    "user_id":  446235,                    # Пользователь = Физ. лицо ИД
    "employee_id": 446235,
}

ORDER = {
    "zona":       "Room - Yashnobod",
    "client":     "Client-1",
    "sklad":      "WH-Yashnobod",           # 623056 dagi kabi (T18_javob_4 kpi_zanjir 4)
    "price_type": "Sotish sum",
    "product":    "TMS-1",
    "qty":        1,
    "price":      10_000,                   # TMS-1 narxi (Sotish sum), 623056 da tasdiqlangan
    "payment_type": "Наличные деньги",      # A02-16-047 ni chetlab o'tadi
}

E2E = {
    "kpi_cel":     10_000,     # КПЭ Цель (sekin terish — BUG-196 chetlab)
    "bonus":        1_000,     # Сумма бонуса (100% выполнение)
    "bonus_min":       50,     # Линейная: Минимальный порог (%) — Cowork 2462 dagi kabi
    "bonus_max":      100,     # Максимальный порог (%)
    "oklad":       30_000,     # Расчет зарплаты QA_T18_Oklad (НДФЛ 12% = 3 600)
    "avans":        5_000,     # Выдано ✓ → kassa
    "vyplata":     10_000,     # Выдано ✓ → kassa (Забронировать → Завершить)
}
# Kassa sarfi run'iga: avans + vyplata = 15 000.


# CODE-013: yangi TC'lar (13.11.2026 COWORK-008, Test_caselar_json_hammasi.json). Hisob summalari TC'dagidek (kassa
# sarfi yo'q); to'lovlar kichik (vazifa 5-band, 1 000–5 000): run'iga kassa sarfi PAY-007 2×2 000 + PAY-008 3 000 = 7 000
# (QAERR-022 to'lovi 1 000 Черновик da qoladi — kassa hujjati o'tkazilmaydi).
BOK7 = {"a": 100_000, "b": 200_000, "c": 300_000, "a2": 50_000}
PAY7 = {"oklad": 30_000, "tolov": 2_000}
PAY8 = {"oklad": 30_000, "tolov": 3_000}
Q022 = {"oklad": 30_000, "tolov": 1_000}

# CODE-014: kashfiyot 13.11 (COWORK-009). Hisob summalari kassa sarfisiz; PAY-009 to'lovi = Задолженность (4 400).
REP4 = {"oklad": 30_000}                                    # oy N va N+1 hisobi (o'z xodimi)
PAY9 = {"oklad": 5_000}                                     # К выплате 4 400 → to'liq to'lanadi (kassa 4 400)
ACC9 = {"ndfl": 10, "inps": 1, "esp": 12, "amount": 1_000_000}
Q023 = {"amount": 100_000}                                  # BUG-205: Начислено xodimdan oldin (BUG-191 sharti)
Q024 = {"ndfl": 100, "inps": 1, "esp": 12, "amount": 100_000}
Q025 = {"oklad": 30_000, "new": 40_000}

# CODE-018: kashfiyot 14.11 (COWORK-010, BUG-208…210). Bonus chegarasi — o'z КПЭ + sozlama, AT shtat (Утвердить YO'Q,
# kassa sarfi yo'q). Bonus kichik (1 000): ulush aniq ko'rinadi (75 % → 750), E2E-A qator jamiga ta'siri minimal.
B05 = {"bonus": 1_000, "min": 50, "max": 100, "cel0": 10_000, "park": 999_999_999}
Q028 = {"oklad": 30_000}

# CODE-023: kashfiyot 15.11 (COWORK-012; BUG-211, BUG-193 Выплата varianti). To'lovlar 1 000 dan — kassa sarfi
# run'iga +3 000 (PAY-011 1 000 Завершена; BOK-009 va QAERR-006 Выплата to'lovlari tozalashda Черновик → o'chiriladi).
PAY11 = {"oklad": 30_000, "tolov": 1_000}
BOK9 = {"oklad": 30_000, "tolov": 1_000}
Q006V = {"oklad": 30_000, "tolov": 1_000}
Q029 = {"oklad": 30_000}
# QAERR-029: o'z QA bo'limi — doimiy (bir marta yaratiladi, keyingi run'lar qayta ishlatadi; yig'ilmaydi)
OWN_OTDEL = {"name": f"{PREFIX}Otdel029", "code": f"{PREFIX}029"}

# CODE-025: kashfiyot 16.11 (BUG-212…214, PAY-012). Kassa: faqat PAY-012 Завершить (1 000), u Черновik → o'chiriladi
# (kassa hujjati ham o'chadi — kassaga yakuniy ta'sir 0); 031/032 — Выдано'siz Черновик, o'chiriladi.
Q030 = {"a": 300_000, "b": 200_000, "new": 300_000}   # BUG-212 qadamlari (kassa yo'q)
Q031 = {"oklad": 30_000, "tolov": 1_000}
Q032 = {"oklad": 30_000, "tolov": 1_000, "len": 2_000}
PAY12 = {"oklad": 30_000, "tolov": 1_000}

# CODE-080: Lead hukmlari 22.11/24.11 (BUG-222, 223, 226; BUG-213 «Рассчитать» va BUG-207 Сотрудник/Вид начисления
# variantlari). Kassa sarfi yo'q: to'lovlar Выдано'siz; Черновик o'chiriladi, Завершена/Забронирована → Черновик → o'chiriladi.
Q033 = {"oklad": 100_000, "uderzh": 10_000}           # BUG-222: 100 000 − НДФЛ 12 000 − Удержание 10 000 = 78 000
Q034 = {"oklad": 100_000, "first": 50_500, "over": 200_000, "rounding": "#000.000000"}   # BUG-223 (Задолженность 88 000)
Q035 = {"oklad": 100_000, "first": 50_000, "over": 200_000}                              # BUG-226 (Задолженность 88 000)
Q031R = {"oklad": 500, "rounding": "#000.000000"}     # BUG-213 «Рассчитать»: Задолженность 440 → yaxlitlash → 0
Q025V = {"ndfl": 12, "inps": 1, "esp": 12, "new_ndfl": 15}   # BUG-207 Вид начисления: B Ставка НДФЛ 12 → 15

# CODE-081: COWORK-062 TC'lari. PAY-013 — TC'dagi 50 000 / 70 000 o'rniga kichik summalar (kassa sarfi run'iga 2 000;
# avans TC tozalashi bo'yicha Завершена qoladi). REP-005 — TC'dagi «Bonus nachisleniya» (begona Вид) o'rniga QA_T18_Oklad
# (НДФЛ 12 %: 100 000 → К выплате 88 000); farq (delta) tekshiriladi, mutlaq qiymat emas (BUG-189).
PAY13 = {"oklad": 30_000, "first": 1_000, "second": 2_000}
REP5 = {"oklad": 30_000, "late": 100_000}
