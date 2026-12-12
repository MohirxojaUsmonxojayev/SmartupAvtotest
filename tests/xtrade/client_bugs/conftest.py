"""client_bugs — umumiy fixture'lar (CODE-052).

Profil: kunduzgi run `--profile s3` (S3 CB, config/shards.py — qa_s3_cb@xan / Toshkent, prefiks `QA-S3-`);
tungi to'liq run — s0 (mohir@xan / Toshkent, prefiks `QA-CB-`). Runner: `scripts/run.sh --suite cb --profile s3`.
"""
import pytest

from config.shards import DEFAULT_PROFILE, active_profile, shard

S0_PREFIX = "QA-CB-"     # SHARDLAR.md: S0 dagi client_bugs yozuvlari


@pytest.fixture(scope="session")
def cb_prefix() -> str:
    """Yaratiladigan yozuv nomi prefiksi: s0 → «QA-CB-», boshqa profil → shard prefiksi + «CB-» (s3: «QA-S3-CB-»)."""
    profile = active_profile()
    return S0_PREFIX if profile == DEFAULT_PROFILE else f"{shard(profile)['prefix']}CB-"


@pytest.fixture
def cb_action_cleanup(auth, page, server):
    """Test yaratgan aksiyalar nomlari ro'yxati; teardown'da har biri «Неактивный» qilinadi (CODE-074).
    `auth` dan keyin yaratiladi → logout'dan OLDIN ishlaydi. Nofaol qilish xatosi yutilmaydi (teardown ERROR)."""
    from tests.xtrade.client_bugs.pages.cb_action import CbAction
    names: list[str] = []
    yield names
    act = CbAction(page, server["base_url"])
    for name in names:
        act.b.open_list_page(server["base_url"] + "/a2/anor/mcg/action_list")
        act.page.locator("smt-data-table .smt-data-row").or_(act.page.get_by_text("Нет результатов")).first.wait_for(
            timeout=30_000)
        act.page.wait_for_timeout(1_500)
        if act.page.locator("smt-data-table").get_by_text(name, exact=True).count():
            act.deactivate(name)
        else:
            print(f"[cb] aksiya «{name}» faol ro'yxatda yo'q (test o'zi nofaol qilgan yoki saqlanmagan)")

