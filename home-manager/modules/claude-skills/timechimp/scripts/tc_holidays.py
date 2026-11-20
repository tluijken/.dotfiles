from datetime import date, timedelta


def _easter(year: int) -> date:
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def _kingsday(year: int) -> date:
    day = date(year, 4, 27)
    return day - timedelta(days=1) if day.weekday() == 6 else day


def holiday_name(day: date) -> str | None:
    easter = _easter(day.year)
    holidays = {
        date(day.year, 1, 1): "Nieuwjaarsdag",
        easter + timedelta(days=1): "2e Paasdag",
        _kingsday(day.year): "Koningsdag",
        easter + timedelta(days=39): "Hemelvaartsdag",
        easter + timedelta(days=50): "2e Pinksterdag",
        date(day.year, 12, 25): "1e Kerstdag",
        date(day.year, 12, 26): "2e Kerstdag",
    }
    return holidays.get(day)
