# client_bugs — Jira'dagi mijoz buglari bo'yicha regress avtotestlari (xtrade)

## Maqsad
Mijozlar tizimdan real foydalanishda duch kelgan va Jira'da task qilingan buglar uchun avtotestlar.
Modul/ssenariy avtotestlari tizim imkoniyatlarini qamraydi; bu papkadagi testlar esa mijozlar **har kuni
ishlatadigan** case'larni tekshiradi — tuzatilgan bug qayta chiqmasligi (regress) uchun.

## Qoidalar
- Manba: Jira bug tasklari (faqat **DEV-BUG** turi; DEV-ERROR va Bug olinmaydi) — qaysi tasklar olinishini Mokhir tasdiqlaydi.
- Bitta test = bitta Jira task; test nomi va docstring'da Jira kaliti (masalan `DEV-10736`).
- Avval faqat **xtrade**; 100% barqaror bo'lgach `tests/online/` ga ko'chiriladi va moslashtiriladi.
- Push: mijoz buglari testlari push qilinadi — faqat Mokhir buyrug'i bilan (LEAD.md, push qoidasi).
- Test ma'lumotlari, login (`.env`), POM — umumiy loyiha qoidalari (CLAUDE.md) bo'yicha.

## Profil va yugurish (CODE-052, 19.11.2026)
- Kunduzgi run — **S3 CB** shard'i: `scripts/run.sh --suite cb --branch main --profile s3`
  (`config/shards.py`: `qa_s3_cb@xan` / filial **Toshkent**; login/parol faqat `.env` — `XTRADE_S3_LOGIN`, `XTRADE_S3_PASSWORD`).
