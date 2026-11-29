# D-Day 달력 표시 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**목표:** 열린 D-Day를 달력 칸과 일정 목록 위에 보여 준다. 보여주기만 하고 DB에는 쓰지 않는다.

**구조:** 순수 계산(`src/dday_marks.py`)이 열린 D-Day를 날짜별 표식(`DDayMark`)으로 묶는다. 표시 위젯(`src/ui_dday_marks.py`)이 그 표식을 그린다. 대상은 칸의 알약·이름 칩·접힌 모서리와 목록 위 D-Day 줄이다. `MainCalendarWindow`는 월 데이터를 갱신할 때 표식을 칸과 목록에 넘긴다. D-Day가 바뀌는 모든 경로에서 `_refresh_dday_display()`를 부른다.

**기술:** Python 3.13, PySide6, qfluentwidgets, pytest-qt.

**설계:** [2026-11-29-dday-calendar-display-design.md](../specs/2026-11-29-dday-calendar-display-design.md). 시안: <https://claude.ai/artifact/JNhfiKFgLPd1iUynU5Weoc>의 '최종안' 페이지.

## 전체 제약

- `database` 쓰기 함수를 부르지 않는다. 읽기는 `db.get_open_dday_widgets()` 하나다. 스키마·설정 키·Export·salt는 그대로다.
- 색은 `ui_dday.dday_cover_color(저장색)`를 쓴다. 공휴일 테마 중이면 `self._holiday_theme.theme().cover`를 쓴다.
- 글꼴은 `ui_dday._dday_font(px, weight)`, 글자 크기는 정수 px다.
- 남은 날 표기는 위젯과 같다. 미래는 `D-N`, 당일은 `D-Day`, 지난 날은 `D+N`이다.
- 지난 D-Day는 `QGraphicsOpacityEffect` 불투명도 0.55로 흐리게 한다.
- 툴팁 문구는 정확히 `D-Day 위젯에서 고칠 수 있어요.`다.
- 모듈은 `src/`에 두고 `import dday_marks`처럼 가져온다(`src.` 접두 금지).
- `bare except`와 이유 없는 `except/pass`는 금지하고, 주석은 한국어로 쓴다.
- DB 읽기 실패(`sqlite3.Error`·`OSError`) 때는 D-Day 표시만 빼고 경고 로그를 남긴다. 일정 표시는 그대로 둔다.
- 커밋에는 이 작업 파일만 넣는다. 작업 트리에 있는 다른 미커밋 변경(`screen_text/` 등)은 건드리지 않는다.
- 시험은 `.\.venv\Scripts\python.exe -m pytest <파일> -q`로 돌린다. 묶음 끝에는 `tools/verify.py quick --tests …`를 돌린다.

## 확인할 위험

1. **D-Day 날짜가 잘못된 값**(빈 문자열, `"?"`, 없는 날짜): 표식을 만들지 않고 넘어간다. 예외가 나면 안 된다. → Task 1 `test_invalid_target_dates_are_skipped`
2. **보는 달 밖의 D-Day**: 그 달 칸에도 목록에도 나오지 않는다. → Task 1 `test_marks_limited_to_range`
3. **D-Day 조회 실패**: 달력과 일정은 그대로 그리고 D-Day만 빠진다. → Task 4 `test_dday_read_failure_keeps_schedules`
4. **중간 크기 칸에 일정이 많은 날**: D-Day 이름 칩이 한 자리를 차지해도 `+N 더`가 나오고 칸이 넘치지 않는다. → Task 2 `test_medium_crowded_day_still_shows_overflow`
5. **크게 모드(플로팅 창이 숨은 상태)에서 미니 카드로 편집·삭제**: 달력이 따라 바뀐다. → Task 4 `test_panel_edit_and_delete_refresh_calendar`

---

### Task 1: 표식 계산 (`dday_marks`)

