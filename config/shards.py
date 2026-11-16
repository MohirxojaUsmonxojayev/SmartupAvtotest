"""
Shard profillari (CODE-026) — `../_Lead/shardlar/SHARDLAR.md` reyestrining PAROLSIZ ko'zgusi.

Shard = bitta test user + bitta filial. Login/parol faqat `.env` dan o'qiladi: bu yerda faqat env KALITI nomlari.
`s0` — default (mohir@xan / Toshkent): profil berilmasa hech narsa o'zgarmaydi.
Tanlash: `pytest --profile s1` yoki `QA_PROFILE=s1` (scripts/run.sh shuni beradi). Faqat xtrade serveriga ta'sir qiladi.
"""
import os

PROFILE_ENV = "QA_PROFILE"
DEFAULT_PROFILE = "s0"

SHARDS = {
    "s0": {"title": "S0 BOY", "user": "mohir@xan",    "filial": "Toshkent",
           "login_env": "XTRADE_LOGIN",    "password_env": "XTRADE_PASSWORD"},
    "s1": {"title": "S1 KZ",  "user": "qa_s1_kz@xan", "filial": "QA-S1-KZ",
           "login_env": "XTRADE_S1_LOGIN", "password_env": "XTRADE_S1_PASSWORD"},
    "s2": {"title": "S2 XS",  "user": "qa_s2_xs@xan", "filial": "QA-S2-XS",
           "login_env": "XTRADE_S2_LOGIN", "password_env": "XTRADE_S2_PASSWORD"},
    "s3": {"title": "S3 CB",  "user": "qa_s3_cb@xan", "filial": "QA-S3-CB",
           "login_env": "XTRADE_S3_LOGIN", "password_env": "XTRADE_S3_PASSWORD"},
}


class ShardConfigError(RuntimeError):
    """Profil noma'lum yoki uning login/paroli `.env` da yo'q."""


def active_profile() -> str:
    return os.getenv(PROFILE_ENV, "").strip().lower() or DEFAULT_PROFILE


def shard(profile: str | None = None) -> dict:
    """Profil yozuvi (parolsiz): {name, title, user, filial, login_env, password_env}."""
    name = (profile or active_profile()).lower()
    if name not in SHARDS:
        raise ShardConfigError(f"Noma'lum profil «{name}» — mavjudlari: {', '.join(SHARDS)}")
    return {"name": name, **SHARDS[name]}


def shard_credentials(profile: str | None = None) -> dict:
    """{email, password} — faqat env'dan. s0 dan boshqa profilda login YOKI parol yo'q bo'lsa ShardConfigError.
    s0: hozirgi xatti-harakat (login default mohir@xan, parol XTRADE_PASSWORD)."""
    sh = shard(profile)
    email = os.getenv(sh["login_env"], "").strip()
    password = os.getenv(sh["password_env"], "").strip()
    if sh["name"] == DEFAULT_PROFILE:
        return {"email": email or sh["user"], "password": password}
    missing = [k for k, v in ((sh["login_env"], email), (sh["password_env"], password)) if not v]
    if missing:
        raise ShardConfigError(
            f"Profil «{sh['name']}» ({sh['title']}: {sh['user']} / filial {sh['filial']}) uchun .env da "
            f"{', '.join(missing)} yo'q — Mokhir kiritishi kerak (SHARDLAR.md). Default profil: s0.")
    return {"email": email, "password": password}
