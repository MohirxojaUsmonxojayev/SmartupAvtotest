"""
Shard profillari (CODE-026) — `../_Lead/shardlar/SHARDLAR.md` reyestrining PAROLSIZ ko'zgusi.

Shard = bitta test user + bitta filial + o'z ma'lumot prefiksi. Login/parol faqat `.env` dan o'qiladi: bu yerda faqat
env KALITI nomlari. Modulga xos ИД'lar (Отдел, kassa …) — modul `data.py` sida profil bo'yicha (masalan Кадры: CODE-055).
`s0` — default (mohir@xan / Toshkent): profil berilmasa hech narsa o'zgarmaydi.
Tanlash: `pytest --profile s1` yoki `QA_PROFILE=s1` (scripts/run.sh shuni beradi). Faqat xtrade serveriga ta'sir qiladi.

Parallel (CODE-053, pytest-xdist): `--profile s1 -n 2` — har worker o'z user'i bilan (1 user = 1 sessiya):
gw0 → s1, gw1 → s1b, gw2 → s1c (`WORKER_POOLS`). Pool profili `base` ga ishora qiladi: filial, prefiks va modul
ma'lumotlari (Отдел, kassa …) base profilniki, faqat login boshqa. Pool'da yetarli profil yo'q yoki uning login/paroli
`.env` da bo'lmasa — run boshlanmaydi (UsageError).
"""
import os

PROFILE_ENV = "QA_PROFILE"
DEFAULT_PROFILE = "s0"

SHARDS = {
    "s0": {"title": "S0 BOY", "user": "mohir@xan",    "filial": "Toshkent", "prefix": "QA-KZ-",
           "login_env": "XTRADE_LOGIN",    "password_env": "XTRADE_PASSWORD"},
    # S1 filiali — Buxoro (MOKHIR-011, 17.11.2026; QA-S1-KZ filiali ishlatilmaydi)
    "s1": {"title": "S1 KZ",  "user": "qa_s1_kz@xan", "filial": "Buxoro",   "prefix": "QA-S1-",
           "login_env": "XTRADE_S1_LOGIN", "password_env": "XTRADE_S1_PASSWORD"},
    # CODE-053: S1 parallel worker'lari — Buxoro, base s1 (user'lar hali yaratilmagan: MOKHIR/COWORK; .env kalitlari)
    "s1b": {"title": "S1 KZ w2", "user": "qa_s1_kz2@xan", "filial": "Buxoro", "prefix": "QA-S1-", "base": "s1",
            "login_env": "XTRADE_S1B_LOGIN", "password_env": "XTRADE_S1B_PASSWORD"},
    "s1c": {"title": "S1 KZ w3", "user": "qa_s1_kz3@xan", "filial": "Buxoro", "prefix": "QA-S1-", "base": "s1",
            "login_env": "XTRADE_S1C_LOGIN", "password_env": "XTRADE_S1C_PASSWORD"},
    # S2 filiali — Astana (COWORK-042, 17.11.2026; asosiy valyutasi USD)
    "s2": {"title": "S2 XS",  "user": "qa_s2_xs@xan", "filial": "Astana",   "prefix": "QA-S2-",
           "login_env": "XTRADE_S2_LOGIN", "password_env": "XTRADE_S2_PASSWORD"},
    # S3 filiali — Toshkent (COWORK-042)
    "s3": {"title": "S3 CB",  "user": "qa_s3_cb@xan", "filial": "Toshkent", "prefix": "QA-S3-",
           "login_env": "XTRADE_S3_LOGIN", "password_env": "XTRADE_S3_PASSWORD"},
}


# pytest-xdist worker → profil (CODE-053): gwN → pool[N]. Pool'i yo'q profil faqat bitta worker'da (-n 1) yuradi.
WORKER_POOLS = {
    "s1": ("s1", "s1b", "s1c"),
}


class ShardConfigError(RuntimeError):
    """Profil noma'lum yoki uning login/paroli `.env` da yo'q."""


def active_profile() -> str:
    return os.getenv(PROFILE_ENV, "").strip().lower() or DEFAULT_PROFILE


def shard(profile: str | None = None) -> dict:
    """Profil yozuvi (parolsiz): {name, base, title, user, filial, prefix, login_env, password_env}."""
    name = (profile or active_profile()).lower()
    if name not in SHARDS:
        raise ShardConfigError(f"Noma'lum profil «{name}» — mavjudlari: {', '.join(SHARDS)}")
    return {"name": name, "base": name, **SHARDS[name]}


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


def base_profile(profile: str | None = None) -> str:
    """Pool profilining asosi (s1b → s1); oddiy profil — o'zi. Modul ma'lumotlari (data.py) shu nom bo'yicha."""
    return shard(profile)["base"]


def worker_pool(profile: str) -> tuple[str, ...]:
    return WORKER_POOLS.get(profile.lower(), (profile.lower(),))


def worker_profile(profile: str, worker_id: str | None) -> str:
    """xdist worker'i uchun profil: worker yo'q («master»/None) → o'zi; gwN → pool[N]; pool yetmasa ShardConfigError."""
    if not worker_id or worker_id == "master":
        return profile.lower()
    pool = worker_pool(profile)
    n = int(worker_id.removeprefix("gw"))
    if n >= len(pool):
        raise ShardConfigError(
            f"Profil «{profile}» uchun {n + 1}-worker user'i yo'q (pool: {', '.join(pool)}) — "
            f"-n {len(pool)} dan ko'p bo'lmasin (config/shards.py WORKER_POOLS)")
    return pool[n]
