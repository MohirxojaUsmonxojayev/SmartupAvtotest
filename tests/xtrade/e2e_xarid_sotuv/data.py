"""
E2E test ma'lumotlari — docs/e2e/E2E_test_cases.md dan.
Nomlardagi {d} → yugurish belgisi (rdate fixture).
CODE-051: shard profili (`--profile`). s0 — o'zgarishsiz (QA-E2E-, Toshkent qiymatlari). s2 — Astana: prefiks QA-S2-E2E,
muhit qiymatlari _ENV_PROFILE dan (COWORK-042/043).
"""
from config.shards import DEFAULT_PROFILE, active_profile, shard

PROFILE = active_profile()
P = "QA-E2E" if PROFILE == DEFAULT_PROFILE else f"{shard(PROFILE)['prefix']}E2E"   # s2 → «QA-S2-E2E»


def names(d: str) -> dict:
    """<P>-...-<d> nomlar (d = rdate; P — profil prefiksi)."""
    return {
        "tmc":            f"{P}-TMS-{d}",
        "tmc_code":       f"{P}-{d}",
        "legal_person":   f"{P} Postavshik MChJ {d}",
        "legal_code":     f"{P}-YUR-{d}",
        "natural_person": f"{P} Mijoz{d}",
        "natural_code":   f"{P}-FIZ-{d}",
        "warehouse":      f"{P} Sklad {d}",
        "purchase_req":   f"{P}-ZR-{d}",
        "purchase_order": f"{P}-ZZ-{d}",
        "purchase":       f"{P}-ZK-{d}",
        "input_doc":      f"{P}-PS-{d}",
        "sale_order":     f"{P}-SZ-{d}",
        "sale_ttn":       f"QA-TTN-{d}",          # TC-12 9-qadam
        "sale_sf":        f"QA-SF-S-{d}",         # TC-12 9-qadam
        "contract":       f"{P}-DOG-{d}",
        "pay1":           f"{P}-PAY1-{d}",
        "pay2":           f"{P}-PAY2-{d}",
    }


def tmc_full(d: str) -> dict:
    """TC-E2E-01 ТМЦ to'liq ma'lumoti. «Наборы ТМЦ» — ENV["tmc_set"] (zanjir uchun SHART, CODE-050); qolgan
    tavsifiy dropdownlar (Производители, Тип кейса, Торговая марка …) — birinchi variant (zanjirga ta'sir qilmaydi)."""
    return {
        "name":        f"{P}-TMS-{d}",
        "unit":        "шт",
        "alt_name":    f"{P} TMS alt {d}",
        "barcode1":    f"4780000{d}01",
        "barcode2":    f"4780000{d}02",
        "code":        f"{P}-{d}",
        "order_no":    "999",
        "order_no_edit": "998",
        "ikpu":        "00000000000000001",
        "article":     f"QA-ART-{d}",
        "tnved":       "0000000000",
        "case1_qty":   "10",
        "case2_qty":   "5",
        "weight_net":  "1.2",
        "weight_gross": "1.5",
        "liter":       "0.75",
        "tip":         "Товар",     # Типы ТМЦ chip
    }


