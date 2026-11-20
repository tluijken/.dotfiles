from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

import tc_config as cfg
from tc_model import Event, Trip
from tc_rules import is_voortman, plan_day

TZ = ZoneInfo("Europe/Amsterdam")
VOORTMAN_DAY = date(2026, 11, 17)
OFFICE_DAY = date(2026, 11, 19)


def ev(title, start, end, day=OFFICE_DAY, partstat="ACCEPTED", others=2,
       is_organizer=False, transparent=False, all_day=False):
    if all_day:
        return Event(title, None, None, True, partstat, is_organizer, others, transparent)
    def at(hhmm):
        h, m = map(int, hhmm.split(":"))
        return datetime(day.year, day.month, day.day, h, m, tzinfo=TZ)
    return Event(title, at(start), at(end), False, partstat, is_organizer, others, transparent)


def at(day, hhmm):
    h, m = map(int, hhmm.split(":"))
    return datetime(day.year, day.month, day.day, h, m, tzinfo=TZ)


@pytest.mark.parametrize("title", ["Thomas @ Voortman", "Thomas @Voorrman", "Detachering/Voortman overleg"])
def test_is_voortman_true(title):
    assert is_voortman(title)


def test_is_voortman_false():
    assert not is_voortman("Localhost meeting")


def test_voortman_day():
    plan = plan_day(VOORTMAN_DAY, [
        ev("Thomas @Voorrman", "08:00", "17:00", VOORTMAN_DAY),
        ev("LT Operations", "11:00", "12:00", VOORTMAN_DAY),
    ])
    assert plan.kind == "voortman"
    assert len(plan.times) == 1
    t = plan.times[0]
    assert (t.project, t.task, t.hours, t.notes) == (4420785, 116403, 8.0, "Thomas @ Voortman")
    assert (t.start, t.end) == (at(VOORTMAN_DAY, "08:00"), at(VOORTMAN_DAY, "17:00"))
    assert plan.trips == [
        Trip("Business", cfg.HOME, cfg.VOORTMAN, 30.6, 4420785),
        Trip("Business", cfg.VOORTMAN, cfg.HOME, 30.6, 4420785),
    ]


def test_voortman_all_day():
    plan = plan_day(VOORTMAN_DAY, [ev("Thomas @ Voortman", None, None, all_day=True)])
    assert plan.kind == "voortman"
    assert len(plan.times) == 1
    t = plan.times[0]
    assert t.hours == 8.0 and t.start is None and t.end is None
    assert len(plan.trips) == 2


def test_short_voortman_event_is_office_day():
    plan = plan_day(date(2026, 11, 18), [
        ev("Detachering/Voortman overleg", "13:00", "14:00", date(2026, 11, 18)),
    ])
    assert plan.kind == "office"
    assert plan.times[0].notes == "Detachering/Voortman overleg"


def test_office_day_with_localhost():
    plan = plan_day(OFFICE_DAY, [
        ev("Localhost meeting", "09:00", "12:30", others=5),
        ev("Rolbeschrijvingen", "15:00", "15:45"),
    ])
    assert plan.kind == "office"
    assert [(t.project, t.task, t.notes, t.hours) for t in plan.times] == [
        (132777, 107912, "Localhost meeting (ISO)", 3.5),
        (132777, 107912, "Rolbeschrijvingen", 0.75),
        (132777, 107912, "ISO", 3.75),
    ]
    assert plan.times[0].start == at(OFFICE_DAY, "09:00")
    assert plan.times[1].end == at(OFFICE_DAY, "15:45")
    assert plan.times[2].start is None and plan.times[2].end is None
    assert plan.trips == [
        Trip("HomeWork", cfg.HOME, cfg.OFFICE, 34.04, 132777),
        Trip("HomeWork", cfg.OFFICE, cfg.HOME, 34.64, 132777),
    ]


def test_office_day_without_localhost():
    plan = plan_day(OFFICE_DAY, [])
    assert [(t.notes, t.hours) for t in plan.times] == [("Operationele zaken / ISO", 8.0)]