- Tungi to'liq run — S0 (`mohir@xan` / Toshkent).
- Yaratiladigan yozuv nomi — faqat `cb_prefix` fixture'idan (`conftest.py`): s3 → `QA-S3-CB-…`, s0 → `QA-CB-…`. Nomni qattiq yozma.
- Filial, user, kassa va boshqa ИД'larni testga qattiq yozma — `server["default_filial"]` / profil bo'yicha `data.py`.
- To'g'ridan-to'g'ri pytest'da `--profile s3` bilan birga `QA_PROFILE=s3` ham qo'y (modul darajasida o'qiladigan `data.py` uchun).
- Namuna: `test_cb_00_profile_smoke.py` — faqat o'qish (login → profil filiali → logout); o'chirilmaydi.

Yaratildi: 16.11.2026 (Mokhir buyrug'i, Lead). Tuzilma va testlar — Claude Code vazifalari (CODE-xxx).

## Testlar (CODE-074, 22.11.2026 — 1-partiya: Cowork `tayyor: true` ro'yxatining 1–20-si, Jira bo'yicha)
| TC | Jira | Test fayl | Yozuv |
|---|---|---|---|
| TC-CB-3253 | DEV-3253 | `test_cb_3253_mandatory_bonus_on_edit.py` | aksiya (oxirida Неактивный) + zakaz |
| TC-CB-3447 | DEV-3447 | `test_cb_3447_mandatory_bonus_action.py` | aksiya (oxirida Неактивный) + zakaz |
| TC-CB-3487 | DEV-3487 | `test_cb_3487_return_status_filter.py` | faqat o'qish |
| TC-CB-3882 | DEV-3882 | `test_cb_3882_action_podbor_lists.py` | saqlanmaydi |
| TC-CB-4927 | DEV-4927 | `test_cb_4927_purchase_card_number.py` | закупка + поступление (TMS-1 +1) |
| TC-CB-4961 | DEV-4961 | `test_cb_4961_order_client_change_confirm.py` | saqlanmaydi |
| TC-CB-4976 | DEV-4976 | `test_cb_4976_legal_person_template.py` | faqat o'qish |
| TC-CB-5519 | DEV-5519 | `test_cb_5519_region_deactivate.py` | region + ichki region (Неактивный) |
| TC-CB-5532 | DEV-5532 | `test_cb_5532_action_bonus_no_duplicates.py` | saqlanmaydi |
| TC-CB-6038 | DEV-6038 | `test_cb_6038_client_restriction_edit.py` | ограничение (oxirida Неактивный) |
| TC-CB-6053 | DEV-6053 | `test_cb_6053_order_manual_discount.py` | 2 zakaz |
| TC-CB-6110 | DEV-6110 | `test_cb_6110_optional_bonus_toggle.py` | aksiya (oxirida Неактивный) + zakaz |

Keyingi partiyaga qolgan (1–20 ichida): TC-CB-3574, 3904, 5042 (BUG-215), 5066, 5710, 5887, 5888, 5980 (BUG-221) —
zakaz holat zanjiri (Отгружен → Доставлен → Архив), ДР, KPI, import fayllari, eski UI formalari kerak.

## Testlar (CODE-075, 24.11.2026 — 2-partiya: qolgan `tayyor: true` TC'lardan 20 tasi)
| TC | Jira | Test fayl | Yozuv |
|---|---|---|---|
| TC-CB-3574 | DEV-3574 | `test_cb_3574_return_keeps_bonus.py` | aksiya (oxirida Неактивный) + zakaz (Доставлен) + отказ |
| TC-CB-3904 | DEV-3904 | `test_cb_3904_full_return_total_equals_order.py` | zakaz (Архив) + vozvrat (Архив) |
| TC-CB-5066 | DEV-5066 | `test_cb_5066_gross_profit_archive_only.py` | faqat o'qish (eski UI hisobot) |
| TC-CB-5980 | DEV-5980 | `test_cb_5980_invoice5_previous_debt.py` | zakaz — **xfail BUG-221** |
| TC-CB-6560 | DEV-6560 | `test_cb_6560_edit_order_basket_price_types.py` | zakaz; QA mijozga «Типы цен» (oxirida olib tashlanadi) |
| TC-CB-6913 | DEV-6913 | `test_cb_6913_partial_return_podbor.py` | zakaz (Архив); vozvrat saqlanmaydi |
| TC-CB-6979 | DEV-6979 | `test_cb_6979_action_payment_type.py` | aksiya (oxirida Неактивный) + 3 zakaz |
| TC-CB-6986 | DEV-6986 | `test_cb_6986_return_saves_without_base_currency_error.py` | zakaz (Архив) + vozvrat (Архив) |
| TC-CB-7080 | DEV-7080 | `test_cb_7080_search_price_cents.py` | saqlanmaydi |
| TC-CB-7161 | DEV-7161 | `test_cb_7161_order_change_history.py` | zakaz (tahrir) |
| TC-CB-7242 | DEV-7242 | `test_cb_7242_return_two_currency_cost.py` | zakaz (Архив) + vozvrat (Архив) |
| TC-CB-7253 | DEV-7253 | `test_cb_7253_delivered_keeps_action.py` | aksiya (oxirida Неактивный) + zakaz (Доставлен) |
| TC-CB-7926 | DEV-7926 | `test_cb_7926_restore_keeps_expeditor_van.py` | zakaz (2× arxiv/tiklash) |
| TC-CB-8548 | DEV-8548 | `test_cb_8548_report_expeditors_filter.py` | faqat o'qish |
| TC-CB-8997 | DEV-8997 | `test_cb_8997_client_payment_offset.py` | 2 ta «Оплата от клиента» (1 000) |
| TC-CB-9159 | DEV-9159 | `test_cb_9159_attach_van.py` | zakaz (Автотранспорт) |
| TC-CB-9687 | DEV-9687 | `test_cb_9687_return_cost_not_inflated.py` | zakaz (Архив) + vozvrat (Архив) |
| TC-CB-9722 | DEV-9722 | `test_cb_9722_invoice7_rows_after_edit.py` | zakaz (В обработке) |
| TC-CB-9939 | DEV-9939 | `test_cb_9939_partial_return_keeps_discount.py` | zakaz (Доставлен) + отказ |
| TC-CB-10124 | DEV-10124 | `test_cb_10124_ttn_autonumber.py` | 2 zakaz (avto ТТН) |

Yangi yordamchilar: `pages/cb_order.py` (ИД bo'yicha zakaz, status, Архив/Восстановить/тип оплаты, bosma shakl,
История изменений, Прикрепление), `pages/cb_return.py` («Возврат (создание)» wizard, ro'yxat statusi, Проводки),
`_return_flow.py` (arxiv zakaz + проводки), `_action_flow.py` (to'lov turi shartli aksiya, «Получить»).
TC'dagidan farqli ma'lumotlar (mantiq bir xil) har test docstring'ida yozilgan (asosan narx turi: Rozrichnaya /
Sotish sum o'rniga qo'lda «Цена»).

Keyingi partiyaga qolgan (6): TC-CB-5042 (BUG-215, Закупка + ДР), 5710 (KPI reja + hisobot), 5887 (инвентаризация
importi), 5888 (jihoz importi), 6877 (KPI importi), 9915 (Saleswork shabloni — Mokhir ruxsati kerak).

## Testlar (CODE-079, 25.11.2026 — 3-partiya: 7 ta takrorlangan bug (xfail strict) + 2 ta regress)
| TC | Jira | Test fayl | Yozuv |
|---|---|---|---|
| TC-CB-10186 | DEV-10186 | `test_cb_10186_zero_sold_not_printed.py` | zakaz (Доставлен) + TMS-1 отказ — **xfail BUG-216** |
| TC-CB-9433 | DEV-9433 | `test_cb_9433_delivery_date_workdays.py` | saqlanmaydi — **xfail BUG-217** |
| TC-CB-3115 | DEV-3115 | `test_cb_3115_ignore_stock_shows_zero_stock.py` | saqlanmaydi (Cowork TMC faqat o'qiladi) — **xfail BUG-218** |
| TC-CB-6915 | DEV-6915 | `test_cb_6915_imported_order_return_status.py` | import zakaz (Архив) + vozvrat — **xfail BUG-219** (faqat s0) |
| TC-CB-9711 | DEV-9711 | `test_cb_9711_ttn_without_payment_type.py` | zakaz (to'lov turisiz → Наличные) — **xfail BUG-220** |
| TC-CB-4958 | DEV-4958 | `test_cb_4958_constructor_markup_margin.py` | faqat o'qish — **xfail BUG-224** |
| TC-CB-4920 | DEV-4920 | `test_cb_4920_filter_date_manual_edit.py` | faqat o'qish: 1–5-qadam regress + 6-qadam **xfail BUG-225** |
| TC-CB-5888 | DEV-5888 | `test_cb_5888_equipment_import_by_client_id.py` | o'z QA mijozi + hujjat (проведено emas) |
| TC-CB-6877 | DEV-6877 | `test_cb_6877_kpi_client_import_columns.py` | o'z QA mijozi (kod bilan) + joriy oy KPI rejasi |

Yangi yordamchilar: `_client.client_id` (mijoz ИД — `client_list:table` javobidan), `ensure_client(code=…)`;
`data.py`: IMPORT_* (zakaz importi ИД'lari, s0), EQUIP_*, ZONA_CODE. Import fayllari test ichida `tmp_path` da yaratiladi.

Davomi (CODE-079, 26.11.2026):
| TC | Jira | Test fayl | Yozuv |
|---|---|---|---|
| TC-CB-5710 | DEV-5710 | `test_cb_5710_kpi_with_plan_filter.py` | faqat o'qish (joriy oy «КПЭ по ТМЦ» rejasi bo'lishi kerak) + 2 ta «КПЭ» hisobot fayli (История) |
| TC-CB-5887 | DEV-5887 | `test_cb_5887_stocktaking_import_card_number.py` | inventarizatsiya (проведено): TMS-1, karta `<cb_prefix><DDMM>-5887-<HHMMSS>`, ortiqcha +1 (har run o'z kartasi) |

| TC-CB-5042 | DEV-5042 | `test_cb_5042_purchase_edit_keeps_extra_cost.py` | ДР (проведено, 3 000, «Кол-во») + закупка «Черновик» (har run o'z ДР'i) — 26.11 BUG-215 takrorlanmadi |
| TC-CB-9915 | DEV-9915 | `test_cb_9915_saleswork_direction_equipment.py` | o'z K-C shabloni `<cb_prefix>9915 K-C` (bir marta yaratiladi; bayroq o'chiriladi/yoqiladi) + 2 ta «Экспорт» zip |

5042: TC «ИТОГО»/«Сумма» raqamlari bilan farq — test docstring'ida (TC 7-qadam 10 000 arifmetik xato; ro'yxat «Сумма» ДР'siz).

**S3 muhiti (22.11.2026):** qa_s3_cb@xan Штат'iga «Рабочая зона» va omborlar biriktirilmagan — zakaz/aksiya/ombor
testlari S3 da `require_option` bilan «Muhit: …» RuntimeError beradi (MOKHIR/COWORK: S3 ni to'ldirish).
Testlar s0 (mohir@xan / Toshkent) da tasdiqlangan.

## Testlar (CODE-082, 26–27.11.2026 — 4-partiya: takrorlanmagan, «tayyor» belgisisiz 24 ta TC-CB)
| TC | Jira | Test fayl | Yozuv |
|---|---|---|---|
| TC-CB-2154 | DEV-2154 | `test_cb_2154_contract_sequential_create.py` | 2 ta QA Договор |
| TC-CB-2246 | DEV-2246 | `test_cb_2246_return_after_action_deactivated.py` | aksiya (Неактивный) + zakaz (Доставлен) + отказ |
| TC-CB-3479 | DEV-3479 | `test_cb_3479_product_card_corrections.py` | 2 inventarizatsiya (+1 / −1, o'z kartasi; qoldiqqa ta'sir 0) |
| TC-CB-3859 | DEV-3859 | `test_cb_3859_visit_constructor_end_coords.py` | faqat o'qish |
| TC-CB-4962 | DEV-4962 | `test_cb_4962_stocktaking_shortage_posts.py` | 2 inventarizatsiya (+1 / −1, o'z kartasi) |
| TC-CB-5313 | DEV-5313 | `test_cb_5313_kpi_room_import_weight_column.py` | saqlanmaydi (import ko'rinishi; «Импорт» bosilmaydi) |
| TC-CB-5567 | DEV-5567 | `test_cb_5567_kpi_room_avg_by_months.py` | saqlanmaydi |
| TC-CB-6533 | DEV-6533 | `test_cb_6533_usd_fraction_price_sum.py` | zakaz (USD) |
| TC-CB-6579 | DEV-6579 | `test_cb_6579_payment_department_select.py` | saqlanmaydi |
| TC-CB-6824 | DEV-6824 | `test_cb_6824_constructor_client_filter.py` | faqat o'qish |
| TC-CB-6865 | DEV-6865 | `test_cb_6865_return_invoice_order_no.py` | zakaz (Доставлен) + отказ (2 TMC) |
| TC-CB-6926 | DEV-6926 | `test_cb_6926_recon_act_active_projects.py` | faqat o'qish |
| TC-CB-6927 | DEV-6927 | `test_cb_6927_recon_act_totals.py` | faqat o'qish |
| TC-CB-8920 | DEV-8920 | `test_cb_8920_natural_person_list_card_excel.py` | faqat o'qish |
| TC-CB-9338 | DEV-9338 | `test_cb_9338_constructor_day_week_totals.py` | faqat o'qish |
| TC-CB-9426 | DEV-9426 | `test_cb_9426_constructor_stock_not_summed.py` | faqat o'qish |
| TC-CB-9435 | DEV-9435 | `test_cb_9435_saleswork_serial_localcode.py` | TC-CB-9915 shabloni (o'zgartirilmaydi) + «Экспорт» zip |
| TC-CB-9538 | DEV-9538 | `test_cb_9538_action_edit_bonus_sklad.py` | aksiya (Неактивный) |
| TC-CB-9944 | DEV-9944 | `test_cb_9944_equipment_registry_excel.py` | faqat o'qish (eski UI hisobot + xlsx) |
| TC-CB-10246 | DEV-10246 | `test_cb_10246_inactive_warehouse_hidden.py` | QA ombor (Неактивный) |
| TC-CB-10255 | DEV-10255 | `test_cb_10255_team_analysis_single_leader.py` | faqat o'qish |

Avtotest yozilmadi (3):
- TC-CB-5046 (DEV-5046) — zakaz «Услуга» zona to'plamiga bog'liq: ikkinchi (QA) zona test user Штат'iga va narx turi
  «Рабочие зоны» ga biriktirilishi kerak (Cowork 17.11 vaqtincha qilib qaytargan) — umumiy sozlama / user huquqi.
  Room - Yashnobod ga barcha to'plamlar biriktirilgan — salbiy qism QA zonasiz tekshirilmaydi.
- TC-CB-5893 (DEV-5893) — «КПЭ по характеристикам ТМЦ» rejasi: KPI formalarida faqat Штат zonalari (Room - Yashnobod,
  Room-Olmazor; jonli 27.11). Reja umumiy zonaga yozilsa boshqa xodimlar KPI/bonusiga ta'sir qiladi; QA zona — Штат o'zgarishi.
- TC-CB-6573 (DEV-6573) — «Логистика»: reys oynasida «+» → «Да» zakazni darhol transport/ekspeditorga biriktiradi va
  saqlanmasa ham `logistics_list` da reys paydo bo'ladi (Cowork 22.11 kuzatuvi) — har run umumiy transport
  (BMWxan) / ekspeditor nomiga QA prefiksisiz reys qoldiradi; marshrut chizig'i Yandex xarita canvas'ida.

Yangi yordamchilar: `_constructor.py`, `_recon.py`, `_lazy_report.py`, `_stocktaking.py` (inventarizatsiya importi),
`_saleswork.py` (TC-CB-9915 dan ajratildi), `CbOrder.print_form(ready=…)`.