def legal_full(d: str) -> dict:
    """TC-E2E-03 Юридическое лицо (ta'minotchi) to'liq ma'lumoti. GPS/Файлы — mustasno (spec)."""
    return {
        "full_name":  f"{P} Postavshik MChJ {d}",
        "alt_name":   f"{P} Postavshik",
        "code":       f"{P}-YUR-{d}",
        "barcode":    f"4780000{d}11",
        "zip":        "100000",
        "web":        "qa-e2e.uz",
        "phone":      f"+99890{d[1:]}",        # UNIQUE, +998+9 raqam (dup_val_on_index oldini oladi)
        "telegram":   f"@qa_e2e_{d}",          # UNIQUE
        "email":      f"qa.e2e.{d}@example.com",  # UNIQUE
        "inn":        f"3{d}",                 # UNIQUE, 9 raqam (ИНН должен быть уникальным!)
        "oked":       "46900",
        "vat":        f"326{d}0",              # UNIQUE, 12 raqam (НДС дубликат bo'lmasin)
        "region":     "Toshkent",
        "address":    "Toshkent, QA ko'chasi 1",
        "orientir":   "QA mo'ljal",
        "post_addr":  "100000, Toshkent",
        # Расчетный счет (dialog)
        "bank_acc_name": f"{P} hisob",
        "bank_mfo":      "00014",
        "bank_name":     "Расчетно-кассовый центр Центрального банка по г. Ташкенту",  # МФО 00014
        "bank_acc_no":   f"202080009{d}000",   # UNIQUE, 20 raqam
        "bank_note":     "QA",
        # Контактные лица (dialog)
        "contact_fio":   "QA Kontakt",
        "contact_phone": "+998900000002",
        "contact_bday":  "01.01.1990",
        # Договор (dialog)
        "contract_name": f"{P} shartnoma {d}",
        "contract_no":   f"{P}-DOG-{d}",
        "contract_sum":  "10000000",
        # Примечание
        "note":          f"{P} izoh",
        # Руководящие должности
        "dir_first":  "Direktor", "dir_last": "QA", "dir_middle": "Testovich",
        "acc_first":  "Buxgalter", "acc_last": "QA", "acc_middle": "Testovna",
    }


def natural_full(d: str, legal_person: str = "") -> dict:
    """TC-E2E-04 Физическое лицо (mijoz) to'liq ma'lumoti. GPS/Файлы — mustasno.
    legal_person — «Юридическое лицо» ulanishi (TC-03 ta'minotchi); bo'sh bo'lsa select_first."""
    return {
        "surname":    f"{P}",
        "first_name": f"Mijoz{d}",             # Имя * (autocomplete, erkin matn)
        "middle":     "Testovich",
        "code":       f"{P}-FIZ-{d}",
        "bday":       "01.01.1995",
        "passport":   f"AA{d[1:]}",            # 2 harf + 7 raqam (UNIQUE)
        "region":     "Toshkent",
        "address":    "Toshkent, QA 2",
        "post_addr":  "100000",
        "legal_person": legal_person,
        "phone":      f"+99891{d[1:]}",        # UNIQUE (legal'dan farqli prefiks)
        "pnfl":       f"3{d}00000",            # ПНФЛ 14 raqam (UNIQUE)
        "telegram":   f"@qa_mijoz_{d}",        # UNIQUE
        "email":      f"qa.mijoz.{d}@example.com",  # UNIQUE
        "web":        "qa-mijoz.uz",
        # Расчетный счет (TC-03 kabi)
        "bank_acc_name": f"{P} hisob FIZ",
        "bank_mfo":      "00014",
        "bank_name":     "Расчетно-кассовый центр Центрального банка по г. Ташкенту",
        "bank_acc_no":   f"202080009{d}001",   # UNIQUE 20 raqam
        "bank_note":     "QA",
        # Договор
        "contract_name": f"{P} shartnoma FIZ {d}",
        "contract_no":   f"{P}-DOGF-{d}",
        "contract_sum":  "5000000",
        # Примечание / Адреса доставки
        "note":          f"{P} mijoz izoh",
        "deliv_short":   f"QA yetkazish {d}",
        "deliv_full":    "Toshkent, QA yetkazish ko'chasi 2",
    }


def warehouse_full(d: str) -> dict:
    """TC-E2E-06 Склад to'liq ma'lumoti. GPS — mustasno."""
    return {
        "name":      f"{P} Sklad {d}",
        "code":      f"{P}-WH-{d}",
        "order_no":  "999",
        "height":    "3",
        "width":     "10",
        "length":    "20",
        "volume":    "600",          # 3×10×20 (avto hisoblanmaydi — qo'lda)
        "note":      f"{P} ombor",
        "address":   "Toshkent, QA 3",
        "orientir":  "mo'ljal",
        "region":    "Toshkent",
    }


