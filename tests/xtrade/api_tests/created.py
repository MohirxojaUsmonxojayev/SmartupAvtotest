"""API testlari yaratgan hujjat ID'lari (CODE-042) — keyingi tozalash uchun.
Har yozuv Allure'ga biriktiriladi va `test-results/api_created.json` ga qo'shiladi (fayl git'ga kirmaydi)."""
import json
from datetime import datetime
from pathlib import Path

import allure

CREATED_FILE = Path("test-results") / "api_created.json"


def record(kind: str, **ids) -> None:
    item = {"sana": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "tur": kind, **ids}
    allure.attach(json.dumps(item, ensure_ascii=False, indent=1), name=f"yaratildi: {kind}",
                  attachment_type=allure.attachment_type.JSON)
    data = json.loads(CREATED_FILE.read_text(encoding="utf-8")) if CREATED_FILE.exists() else []
    data.append(item)
    CREATED_FILE.parent.mkdir(parents=True, exist_ok=True)
    CREATED_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
