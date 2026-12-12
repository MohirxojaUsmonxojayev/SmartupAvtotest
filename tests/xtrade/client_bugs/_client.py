"""client_bugs — testning o'z QA mijozi (CODE-075-fix): nomi `<cb_prefix><jira> Mijoz`, «Рабочие зоны» = D.ZONA.

Mijoz bir marta yaratiladi va saqlanib qoladi (keyingi run'lar uni qayta ishlatadi) — Cowork mijozlariga
(masalan QA-CB-1811-5980 Mijoz) tegilmaydi. Yaratish: Физическое лицо (Имя, Рабочие зоны, ☑ Клиент,
Характеристики Группа/Категория/Тип) → mijoz «Клиенты» ro'yxatida avtomatik paydo bo'ladi (TC-E2E-04 kabi).
"""
from tests.xtrade.client_bugs import data as D
from tests.xtrade.e2e_xarid_sotuv.pages.natural_person_page import NaturalPersonPage
from utils.base_page import BasePage


def qa_client_name(cb_prefix: str, jira: str) -> str:
    """s0: «QA-CB-6560 Mijoz», s3: «QA-S3-CB-6560 Mijoz»."""
    return f"{cb_prefix}{jira} Mijoz"


def ensure_client(b: BasePage, base_url: str, name: str, code: str | None = None) -> bool:
    """«Клиенты» ro'yxatida `name` bo'lsa — True (mavjud); yo'q bo'lsa Физ. лицо sifatida yaratadi → False.
    `code` (CODE-079, TC-CB-6877: import «по коду») — yaratishda «Код» maydoniga yoziladi.
    Qidiruvda yo'qligi `search_list_row` ning AssertionError'i bilan aniqlanadi (javob kelmasa — RuntimeError,
    u ushlanmaydi)."""
    np = NaturalPersonPage(b.page, base_url)
    b.goto_retry(base_url + np.CLIENT_LIST)
    b.page.get_by_role("button", name="Создать", exact=True).first.wait_for(state="visible", timeout=30_000)
    try:
        b.search_list_row(name)
    except AssertionError as e:
        print(f"[cb] QA mijoz «{name}» yo'q — yaratiladi ({e})")
    else:
        print(f"[cb] QA mijoz «{name}» mavjud — qayta ishlatiladi")
        return True
    np.open_list()
    np.open_create()
    np._fill_name_autocomplete(name)
    if code:
        b.input(label="Код", value=code, expect_value=code)
    b.multiselect("Рабочие зоны", D.ZONA, exact=False)
    b.checkbox("Клиент", True)
    np.fill_characteristics()
    np.save()
    np.expect_client_created(name)
    print(f"[cb] QA mijoz «{name}» yaratildi ({D.ZONA}{', kod ' + code if code else ''})")
    return False


def client_id(b: BasePage, base_url: str, name: str) -> str:
    """«Клиенты» ro'yxati qidiruvi javobidan (`client_list:table`, 1-ustun — ИД) `name` mijozining ИД'si (CODE-079,
    TC-CB-5888: import «по ИД»). UI ro'yxatida ИД ustuni yo'q — javob JSON'idan olinadi."""
    import json
    np = NaturalPersonPage(b.page, base_url)
    b.goto_retry(base_url + np.CLIENT_LIST)
    b.page.get_by_role("button", name="Создать", exact=True).first.wait_for(state="visible", timeout=30_000)
    seen = []

    def on_resp(r):
        if r.url.split("?")[0].endswith("client_list:table"):
            seen.append(r)

    b.page.on("response", on_resp)
    try:
        b.search_list_row(name)
        b.page.wait_for_timeout(1_000)
    finally:
        b.page.remove_listener("response", on_resp)
    ids = []
    for r in reversed(seen):
        rows = json.loads(r.text()).get("data", [])
        ids = [x[0] for x in rows if len(x) > 1 and str(x[1]).startswith(name)]
        if ids:
            break
    if len(ids) != 1:
        raise RuntimeError(f"«{name}» mijozi ИД'si aniqlanmadi ({len(seen)} ta javob)")
    return ids[0]