**Files:**
- Create: `src/dday_marks.py`
- Test: `tests/test_dday_marks.py`
- 함께 커밋: `docs/superpowers/specs/2026-11-29-dday-calendar-display-design.md`, 이 계획 문서

**Interfaces:**
- Produces:
  - `dday_label(target: date, today: date) -> tuple[str, bool]`: `(표기, 지났는지)`
  - `@dataclass(frozen=True) class DDayMark`: `widget_id: int`, `name: str`, `target_date: str`, `label: str`, `past: bool`, `cover: str`
  - `marks_by_date(widgets: list[dict], first: str, last: str, today: date, cover_for: Callable[[str], str]) -> dict[str, list[DDayMark]]`
    - `widgets`는 `db.get_open_dday_widgets()`가 돌려주는 모양이다(`id`, `name`, `target_date`, `color`).
    - `first`~`last`(ISO 날짜, 양끝 포함) 안의 D-Day만 담는다. 날짜마다 `widget_id` 오름차순이다.
    - `cover`는 `cover_for(widget["color"])` 값이다.

- [ ] **Step 1: 실패하는 시험 쓰기** — `tests/test_dday_marks.py`(Qt 없이 돈다)

```python
from datetime import date
from dday_marks import DDayMark, dday_label, marks_by_date

TODAY = date(2026, 11, 29)

def test_dday_label_future_today_past():
    assert dday_label(date(2026, 12, 10), TODAY) == ("D-11", False)
    assert dday_label(TODAY, TODAY) == ("D-Day", False)
    assert dday_label(date(2026, 11, 26), TODAY) == ("D+3", True)

def _w(i, name, day, color="#C4D5FF"):
    return {"id": i, "name": name, "target_date": day, "color": color}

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
    marks = marks_by_date([_w(1, "가", ""), _w(2, "나", "?"), _w(3, "다", "2026-02-30")],
                          "2026-01-01", "2026-12-31", TODAY, lambda c: c)
    assert marks == {}

def test_cover_for_receives_stored_color():
    seen = []
    marks_by_date([_w(1, "가", "2026-12-05", "#D0FFF1")], "2026-12-01", "2026-12-31",
                  TODAY, lambda c: seen.append(c) or "#2E8F6E")
    assert seen == ["#D0FFF1"]
```

- [ ] **Step 2: 실패 확인** — `.\.venv\Scripts\python.exe -m pytest tests/test_dday_marks.py -q` → `ModuleNotFoundError: dday_marks`

- [ ] **Step 3: `src/dday_marks.py` 구현.** Qt를 import하지 않는다. 날짜 파싱은 `date.fromisoformat`이고, `ValueError`·`TypeError`가 나면 그 D-Day를 건너뛴다(이유 주석 필수).

- [ ] **Step 4: 통과 확인** — 같은 명령 → 5 passed

- [ ] **Step 5: 커밋**

```powershell
git add src/dday_marks.py tests/test_dday_marks.py docs/superpowers/specs/2026-11-29-dday-calendar-display-design.md docs/superpowers/plans/2026-11-29-dday-calendar-display.md
git commit -m "feat: D-Day 달력 표식 계산(dday_marks)과 설계·계획 문서"
```

---

### Task 2: 달력 칸 표시 (알약·이름 칩·접힌 모서리)

**Files:**
- Create: `src/ui_dday_marks.py`
- Modify: `src/ui_main.py` `CalendarDayButton`(약 610~930줄)
- Test: `tests/test_ui_calendar_dday.py`

**Interfaces:**
- Consumes: `DDayMark`(Task 1)
- Produces (`src/ui_dday_marks.py`):
  - `class DDayPill(QLabel)`: `__init__(parent)`, `set_mark(mark: DDayMark, scale: str)`. `scale`은 `"large"` 또는 `"medium"`이다.
  - `class DDayNameChip(QLabel)`: `__init__(parent)`, `set_text_mark(text: str, mark: DDayMark | None, height: int, font_px: int, border_px: int)`. `mark`가 `None`이면 흐린 넘침 칩이다.
  - `class DDayCorner(QWidget)`: `__init__(parent)`, `set_color(cover: str | None)`. `None`이면 숨는다.
  - `dday_ink(cover: str) -> str` = `QColor(cover).darker(130).name()`
