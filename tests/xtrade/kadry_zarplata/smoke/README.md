# smoke/ — T18 «Кадры и зарплата» smoke (TC-KDR-*)

- `test_kz_smoke_00_pages_open.py` — 8 forma ochiladi (TC-KDR-*-001, CODE-003). Faqat o'qiydi, reruns bor.
- `test_kz_smoke_<forma>.py` (CODE-008) — 39 TC, COWORK-005 tasdig'i (`T18_javob_5.json` → `smoke_tasdiq`):
  EMP 002–007, PAY 002–006, BOK 002–006, DED 002–006, BON 002–004, ACC 002–008, PYT 002–007, REP 002–003.
  `mos`/`eskirgan` (26) — oddiy test, yangi kutilgan natija bilan; `bug` (13) — `@known_bug` (QAERR-008, 015, 016, 019–021).
- CODE-013 (kashfiyot 12.11, COWORK-008): BOK-007 (3 xodim, qator o'chirish, ikkinchi qator, Проводки), BOK-008
  (Провести → Отменить → Провести), PAY-007 (Забронировать → Черновик → Забронировать → Завершить, kassa hujjatlari),
  PAY-008 (qisman to'lov ↔ Сальдо на конец). PAY-002 «Завершена» qatorni tanlaydi. Проводки hisob raqamlari faqat Allure.
  Kassa sarfi run'iga +7 000 (PAY-007 2×2 000, PAY-008 3 000); hisoblar/to'lovlar qoladi.
- CODE-014 (kashfiyot 13.11, COWORK-009): REP-004 (Октябрь → Ноябрь, QA_T18_Otdel: Сальдо uzilmaydi, ИТОГО = yig'indi),
  PAY-009 (nofaol xodimga to'liq to'lov 4 400, kassa; hisobot faqat Allure — BUG-192; oxirida qayta faollashtiriladi),
  ACC-009 (o'z QA-KZ вид начисления 10/1/12 → Расчет 1 000 000 → 4 проводка). Kassa sarfi run'iga yana +4 400.
- CODE-018 (kashfiyot 14.11, COWORK-010): BON-005 — o'z КПЭ (Цель sekin, BUG-196) + sozlama (1 000, Линейная 50–100 %)
  QA-KZ-AT-Shtat uchun; Цель Факт'dan (`_kpi_bonus.KpiBonus.goal_for`): 75 % → 750, 49 % → 0, 150 % → 1 000 (max).
  Утвердить yo'q (K-3). CODE-020: oxirida o'z sozlamasi va КПЭ o'chiriladi (yig'ilmaydi); o'chmasa — ogohlantirish +
  Цель «park» (999 999 999 → bonus 0). «Обновить» javobi ($update_calc + :model) tekshiriladi; Факт = 0 → skip.
  PAY-010 — xodimsiz Выплата «Завершить» → «Должен быть хотя бы один сотрудник» (ro'yxat yo'li — bugs/027). Kassa sarfi yo'q.
- CODE-023 (kashfiyot 15.11, COWORK-012; TC bazada bo'lmagani uchun matn — COWORK-012 4/5-band):
  PAY-011 — Выдано'siz Завершена (kassa hujjati Проведено «Нет», Задолженность o'zgarmaydi) → «Изменить статус» →
  Черновик → «Изменить» → Выдано + Дата выдачи → Завершить → BITTA o'tkazilgan kassa hujjati, Задолженность −1 000.
  BOK-009 — kelajak oy (joriy+1) hisobi → 1 000 to'lov → hisob «Отменить» → A02-02-019 (Счет 6710); tozalash: to'lov
  Черновик → o'chiriladi, hisob Отменить → o'chiriladi (muvaffaqiyatsiz — ogohlantirish). Kassa sarfi run'iga +1 000 (PAY-011).
- CODE-025 (kashfiyot 16.11, Lead hukmi): PAY-012 — Завершена (1 000, Выдано) → Статус «Черновик» (kassa hujjati «Нет»;
  menyuda Архив yo'q, Завершено bor) → «Удалить» → kassa hujjati ham o'chadi. Kassaga yakuniy ta'sir 0.
- CODE-081 (COWORK-062, Lead hukmi 22.11/24.11): PAY-013 — Аванс 1 000 Завершена (kassa 4210, Да) → Черновик → Изменить →
  2 000 → Завершить → kassada BITTA 2 000 hujjat (dublikatsiz). Avans qoladi; kassa sarfi run'iga +2 000.
  REP-005 — oy N va N+1 hisoblari bo'lgan xodimga oy N ga kech Расчет 100 000 (QA_T18_Oklad, К выплате 88 000): N Сальдо
  на конец, N+1 Сальдо на начало/конец va Задолженность +88 000 (farq). BOK-009 `[kelajak]`/`[joriy]` — B: joriy oy
  to'langan hisob «Отменить» → A02-02-019 (Счет 6710, Организация = filial, С периода = bugun, Лицо = xodim).
- CRUD testlari o'z `QA-` yozuvini yaratadi va TC bo'yicha o'chiradi (faqat o'zinikini). Tahrir nomi `<nom>e`
  (TC literal «QA-ACC-1e»/«QA-DED-1» mavjud yozuvlar bilan to'qnashadi — BUG-202 alohida bugs/017 da).
- Ko'rish sahifalari bo'sh maydonni ko'rsatmaydi: ACC/DED/PYT-003 da shartli yorliqlar (`_oper.CONDITIONAL`) faqat Allure'ga.
- EMP-007: xodim o'chiriladi, inline yaratilgan QA- Физ. лицо qoladi (Справочники moduli — doiradan tashqari).
