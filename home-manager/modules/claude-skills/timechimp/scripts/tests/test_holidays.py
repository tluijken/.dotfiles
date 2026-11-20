from datetime import date

import pytest

from tc_holidays import holiday_name


@pytest.mark.parametrize(
    "day,name",
    [
        (date(2027, 1, 1), "Nieuwjaarsdag"),
        (date(2026, 4, 6), "2e Paasdag"),
        (date(2026, 4, 27), "Koningsdag"),
        (date(2025, 4, 26), "Koningsdag"),
        (date(2026, 5, 14), "Hemelvaartsdag"),
        (date(2026, 5, 25), "2e Pinksterdag"),
        (date(2026, 12, 25), "1e Kerstdag"),
        (date(2026, 12, 26), "2e Kerstdag"),
        (date(2026, 4, 3), None),
        (date(2025, 5, 5), None),
        (date(2030, 5, 5), None),
        (date(2026, 11, 20), None),
    ],
)
def test_holiday_name(day, name):
    assert holiday_name(day) == name