- Produces (`CalendarDayButton`):
  - `set_ddays(marks: list[DDayMark]) -> None`
  - 속성 `dday_pill`, `dday_corner`, `dday_chips() -> list[QLabel]`(보이는 이름 칩)

정한 값(설계 그대로):

| 크기 | 알약 높이/글자/좌우 여백 | 이름 칩 높이/글자/테두리 |
|---|---|---|
| large | 18 / 12px / 7 | 22 / 13px / 2px |
| medium | 15 / 10px / 5 | 16 / 10px / 1px |

- 알약: 커버색 바탕, 흰 글자 굵기 ExtraBold, 모서리는 높이의 절반이다. 위치는 `day_label` 오른쪽 6px, 세로 가운데다.
  - `resizeEvent`·`_set_mode`에서 자리를 잡는다. 레이아웃 밖 자식이고 `WA_TransparentForMouseEvents`다.
- 이름 칩: 흰 바탕, 커버색 테두리, `dday_ink(cover)` 글자 굵기 DemiBold, 모서리 4px, 말줄임.
  - 칩 묶음(`_dday_box`, VBox, 간격 = `chip_spacing`, 아래 여백 = `chip_spacing`)은 `layout.indexOf(self._chips_container)` 앞에 넣는다.
  - 그래서 막대 오버레이(`ui_calendar_spans`가 `chips_container` 기준)와 `set_events`의 `fit`이 자동으로 맞춰진다.
- 같은 날 표식이 2개 이하이면 이름 칩을 모두 둔다. 3개 이상이면 첫 이름 칩과 흐린 칩 `+{n-1} D-Day`를 둔다. 알약은 첫 표식 값이다.
- 기본 크기(`compact`): 알약과 칩은 숨기고 `DDayCorner`만 보인다.
  - 크기 14×14, 첫 표식 색의 직각삼각형이다. 왼쪽 위 꼭짓점은 반지름 6px로 둥글게 하고, 칸 모서리에 맞춘다.
  - 위치는 `(2, 2)`(구분선을 켰을 때) 또는 `(0, 0)`이다. 오른쪽 위 공휴일 점과 겹치지 않는다.
- `mark.past`이면 알약·칩·모서리에 `QGraphicsOpacityEffect(0.55)`를 준다.

- [ ] **Step 1: 실패하는 시험 쓰기** — `tests/test_ui_calendar_dday.py`

  `tests/test_ui_calendar_cells.py`의 `quiet_desktop`·`_window` 패턴을 쓴다. 창을 만들기 전에 `db.create_dday_widget(name, iso, x=100, y=100, color="#C4D5FF")`로 D-Day를 만든다. 날짜는 `date.today() + timedelta(days=11)` 등 오늘 기준이고, 같은 달이 되도록 정한다(달 끝이면 `win._current_month`를 그 달로 옮기고 `_refresh_calendar()`).

  - `test_large_cell_shows_pill_and_name_chip_above_schedules`
    - `cell.dday_pill.isVisible()`, `text() == "D-11"`, `height() == 18`
    - `pill.x() >= cell.day_label.geometry().right() + 6`
    - `cell.dday_chips()[0].text()`가 이름
    - 칩의 아래 끝(창 좌표) ≤ `chips_container`의 위 끝(창 좌표)
  - `test_medium_sizes`: 알약 높이 15, 칩 높이 16
  - `test_compact_shows_corner_only`
    - `cell.dday_corner.isVisible()`, `geometry().topLeft() == QPoint(0, 0)`
    - 알약은 숨음, `dday_chips() == []`
  - `test_past_dday_is_dimmed`: 3일 전 D-Day의 알약 `text() == "D+3"`, `graphicsEffect().opacity() == pytest.approx(0.55)`
  - `test_three_ddays_same_day_collapse`: 같은 날 3개 → 칩 텍스트 `[이름1, "+2 D-Day"]`
  - `test_medium_crowded_day_still_shows_overflow`: D-Day 1개와 일정 6개 → 칩 컨테이너 안에 `"+"`로 시작하는 넘침 칩이 있고, 마지막 칩 아래 끝 ≤ 칸 높이
  - `test_cell_without_dday_has_nothing`: 다른 칸은 알약·모서리 숨음, 칩 없음