def test_filtering():
    plan = plan_day(OFFICE_DAY, [
        ev("Declined", "09:00", "10:00", partstat="DECLINED"),
        ev("Transparent", "09:00", "10:00", transparent=True),
        ev("Workout met Niels", "10:00", "11:00", others=0),
        ev("Block / Localhost stuff fixen", "11:00", "12:00", others=0),
        ev("Needs action", "13:00", "14:00", partstat="NEEDS-ACTION"),
        ev("Tentative", "14:00", "15:00", partstat="TENTATIVE"),
        ev("Organized", "15:00", "16:00", partstat=None, is_organizer=True, others=1),
    ])
    assert [t.notes for t in plan.times[:-1]] == ["Tentative", "Organized"]
    assert plan.not_booked == ["Needs action"]
    assert plan.times[-1].hours == 6.0
    assert plan.times[-1].notes == "ISO"


def test_overlap_merges_meetings():
    plan = plan_day(OFFICE_DAY, [
        ev("A", "10:00", "11:00"),
        ev("B", "10:30", "11:30"),
    ])
    first = plan.times[0]
    assert first.notes == "A + B" and first.hours == 1.5
    assert first.start == at(OFFICE_DAY, "10:00") and first.end == at(OFFICE_DAY, "11:30")
    assert plan.times[-1].hours == 6.5


def test_no_remainder_when_meetings_fill_day():
    plan = plan_day(OFFICE_DAY, [
        ev("Lang", "08:00", "12:00"),
        ev("Langer", "13:00", "17:00"),
    ])
    assert [t.notes for t in plan.times] == ["Lang", "Langer"]


def test_holiday():
    day = date(2026, 4, 27)
    plan = plan_day(day, [])
    assert plan.kind == "holiday"
    assert [(t.project, t.task, t.hours, t.notes) for t in plan.times] == [(4239092, 284566, 8.0, "Koningsdag")]
    assert plan.trips == []


@pytest.mark.parametrize("title", ["Vakantie", "vrij", "VERLOF", "Ziek"])
def test_free_day(title):
    plan = plan_day(OFFICE_DAY, [ev(title, None, None, all_day=True, partstat=None, others=0)])
    assert plan.kind == "free"
    assert plan.times == [] and plan.trips == []


def test_weekend():
    plan = plan_day(date(2026, 11, 21), [ev("Localhost meeting", "09:00", "10:00", date(2026, 11, 21))])
    assert plan.kind == "weekend"
    assert plan.times == [] and plan.trips == []


def test_is_voortman_rejects_voortgang():
    assert not is_voortman("Voortgang project")


@pytest.mark.parametrize("title", ["Vrije dag", "Verlofdag", "Ziekmelding", "Vakantiedag"])
def test_free_day_substring(title):
    plan = plan_day(OFFICE_DAY, [ev(title, None, None, all_day=True, partstat=None, others=0)])
    assert plan.kind == "free"


def test_remainder_iso_from_non_meeting_localhost_event():
    plan = plan_day(OFFICE_DAY, [ev("Block / Localhost stuff fixen", "11:00", "12:00", others=0)])
    assert [(t.notes, t.hours) for t in plan.times] == [("ISO", 8.0)]


def test_filtering_remainder_note_is_iso():
    plan = plan_day(OFFICE_DAY, [
        ev("Block / Localhost stuff fixen", "11:00", "12:00", others=0),
        ev("Tentative", "14:00", "15:00", partstat="TENTATIVE"),
    ])
    assert plan.times[-1].notes == "ISO"


def test_free_day_keeps_title_for_report():
    plan = plan_day(OFFICE_DAY, [ev("Vakantie Italië", None, None, all_day=True, partstat=None, others=0)])
    assert plan.kind == "free" and plan.reason == "Vakantie Italië"


def test_own_organized_free_event_with_attendees_frees_day():
    plan = plan_day(OFFICE_DAY, [ev("Vrij", None, None, all_day=True, partstat="ACCEPTED", is_organizer=True)])
    assert plan.kind == "free"


def test_colleague_free_invite_does_not_free_day():
    plan = plan_day(OFFICE_DAY, [ev("Jan vrij", None, None, all_day=True, partstat="NEEDS-ACTION", others=1)])
    assert plan.kind == "office"


