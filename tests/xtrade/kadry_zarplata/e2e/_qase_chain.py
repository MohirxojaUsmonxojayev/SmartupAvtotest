"""
CODE-099: E2E zanjir (bonus 7 test → Qase case 201; oylik 5 test → case 202) uchun yagona Qase natijasi.

Muammo: qase-pytest HAR test uchun alohida natija yuboradi (bir xil case id bilan); Qase run'da case holati — OXIRGI natija.
Zanjirda qadam yiqilsa keyingilari skip bo'ladi → oxirgi natija «skipped» bo'lib yiqilishni yashiradi.
Yechim: zanjirning OXIRGI (shu run'da ishlagan) testining Qase natijasi butun zanjir holatiga almashtiriladi.
pytest hisoboti (passed/failed/skipped) O'ZGARMAYDI — faqat Qase result.execution.status.
"""
from __future__ import annotations

PASSED, FAILED, SKIPPED = "passed", "failed", "skipped"


def chain_status(outcomes: list[str], total: int) -> str:
    """outcomes — shu run'da ishlagan zanjir testlari natijalari (passed|failed|skipped), total — zanjirdagi jami test soni.
    failed bor → failed; hammasi (total ta) passed → passed; aks holda (skip yoki to'liq bo'lmagan zanjir) → skipped."""
    if FAILED in outcomes:
        return FAILED
    if len(outcomes) == total and all(o == PASSED for o in outcomes):
        return PASSED
    return SKIPPED


def apply_to_qase(status: str, message: str) -> bool:
    """Joriy test'ning Qase natijasini almashtiradi. Qase o'chiq bo'lsa (QASE_MODE yo'q) — False (hech narsa qilinmaydi)."""
    try:
        from qase.pytest.plugin import PluginNotInitializedException, QasePytestPluginSingleton
    except ImportError:
        return False
    try:
        plugin = QasePytestPluginSingleton.get_instance()
    except PluginNotInitializedException:
        return False          # QASE_MODE o'chiq — plugin yaratilmagan: natija yuborilmaydi
    if plugin.ignore or plugin.runtime.result is None:
        return False
    plugin.runtime.result.execution.status = status
    plugin.runtime.result.add_message(message)
    return True