- [ ] **Step 2: 실패 확인** — `.\.venv\Scripts\python.exe -m pytest tests/test_ui_calendar_dday.py -q` → `AttributeError: 'CalendarDayButton' object has no attribute 'dday_pill'`

- [ ] **Step 3: `src/ui_dday_marks.py`의 세 위젯과 `dday_ink` 구현**

- [ ] **Step 4: `CalendarDayButton`에 `set_ddays`·`dday_pill`·`dday_corner`·`dday_chips` 추가.**
  - `_set_mode`에서 크기에 맞게 보이고 숨긴다.
  - 임시로 `MainCalendarWindow._refresh_month_data()` 끝에 칸별 `set_ddays`를 붙여 시험을 통과시킨다. 조회는 `db.get_open_dday_widgets()`, 계산은 `marks_by_date`, 색은 `dday_cover_color`다. 정식 연결은 Task 4에서 다듬는다.
  - `set_ddays`는 칸마다 `set_events`보다 **먼저** 부른다.

- [ ] **Step 5: 통과 확인** — 같은 명령 → 7 passed. 이어서 `tests/test_ui_calendar_cells.py`도 통과하는지 확인한다.

- [ ] **Step 6: 커밋** — `git add src/ui_dday_marks.py src/ui_main.py tests/test_ui_calendar_dday.py` → `feat: 달력 칸에 D-Day 알약·이름 칩·접힌 모서리 표시`

---

### Task 3: 일정 목록 위 D-Day 줄

**Files:**
- Modify: `src/ui_dday_marks.py`, `src/ui_main.py`(일정 패널 구성 약 2557~2578줄, `_load_schedules` 약 2774줄)
- Test: `tests/test_ui_dday_rows.py`

**Interfaces:**
- Consumes: `DDayMark`, `DDayPill`(Task 1·2)
- Produces:
  - `class DDayRowsBox(QWidget)`: `set_marks(marks: list[DDayMark]) -> None`, `rows() -> list[QWidget]`. 표식이 없으면 스스로 숨는다.
  - `MainCalendarWindow._dday_rows_box`, `MainCalendarWindow._refresh_dday_rows() -> None`

정한 모양:
- 줄은 흰 바탕, 커버색 2px 테두리, 모서리 8px다.
- 왼쪽 이름은 14px DemiBold `dday_ink`, 오른쪽 알약은 13px ExtraBold, 높이 20, 좌우 여백 9다.
- 줄 사이는 4px, 마지막 줄 아래에 1px `#E8EBF0` 구분선을 둔다.
- 각 줄의 `toolTip()`은 `D-Day 위젯에서 고칠 수 있어요.`다.
- 상자는 `panel_layout`에서 `schedule_list` 바로 앞에 넣는다. `schedule_list`의 항목이 아니다.
- `_refresh_dday_rows()`는 `_load_schedules()` 마지막(성공·실패 모두)에서 부른다. 고른 날 하루만 `marks_by_date(…, sel, sel, …)`로 계산한다.

