# 정부대전 근무시간 잠금 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 평일 09~18시(점심 12~13시 제외)에는 기후노트 안의 정부대전을 열 수 없게 하고, 하던 게임은 5분 전에 알린 뒤 정각에 저장하고 닫는다.

**Architecture:** 시각 판단은 Qt 없는 `ministry_fighter/playtime.py` 한 곳에서 한다. 본체 주머니는 공용 선택 항목 `MiniAppSpec.closed_notice`로 회색 아이콘과 안내를 보인다. 게임 창은 등록부가 넘긴 `work_hours`로 스스로 닫힌다. 개발 도구와 직접 만든 창(시험)은 `work_hours`가 없어서 막히지 않는다.

**Tech Stack:** Python 3.13, PySide6, pytest-qt

**Spec:** `docs/superpowers/specs/2026-11-20-ministry-fighter-work-hours-design.md`

## Global Constraints

- 구간(시작 포함, 끝 제외): 일하는 날 `[09:00,12:00)`·`[13:00,18:00)`만 닫힘. 쉬는 날은 토·일과 `holidays.is_holiday("YYYY-MM-DD")`가 참인 날.
- 알림은 닫힘 5분 전(`WARN_BEFORE = timedelta(minutes=5)`)이다. 닫힘 시각이 되면 기존 숨김 경로(`hide()` → `hideEvent` → `cancel_work`)로 닫는다.
- DB·salt·설정 키·게임 저장 형식은 바꾸지 않는다. `ui_main`에 게임 전용 분기를 넣지 않는다.
- 빌드(일반·release)는 하지 않는다(사용자 2026-11-20). 검증은 바꾼 파일의 시험과 묶음 끝 `quick --tests`.
- 실행: 작업 폴더에서 `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`.

## Review Focus

- **지금이 근무시간이다**: 시험은 실제 시계로 돌면 안 된다. 실제 등록부로 게임을 여는 시험(`test_ministry_fighter_app.py`)은 `playtime.now`를 쉬는 날로 고정한다(과제 4).
- **11:59에 연 주머니를 12:00에 누른다**: 누를 때 다시 판단해 원래 아이콘으로 열린다(과제 2 시험).
- **점심에 열어 둔 게임을 12:58에 숨겼다가 13:05에 타일을 누른다**: 본체가 막고 창이 다시 보이지 않는다(과제 2 본체 시험).
- **12:57에 처음 연다**: 열자마자 알림이 뜨고, 닫힘까지 타이머가 30초보다 짧게 잡힌다(과제 3 시험).
- **자료 밖 연도(2051년) 평일**: 공휴일을 계산하지 않고 일하는 날로 본다(과제 1 표 시험).

---

### Task 1: 시각 판단 `playtime`

**Files:**
- Create: `ministry_fighter/playtime.py`
- Modify: `ministry_fighter/labels.py`(근무시간 글 넷)
- Test: `tests/test_ministry_fighter_playtime.py`

**Interfaces:**
- Produces:
  - `PlayStatus(now: datetime, open: bool, closes_at: datetime | None, opens_at: datetime | None)`. frozen dataclass이고, 속성 `warning_due: bool`을 둔다(열림이고 `closes_at - now <= WARN_BEFORE`일 때 참).
  - `status(now: datetime, is_holiday: Callable[[str], bool]) -> PlayStatus`. `closes_at`과 `opens_at`은 같은 날 안의 다음 경계뿐이다(일하는 날 09시 전 → 09:00, 점심 → 13:00, 그 밖 None. 닫힘이면 12:00 또는 18:00).
  - `notice(state: PlayStatus) -> str | None`. 닫혀 있으면 `labels.WORK_CLOSED + "\n" + labels.WORK_OPENS.format(time="12:00")` 꼴의 글을 돌려준다.
  - `now() -> datetime`: `datetime.now()`. 시험이 바꿔 끼운다.
  - labels 글
    - `WORK_CLOSED = "근무시간에는 열리지 않습니다"`
    - `WORK_OPENS = "오늘 {time}부터 할 수 있습니다"`
    - `WORK_WARNING = "{time}부터 근무시간입니다 · 그때 저장하고 닫습니다"`
    - `WORK_STATUS = "{time}에 닫힘(근무시간)"`