# Doimiy qiymatlar (muhit ma'lumotiga tayanadi — kerak bo'lsa moslanadi)
ENV = {
    "unit":          "шт",                     # Ед. изм.
    "room":          "Room - Yashnobod",        # Рабочая зона (buyurtma uchun shart)
    # CODE-050 (COWORK-040): ТМЦ «Наборы ТМЦ» — Room - Yashnobod zonasiga bog'langan to'plam. «Birinchi variant» olinmaydi:
    # alifbo bo'yicha birinchisi boshqa QA yozuvi (QA-CB-1711-5046 nabor, boshqa zona) bo'lib qolgan → Подбор bo'sh.
    "tmc_set":       "TMS",
    "price_sell":    15000,                      # Sotish sum (Цена продажи)
    "price_buy":     10000,                      # Olish sum / xarid narxi (Цена закупа)
    "price_type_sell": "Sotish sum",             # TC-02: narx turi (Цена продажи, Узбекский сум)
    "price_type_buy":  "Olish sum",              # TC-02: narx turi (Цена закупа, Узбекский сум)
    "payment_type":  "Наличные деньги",
    "currency":      "Узбекский сум",
    "shtat":         "Main Manager",            # TC-12 Step1 «Штат»
    "kassa":         "Основная касса",          # TC-16 Оплата от клиента
    # CODE-057: Физ. лицо «Характеристики» — «birinchi variant» o'rniga nom. Jonli (21.11.2026, S0/S1/S2 bir xil, kompaniya
    # bo'yicha): Группа yagona «A»; Категория A/B/C → «A»; Тип Клиент/Контактное лицо/Сотрудник → «Клиент».
    "np_group":      "A",
    "np_category":   "A",
    "np_type":       "Клиент",
}

# CODE-051: shard profili bo'yicha muhit qiymatlari (S0 da yo'q — ENV o'zgarishsiz). Faqat mavjud yozuvlar; yo'g'i yaratilmaydi.
_ENV_PROFILE = {
    # Astana (COWORK-042/043/046): zona QA-S2-Zona 18969, kassa QA-S2-Kassa 22425 (USD + UZS), narx turlari UZS.
    # Faqat NOM bo'yicha tanlanadi (ИД izohda — ma'lumot uchun). Asosiy valyuta USD; UZS kursi 1 USD = 12 000 (19.11.2026).
    "s2": {
        "room":            "QA-S2-Zona",
        "shtat":           "QA-S2-XS-Shtat",       # qa_s2_xs Штат 454264 (zona QA-S2-Zona)
        "kassa":           "QA-S2-Kassa",
        "price_type_sell": "Sotish sum S2",        # «Sotish sum» nomi kompaniya bo'yicha band
        "price_type_buy":  "Olish sum S2",         # COWORK-046: ИД 74140, kod S2003, Цена закупа, UZS
        "tmc_set":         "QA-S2-TMS",            # COWORK-046: Набор ТМЦ ИД 13983 (QAS2TMS) → QA-S2-Zona; boshida 0 ТМЦ —
                                                   # TC-01 yangi ТМЦ ni shu to'plamga qo'shadi (Подбор TC-12 shunga tayanadi)
    },
}
ENV.update(_ENV_PROFILE.get(PROFILE, {}))

# Kutilgan raqamlar (har qadamда FARQ sifatida assert qilinadi)
EXPECTED = {
    "req_qty":        100,        # запрос miqdori
    "purchase_sum":   1_000_000,  # закупка (100 × 10 000)
    "order_qty":      30,          # sotuv buyurtmasi
    "order_sum":      450_000,     # 30 × 15 000
    "return_qty":     5,           # qaytarish
    "return_sum":     75_000,      # 5 × 15 000
    "pay1":           200_000,
    "pay2":           175_000,
    # qoldiq: 100 → (sotuvdan keyin доступно 70) → qaytarishdan keyin 75
    "stock_after_input":  100,
    "stock_after_return": 75,
    # mijoz qarzi: 450 000 → 375 000 (qaytarish) → 175 000 (pay1) → 0 (pay2)
    "client_debt_steps":  [450_000, 375_000, 175_000, 0],
    "supplier_debt":      1_000_000,
}
