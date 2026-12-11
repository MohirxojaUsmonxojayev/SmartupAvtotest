"""Unit (CODE-016, brauzersiz): REP-004 oy juftligi — 12 oy uchun, yil chegarasi (yanvar → o'tgan yil dekabri)."""
import datetime

import pytest

from ._common import month_pair

EXPECTED = {1: ((2026, 12), (2027, 1))} | {m: ((2027, m - 1), (2027, m)) for m in range(2, 13)}


@pytest.mark.parametrize("month", range(1, 13))
def test_month_pair(month):
    assert month_pair(datetime.date(2027, month, 15)) == EXPECTED[month]


@pytest.mark.parametrize("day", [1, 28, 31])
def test_month_pair_january_edges(day):
    assert month_pair(datetime.date(2026, 1, day)) == ((2025, 12), (2026, 1))