- [ ] **Step 1: 실패하는 시험 쓰기** — `tests/test_ui_dday_rows.py`
  - `test_selected_dday_date_shows_row_outside_list`
    - D-Day와 일정 2개가 있는 날을 `win._on_date_selected(iso)`로 고른다.
    - `win._dday_rows_box.isVisible()`, 줄 1개, 줄 안 라벨 텍스트에 이름과 `D-11`
    - `win.schedule_list.count() == 2`, `win.count_label.text() == "총 2개"`
  - `test_row_tooltip`: `rows()[0].toolTip() == "D-Day 위젯에서 고칠 수 있어요."`
  - `test_row_double_click_does_nothing`: `qtbot.mouseDClick(row, Qt.LeftButton)` 뒤 `win._editing_item is None`, 그리고 `db.get_open_dday_widgets()`가 그대로다.
  - `test_date_without_dday_hides_box`: 다른 날을 고르면 `isHidden()`
  - `test_rows_box_sits_above_list`: 상자의 아래 끝(창 좌표) ≤ `schedule_list`의 위 끝, 세 크기 모두(parametrize `compact`·`medium`·`large`)

- [ ] **Step 2: 실패 확인** — `.\.venv\Scripts\python.exe -m pytest tests/test_ui_dday_rows.py -q` → `AttributeError: … '_dday_rows_box'`

- [ ] **Step 3: `DDayRowsBox` 구현과 패널 배치·`_refresh_dday_rows` 연결**

- [ ] **Step 4: 통과 확인** — 같은 명령 → 통과. 이어서 `tests/test_ui_right_column.py`와 `tests/test_ui.py`도 통과하는지 확인한다(패널 배치 회귀).

- [ ] **Step 5: 커밋** — `feat: 일정 목록 위에 D-Day 줄(보기 전용)`

---

### Task 4: 갱신 경로 연결

**Files:**
- Modify: `src/ui_dday.py`(`DDayWidgetWindow`), `src/ui_main.py`
- Test: `tests/test_ui_dday_refresh.py`

**Interfaces:**
- Consumes: Task 2·3의 `set_ddays`, `_refresh_dday_rows`
- Produces:
  - `DDayWidgetWindow.widget_changed = Signal(int)`: 아래 두 곳에서 DB 저장 **뒤**에 보낸다.
    - `mouseDoubleClickEvent` 편집 수락
    - `_apply_color(save=True)`
  - `MainCalendarWindow._dday_marks_for_range(first: str, last: str) -> dict[str, list[DDayMark]]`
    - Task 2의 임시 조회를 이 함수로 옮긴다. 조회 실패면 `{}`와 `_logger.warning`이다.
  - `MainCalendarWindow._refresh_dday_display() -> None` = `_refresh_month_data()` + `_refresh_dday_rows()`

연결할 곳(`_refresh_dday_display()` 호출):
- `_on_new_dday_widget`: 만든 뒤
- 새 창을 만드는 두 곳(`_on_new_dday_widget`, `_load_open_dday_widgets`): `win.widget_changed.connect(lambda _id: self._refresh_dday_display())`
- `_on_dday_widget_closed`: pop 뒤. 플로팅 삭제와 미니 카드 삭제가 둘 다 이 경로를 지난다.
- `_on_panel_dday_edit`: DB 갱신 뒤
- `_on_import_complete`: `_load_open_dday_widgets()` 뒤
- 공휴일 테마·자정·크기 전환은 이미 `_refresh_calendar()`를 거친다. `_refresh_calendar` → `_refresh_month_data`, `_on_date_selected` → `_load_schedules`이므로 추가 연결은 없다. 시험으로만 확인한다.

