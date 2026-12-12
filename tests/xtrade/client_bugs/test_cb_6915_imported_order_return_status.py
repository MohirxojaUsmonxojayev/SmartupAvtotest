"""
TC-CB-6915 — import qilingan zakaz bo'yicha vozvratning statusi xatosiz o'zgaradi (qo'lda yaratilgan zakaz kabi).

Jira: DEV-6915 (Customer Care, yaratilgan 30.12.2025, CLOSED) — mijozda import qilingan zakazlar vozvratida status
o'zgartirishda xato chiqqan (qo'lda yaratilganlarda yo'q).
TC: SmartUp_QA/Regression/Test_caselar/03_Продажа/14_Возвраты/test_cases.md (COWORK-030, 17.11 **Fail** → BUG-219).
BUG-219 (hali bor: тенге vozvrati «Архив» ga o'tkazilganda A02-02-010 «Сумма транзакции не была указана»; Cowork
kuzatuvi — qo'lda yaratilgan тенге vozvratida ham, so'mda yo'q) — test yiqilgan holda qoladi: xfail(strict=True).
Bug tuzatilsa XPASS → strict FAILED (xfail olib tashlanadi). 5-qadam (qo'lda zakaz bilan taqqoslash) — TC-CB-6986.
Import fayli test ichida yaratiladi (Cowork shabloni ustunlari, `fayllar/QA-CB-1711-6915_zakaz_import_shablon.xlsx`):
ИД'lar `data.py` (IMPORT_*: Room - Yashnobod, Main Manager, QA-E2E Mijoz3010, WH-Yashnobod, Rozrichnaya) — faqat s0;
ТМЦ kodi 1000 (TMS-1) × 1, «Тип ТМЦ» = G, «Балансовый» = Y (Cowork: «Товар»/«Да» rad etiladi), «Тип оплаты» bo'sh
(standart moslikda «Скидка» bilan bir ustun). Import zakazi «Черновик» va to'lov turisiz — «Доставлен» uchun
tahrirda «Наличные деньги» + ТТН qo'yiladi (Cowork: to'lov turisiz A02-16-047).
Yozuvlar: zakaz (Примечание/ТТН `<cb_prefix>6915-<HHMMSS>`) → Доставлен → Архив; vozvrat (Примечание ТТН + «-R»).
UI qadamlaridagi Playwright expect xatosi RuntimeError ga aylantiriladi — soxta XFAIL bo'lmasin.
"""
import openpyxl
import allure
import pytest
from playwright.sync_api import Page, expect
from qase.pytest import qase

from config.shards import DEFAULT_PROFILE, active_profile
from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs._action_flow import ttn as make_ttn
from tests.xtrade.client_bugs.pages.cb_order import _ROW_JS, CbOrder, num
from tests.xtrade.client_bugs.pages.cb_return import CbReturn
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Возвраты")]

IMPORT_PATH = "/a2/anor/mdeal/order/import"
HEADER = ["Рабочая зона", "Штат", "Клиент", "Проект", "Договор", "Номер счет-фактуры", "Экспедитор", "Автотранспорт",
          "Склад", "ИД типа цены", "Серийный номер", "Номер карточки", "Срок годности", "Количество возврата",
          "Тип оплаты", None, "ТМЦ", "Количество заказа", "Тип ТМЦ", "Балансовый", "Примечание", "Сумма консигнации",
          "Дата консигнации"]


def _import_file(path, note: str) -> str:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Шаблон импорта заказа"
    ws.append(HEADER)
    ws.append([D.IMPORT_ZONA_ID, D.IMPORT_SHTAT_ID, D.IMPORT_CLIENT_ID, None, None, None, None, None, D.IMPORT_SKLAD_ID,
               D.IMPORT_PRICE_TYPE_ID, None, None, None, None, None, None, D.TMS1_CODE, 1, "G", "Y", note, None, None])
    wb.save(path)
    return str(path)


