"""
CODE-069: Сотрудник tayyorlovi — testning O'Z UI sessiyasi (kz_page cookie'si) orqali ichki `employee+add:save`
so'rovi (ochiq API emas; Mokhir ruxsati 21.11.2026, CODE-054 review). UI formada to'ldirish + ro'yxatda tekshirish
(~14 s) o'rniga ~1–2 s.

Jonli (22.11.2026, S1/Buxoro, UI forma trace'idan, faqat o'qib):
  POST /b/anor/mhr/employee+add:save
    header: company_id, filial_id, user_id, project_code, lang_code (UI so'rovlaridagi qiymatlar — kz_page'dan olinadi)
    tana:   {"state": "A", "name": <Физ. лицо nomi>, "tin": null, "pension_payment_account": null,
             "employee_number": <Табельный>, "division_id": <Отдел ИД>, "job_id": <Должность ИД>, "rank_id": null,
             "responsible_person_id": null, "responsible_person_name": null, "employee_id": <person_id>}
    javob:  200 {"employee_id": <person_id>, "name": <nom>}
  Tasdiq: POST /b/anor/mhr/employee_list:table (employee_id bo'yicha) — Отдел/Должность/Статус (CODE-006 tekshiruvi).

Xato (HTTP ≠ 200, javob mos emas, tarmoq xatosi) → EmployeeSetupError; conftest buni aniq xabar bilan
yozadi (print + Allure) va UI tayyorloviga qaytadi (vazifa 3-qadam). Save o'tib, faqat tasdiq yiqilsa (saved=True) —
yozuv bor, UI'da qayta yaratilmaydi → RuntimeError (test ERROR). Jim yutish yo'q.
Faqat QA- prefiksli xodim yaratiladi.
"""
import json
import time

import allure
from playwright.sync_api import Error as PlaywrightError

from .pages.kz_base_page import BACKEND

_SAVE = "/b/anor/mhr/employee+add:save"
_TABLE = "/b/anor/mhr/employee_list:table"
_HEADER_KEYS = ("company_id", "filial_id", "user_id", "project_code", "lang_code")
TIMEOUT_MS = 60_000


class EmployeeSetupError(RuntimeError):
    """Сотрудник so'rov orqali yaratilmadi / tasdiqlanmadi.
    saved=True — save javobi 200 va mos keldi (yozuv bor), xato tasdiqda: UI'da QAYTA yaratilmaydi."""

    def __init__(self, msg: str, saved: bool = False):
        super().__init__(msg)
        self.saved = saved


def remember_headers(page) -> None:
    """kz_page: UI'ning /b/ so'rovlaridagi sessiya header'larini (company_id, filial_id, user_id …) eslab qoladi."""
    page._kz_b_headers = {}

    def _on_request(req):
        if BACKEND.search(req.url):      # CODE-080: /xtrade/b/ yoki /xtrade/ka/b/
            h = req.headers
            if h.get("company_id") and h.get("user_id"):
                page._kz_b_headers = {k: h[k] for k in _HEADER_KEYS if h.get(k)}

    page.on("request", _on_request)