- [ ] **Step 1: 실패하는 시험 쓰기** — `tests/test_ui_dday_refresh.py`
  - `test_create_shows_mark`: `monkeypatch.setattr("ui_dday.DDayCreateDialog", Fake)`로 바꾼다. `Fake.exec()`는 `True`, `get_result()`는 `("시험", iso)`다. `win._on_new_dday_widget()` 뒤 그 칸 알약이 보인다.
  - `test_floating_rename_and_color_refresh`: `compact`에서 플로팅 창을 꺼낸다.
    - `Fake` 대화상자(Accepted, `("새 이름", iso2)`)로 `win_dd.mouseDoubleClickEvent(왼쪽 버튼 이벤트)`를 부른다. 옛 칸 모서리는 숨고, 새 칸 모서리가 보인다.
    - `_apply_color("#B25C8B", save=True)` 뒤 새 칸 `dday_corner`의 색이 `#B25C8B`다.
  - `test_panel_edit_and_delete_refresh_calendar`: `large`에서 `Fake` 대화상자로 `win._on_panel_dday_edit(id)`를 부르면 칩 이름이 바뀐다. 이어 `db.delete_dday_widget(id)`와 `win._on_dday_widget_closed(id)` 뒤에는 칸 알약이 숨는다.
  - `test_holiday_theme_cover_used`: `monkeypatch.setattr(win._holiday_theme, "theme", lambda: SimpleNamespace(cover="#9B2D30"))` 뒤 `_refresh_dday_display()`를 부르면 알약 스타일에 `#9B2D30`이 있다.
  - `test_dday_read_failure_keeps_schedules`: `db.get_open_dday_widgets`가 `sqlite3.OperationalError`를 내게 바꾼다. `_refresh_dday_display()`는 예외가 없고, 일정 칩은 그대로이며, 알약은 숨는다.
  - `test_no_database_writes`: `db.update_dday_widget`·`db.add_schedule`·`db.save_setting`을 호출하면 실패하는 가짜로 바꾼다. `_refresh_calendar()`와 `_on_date_selected()`가 통과한다.

- [ ] **Step 2: 실패 확인** — `.\.venv\Scripts\python.exe -m pytest tests/test_ui_dday_refresh.py -q` → 생성·편집 뒤 표식이 그대로인 실패

- [ ] **Step 3: 시그널·`_dday_marks_for_range`·`_refresh_dday_display`와 호출 지점 구현**

- [ ] **Step 4: 통과 확인** — 같은 명령, 그리고 `tests/test_ui_dday_panel.py tests/test_ui_dday_shadow.py tests/test_ui_holiday_theme_widgets.py` 통과

- [ ] **Step 5: 커밋** — `feat: D-Day 만들기·편집·색·삭제·가져오기 때 달력 표시 갱신`

---

### Task 5: 문서와 묶음 검사

**Files:**
- Modify: `docs/UI_PATTERNS.md`(`## D-Day Widgets` 절), `docs/agent-guides/UI.md`(D-Day 관련 줄)
- Create: `docs/work/2026-11-29-dday-calendar-display.md`(작업 기록 양식 `docs/templates/WORK_NOTE.md`)

- [ ] **Step 1: 문서에 계약 추가.** `UI_PATTERNS.md` D-Day 절에 한 항목을 추가한다.
  - **달력 표시(표시 전용)**: 출처 `get_open_dday_widgets`, DB 쓰기 없음
  - 크기별 모양(알약·이름 칩·접힌 모서리), 목록 위 줄(목록 항목 아님, 개수·검색 제외), 툴팁 문구
  - 갱신 경로와 테마 색
  - `UI.md`에는 위 절로 가는 한 줄만 둔다.
- [ ] **Step 2: 묶음 검사** — `.\.venv\Scripts\python.exe tools/verify.py quick --tests tests/test_dday_marks.py tests/test_ui_calendar_dday.py tests/test_ui_dday_rows.py tests/test_ui_dday_refresh.py tests/test_ui_calendar_cells.py tests/test_ui_dday_panel.py tests/test_ui_right_column.py tests/test_ui_holiday_theme_calendar.py tests/test_ui_holiday_theme_widgets.py tests/test_packaging.py`
  - 통과 기준: 종료 코드 0과 `output/harness/<run-id>/summary.md`의 통과 표시
  - 실행 ID를 작업 기록에 적는다.
- [ ] **Step 3: 작업 기록 작성.** 목표·완료 조건·실행 ID를 적는다. 수동 미확인(실제 앱 세 크기 화면, Win+D·DPI)은 따로 구분한다.
- [ ] **Step 4: 커밋** — `docs: D-Day 달력 표시 계약과 작업 기록`
