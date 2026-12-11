"""
CODE-054: test ma'lumotini Smartup API orqali tayyorlash (UI testlarning tayyorlov qismi).

Hozir: Физ. лицо (Natural persons / Import → Export) — `kz_employee` / `kz_employees` xodimining shaxsi.
UI inline yaratish (~8–10 s) o'rniga API (~1 s); Сотрудник formasi UI'da qoladi (API'da Сотрудник endpoint'i yo'q).
Xodim yaratishni O'ZI tekshiradigan testlar (EMP smoke, E2E-B xodim) — UI inline, o'zgarmagan.

- API user — API testlaridagi (default admin@xan; `.env`: API_LOGIN, API_PASSWORD → bo'sh/CHANGE_ME bo'lsa XTRADE_PASSWORD).
  Parol faqat env'dan; Allure'ga Authorization header MASKALANIB biriktiriladi.
- Header: project_code (API_PROJECT_CODE, default trade), filial_id — profil filiali (data.PROFILE_KZ["api_filial_id"]).
- API ishlamasa yoki xato bersa — RuntimeError (UI'ga fallback YO'Q, yashirilmaydi).
- Manba: Smartup_Avto_api (api-tests) `api_client.py` / `refs.natural_person` — kerakli qismi (CODE-040/041).
"""
import json
import os
import time

import allure
import requests
from http.cookiejar import DefaultCookiePolicy

from config.servers import SERVERS

TIMEOUT = 60
_PLACEHOLDER = "CHANGE_ME"
_NP_IMPORT = "/b/anor/mxsx/mr/natural_person$import"
_NP_EXPORT = "/b/anor/mxsx/mr/natural_person$export"


class ApiSetupError(RuntimeError):
    """API tayyorlovi bajarilmadi (sozlama yo'q, HTTP xato, import errors[])."""


def _env(name: str) -> str:
    return os.getenv(name, "").strip()


def _password() -> str:
    for key in ("API_PASSWORD", "XTRADE_PASSWORD"):
        pwd = _env(key)
        if pwd and pwd != _PLACEHOLDER:
            return pwd
    raise ApiSetupError("API tayyorlovi: .env da API_PASSWORD / XTRADE_PASSWORD yo'q")


class ApiSetup:
    def __init__(self, filial_id: str):
        if not filial_id:
            raise ApiSetupError("API tayyorlovi: profil uchun api_filial_id berilmagan (data.py _PROFILES)")
        self.base_url = SERVERS["xtrade"]["base_url"].rstrip("/")
        self.login = _env("API_LOGIN") or "admin@xan"
        self.session = requests.Session()
        self.session.cookies.set_policy(DefaultCookiePolicy(allowed_domains=[]))     # cookie saqlanmaydi
        self.session.auth = (self.login, _password())
        self.session.headers.update({"Content-Type": "application/json",
                                     "project_code": _env("API_PROJECT_CODE") or "trade",
                                     "filial_id": filial_id})

    # ---- transport -------------------------------------------------------------------------------
    def _post(self, path: str, body: dict) -> dict:
        started = time.monotonic()
        try:
            raw = self.session.post(self.base_url + path, json=body, timeout=TIMEOUT, allow_redirects=False)
        except requests.RequestException as e:
            raise ApiSetupError(f"API {path}: so'rov bajarilmadi ({type(e).__name__}: {e})") from e
        elapsed = time.monotonic() - started
        headers = {k: ("***" if k.lower() == "authorization" else v) for k, v in raw.request.headers.items()}
        allure.attach(json.dumps({"url": raw.request.url, "headers": headers, "body": body}, ensure_ascii=False, indent=2),
                      name=f"API so'rov {path}", attachment_type=allure.attachment_type.JSON)
        allure.attach(f"status: {raw.status_code}\nvaqt: {elapsed:.2f}s\n\n{raw.text[:5000]}",
                      name=f"API javob {raw.status_code} {path}", attachment_type=allure.attachment_type.TEXT)
        if raw.status_code != 200:
            raise ApiSetupError(f"API {path} ({self.login}): HTTP {raw.status_code}: {raw.text[:500]}")
        try:
            data = raw.json()
        except ValueError as e:
            raise ApiSetupError(f"API {path}: JSON emas: {raw.text[:500]}") from e
        if not isinstance(data, dict):
            raise ApiSetupError(f"API {path}: JSON obyekt kutilgan: {raw.text[:500]}")
        return data

    # ---- Физ. лицо --------------------------------------------------------------------------------
    def natural_person(self, name: str) -> str:
        """Физ. лицо: Имя = name, code = name (yagona, QA- prefiks), Активный → import → export bilan tasdiq.
        is_budgetarian majburiy (yo'q bo'lsa xom «ORA-20999 … null value is_budgetarian», 21.11.2026).
        Qaytaradi: person_id. Har xato — ApiSetupError."""
        if not name.startswith("QA-"):
            raise ApiSetupError(f"API tayyorlovi: faqat QA- prefiksli yozuv yaratiladi: {name!r}")
        rec = {"first_name": name, "code": name, "state": "A", "gender": "M",
               "is_budgetarian": "N", "is_client": "N", "is_supplier": "N"}
        data = self._post(_NP_IMPORT, {"natural_person": [rec]})
        if data.get("errors") or data.get("successes") != [{"code": name}]:
            raise ApiSetupError(f"API Физ. лицо «{name}» import qilinmadi: errors={data.get('errors')}, "
                                f"successes={data.get('successes')}")
        found = [r for r in self._post(_NP_EXPORT, {"code": name}).get("natural_person") or [] if r.get("code") == name]
        if len(found) != 1 or found[0].get("first_name") != name or found[0].get("state") != "A":
            raise ApiSetupError(f"API Физ. лицо «{name}»: export'da 1 ta faol yozuv kutilgan, keldi: {found}")
        return str(found[0]["person_id"])
