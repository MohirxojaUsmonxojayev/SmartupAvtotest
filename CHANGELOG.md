# CHANGELOG

## Run #21 tuzatishlari (CODE-148, 18.12.2026)
- cb_3904: `_archive_cell` — «Архив заказов» da zakaz ko'rinmasa ro'yxat qayta ochilib 3 martagacha qidiriladi (5 s oraliq); yiqilganda birinchi sahifa matni Allure'ga. Assert o'zgarmagan.
- cb_6913: `flaky(reruns=1, only_rerun=["SessionLost"])` — faqat sessiya uzilishida 1 marta qayta; `session_guard` o'zgarmagan.
- api_105/115 (`ui_check.py`): `expect_row` «:table» javobi kelmasligini ham qayta urinadi; `expect_form` formani 45 s kutadi va 1 marta qayta bosadi. API testlar yiqilganda screenshot/URL/html Allure'ga (`conftest.py`: `ui` fixture sahifasi).
- Lokal S0: 4 test o'tdi (105: 31 s, 115: 9 s, 3904: 183 s, 6913: 163 s), qayta urinish ishlatilmadi.

## v0.4 — API testlar (api-v04, 17.12.2026)
Asos: origin/main (2f77399) + `tests/xtrade/api_tests/`, `scripts/run_api.sh`, `scripts/api_coverage.py`, `scripts/api_summary.py`; `pytest.ini` ga `api` marker.
- **118 test** (`scripts/run_api.sh`, admin@xan Basic Auth): to'liq suite 231 test → 162 passed / 0 failed / 15 skipped / 54 xfailed; qoldirilganlar `-k` bilan 2-marta: 118/118 passed.
- Qamrov: 63 endpoint spetsifikatsiyasidan 59 tasdiqlangan, 2 qisman, 2 chiqarilgan (API-S-19 onlayn kassa, API-S-20 marking/CRPT — MOKHIR-023); UI forma tekshiruvi 61 endpoint.
- v0.4 da YO'Q (lokal `api-tests` da qoladi): barcha skip/xfail (known_bug) testlar — funksiya darajasida, shu jumladan aralash parametrli 9 funksiya (`test_api_010_export_contract` fayli butunlay); Return Reason export 403 (MOKHIR-016, TASK-2198).
- Yiqilish/error yo'q. Run: 20261217_1141_api (to'liq), 20261217_1238_api (tasdiq).
- Actions (`autotest.yml`): xtrade da 5-bosqich `5/5 api` (client_bugs dan keyin, ketma-ket; `pytest tests/xtrade/api_tests -m api`, admin@xan Basic Auth, parol = secret `XTRADE_PASSWORD` — admin@xan va mohir@xan paroli bir xil; login default admin@xan). Bosqich yorliqlari 1/4…4/4 → 1/5…5/5.
- `scripts/run_api.sh`: `addopts` ga `-p config.pytest_profile` qo'shildi (main'dagi `--profile` plagini bilan).

## GitHub'da faqat toza testlar (15.12.2026)
- 2 login + 17 E2E + 95 Кадры + 58 client_bugs (+4 oflayn) = 176; muammoli testlar lokal arxivda (`lokal-arxiv`).
- Actions: faqat `autotest.yml` (cron/schedule yo'q): xtrade — 1/4 login → 2/4 E2E → 3/4 Кадры → 4/4 client_bugs ketma-ket; online — tests/online; qo'lda yoki Telegram'dan. `e2e.yml`, `versions.yml` olib tashlandi.
- Olib tashlandi: 10 ta `cb_bug` (client_bugs), 5 ta `cash_blocked` (kz_smoke_pay 007/009/011/012/013).

- (eskirgan) `versions.yml` CODE-131 da olib tashlangan; taglar qo'lda qo'yiladi (v0.1–v0.4).

## v0.2 — Кадры и зарплата (kz_server)
Asos: v0.1 + `tests/xtrade/kadry_zarplata/` (commit'lar 5fc843c, 23a469b, 9bffc7d).
- **95 test** (`pytest tests/xtrade/kadry_zarplata -m "not known_bug and not cash_blocked"`): smoke, e2e/bonus 01–07, e2e/oylik 01–02, `bugs/` dan 4 ta tuzatilgan bug fayli (004, 006-hisob, 010, 023), unit testlar.
- S0 da ketma-ket run'lar: 95/95 (11.12 18:13; 12.12 10:17 va 10:36).
- v0.2 da YO'Q: cash testlar (8 ta: PAY-007/009/011/012/013 va e2e/oylik 03–05 — cash `operation_list:table` 500, TASK-2101), ochiq bug testlari, `bug_cases/`, client_bugs.
- Ma'lum cheklov: cash 500 (TASK-2101) tuzalmaguncha cash testlar kiritilmaydi. 10 ta bonus test S1 profilida skip bo'ladi.
- `pytest.ini`: `kz`, `known_bug`, `cash_blocked`, `e2e_bonus` marker'lari.

## v0.1 — login + xarid→sotuv E2E (98b5fa7, 11.12.2026)
- Login testlari: `tests/xtrade/test_login.py`, `tests/online/test_login.py` (2 test).
- Xarid→sotuv E2E: `tests/xtrade/e2e_xarid_sotuv/` — **17 test** (TC-E2E-01…17).
- GitHub Actions: `e2e.yml` (`workflow_dispatch` + nightly `schedule` 02:00 UTC); global `--reruns` yo'q.
- Tasdiq: CI run 48734336454 (11.12) — 17/17; S0 da lokal 17/17.
