"""
A — smoke (avtorizatsiya), CODE-040. Ma'lumot yaratilmaydi: avtorizatsiyasiz/noto'g'ri parolli so'rovlar
server tomonidan rad etiladi (401), shu sabab `$import`/`$change_status` path'lari ham xavfsiz.
Tekshiruv yozuvi: test-results/api_topilmalar/CODE-040_tekshiruv.json.
"""
import pytest

from tests.xtrade.api_tests import spec

ALL = spec.endpoints()
FAKE_LOGIN = "qa_api_neg@xan"       # mavjud bo'lmagan login
UNKNOWN_PATH = "/b/anor/mxsx/mdeal/no_such$export"


@pytest.mark.parametrize("ep", ALL, ids=[e.name for e in ALL])
def test_api_001_no_auth_401(api_anon, ep):
    """Barcha 63 endpoint — daraja A. Authorization header'siz so'rov → 401, JSON emas."""
    resp = api_anon.post(ep.path, {})
    assert resp.status == 401, f"{ep.path}: avtorizatsiyasiz 401 kutilgan, keldi {resp.status}: {resp.text[:300]}"
    assert not resp.is_json, f"{ep.path}: 401 javobida ma'lumot (JSON) qaytdi: {resp.text[:300]}"


def test_api_002_unknown_login_401(api_anon):
    """Inventory / Export — daraja A. Mavjud bo'lmagan login (Basic Auth) → 401.
    Real user'ga (admin@xan, mohir@xan) noto'g'ri parol YUBORILMAYDI (hisob bloklanishi xavfi; Mokhir qarori 17.11)."""
    ep = spec.endpoint("Inventory / Export")
    resp = api_anon.clone(FAKE_LOGIN, "notogri-parol-qa").post(ep.path, {})
    assert resp.status == 401, f"{ep.path}: mavjud bo'lmagan login bilan 401 kutilgan, keldi {resp.status}: {resp.text[:300]}"
    assert not resp.is_json, f"{ep.path}: 401 javobida ma'lumot (JSON) qaytdi: {resp.text[:300]}"


def test_api_003_unknown_path_404(api_anon):
    """Noma'lum path (`/b/anor/mxsx/mdeal/no_such$export`) — daraja A. → 404."""
    resp = api_anon.post(UNKNOWN_PATH, {})
    assert resp.status == 404, f"noma'lum path: 404 kutilgan, keldi {resp.status}: {resp.text[:300]}"


def test_api_004_valid_auth_export_200_json(api, api_cfg):
    """Inventory / Export — daraja A. To'g'ri Basic Auth + tor filtr (modified: kecha…bugun) → 200 va JSON obyekt."""
    ep = spec.endpoint("Inventory / Export")
    resp = api.post(ep.path, spec.export_filter(ep, api_cfg["filial_code"]))
    assert resp.status == 200, f"{ep.path}: 200 kutilgan, keldi {resp.status}: {resp.text[:2000]}"
    assert isinstance(resp.data, dict), f"{ep.path}: JSON obyekt kutilgan, keldi: {resp.text[:500]}"
