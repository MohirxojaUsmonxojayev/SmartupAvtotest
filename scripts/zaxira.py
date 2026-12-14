"""Run natijalarining kichik fayllarini test-results/ dan TASHQARIGA nusxalash (CODE-121).

14.12.2026 da test-results/ to'liq o'chib ketgan (git'da yo'q, zaxira yo'q edi). Endi `scripts/run.sh` oxirida
(run_suite.py) quyidagilar `../_Jurnal/code/natijalar/` ga ko'chiriladi — faqat nusxa, hech narsa o'chirilmaydi:
  <run>/           summary.md, summary.json, pytest.log, *_jadval.md   (trace va allure-results ko'chmaydi)
  api/<papka>/<vaqt>/  api_qamrov.json, api_topilmalar/                (vaqt = manbadagi eng yangi fayl)

Qo'lda (masalan jadval run'dan keyin yozilsa yoki API run'dan so'ng):
  .venv/bin/python scripts/zaxira.py test-results/runs/<run>
  .venv/bin/python scripts/zaxira.py --api
"""
import datetime
import glob
import os
import shutil
import sys

MAIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(os.path.dirname(MAIN), "_Jurnal", "code", "natijalar")
RUN_FILES = ("summary.md", "summary.json", "pytest.log", "*_jadval.md")
# API run'lari alohida worktree'da (branch api-tests) yuradi; qo'lda yozilgan topilmalar asosiy papkada ham bor.
API_ROOTS = (MAIN, os.path.join(os.path.dirname(MAIN), "Smartup_Avto_api"))


def _copy(src: str, folder: str) -> str:
    os.makedirs(folder, exist_ok=True)
    return shutil.copy2(src, os.path.join(folder, os.path.basename(src)))


def backup_run(run_dir: str, dest: str = DEST) -> list[str]:
    if not os.path.isdir(run_dir):
        raise FileNotFoundError(f"run papkasi yo'q: {run_dir}")
    folder = os.path.join(dest, os.path.basename(os.path.normpath(run_dir)))
    return [_copy(src, folder) for pattern in RUN_FILES for src in sorted(glob.glob(os.path.join(run_dir, pattern)))]


def backup_api(dest: str = DEST, roots: tuple = API_ROOTS) -> list[str]:
    copied = []
    for root in roots:
        results = os.path.join(root, "test-results")
        files = [p for p in (os.path.join(results, "api_qamrov.json"),) if os.path.isfile(p)]
        files += sorted(p for p in glob.glob(os.path.join(results, "api_topilmalar", "*")) if os.path.isfile(p))
        if not files:
            continue
        # Har holat alohida papkaga: kamayib qolgan yangi holat eski nusxani bosib yubormaydi.
        stamp = datetime.datetime.fromtimestamp(max(map(os.path.getmtime, files))).strftime("%Y%m%d-%H%M")
        folder = os.path.join(dest, "api", os.path.basename(root), stamp)
        for src in files:
            sub = "api_topilmalar" if os.path.basename(os.path.dirname(src)) == "api_topilmalar" else ""
            copied.append(_copy(src, os.path.join(folder, sub)))
    return copied


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    copied = backup_api() if argv[0] == "--api" else backup_run(argv[0]) + backup_api()
    print(f"zaxira: {len(copied)} fayl → {DEST}")
    for path in copied:
        print(f"  {os.path.relpath(path, DEST)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