@pytest.mark.parametrize("title, kind", [
    ("Vrijdagmiddagborrel planning", "office"),
    ("Vrijwilligersdag", "office"),
    ("Ziek thuis", "free"),
    ("Vrije dag (verhuizing)", "free"),
])
def test_free_word_only_as_token(title, kind):
    plan = plan_day(OFFICE_DAY, [ev(title, None, None, all_day=True, partstat=None, others=0)])
    assert plan.kind == kind


def test_two_short_voortman_blocks_make_a_voortman_day():
    plan = plan_day(VOORTMAN_DAY, [
        ev("Thomas @ Voortman", "08:00", "11:30", VOORTMAN_DAY),
        ev("Thomas @ Voortman", "12:30", "16:00", VOORTMAN_DAY),
    ])
    assert plan.kind == "voortman"
    assert [(t.start, t.end, t.hours) for t in plan.times] == [
        (at(VOORTMAN_DAY, "08:00"), at(VOORTMAN_DAY, "11:30"), 3.5),
        (at(VOORTMAN_DAY, "12:30"), at(VOORTMAN_DAY, "16:00"), 3.5),
    ]
    assert all(t.project == cfg.VOORTMAN_PROJECT and t.notes == "Thomas @ Voortman" for t in plan.times)
    assert len(plan.trips) == 2


def test_two_four_hour_voortman_blocks_total_eight():
    plan = plan_day(VOORTMAN_DAY, [
        ev("Thomas @ Voortman", "08:00", "12:00", VOORTMAN_DAY),
        ev("Thomas @Voorrman", "13:00", "17:00", VOORTMAN_DAY),
    ])
    assert plan.kind == "voortman"
    assert len(plan.times) == 2 and sum(t.hours for t in plan.times) == 8.0
    assert len(plan.trips) == 2


def test_single_short_voortman_block_is_office_day():
    plan = plan_day(VOORTMAN_DAY, [ev("Thomas @ Voortman", "08:00", "11:30", VOORTMAN_DAY)])
    assert plan.kind == "office"


def test_vrimibo_counts_one_hour():
    plan = plan_day(OFFICE_DAY, [ev("VriMiBo", "16:00", "17:30")])
    first = plan.times[0]
    assert first.hours == 1.0
    assert (first.start, first.end) == (at(OFFICE_DAY, "16:00"), at(OFFICE_DAY, "17:00"))
    assert plan.times[-1].hours == 7.0


def test_vrimibo_matched_inside_longer_title():
    plan = plan_day(OFFICE_DAY, [ev("Vrijdag VRIMIBO borrel", "16:00", "18:00")])
    assert plan.times[0].hours == 1.0
    assert plan.times[0].end == at(OFFICE_DAY, "17:00")


def test_vrimibo_cap_applies_before_merge():
    plan = plan_day(OFFICE_DAY, [ev("VriMiBo", "16:00", "17:30"), ev("Retro", "17:10", "17:40")])
    assert [(t.hours, t.notes) for t in plan.times[:2]] == [(1.0, "VriMiBo"), (0.5, "Retro")]
    assert plan.times[-1].hours == 6.5
    plan = plan_day(OFFICE_DAY, [ev("VriMiBo", "16:00", "17:30"), ev("Retro", "16:30", "17:20")])
    assert plan.times[0].notes == "VriMiBo + Retro"
    assert plan.times[0].end == at(OFFICE_DAY, "17:20")


def test_vrimibo_shorter_than_one_hour_unchanged():
    plan = plan_day(OFFICE_DAY, [ev("VriMiBo", "16:00", "16:30")])
    assert plan.times[0].hours == 0.5


@pytest.mark.parametrize("end,hours,pause", [("17:00", 8.0, 1.0), ("16:00", 8.0, 0.0), ("13:00", 5.0, 0.0)])
def test_voortman_pause_from_nine_hours(end, hours, pause):
    plan = plan_day(VOORTMAN_DAY, [ev("Thomas @ Voortman", "08:00", end, VOORTMAN_DAY)])
    t = plan.times[0]
    assert (t.hours, t.pause) == (hours, pause)
    assert t.end == at(VOORTMAN_DAY, end)