class EmployeeRequestSetup:
    def __init__(self, page, base_url: str, filial_id: str):
        self.page = page
        self.base_url = base_url.rstrip("/")
        self.filial_id = filial_id

    def _headers(self) -> dict:
        h = dict(getattr(self.page, "_kz_b_headers", {}) or {})
        missing = [k for k in ("company_id", "filial_id", "user_id", "project_code") if not h.get(k)]
        if missing:
            raise EmployeeSetupError(f"Сотрудник so'rovi: UI sessiya header'lari yo'q ({', '.join(missing)})")
        if h["filial_id"] != self.filial_id:
            raise EmployeeSetupError(f"Сотрудник so'rovi: sessiya filiali {h['filial_id']} ≠ profil filiali "
                                     f"{self.filial_id} (data.py api_filial_id)")
        return {**h, "content-type": "application/json", "accept": "application/json, text/plain, */*"}

    def _post(self, path: str, body: dict):
        headers = self._headers()
        started = time.monotonic()
        try:
            resp = self.page.request.post(self.base_url + path, data=json.dumps(body, ensure_ascii=False),
                                          headers=headers, timeout=TIMEOUT_MS, max_redirects=0)
        except PlaywrightError as e:     # tarmoq / timeout — sababi bilan qayta ko'tariladi (yutilmaydi)
            raise EmployeeSetupError(f"Сотрудник so'rovi {path}: bajarilmadi ({type(e).__name__}: {e})") from e
        text = resp.text()
        allure.attach(json.dumps({"url": path, "headers": {k: headers[k] for k in _HEADER_KEYS if k in headers},
                                  "body": body}, ensure_ascii=False, indent=2),
                      name=f"so'rov {path}", attachment_type=allure.attachment_type.JSON)
        allure.attach(f"status: {resp.status}\nvaqt: {time.monotonic() - started:.2f}s\n\n{text[:3000]}",
                      name=f"javob {resp.status} {path}", attachment_type=allure.attachment_type.TEXT)
        if resp.status != 200:
            raise EmployeeSetupError(f"Сотрудник so'rovi {path}: HTTP {resp.status}: {text[:500]}")
        try:
            return json.loads(text)
        except ValueError as e:
            raise EmployeeSetupError(f"Сотрудник so'rovi {path}: JSON emas: {text[:500]}") from e

    def create(self, person_id: str, name: str, otdel: dict, lavozim: dict) -> str:
        """Сотрудник: Физ. лицо person_id, Табельный = name, Отдел/Должность ИД (data.SPR), Статус Активный.
        Ro'yxat so'rovida tasdiqlanadi. Qaytaradi: employee_id."""
        if not name.startswith("QA-"):
            raise EmployeeSetupError(f"Faqat QA- prefiksli xodim yaratiladi: {name!r}")
        body = {"state": "A", "name": name, "tin": None, "pension_payment_account": None,
                "employee_number": name, "division_id": str(otdel["id"]), "job_id": str(lavozim["id"]),
                "rank_id": None, "responsible_person_id": None, "responsible_person_name": None,
                "employee_id": str(person_id)}
        saved = self._post(_SAVE, body)
        if not isinstance(saved, dict) or str(saved.get("employee_id")) != str(person_id) or saved.get("name") != name:
            raise EmployeeSetupError(f"Сотрудник «{name}»: save javobi kutilmagan: {str(saved)[:300]}")
        try:
            row = self.find(person_id)
        except EmployeeSetupError as e:
            raise EmployeeSetupError(f"Сотрудник «{name}» saqlandi, tasdiq so'rovi xato: {e}", saved=True) from e
        if row is None:
            raise EmployeeSetupError(f"Сотрудник «{name}» (ИД {person_id}) save'dan keyin ro'yxatda yo'q", saved=True)
        expected = {"employee_number": name, "division_id": str(otdel["id"]), "job_id": str(lavozim["id"]), "state": "A"}
        diff = {k: (row.get(k), v) for k, v in expected.items() if row.get(k) != v}
        if diff:
            raise EmployeeSetupError(f"Сотрудник «{name}» ro'yxatda mos emas (bor, kutilgan): {diff}", saved=True)
        return str(person_id)

    def find(self, employee_id: str) -> dict | None:
        """Ro'yxat (Активный + Неактивный) dan employee_id bo'yicha qator: {ustun: qiymat} yoki None."""
        cols = ["employee_number", "name", "division_id", "division_name", "job_id", "job_name", "state", "employee_id"]
        data = self._post(_TABLE, {"p": {"column": cols, "filter": ["and", [["employee_id", "=", str(employee_id)],
                                                                          ["state", "=", ["A", "P"]]]],
                                         "sort": ["employee_number"], "offset": 0, "limit": 5}})
        rows = data.get("data") if isinstance(data, dict) else None
        if not isinstance(rows, list):
            raise EmployeeSetupError(f"employee_list:table javobi kutilmagan: {str(data)[:300]}")
        if len(rows) > 1:
            raise EmployeeSetupError(f"employee_id={employee_id}: ro'yxatda {len(rows)} qator")
        return dict(zip(cols, rows[0])) if rows else None
