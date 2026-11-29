"""D-Day 달력 표식 계산(표시 전용): 남은 날 표기와 날짜별 묶음."""
from datetime import date

from dday_marks import DDayMark, dday_label, marks_by_date

TODAY = date(2026, 11, 29)


def _w(widget_id, name, day, color="#C4D5FF"):
    return {"id": widget_id, "name": name, "target_date": day, "color": color}


def test_dday_label_future_today_past():
    assert dday_label(date(2026, 12, 10), TODAY) == ("D-11", False)
    assert dday_label(TODAY, TODAY) == ("D-Day", False)
    assert dday_label(date(2026, 11, 26), TODAY) == ("D+3", True)


def test_marks_grouped_by_date_in_id_order():
    marks = marks_by_date([_w(3, "나", "2026-12-10"), _w(1, "가", "2026-12-10")],
                          "2026-12-01", "2026-12-31", TODAY, lambda c: "#46679C")
    assert [m.widget_id for m in marks["2026-12-10"]] == [1, 3]
    assert marks["2026-12-10"][0] == DDayMark(1, "가", "2026-12-10", "D-11", False, "#46679C")


def test_marks_limited_to_range():
    marks = marks_by_date([_w(1, "가", "2026-11-30"), _w(2, "나", "2027-01-01")],
                          "2026-12-01", "2026-12-31", TODAY, lambda c: c)
    assert marks == {}


def test_invalid_target_dates_are_skipped():
    marks = marks_by_date([_w(1, "가", ""), _w(2, "나", "?"), _w(3, "다", "2026-02-30"),
                           _w(4, "라", None)],
                          "2026-01-01", "2026-12-31", TODAY, lambda c: c)
    assert marks == {}


def test_cover_for_receives_stored_color():
    seen = []

    def cover_for(stored):
        seen.append(stored)
        return "#2E8F6E"

    marks = marks_by_date([_w(1, "가", "2026-12-05", "#D0FFF1")], "2026-12-01", "2026-12-31",
                          TODAY, cover_for)
    assert seen == ["#D0FFF1"]
    assert marks["2026-12-05"][0].cover == "#2E8F6E"
