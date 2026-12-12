"""client_bugs — aksiya + zakaz umumiy qadamlari (TC-CB-3447 / 3253 / 6110). CODE-074."""
import datetime
import re

from playwright.sync_api import expect

from config.shards import active_profile
from tests.xtrade.client_bugs import data as D
from tests.xtrade.client_bugs.pages.cb_action import CbAction
from tests.xtrade.client_bugs.pages.cb_order import CbOrder, require_option


def action_name(cb_prefix: str, jira: str) -> str:
    now = datetime.datetime.now()
    return f"{cb_prefix}{now:%d%m}-{jira}-{now:%H%M%S}"


def ttn(cb_prefix: str, jira: str) -> str:
    """ТТН maxlength 20: `<prefix><jira>-<HHMMSS>` (s3: «QA-S3-CB-3447-171546» = 20)."""
    return f"{cb_prefix}{jira}-{datetime.datetime.now():%H%M%S}"


def create_tms1_bonus_action(act: CbAction, name: str, *, mandatory: bool, cleanup: list) -> None:
    """TC-CB-3447 aksiyasi: Room - Yashnobod, WH-Yashnobod, Кол-во; TMS-1 ≥ 5 → bonus TMS-1 × 1 → «Завершить».
    Nom `cleanup` ga qo'shiladi (teardown «Неактивный»)."""
    act.open_create()
    act.fill_main(name, D.ZONA, D.SKLAD, mandatory=mandatory)
    act.to_conditions()
    act.set_condition(D.TMS1, D.TMS1_CODE, 5)
    act.set_bonus(D.TMS1, D.TMS1_CODE, 1)
    assert act.table_names("main_value") == [D.TMS1], act.table_names("main_value")
    assert act.table_names("value") == [D.TMS1], act.table_names("value")
    cleanup.append(name)
    act.finish()


def promo_text(o: CbOrder) -> str:
    """2-qadam «Акции» tabi matni (tab nomidagi son bilan birga — «Акции\\n1»)."""
    o.tab("Акции")
    return o.page.locator("main").inner_text()


def start_order(o: CbOrder, qty: int) -> None:
    o.open_create()
    require_option(o.b, "Рабочая зона", D.ZONA, active_profile())
    o.step1(D.ZONA, D.SHTAT, D.CLIENT_A)
    o.add(D.SKLAD, D.PRICE_TYPE, D.TMS1, qty)


def open_edit_by_ttn(o: CbOrder, ttn_value: str) -> None:
    """Ro'yxat → qator → «Редактировать» (to'g'ridan-to'g'ri URL modified_id'siz ochilmaydi: «Hashmap:modified_id
    not found») → 2-qadam."""
    from tests.xtrade.e2e_xarid_sotuv.pages._grid import click_row_button
    o.b.open_list_page(o.base_url + o.so.LIST_PATH)
    click_row_button(o.b, ttn_value, "Редактировать", exact=True)
    o.b.expect_form_open()
    o.page.get_by_role("button", name="Далее", exact=True).first.wait_for(timeout=30_000)
    o.page.wait_for_timeout(1_500)
    o.so._next()
    o.row(D.TMS1)


def create_litr_bonus_action(act: CbAction, name: str, *, cleanup: list) -> None:
    """TC-CB-6979 aksiyasi (3574 / 7253 old sharti): Room - Yashnobod, WH-Yashnobod, «Типы оплат» = Перечисление,
    nomajburiy; TMS litr ≥ 7 → bonus TMS litr × 1 → «Завершить». Nom `cleanup` ga (teardown «Неактивный»). CODE-075."""
    act.open_create()
    act.fill_main(name, D.ZONA, D.SKLAD, mandatory=False, payment_types=(D.PAYMENT_TRANSFER,))
    act.to_conditions()
    act.set_condition(D.TMS_LITR, D.TMS_LITR_CODE, 7)
    act.set_bonus(D.TMS_LITR, D.TMS_LITR_CODE, 1)
    assert act.table_names("main_value") == [D.TMS_LITR], act.table_names("main_value")
    assert act.table_names("value") == [D.TMS_LITR], act.table_names("value")
    cleanup.append(name)
    act.finish()


def litr_order_with_bonus(o: CbOrder, action: str, qty: int = 7, *, tms1: int = 0) -> None:
    """Zakaz 1–2-qadam: QA mijoz, TMS litr × qty → «Акции» tabida `action` bloki → uning «Получить» tumbleri yoqiladi
    (nomajburiy aksiya; boshqa faol aksiya bo'lsa ham aynan shu aksiyaniki)."""
    start_order_with(o, D.TMS_LITR, qty)
    if tms1:
        o.add(D.SKLAD, D.PRICE_TYPE, D.TMS1, tms1)
    o.tab("Акции")
    sw = o.page.locator("main").get_by_text(action, exact=True).first.locator(
        "xpath=ancestor::*[.//*[@role='switch']][1]").get_by_role("switch").first
    expect(sw).to_be_visible(timeout=15_000)
    if sw.get_attribute("aria-checked") != "true":
        sw.click()
    expect(sw).to_have_attribute("aria-checked", "true", timeout=10_000)


def start_order_with(o: CbOrder, product: str, qty: int, price_type: str = D.PRICE_TYPE,
                     client: str = D.CLIENT_A) -> None:
    o.open_create()
    require_option(o.b, "Рабочая зона", D.ZONA, active_profile())
    o.step1(D.ZONA, D.SHTAT, client)
    o.add(D.SKLAD, price_type, product, qty)


def choose_payment(o: CbOrder, payment: str) -> None:
    """3-qadam «Тип оплаты» varianti (tasdiq oynasi chiqishi mumkin — shu sabab expect_selected YO'Q)."""
    o.b._open_select("Тип оплаты")
    o.page.wait_for_timeout(1_000)
    o.page.locator(".cdk-overlay-pane").last.get_by_text(payment, exact=True).first.click()
    o.page.wait_for_timeout(2_000)


def view_has_promo_tab(o: CbOrder) -> bool:
    """Заказ / Просмотр TMC tablarida «Акция» bormi (bonus qatori bo'lsa chiqadi)."""
    return o.page.locator("main button").filter(has_text=re.compile(r"^\s*Акция\s*$")).count() > 0
