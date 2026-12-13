"""Hesse (Germany) public holidays and working-day counting (Member 2, US-E09).

No table is needed: the holidays are calculated for any year.
Weekends and Hesse public holidays are not counted as leave days.
"""

from datetime import date, timedelta


def easter_sunday(year: int) -> date:
    """Easter Sunday for a year (Gregorian calendar, anonymous algorithm)."""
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


def hesse_public_holidays(year: int) -> dict[date, str]:
    """All statutory public holidays in Hesse for one year, as {date: name}."""
    easter = easter_sunday(year)
    holidays = {
        date(year, 1, 1): "Neujahr",
        easter - timedelta(days=2): "Karfreitag",
        easter + timedelta(days=1): "Ostermontag",
        date(year, 5, 1): "Tag der Arbeit",
        easter + timedelta(days=39): "Christi Himmelfahrt",
        easter + timedelta(days=50): "Pfingstmontag",
        easter + timedelta(days=60): "Fronleichnam",
        date(year, 10, 3): "Tag der Deutschen Einheit",
        date(year, 12, 25): "1. Weihnachtstag",
        date(year, 12, 26): "2. Weihnachtstag",
    }
    return dict(sorted(holidays.items()))


def is_working_day(day: date) -> bool:
    """Monday to Friday and not a Hesse public holiday."""
    return day.weekday() < 5 and day not in hesse_public_holidays(day.year)


def working_days_by_year(start: date, end: date) -> dict[int, int]:
    """Working days between start and end (both included), split by year.

    A request from 28 Dec to 5 Jan uses days from two leave periods.
    """
    result: dict[int, int] = {}
    day = start
    while day <= end:
        if is_working_day(day):
            result[day.year] = result.get(day.year, 0) + 1
        day += timedelta(days=1)
    return result


def count_working_days(start: date, end: date) -> int:
    """Total working days between start and end (both included)."""
    return sum(working_days_by_year(start, end).values())