def _import(o: CbOrder, base_url: str, file: str) -> dict:
    """«Заказ (импорт)»: «Статус» = Новый, fayl → «Импорт» → «Импортировать?» «Да» (fayl tahlili, qatorlar + xatolar) →
    «Сохранить» (zakaz shundan keyin yaratiladi; 25.11 jonli: tahlil bosqichidagi ИД hali bazada yo'q) →
    natija qatori (ИД заказа, mijoz, Штат …)."""
    o.b.open_list_page(base_url + o.so.LIST_PATH)       # SPA isitiladi (a2 chuqur route)
    o.page.goto(base_url + IMPORT_PATH, wait_until="commit", timeout=60_000)
    inp = o.page.locator("input[type=file]").first
    inp.wait_for(state="attached", timeout=30_000)
    o.page.wait_for_timeout(2_000)
    o.so._pick("Статус", "Новый", exact=True)
    inp.set_input_files(file)
    expect(o.page.locator("main")).to_contain_text(file.rsplit("/", 1)[-1], timeout=15_000)
    o.page.wait_for_timeout(2_000)
    o.page.locator("main button", has_text="Импорт").first.click()
    o.b.confirm("Да")
    deal = o.page.locator("main .smt-data-row").filter(has_text=D.TMS1).first
    expect(deal).to_be_visible(timeout=60_000)
    o.page.wait_for_timeout(1_500)
    errs = o.page.locator("main").inner_text().split("Номер строки")[-1]
    row = deal.evaluate(_ROW_JS)
    allure.attach(f"{row}\n--- xatolar bo'limi ---\n{errs}", name="import natijasi (tahlil)")
    if "Нет результатов" not in errs:
        raise RuntimeError(f"import faylida xatolar: {errs[:500]!r}")
    o.page.locator("main button", has_text="Сохранить").first.click()
    o.b.confirm_yes_if_any(timeout=10_000)
    o.page.wait_for_timeout(5_000)
    dlg = [t for t in o.page.locator("[role=dialog]:visible").all_inner_texts() if "Ошибка" in t]
    if dlg:
        raise RuntimeError(f"import «Сохранить» xatosi: {dlg}")
    return row


@pytest.mark.cb_bug
@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="BUG-219 / DEV-6915: тенге vozvrati «Архив» ga — A02-02-010 «Сумма транзакции не была указана»")
@qase.id(129)  # TC-CB-6915
@title("TC-CB-6915 (DEV-6915): import qilingan zakaz vozvrati «Архив» ga xatosiz o'tadi")
def test_cb_6915_imported_order_return_status(auth, page: Page, server: dict, cb_prefix: str, tmp_path):
    if active_profile() != DEFAULT_PROFILE:
        raise RuntimeError(f"Muhit: import ИД'lari (data.IMPORT_*) faqat {DEFAULT_PROFILE} uchun — profil "
                           f"{active_profile()} Штат/ИД'lari aniqlanmagan")
    o, rt = CbOrder(page, server["base_url"]), CbReturn(page, server["base_url"])
    ttn = make_ttn(cb_prefix, "6915")
    auth.switch_filial(server["default_filial"])
    try:
        with step(f"1 - «Заказ (импорт)»: QA fayl (TMS-1 × 1, Примечание {ttn}) → «Импорт» → «Да» → zakaz yaratiladi"):
            imp = _import(o, server["base_url"], _import_file(tmp_path / f"{ttn}.xlsx", ttn))
            deal = next((v for k, v in imp.items() if k.endswith("deal_id") and v.strip().isdigit()), None)
            if not deal:
                raise RuntimeError(f"import natijasida «ИД заказа» yo'q: {imp}")
            row = o.list_row(deal, D.CLIENT_A)
            allure.attach(str(row), name="zakaz (ro'yxat)")
            # kuzatuv (25.11 jonli): import zakazida ham «Источник» = «Заказ» (TC qadam matni «importni ko'rsatadi»,
            # kutilgan natija — «Zakaz yaratiladi»); bloklamaydi, Allure'da qoladi
            print(f"[cb] 6915: import zakaz {deal} — «Источник» = {row.get('document_source_name')!r}")

        with step(f"2a - «Редактировать» → «Тип оплаты» = «Наличные деньги», ТТН {ttn} → «Сохранить»"):
            o.open_edit(deal, D.CLIENT_A)
            o.to_finish()
            o.save(D.PAYMENT_CASH, ttn)

        with step("2 - «Изменить статус» → «Доставлен» → «Архив»"):
            o.set_status(deal, D.CLIENT_A, "Доставлен")
            o.set_status(deal, D.CLIENT_A, "Архив")

        with step("3 - Возвраты → «Создать» → «ИД заказа» = import zakaz → «Сохранить» → «Черновик»"):
            rt.open_create()
            rt.main_info(deal, D.SKLAD)
            rt.next()
            r = rt.row(D.TMS1)
            if num(r["quantity"]) != 1:
                raise RuntimeError(f"vozvrat qatori: {r}")
            rt.next()
            rt.extra_info(payment=D.PAYMENT_CASH, reason="Обмен", note=f"{ttn}-R")
            rt.next()
            rt.save()
            ret = rt.list_row()
            allure.attach(str(ret), name="vozvrat")
            if ret["status_name"] != "Черновик":
                raise RuntimeError(f"vozvrat «Черновик» emas: {ret}")
    except AssertionError as e:
        raise RuntimeError(f"UI/tayyorlash xatosi (BUG-219 assert'i emas): {e}") from e

    with step("4 - Ro'yxat → «Статус» → «Архив» → «Да» → status o'zgaradi, xato yo'q"):
        rt.set_status("Архив")      # xato oynasi bo'lsa AssertionError (BUG-219)
        assert rt.list_row()["status_name"] == "Архив", rt.list_row()