- [ ] 표 시험을 쓴다. 2026-11-20은 금요일, 11-21은 토요일이다. 평일 공휴일은 가짜 `is_holiday`로 준다. 2051-01-02(월)는 진짜 `holidays.is_holiday`로 본다. 각 시각의 (open, closes_at, opens_at)은 다음과 같다.
  - 08:59:59 → (참, 09:00, None)
  - 09:00 → (거짓, None, 12:00)
  - 11:59:59 → (거짓, None, 12:00)
  - 12:00 → (참, 13:00, None)
  - 12:55 → `warning_due` 참
  - 12:54:59 → `warning_due` 거짓
  - 12:59:59 → (참, 13:00, None)
  - 13:00 → (거짓, None, 18:00)
  - 17:59:59 → (거짓, None, 18:00)
  - 18:00 → (참, None, None)
  - 토요일 10:00 → (참, None, None)
  - 평일 공휴일 10:00 → (참, None, None)
  - 2051 평일 10:00 → (거짓, …)
  - `notice`: 10:00 → `"근무시간에는 열리지 않습니다\n오늘 12:00부터 할 수 있습니다"`, 14:00 → 둘째 줄이 `18:00`, 열림 → None
- [ ] 실패를 확인한다. 그다음 구현하고 통과를 확인한다.
- [ ] 커밋한다.

### Task 2: 공용 연결 — 주머니 회색 아이콘·안내, 본체 막기

**Files:**
- Modify: `src/ui_mini_apps.py`(`MiniAppSpec`, `MiniAppsPocket`)
- Modify: `src/ui_main.py`(`_open_optional_mini_app`)
- Test: `tests/test_optional_mini_apps.py`

**Interfaces:**
- Produces:
  - `MiniAppSpec.closed_notice: Callable[[], str | None] | None = None`
  - `grayscale_icon(path: Path) -> QIcon`. 256px로 그린 뒤 `Format_Grayscale8`로 바꾸고, `CompositionMode_DestinationIn`으로 원래 알파를 씌운다.
  - 주머니 속성
    - `closed_notice_label: QLabel`(objectName `miniAppsClosedNotice`, 카드의 자식)
    - `CLOSED_NOTICE_MS = 3000`
  - 근무시간 타일
    - 접근 이름은 `f"{spec.accessible_name} (근무시간)"`이다.
    - 툴팁은 안내 글을 한 줄로 이은 것이다.

- [ ] `FAKE_CLOSED` 시험을 쓴다. `closed_notice`가 바꿀 수 있는 목록 값을 돌려주게 한다.
  - 닫힘
    - 타일 아이콘 가운데 화소는 r==g==b다.
    - 접근 이름 끝이 `(근무시간)`이다.
    - 누르면 창이 생기지 않고, 주머니가 열려 있고, 안내가 보이며 글이 같다.
    - 3초 타이머가 돌고 있다.
  - 같은 주머니에서 값을 None으로 바꾸고 누르면 창이 열린다.
  - 닫힘 동안 `_open_optional_mini_app("fake_closed")`를 불러도 `_optional_windows`가 비어 있다.
  - 점심에 열어 둔 창을 숨긴 뒤 닫힘이 되어 다시 불러도 창이 보이지 않는다.
- [ ] 실패를 확인한다. 그다음 구현한다.
  - 말풍선은 타일 아래에 둔다. 카드 안에 들어가지 않으면 타일 위에 둔다.
  - 주머니가 숨을 때 타이머를 멈춘다.
- [ ] 통과를 확인하고, 기존 `test_optional_mini_apps`·`test_ui_mini_apps`·`test_ui_mini_app_spacing`·`test_mini_app_icons`가 그대로 통과하는지 본다.
- [ ] 커밋한다.

