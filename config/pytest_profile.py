"""
pytest plugin (pytest.ini `-p config.pytest_profile`, CODE-062): `--profile` opsiyasi va uni ERTA env'ga yozish.

Muammo: pytest papka conftest'larini (kadry_zarplata, e2e_xarid_sotuv, client_bugs) va ular import qiladigan
`data.py` ni `pytest_configure` dan OLDIN yuklaydi ("initial conftests"). `data.PROFILE = active_profile()` modul
darajasida o'qiladi → to'g'ridan-to'g'ri `pytest --profile s1 ...` da u s0 (default) bo'lib qolardi.
Yechim: `-p` plugin conftest'lardan oldin ro'yxatdan o'tadi; `pytest_load_initial_conftests` (tryfirst) da
`--profile` allaqachon parse qilingan — env'ga yozamiz, keyin conftest/data.py import qilinadi.
"""
import os

import pytest

from config.shards import DEFAULT_PROFILE, PROFILE_ENV, SHARDS


def pytest_addoption(parser):
    parser.addoption(
        "--profile",
        action="store",
        default=None,
        choices=sorted(SHARDS),
        help=f"Shard profili (config/shards.py): xtrade user + filial. Default {DEFAULT_PROFILE} "
             f"(yoki env {PROFILE_ENV}) — hozirgi xatti-harakat.",
    )


@pytest.hookimpl(tryfirst=True)
def pytest_load_initial_conftests(early_config):
    profile = early_config.known_args_namespace.profile
    if profile and not os.getenv("PYTEST_XDIST_WORKER"):
        # worker'da env'ni controller (root conftest) allaqachon worker profiliga (s1b …) o'rnatgan — tegmaymiz
        os.environ[PROFILE_ENV] = profile
