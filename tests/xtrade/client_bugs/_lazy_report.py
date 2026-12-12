"""client_bugs — asinxron («lazy») a2 hisobotlari: «Сформировать» → «Генерация отчета с именем … завершено» →
«История» (`/b/biruni/md/lazy_report_list:table`, eng yangisi birinchi) → fayl `b/biruni/m:download_file_v2?sha=`.
TC-CB-5710 (CODE-079) usuli umumlashtirilgan (CODE-082: TC-CB-10246, 10255). UI'da yuklash tugmasi yo'q.
"""
import datetime
import io
import re
import time
from zoneinfo import ZoneInfo

import openpyxl
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeout


def generate_xlsx(page: Page, base_url: str, timeout_ms: int = 300_000) -> tuple[bytes, list[list]]:
    """Joriy formada «Сформировать» → tayyor fayl (bytes) va uning faol varag'i qatorlari. Fayl xlsx bo'lmasa
    (masalan «Общий отчет по складам» — HTML) qatorlar o'rniga bitta qator: [fayl matni]."""
    started = datetime.datetime.now(ZoneInfo("Asia/Tashkent")).replace(microsecond=0, tzinfo=None) - datetime.timedelta(seconds=5)
    page.get_by_role("button", name="Сформировать").first.click()
    try:   # bildirishnoma ba'zan chiqmaydi/tez yo'qoladi (26.11 jonli) — keyin «История» so'rov bilan kutiladi
        page.get_by_text(re.compile(r"Генерация отчета .* завершено")).first.wait_for(timeout=60_000)
    except PlaywrightTimeout:
        print("[lazy] «… завершено» bildirishnomasi 60 s da ko'rinmadi — «История» kuzatiladi")
    deadline = time.monotonic() + timeout_ms / 1000
    row, sha = None, None
    while True:
        with page.expect_response(lambda r: r.url.endswith("/b/biruni/md/lazy_report_list:table"),
                                  timeout=60_000) as ri:
            page.get_by_text("История", exact=True).first.click()
        row = ri.value.json()["data"][0]       # eng yangisi (sort -created_on)
        created = datetime.datetime.strptime(str(row[3]), "%d.%m.%Y %H:%M:%S")
        sha = next((str(v) for v in row if re.fullmatch(r"[0-9a-f]{32,}", str(v or ""))), None)
        if created >= started and row[4] == "C" and sha:
            break
        if time.monotonic() > deadline:
            raise RuntimeError(f"hisobot fayli {timeout_ms // 1000} s da tayyor bo'lmadi: {row}")
        page.get_by_text("Параметры", exact=True).first.click()
        page.wait_for_timeout(10_000)
    resp = page.request.get(base_url + f"/b/biruni/m:download_file_v2?sha={sha}")
    if not resp.ok:
        raise RuntimeError(f"hisobot fayli yuklanmadi: {resp.status}")
    body = resp.body()
    if not body.startswith(b"PK"):
        return body, [[body.decode("utf-8", "ignore")]]
    ws = openpyxl.load_workbook(io.BytesIO(body), read_only=True).active
    return body, [list(r) for r in ws.iter_rows(values_only=True)]