### Task 3: 게임 창 — 5분 전 알림, 정각 닫기

**Files:**
- Modify: `ministry_fighter/window.py`
- Test: `tests/test_ministry_fighter_window.py`

**Interfaces:**
- Consumes: Task 1의 `PlayStatus`, `labels.WORK_WARNING`, `labels.WORK_STATUS`
- Produces
  - `MinistryFighterWindow(..., work_hours: Callable[[], PlayStatus] | None = None)`
  - `WORK_POLL_MS = 30_000`, `BANNER_MS = 5000`
  - `work_banner: QLabel`(objectName `ministryFighterWorkBanner`, `view`의 자식)
  - `_work_timer`(singleShot QTimer)
  - `_check_work_hours() -> None`

- [ ] 시험을 쓴다. 가짜 시계는 `PlayStatus` 목록에서 꺼낸다.
  - `work_hours`가 없으면 `_work_timer`가 서 있다.
  - 12:50 열림 → 알림이 보이지 않고, 타이머는 300초 안이다(알림 시각까지).
  - 12:57 → 알림 글이 `"13:00부터 근무시간입니다 · 그때 저장하고 닫습니다"`이고 보인다. 상태줄은 `"13:00에 닫힘(근무시간)"`이다. 같은 시각에 다시 확인해도 알림이 다시 켜지지 않는다(5초 뒤 숨은 채로 있다).
  - 13:00 닫힘 → 대전 중이었으면 창이 숨고, 멈춤 화면이며 저장 파일이 생긴다.
  - 닫힘 시각에 보이면 바로 숨는다.
  - 숨을 때 `_work_timer`가 멈춘다.
- [ ] 실패를 확인한다. 그다음 구현한다.
  - `showEvent`와 타이머에서 `_check_work_hours`를 부른다.
  - 다음 간격은 `min(WORK_POLL_MS, 다음 일(알림·닫힘)까지 남은 밀리초)`이고, 최소 250이다.
  - `shutdown`·`discard`·`hideEvent`에서 멈춘다.
  - 상태줄 우선순위는 저장 실패 > 근무시간 > 입력 표시다.
- [ ] 통과를 확인한다.
- [ ] 커밋한다.

### Task 4: 등록과 문서

**Files:**
- Modify: `ministry_fighter/app.py`
  - `play_status() -> PlayStatus`: `playtime.status(playtime.now(), holidays.is_holiday)`
  - `closed_notice() -> str | None`
  - `_create_window`가 `work_hours=play_status`를 넘긴다.
  - `APP`에 `closed_notice`를 넣는다.
- Modify: `tests/test_ministry_fighter_app.py`
  - 자동 고정: `playtime.now`를 2026-11-21(토) 10:00으로 둔다.
  - 새 시험: 2026-11-20 10:00에는 실제 등록부의 타일이 회색이고, 누르면 게임 창이 생기지 않는다.
  - 새 시험: 12:30에 연 창의 `_work_timer`가 돈다.
- Modify: 문서
  - `docs/MINISTRY_FIGHTER.md`: 붙는 방식에 선택 항목 넷째, 수명 표에 근무시간 줄
  - `docs/agent-guides/MINI_APPS.md`: 주머니 줄
  - 작업 기록 `docs/work/2026-11-13-ministry-fighter.md`: 새 절

- [ ] 시험을 쓴다. 실패를 확인한다. 그다음 구현하고 통과를 확인한다.
- [ ] 문서를 고친다.
- [ ] `quick --tests`를 돌린다. 대상은 바꾼 시험 파일과 `test_screen_text_ui.py`·`test_ui_document_converter.py`·`test_ui_mini_apps.py`·`test_ui_mini_app_spacing.py`·`test_mini_app_icons.py`이고, 실행 ID를 기록한다.
- [ ] 커밋한다.
- [ ] 브랜치 전체를 최종 검토하고, 고친 뒤 기록한다.
