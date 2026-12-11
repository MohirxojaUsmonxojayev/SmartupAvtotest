# e2e/ — T18 E2E (CODE-008: ikki mustaqil zanjir)

## bonus/ — E2E-A (marker `e2e_bonus`), har run (CODE-010: oxirida o'z hisobini o'chiradi)
`QA-KZ-AT-Shtat` / `QA-KZ-AT-Xodim` (COWORK-005, `data.AT`), admin `mohir@xan`.

| № | Fayl | Qadam | Assert |
|---|---|---|---|
| 01 | test_kz_e2e_01_kpi.py | КПЭ по штатам, Цель 10 000 (sekin terish) | Цель = 10 000 |
| 02 | test_kz_e2e_02_bonus_setting.py | Настройка: 1 000, Линейная 50–100 %, Матрица → AT shtat | saqlandi |
| 03 | test_kz_e2e_03_order.py | Заказ TMS-1 × 1 × 10 000 → Архив | Архив, 10 000, ТП avtomatik |
| 04 | test_kz_e2e_04_dashboard.py | Дашборд по КПЭ | Факт ≥ baza + 10 000 |
| 05 | test_kz_e2e_05_bonus_result.py | Результат → Обновить | Факт = baza (03) + 10 000, Цель 10 000, Выполнение = Факт/Цель, к оплате 1 000 |
| 06 | test_kz_e2e_06_utverdit.py | Утвердить → Расчет зарплаты → **Сохранить** (Провести yo'q) | saqlandi, xodim, Начислено = Результат qatori к оплате |
| 07 | test_kz_e2e_07_cleanup.py | o'z hisobini «Удалить» (ИД + Номер QA-KZ- tekshiruvi) | Результат qatori «ochiq» |

- **Qulf (K-3):** «Утвердить» hisobi qatorni qulflaydi; hisob o'chirilsa ochiladi (COWORK-007). 07 shu run hisobini
  o'chiradi; 06/07 yiqilsa — `bonus_book_cleanup` teardown o'chiradi (faqat shu run ИД si/nomi).
  `bonus/conftest.py` boshida qatorni tekshiradi; «qulflangan» bo'lsa butun E2E-A skip (sabab + bog'liq hisob ИД si).
- Yig'ilish: har run yangi KPI, sozlama va buyurtma qo'shadi — Факт oy davomida o'sadi, shuning uchun 05 farqni,
  06 qator jamini tekshiradi. CODE-021: session teardown hisob o'chirilgach shu run'ning o'z sozlamasi → o'z КПЭ ni
  o'chiradi (`delete_own_row`, xato — ogohlantirish) — «Количество показателей» yig'ilmaydi; buyurtmalar qoladi.
- 06 «Провести» chiqarilgan: A02-02-019 (Счет 4210) — COWORK-006 natijasigacha. Месяц/вид (K-1/K-2) — faqat Allure.

## oylik/ — E2E-B (marker `e2e`), har run
| № | Fayl | Qadam | Assert |
|---|---|---|---|
| 01 | test_kz_e2e_01_xodim.py | o'z xodimi (QA_T18_Otdel/Lavozim) | ro'yxatda Активный |
| 02 | test_kz_e2e_02_oklad.py | QA_T18_Oklad 30 000 → Провести | НДФЛ = Удержано = 3 600 |
| 03 | test_kz_e2e_03_avans.py | Аванс 5 000, Выдано ✓ → Завершить | Завершена, kassa 4210 Проведено Да |
| 04 | test_kz_e2e_04_vyplata.py | Выплата 10 000 → Забронировать → Завершено | kassa 6710 Нет → Да; Оплачено 10 000 |
| 05 | test_kz_e2e_05_report.py | Hisobot (filtr: shu xodim) | начисления 30 000, удержания 3 600, выплаты 15 000 (absolyut) |

Kassa sarfi run'iga: 15 000 (E2E-B). Zanjir ichida qadam yiqilsa shu zanjirning keyingilari skip;
diagnostika `KZ_E2E_CONTINUE=1`. Yozuvlar saqlanadi (faqat E2E-A bonus hisobi o'chiriladi).

## Qase: zanjir = bitta case (CODE-099)
bonus (7 test) → case 201, oylik (5 test) → case 202. qase-pytest har test uchun alohida natija yuboradi, Qase run'da case holati — oxirgi natija;
zanjirda yiqilgan qadamdan keyingilari skip bo'lgani uchun oxirgi natija yiqilishni yashirardi. `conftest.py` (`pytest_runtest_logfinish`, tryfirst) zanjirning
shu run'dagi OXIRGI testining Qase natijasini butun zanjir holatiga almashtiradi (`_qase_chain.chain_status`): failed bor → failed; hammasi passed → passed;
aks holda (skip yoki to'liq bo'lmagan zanjir, masalan cash_blocked/-k) → skipped. pytest hisoboti o'zgarmaydi. QASE_MODE o'chiq bo'lsa hech narsa qilmaydi.
Tekshiruv: `test_kz_unit_chain_status.py` (jadval) + `QASE_MODE=report` (lokal fayl, serverga yubormaydi) simulyatsiyasi.
