"""CODE-099: zanjir yagona natija qoidasi (Qase'ga yubormasdan) — chain_status jadvali."""
import pytest

from ._qase_chain import chain_status

P, F, S = "passed", "failed", "skipped"


@pytest.mark.parametrize("outcomes,total,want", [
    ([P] * 7, 7, "passed"),                         # hammasi o'tdi
    ([P, P, F, S, S, S, S], 7, "failed"),           # o'rtada yiqildi, qolganlari skip → failed (oxirgi skip yashirmaydi)
    ([F, S, S, S, S, S, S], 7, "failed"),           # birinchi qadam yiqildi
    ([P] * 6 + [F], 7, "failed"),                   # oxirgisi yiqildi
    ([S] * 7, 7, "skipped"),                        # profil bonus'siz (S1) — hammasi skip
    ([P, P], 5, "skipped"),                         # to'liq bo'lmagan zanjir (cash_blocked/-k): passed deyilmaydi
    ([P, P, P, S], 5, "skipped"),                   # skip aralash, failed yo'q
    ([P, P, P, P, F], 5, "failed"),
    ([P] * 5, 5, "passed"),
    ([], 5, "skipped"),
])
def test_kz_unit_chain_status(outcomes, total, want):
    assert chain_status(outcomes, total) == want
