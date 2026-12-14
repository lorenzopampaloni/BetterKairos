from betterkairos.intervals import free_windows, to_minutes, to_hhmm

O, C = 480, 1200  # 08:00, 20:00


def test_parse_and_format():
    assert to_minutes("08:30:00") == 510 and to_minutes("08:30") == 510
    assert to_hhmm(510) == "08:30"


def test_no_bookings_is_free_all_day():
    assert free_windows([], O, C, 30) == [(480, 1200)]


def test_gaps_between_bookings():
    assert free_windows([(540, 660), (840, 960)], O, C, 30) == [(480, 540), (660, 840), (960, 1200)]


def test_overlapping_and_back_to_back_are_merged():
    assert free_windows([(540, 660), (600, 720), (720, 780)], O, C, 30) == [(480, 540), (780, 1200)]


def test_bookings_outside_hours_are_clipped():
    assert free_windows([(420, 510), (1140, 1260)], O, C, 30) == [(510, 1140)]


def test_short_gaps_are_dropped():
    assert free_windows([(480, 600), (620, 1200)], O, C, 30) == []


def test_unsorted_input():
    assert free_windows([(840, 960), (540, 660)], O, C, 30) == [(480, 540), (660, 840), (960, 1200)]
