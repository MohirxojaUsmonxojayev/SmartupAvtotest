"""
CODE-052 — client_bugs profil namunasi (FAQAT O'QISH: yozuv yaratmaydi).

Faol shard profili (`--profile s3` → qa_s3_cb@xan / Toshkent) bilan login → dashboard → profil filialiga o'tish →
filial almashtirgichda shu filial nomi → logout. Mijoz bug testlari (DEV-BUG) shu profil bilan yuradi.
"""
import allure
import pytest
from playwright.sync_api import Page, expect

from config.shards import active_profile, shard
from flows.auth_flow import _ORG_SWITCHER_NEW
from utils.step import step, title

pytestmark = [allure.epic("Xtrade"), allure.feature("client_bugs"), allure.story("Profil")]


@pytest.mark.flaky(reruns=1, reruns_delay=3)  # CODE-015: faqat o'qish/navigatsiya
@title("client_bugs: shard profili bilan login → profil filiali")
def test_cb_00_profile_smoke(auth, page: Page, server: dict, cb_prefix: str):
    sh = shard(active_profile())
    with step(f"1 - Profil {sh['name']} ({sh['title']}): filial {server['default_filial']}, prefiks {cb_prefix}"):
        assert server["profile"] == sh["name"], f"server profili {server['profile']!r}, kutilgan {sh['name']!r}"
        assert server["default_filial"] == sh["filial"]
        assert cb_prefix.startswith("QA-")

    with step(f"2 - Filial «{sh['filial']}» ga o'tish"):
        auth.switch_filial(sh["filial"])

    with step("3 - Filial almashtirgichda profil filiali"):
        expect(page.locator(_ORG_SWITCHER_NEW)).to_contain_text(sh["filial"], timeout=20_000)
