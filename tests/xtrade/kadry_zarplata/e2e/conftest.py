"""
T18 E2E (CODE-008): ikki mustaqil zanjir, umumiy `kz_page` sessiyasi.
  bonus/ (E2E-A, marker `e2e_bonus`): KPI → bonus sozlama → buyurtma Архив → dashboard → Результат «Обновить» →
         «Утвердить» → Сохранить. Har run: 07 o'z hisobini o'chiradi (K-3 qulfi ochiladi); boshida qulf tekshiriladi (bonus/conftest.py).
  oylik/ (E2E-B, marker `e2e`): o'z xodimi → oklad → avans → Выплата → hisobot. Har run.

- `chain` (session): har zanjirning holati alohida (`chain["bonus"]`, `chain["oylik"]`).
- Zanjir ichida qadam yiqilsa, SHU zanjirning keyingi qadamlari `skip("oldingi qadam yiqildi: NN")`; boshqa zanjirga ta'sir yo'q.
- Diagnostika: KZ_E2E_CONTINUE=1 — yiqilgan qadamdan keyin ham davom etadi (odatiy run'da qo'yilmaydi).
"""
import glob
import os
import re

import allure
import pytest

from ._qase_chain import FAILED, PASSED, SKIPPED, apply_to_qase, chain_status

E2E_DIR = os.path.dirname(__file__)
_FAILED: dict[str, str] = {}
_OUT: dict[str, str] = {}              # nodeid -> passed|failed|skipped (CODE-099: Qase zanjir natijasi)
_LAST: dict[str, tuple[str, list[str], int]] = {}   # oxirgi ishlaydigan test nodeid -> (zanjir, zanjir nodeid'lari, jami)


def _chain_of(item) -> str | None:
    path = str(item.fspath)
    if not path.startswith(E2E_DIR):
        return None
    rel = os.path.relpath(path, E2E_DIR).split(os.sep)
    return rel[0] if len(rel) > 1 else None


def _step_no(item) -> str:
    m = re.search(r"test_kz_e2e_(\d+)_", item.name)
    return m.group(1) if m else item.name


def pytest_collection_modifyitems(config, items):
    for item in items:
        name = _chain_of(item)
        if name == "bonus":
            item.add_marker(pytest.mark.e2e_bonus)
        elif name == "oylik":
            item.add_marker(pytest.mark.e2e)


def pytest_collection_finish(session):
    """CODE-099: har zanjirning shu run'dagi OXIRGI testini aniqlaydi (deselect'dan keyin)."""
    for name in ("bonus", "oylik"):
        mine = [i for i in session.items if _chain_of(i) == name]
        if mine:
            total = len(glob.glob(os.path.join(E2E_DIR, name, "test_kz_e2e_*.py")))
            _LAST[mine[-1].nodeid] = (name, [i.nodeid for i in mine], total)


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_logfinish(nodeid, location):
    """CODE-099: qase-pytest natijani aynan shu hook'da yuboradi (ro'yxatga qo'shadi) — undan OLDIN zanjirning
    oxirgi testining Qase natijasini butun zanjir holatiga almashtiramiz. pytest hisoboti o'zgarmaydi."""
    if nodeid not in _LAST:
        return
    name, ids, total = _LAST[nodeid]
    status = chain_status([_OUT.get(i, SKIPPED) for i in ids], total)
    apply_to_qase(status, f"E2E zanjir «{name}»: yagona natija {status} ({len(ids)}/{total} qadam ishladi)")


def pytest_runtest_setup(item):
    name = _chain_of(item)
    if name and name in _FAILED and os.getenv("KZ_E2E_CONTINUE") != "1":
        pytest.skip(f"oldingi qadam yiqildi: {_FAILED[name]}")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    if _chain_of(item):
        if rep.failed:
            _OUT[item.nodeid] = FAILED
        elif rep.when == "setup" and rep.skipped:
            _OUT[item.nodeid] = SKIPPED
        elif rep.when == "call" and rep.passed and _OUT.get(item.nodeid) != FAILED:
            _OUT[item.nodeid] = PASSED
    name = _chain_of(item)
    if name and rep.failed and name not in _FAILED:
        _FAILED[name] = _step_no(item)


@pytest.fixture(scope="session")
def _chains() -> dict:
    return {"bonus": {}, "oylik": {}}


@pytest.fixture
def chain(request, _chains) -> dict:
    """Joriy zanjir holati (bonus yoki oylik)."""
    name = _chain_of(request.node)
    if name not in _chains:
        raise RuntimeError(f"chain fixture faqat e2e/bonus yoki e2e/oylik ichida: {request.node.nodeid}")
    return _chains[name]


@pytest.fixture
def chain_attach(chain):
    yield
    allure.attach("\n".join(f"{k} = {v}" for k, v in chain.items()), name="zanjir_holati",
                  attachment_type=allure.attachment_type.TEXT)
