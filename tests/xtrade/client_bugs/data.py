"""client_bugs — test ma'lumotlari (spravochniklar faqat TANLANADI; yangi yozuvlar `cb_prefix` bilan).

Manba: Cowork TC'lari (SmartUp_QA/Regression, TC-CB-*) — filial Toshkent, a2 UI. Nomlar jonli s0 (mohir@xan / Toshkent)
da tasdiqlangan (CODE-074, 22.11.2026). s3 (qa_s3_cb@xan / Toshkent) — xuddi shu filial: nomlar bir xil, lekin
22.11.2026 holatida S3 Штат'iga «Рабочая зона» va omborlar biriktirilmagan (zakaz/aksiya formasida variant yo'q) —
testlar `require_option` orqali aniq «muhit» xatosi bilan to'xtaydi (MOKHIR: S3 muhitini to'ldirish).
"""
ZONA = "Room - Yashnobod"
SHTAT = "Main Manager"
CLIENT_A = "QA-E2E Mijoz3010"            # «QA-E2E Mijoz3010 Testovich» (Room - Yashnobod)
CLIENT_A_FULL = "QA-E2E Mijoz3010 Testovich"
CLIENT_B = "Client-1 Yashnobod"         # TC-CB-4961: faqat tanlanadi, zakaz saqlanmaydi
SKLAD = "WH-Yashnobod"
PRICE_TYPE = "Rozrichnaya"              # TMS-1 = 110 (тенге)
PAYMENT_CASH = "Наличные деньги"

