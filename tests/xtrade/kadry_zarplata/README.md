# kadry_zarplata — T18 «Кадры и зарплата» (Ish haqi sikli) avtotestlari

## Ishga tushirish
```bash
pytest -m kz                                   # barcha T18 testlar
pytest tests/xtrade/kadry_zarplata             # papka bo'yicha
pytest tests/xtrade/kadry_zarplata/smoke -m kz # faqat smoke (8 forma)
```
Server to'plamlari (`scripts/run.sh --suite …`): `kz_server` = `not known_bug and not cash_blocked` (70), `kz_bug` = `known_bug` (54), `kz_cash` = `cash_blocked` (8).
`cash_blocked` (CODE-096): TASK-2101 — cash `operation_list:table` 500; PAY-007/009/011/012/013 va e2e/oylik 03/04/05. Tuzalgach markerni olib tashla, `kz_cash` ni bir marta yurgiz.
Login/parol faqat `.env` (`XTRADE_LOGIN`, `XTRADE_PASSWORD`). Filial — Toshkent.

## Tuzilma
| Yo'l | Nima |
|---|---|
| `conftest.py` | `kz` marker, `kz_page` (bitta login), `kz_net` (4xx/5xx), `kz_data`, known-bug hook |
| `data.py` | `names(d)` → `QA-KZ-<DDMM>-<tur>`, `SPR` (QA_T18_ spravochnik ИД'lari), `SUM`, `SMOKE` (TC-KDR-*-001 kutilganlari) |
| `known_bug.py`, `known_bugs.json` | known-bug (strict xfail) mexanizmi |
| `pages/` | `EmployeePage`, `BookPage`, `PaymentPage`, `OperTypePage(kind)`, `BonusPage`, `ReportPage`, `CashDocPage` (faqat o'qish) |
| `smoke/` | `test_kz_smoke_00_pages_open.py` — 8 forma a2 route'da ochiladi |
| `e2e/` | K22–K30 zanjiri (CODE-005), tartib — `e2e/README.md` |
| `bugs/` | QAERR-T18-NNN bug-testlari (CODE-004), nomlash — `bugs/README.md` |

Route va selektorlar: `docs/e2e/lokatorlar/07_kadry_zarplata.md`.

## Test ma'lumotlari
- Yaratiladigan yozuvlar faqat `QA-KZ-<DDMM><HHMM>-<tur><tag>` (masalan `QA-KZ-10111730-Xodim004`,
  `QA-KZ-10111730-Hisob004`). Run belgisi session boshida bir marta hisoblanadi; `tag` — QAERR raqami.
- Har bug-test o'z ma'lumotini yaratadi (`kz_employee` fixture: Физ. лицо — API (CODE-054), Сотрудник — UI sessiyasi
  orqali ichki `employee+add:save` so'rovi (CODE-069, `employee_setup.py`; xato → aniq xabar va UI formasi), Отдел/Должность
  profil bo'yicha), boshqa testga bog'liq emas. Xodim yaratishni o'zi tekshiradigan EMP smoke va E2E-B 01 — UI'da.
- Mavjud spravochniklar FAQAT tanlanadi: QA_T18_Oklad (202721), QA_T18_Ushlash (202722), QA_T18_Oylik (202723),
  QA_T18_Otdel (1781), QA_T18_Lavozim (1981). Ular o'zgartirilmaydi/o'chirilmaydi.
- Summalar: 3 000 000, 1 000 000, 500 000, 200 000, 100 000.
- Tashqi tizimlarga (WMS, Soliq, Faktura, Telegram, CRPT) hech narsa yuborilmaydi; kassa hujjatlari faqat o'qiladi.

## Tozalash qoidasi
- **E2E zanjir** (`e2e/`) — o'z yozuvlarini oxirida **o'chirmaydi** (tahlil va qayta tekshirish uchun).
- **Bug-testlar** (`bugs/`) — o'z yozuvlarini **o'chirmaydi** (tahlil uchun). Nofaol qilinadigan xodim — faqat testning o'zi yaratgani.
- **Smoke CRUD** testlari — yaratgan `QA-KZ-…` yozuvini test oxirida (fixture teardown) **o'chiradi**.
- Faqat test o'zi yaratgan, `QA-` prefiksli yozuv o'chiriladi; begona yozuvga tegilmaydi.

## Known-bug (ma'lum bug) mexanizmi
Test kutilgan natijaga yoziladi; bug hali tuzatilmagan bo'lsa test **yiqiladi** va strict xfail bilan belgilanadi
(CLAUDE.md 3: test natijaga moslanmaydi).

1. `known_bugs.json` ga yozuv:
   ```json
   "QAERR-T18-004": {"bug": "BUG-191", "jira": "", "holat": "open", "sabab": "Удержано 0, Подоходный налог yo'q"}
   ```
2. Testga dekorator:
   ```python
   from tests.xtrade.kadry_zarplata.known_bug import known_bug   # yoki: from ..known_bug import known_bug

   @known_bug("QAERR-T18-004")
   def test_qaerr_t18_004_ndfl_summa_xodimdan_oldin(kz_page, kz_server, kz_data, kz_employee):
       ...
       assert qarz == kutilgan   # test case bo'yicha
   ```
3. Natija:
   | holat | assert yiqildi | test o'tdi | Timeout/boshqa xato |
   |---|---|---|---|
   | `open` | XFAIL (kutilgan) | XPASS(strict) → **FAILED**: bug tuzatilgan, `holat: fixed` qiling | FAILED |
   | `fixed` | FAILED (regressiya) | PASSED | FAILED |

   `raises=AssertionError`: faqat kutilgan natija assert'i XFAIL bo'ladi. Tayyorlash xatolari (yozuv saqlanmadi,
   o'tkazilmadi) `RuntimeError` bilan ko'tariladi va bug orqasiga yashirinmaydi. DIQQAT: Playwright `expect()`
   ham AssertionError beradi — yangi bug-testni birinchi marta `--runxfail` bilan yurgizib, yiqilish sababi
   aynan bug ekanini tekshiring.
4. Allure: `known_bug=<QAERR-ID>` va `bug=<BUG-…>` label'lari.
5. ID json'da yo'q yoki `holat` noto'g'ri → kolleksiya xatosi.

Tekshirish: `pytest tests/xtrade/kadry_zarplata/bugs -o addopts="" --runxfail` — har test haqiqiy sabab bilan yiqiladi.

## Reruns
`pytest.ini` dagi `--reruns 1` smoke'dan tashqari kz testlarida o'chirilgan (`conftest.py` → `flaky(reruns=0)`):
yozuv yaratuvchi test qayta urinishda ikkinchi xodim/hisob yaratmasin. Smoke faqat o'qiydi — unda reruns qoladi.

## Parallel (pytest-xdist, CODE-053)
`scripts/run.sh --suite kz --branch t18-kadry --profile s1 -- -n 2` — har worker o'z user'i bilan (gw0 `qa_s1_kz@xan`,
gw1 `qa_s1_kz2@xan`, gw2 `qa_s1_kz3@xan`; `config/shards.py` WORKER_POOLS), hammasi Buxoro filialida, prefiks `QA-S1-`.
`--dist loadgroup` avtomatik. Worker user'i `.env` da bo'lmasa run boshlanmaydi. S0 (mohir@xan) — faqat `-n 1`.

| Guruh (`xdist_group`) | Testlar | Sabab |
|---|---|---|
| `kz_bonus` | `e2e/bonus/*`, `smoke/test_kz_smoke_bon.py`, QAERR-011, QAERR-026 | AT shtat (QA-KZ-AT-Shtat), КПЭ / Настройка бонуса oyiga bitta, K-3 qulfi (S1 da asosan skip) |
| `kz_e2e_oylik` | `e2e/oylik/01…05` | `chain` holati va `_FAILED` jarayon xotirasida, qadamlar tartibi shart |
| `kz_smoke_<fayl>` | har smoke fayli alohida guruh | fayl ichidagi qadamlar fayl tartibida yozilgan |
| erkin | `bugs/*` (bonusdan tashqari), `test_kz_unit_*` | har test o'z xodimi/hujjati (`kz_date` + `tag`) bilan |

Umumiy holat: kassa qoldig'i (`KassaBudget`) worker'lar o'rtasida fayl hisobida umumiy (yig'indi bo'yicha);
`kz_date` pool worker'larida base profil raqami (bitta run — test ikki worker'da yurmaydi, nomlar `tag` bilan farqlanadi);
`QA-S1-Otdel029` — `ensure` (bor bo'lsa yaratilmaydi). Ustun sozlamasi (CODE-056) — har yangi user'da o'zi yoqiladi.
