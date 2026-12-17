"""
Smartup API klienti (CODE-040) — xtrade, `requests` ustida.

- Basic Auth (login/parol faqat `.env` dan), headerlar: project_code, filial_id, Content-Type.
- `post(path, body)` → ApiResponse(status, data|None, text, elapsed).
- Har so'rov/javob Allure'ga biriktiriladi; Authorization header MASKALANADI, parol hech qayerga yozilmaydi.
- Cookie saqlanmaydi: har so'rov faqat o'z Authorization header'i bilan baholanadi
  (aks holda avtorizatsiyali javob cookie'si keyingi «avtorizatsiyasiz» so'rovni ham o'tkazib yuborardi).
"""
import json
import os
import time
from dataclasses import dataclass
from http.cookiejar import DefaultCookiePolicy

import allure
import requests

from config.servers import SERVERS

from tests.xtrade.api_tests import coverage_rec

PLACEHOLDER = "CHANGE_ME"
TIMEOUT = 120
_ATTACH_LIMIT = 20_000      # Allure'ga biriktiriladigan javob matni chegarasi (belgi)

# API-M-03 (CODE-049, CODE-058): jihoz so'rovi/ko'chirishi (mqpf) endpointlari qisqa vaqtda bir necha so'rovdan keyin
# 429 «Слишком много запросов за короткое время» qaytaradi (hujjatda limit yo'q). Jonli o'lchov (22.11.2026): 15 daqiqa
# jimlikdan keyin 30 s oraliqda 6 ta so'rov 200, 7-si 429; blok vaqtida so'rov yuborilsa blok cho'ziladi (4–15 daqiqa).
# Lead varianti (a): testlar sekinlashtiriladi — shu path'larga so'rovlar orasida kamida THROTTLE_GAP_S (env API_MQPF_GAP_S),
# 429 da RETRY_429_S kutib qayta yuboriladi (har kutish Allure'ga yoziladi). Urinishlardan keyin ham 429 — javob testga
# qaytadi (test yiqiladi).
THROTTLED_PATHS = ("/mqpf/equipment_request$", "/mqpf/equipment_movement$")
THROTTLE_GAP_S = float(os.getenv("API_MQPF_GAP_S", "60"))
RETRY_429_S = (300, 600)
THROTTLE_STATS = {"requests": 0, "waits_429": 0}     # run davomida (jurnal uchun)
_last_throttled = [0.0]


def _env(name: str) -> str:
    return os.getenv(name, "").strip()


def api_settings() -> dict:
    """`.env` dagi API sozlamalari (parolsiz qismi default bilan)."""
    return {
        "base_url": SERVERS["xtrade"]["base_url"],
        "login": _env("API_LOGIN") or "admin@xan",
        "ui_login": _env("API_UI_LOGIN") or "admin@xan",
        "project_code": _env("API_PROJECT_CODE") or "trade",
        "filial_id": _env("API_FILIAL_ID") or "159720",
        "filial_code": _env("API_FILIAL_CODE") or "001",
    }


def _password(name: str) -> str:
    """`name` env qiymati; bo'sh yoki CHANGE_ME bo'lsa — XTRADE_PASSWORD (admin@xan paroli shu bilan bir xil). Yo'q bo'lsa ''."""
    pwd = _env(name)
    if pwd and pwd != PLACEHOLDER:
        return pwd
    pwd = _env("XTRADE_PASSWORD")
    return "" if pwd == PLACEHOLDER else pwd


def api_password() -> str:
    """Basic Auth paroli: API_PASSWORD → XTRADE_PASSWORD."""
    return _password("API_PASSWORD")


def api_ui_password() -> str:
    """UI tekshiruvi paroli: API_UI_PASSWORD → XTRADE_PASSWORD."""
    return _password("API_UI_PASSWORD")


@dataclass
class ApiResponse:
    status: int
    data: object        # dict/list — javob JSON bo'lsa; aks holda None
    text: str
    elapsed: float      # soniya
    content_type: str

    @property
    def is_json(self) -> bool:
        return self.data is not None


class ApiClient:
    def __init__(self, base_url: str, login: str | None = None, password: str | None = None,
                 project_code: str | None = None, filial_id: str | None = None):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.cookies.set_policy(DefaultCookiePolicy(allowed_domains=[]))    # cookie qabul qilinmaydi
        self.session.auth = (login, password) if login is not None else None
        self.session.headers["Content-Type"] = "application/json"
        if project_code:
            self.session.headers["project_code"] = project_code
        if filial_id:
            self.session.headers["filial_id"] = filial_id

    def clone(self, login: str | None, password: str | None) -> "ApiClient":
        """Xuddi shu headerlar, boshqa (yoki yo'q) credentials bilan yangi klient."""
        return ApiClient(self.base_url, login, password,
                         self.session.headers.get("project_code"), self.session.headers.get("filial_id"))

    def post(self, path: str, body: dict | None = None) -> ApiResponse:
        coverage_rec.path(path)
        if any(p in path for p in THROTTLED_PATHS):
            return self._post_throttled(path, body)
        return self._send(path, body)

    def _post_throttled(self, path: str, body: dict | None) -> "ApiResponse":
        waits = iter(RETRY_429_S)
        while True:
            gap = THROTTLE_GAP_S - (time.monotonic() - _last_throttled[0])
            if gap > 0:
                time.sleep(gap)
            THROTTLE_STATS["requests"] += 1
            resp = self._send(path, body)
            _last_throttled[0] = time.monotonic()
            wait_s = next(waits, None)
            if resp.status != 429 or wait_s is None:
                return resp
            THROTTLE_STATS["waits_429"] += 1
            allure.attach(f"{path}: 429 → {wait_s} s kutib qayta yuboriladi (API-M-03)", name="429 kutish",
                          attachment_type=allure.attachment_type.TEXT)
            time.sleep(wait_s)

    def _send(self, path: str, body: dict | None) -> "ApiResponse":
        url = self.base_url + path
        payload = {} if body is None else body
        started = time.monotonic()
        raw = self.session.post(url, json=payload, timeout=TIMEOUT, allow_redirects=False)
        elapsed = time.monotonic() - started
        try:
            data = raw.json()
        except ValueError:      # JSON emas (401/404 matni, HTML xato sahifasi) — matn sifatida qaytadi
            data = None
        resp = ApiResponse(raw.status_code, data, raw.text, elapsed, raw.headers.get("Content-Type", ""))
        self._attach(path, raw.request, payload, resp)
        return resp

    @staticmethod
    def _attach(path: str, request: requests.PreparedRequest, payload: dict, resp: ApiResponse) -> None:
        headers = {k: ("***" if k.lower() == "authorization" else v) for k, v in request.headers.items()}
        allure.attach(
            json.dumps({"method": request.method, "url": request.url, "headers": headers, "body": payload},
                       ensure_ascii=False, indent=2),
            name=f"so'rov {path}", attachment_type=allure.attachment_type.JSON)
        text = resp.text if len(resp.text) <= _ATTACH_LIMIT else resp.text[:_ATTACH_LIMIT] + "\n… (qisqartirildi)"
        allure.attach(
            f"status: {resp.status}\nvaqt: {resp.elapsed:.2f}s\ncontent-type: {resp.content_type}\n\n{text}",
            name=f"javob {resp.status} {path}", attachment_type=allure.attachment_type.TEXT)