TMS1 = "TMS-1"                           # код 1000, TMS maker
TMS1_FULL = "TMS-1 / TMS maker / Toshkent"
TMS1_PRICE = 110
TMS2 = "TMS-2"                           # код 2003
TMS_LITR = "TMS litr"                    # код 110011
SUPPLIER = "TMS maker"
TMS1_CODE = "1000"                       # aksiya qidiruvi kod bo'yicha (nom bo'yicha QA-E2E-TMS-… bosib ketadi)
TMS_LITR_CODE = "110011"
TMS_LITR_PRICE = 100                     # Rozrichnaya (CODE-075, TC-CB-9722 / 10124)
EXPEDITOR = "Aliyev Ali"                 # TC-CB-7926 / 9159: mavjud экспедитор (faqat tanlanadi)
VAN = "BMWxan|10B888BB"                  # Автотранспорт varianti (ko'rishda «BMWxan»); raqami QA-VAN-… bilan bir xil
VAN_NAME = "BMWxan"
KASSA = "Основная касса"                 # TC-CB-8997 (Оплата от клиента, Наличные деньги)
PAYMENT_TRANSFER = "Перечисление"
PRICE_TYPE_SUM = "Sotish sum"              # TMS-1 = 10 000 so'm (vozvrat TC-lari: zakaz so'mda)
TMS1_PRICE_SUM = 10_000
# TC-CB-8548: «Возвраты и отказы» → «Экспедиторы» — filialdagi «Экспедитор» rolidagi user (Cowork, 17.11) va
# экспедитор bo'lmagan mavjud user'lar (Main Manager / Cowork rollari; zakaz «Экспедитор» ro'yxatida bor)
EXPEDITOR_ROLE_USER = "QA_Ekspeditor"
NON_EXPEDITOR_USERS = ("Usmonxo'jayev Mohir", "QA_Cowork", "Aliyev Ali")
PRICE_TYPE_USD = "Sotish dollar"         # TC-CB-7080: TMS-2 = 1.5, QA TMC = 1.25
QA_TMC_7080 = "QA-CB-1711-7080"          # Cowork QA TMC (код QA-CB-7080, Sotish dollar 1.25, WH-Yashnobod qoldig'i 10)
QA_TMC_7080_CODE = "QA-CB-7080"
# Cowork QA mijozi (Room - Yashnobod, faqat so'm qarzi; 18.11 COWORK-041) — FAQAT O'QISH: TC-CB-5066 da «Доставлен»
# zakaz 921144 mijozi sifatida qidiriladi. CODE-075-fix: TC-CB-6560 / 5980 unga tegmaydi — o'z QA mijozlari
# `<cb_prefix>6560 Mijoz` / `<cb_prefix>5980 Mijoz` (_client.ensure_client: yo'q bo'lsa yaratiladi, saqlanib qoladi).
CLIENT_B5980 = "QA-CB-1811-5980 Mijoz"
# TC-CB-5066 (Cowork, COWORK-035/041): QA-C040-TMC — 18–22.11.2026 da Архив zakaz 921149 (2 × 1 000 = 2 000, tannarx
# 1 000) va «Доставлен» zakaz 921144 (5 × 1 000 = 5 000, mijoz QA-CB-1811-5980 Mijoz). O'tgan davr — o'zgarmaydi.
GP_TMC = "QA-C040-TMC"
GP_PERIOD = ("18.11.2026", "22.11.2026")
GP_DELIVERED_DEAL = "921144"
GP_ARCHIVE_REVENUE = 2_000
GP_DELIVERED_REVENUE = 5_000
# TC-CB-6915 (CODE-079): «Заказ (импорт)» fayli ИД'lari — s0 / Toshkent (25.11.2026 jonli, order+add:rooms/robots;
# import natijasida nomlar tasdiqlandi). Штат — test user'ning «Main Manager» i (Cowork «QA-Cowork-Shtat» 452560 EMAS).
IMPORT_ZONA_ID = 2502                     # Room - Yashnobod
IMPORT_SHTAT_ID = 438161                  # Main Manager (Usmonxo'jayev Mohir)
IMPORT_CLIENT_ID = 405211                 # QA-E2E Mijoz3010 Testovich
IMPORT_SKLAD_ID = 2031                    # WH-Yashnobod
IMPORT_PRICE_TYPE_ID = 65266              # Rozrichnaya (тенге; TMS-1 = 110)
# TC-CB-5888 (CODE-079): «Ввод начальных остатков оборудования клиента» importi — mavjud jihoz ТМЦ (Cowork 18.11 ham
# shuni ishlatgan; QA jihoz xarakteristikasi yo'q). Hujjat saqlanadi, проведено QILINMAYDI.
EQUIP_CODE = "2002"
EQUIP_NAME = "Welcome add"
# TC-CB-6877 (CODE-079): «КПЭ клиентов по ТМЦ» importi «по коду» — Room - Yashnobod kodi (Cowork fayli, 18.11)
ZONA_CODE = "1000001"
# CODE-082 (4-partiya) -------------------------------------------------------------------------------------------------
# TC-CB-9538: Cowork QA aksiyasi (QA-CB-1611-6979, 16.11) — faqat «Изменить» bilan ochiladi, saqlanmaydi
ACTION_9538_ID = 258617
# TC-CB-6926/6927: «Акт-сверки» — QA mijoz (04.11.2026: zakaz 599459 375 000 + kassa 200 000 / 175 000; COWORK-035)
RECON_CLIENT = "QA-E2E Mijoz03111701"
RECON_BEGIN = "01.10.2026"
# TC-CB-10255: «Анализ работы команд» — Room - Yashnobod Штат'ining joriy rahbari (Cowork 17.11 xlsx)
ZONA_LEADER = "Azizov Aziz"
# TC-CB-6926: «Акт-сверки» → «Проекты» — filialning faol proyektlari (Cowork 22.11; nofaollari ro'yxatda bo'lmasligi kerak)
ACTIVE_PROJECTS = ("Test project 2", "test_api-project2", "test_api_project", "test_subfilial", "Другие")
# TC-CB-3859: mobil vizit (Cowork 22.11, «Конструктор отчётов по визитам») — boshlang'ich ≠ yakuniy koordinata
VISIT_3859 = {"id": "20943", "start": "41.31100489,69.23910826", "end": "41.3109554,69.2390245"}
# TC-CB-6579: «Выплаты» to'lov turi «Naqd1» (oper_type_id, s0) va QA bo'limlari (Cowork 22.11 tanlagan)
PAYMENT_OPER_TYPE = 2132
QA_OTDELS = ("QA-DIV-1", "QA-KZ-Otdel029")
# TC-CB-3479: TMS-1 product_id (ТМЦ kartasi `inventory_view?product_id=`; inventory_list:table, 26.11)
TMS1_PRODUCT_ID = 66157
