# 정부대전 달리기 점프(잔상) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 달리는 중 ↗ 점프는 가로 속도 1.2배로 더 멀리 날고, 떠 있는 동안 대표색 잔상 셋이 몸 뒤를 따른다.

**Architecture:** `Fighter`가 '달리기 점프' 표시와 지난 위치 목록(`trail`)을 갖는다. `hud.run_jump_ghosts`가 그릴 잔상(움직임 끄기면 없음)을 정하고, 앱 `render`(도트·키운 화면 두 경로)와 체험판(`glue` → `template.html`)이 같은 판단을 쓴다. 기술표 '기본 조작'에 한 줄 더한다.

**Tech Stack:** Python 3.13, PySide6(QImage/QPainter), pytest, 체험판 Pyodide + canvas JS.

**Spec:** `docs/superpowers/specs/2026-11-28-ministry-fighter-run-jump-design.md`

## Global Constraints

- 거리 1.2배: 공중 가로 속도 `jump_speed * 6 // 5`(24→28, 26→31). 높이·`air_ticks`·`prejump`·착지 틱은 그대로.
- 달리기 점프는 `run` 상태에서 방향 9일 때만. 달리다 8·7, 서서 9는 지금과 한 도트도 다르지 않다.
- 잔상: 3·6·9틱 전 위치, 앞(3틱)일수록 진하게, 캐릭터 `accent` 단색 실루엣, 몸 밑에. 움직임 끄기면 없다.
- 새 그림·새 저장 키·CPU 판단 규칙 변경·승률 손질 없음. 일정 DB·기후노트 쪽 파일은 건드리지 않는다.
- 검증은 '가볍게': 과제마다 바꾼 파일 시험, 끝에 `quick --tests` 한 번, full은 하지 않는다(main 합치기 때).

## Review Focus

1. 공중에서 맞거나 잡혀 `air`를 벗어나면 잔상이 그 틱에 사라진다 → Task 1 `test_run_jump_trail_clears_when_hit_in_the_air`.
2. 점프 준비 4틱 안에 특수기로 바뀐 뒤 다음 보통 점프가 1.2배로 새지 않는다 → Task 1 `test_run_jump_flag_does_not_leak_into_the_next_jump`.
3. 초필살기 멈춤(화면 멈춘 틱)에는 trail이 늘지 않아 잔상이 몸에 겹쳐 붙지 않는다 → Task 1 `test_frozen_ticks_do_not_grow_the_trail`.
4. 물 무대에서 잔상이 수면 아래로 그려지지 않는다(빛 테두리와 같은 자름) → Task 2 `test_run_jump_ghost_is_clipped_at_the_water_line`.
5. 바뀐 조작키·좁은 기술표 칸에서 다섯 줄이 겹치지 않는다 → Task 3 `test_basics_five_lines_do_not_overlap`.

---

### Task 1: Fighter 달리기 점프와 지난 위치

**Files:**
- Modify: `ministry_fighter/fighter.py` (`__init__` 66~68줄 부근, `step` 98~109, `_in_neutral` 140~143, `_in_prejump` 176~184)
- Test: `tests/test_ministry_fighter_fighter.py`

**Interfaces:**
- Produces: `RUN_JUMP_NUM, RUN_JUMP_DEN = 6, 5`, `TRAIL_KEEP = 10`; `Fighter.run_jumping() -> bool`(`state == "air"`이고 이번 점프가 달리기 점프); `Fighter.trail: list[tuple[int, int, str, int, int]]` = `(x, y, anim, anim_frame, facing)`, 가장 새것이 끝, 최대 `TRAIL_KEEP`개, `run_jumping()`이 거짓인 틱에는 빈 목록.

- [ ] **Step 1: 시험 고치기·더하기**

```python
def test_up_forward_out_of_a_run_is_a_longer_run_jump(me):        # 옛 test_up_forward_out_of_a_run_is_a_forward_jump
    double_tap(me, 6)
    before = me.x
    run(me, hold(9), 5)
    assert me.run_jumping()
    run(me, hold(5), 37)
    assert me.x == before + 38 * (24 * 6 // 5)                      # 28씩
    assert (me.state, me.run_jumping(), me.trail) == ("land", False, [])

def test_up_or_up_back_out_of_a_run_stays_a_plain_jump(me, climate):
    double_tap(me, 6); before = me.x
    run(me, hold(8), 5); run(me, hold(5), 37)
    assert me.x == before and not me.run_jumping()
    back = Fighter(climate, START, 1); double_tap(back, 6); before = back.x
    run(back, hold(7), 5); run(back, hold(5), 37)
    assert back.x == before - 38 * 24

def test_run_jump_trail_keeps_the_last_ten_positions(me):
    double_tap(me, 6); run(me, hold(9), 5)
    assert len(me.trail) == 1 and me.trail[-1][:2] == (me.x, me.y)
    run(me, hold(5), 15)
    assert len(me.trail) == fighter_module.TRAIL_KEEP and me.trail[-1][:2] == (me.x, me.y)

def test_run_jump_trail_clears_when_hit_in_the_air(me, climate):
    # 공중의 me를 맞혀(기존 test_launcher_floats_a_jumping_body… 의 때리는 방법을 따름) state가 air가 아니게 된 틱
    ...
    assert me.state != "air" and not me.run_jumping() and me.trail == []

def test_run_jump_flag_does_not_leak_into_the_next_jump(me):
    double_tap(me, 6)
    run(me, hold(9))                          # 점프 준비
    motion(me, 2, 3, 6, button="main_light")  # 준비 중 특수기(기후부 ↓↘→)
    run(me, hold(5), 80)                      # 끝까지
    before = me.x
    run(me, hold(9), 5); run(me, hold(5), 37)
    assert me.x == before + 38 * 24

def test_frozen_ticks_do_not_grow_the_trail(me):
    double_tap(me, 6); run(me, hold(9), 8)
    kept = list(me.trail)
    for _ in range(5):
        me.remember(hold(5))
    assert me.trail == kept
```

`test_forward_jump_travels_and_keeps_direction_in_the_air`(서서 9 → `38 * 24`)는 그대로 둔다. 맞히는 시험의 '...'는 같은 파일의 공중 맞기 시험이 쓰는 방법(상대 Fighter와 match 또는 `take_hit` 류)을 그대로 쓴다.

- [ ] **Step 2: 실패 확인** — `.\.venv\Scripts\python.exe -m pytest tests/test_ministry_fighter_fighter.py -k "run_jump or out_of_a_run or frozen_ticks" -q` → 새 시험 FAIL(`run_jumping` 없음).

- [ ] **Step 3: 구현**
  - `_in_neutral`의 점프 갈래에서 `self._run_jump = self.state == "run" and direction == 9`(이 줄에 닿을 때 `state`는 아직 직전 상태다).
  - `_in_prejump`에서 특수기로 바뀌면 `_run_jump = False`, 뜰 때 속도 `jump_speed * RUN_JUMP_NUM // RUN_JUMP_DEN`(달리기 점프일 때만).
  - `run_jumping()` = `self.state == "air" and self._run_jump`.
  - `step` 끝(`_slide()` 뒤): `run_jumping()`이면 `(x, y, anim, anim_frame, facing)`를 붙이고 `TRAIL_KEEP`개로 자름, 아니면 `trail.clear()`. `remember`는 손대지 않는다.

- [ ] **Step 4: 통과 확인** — 같은 명령 PASS, 그리고 `tests/test_ministry_fighter_fighter.py` 전체 PASS.

- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 달리다 ↗는 1.2배 멀리 나는 달리기 점프(지난 위치 기록)`

### Task 2: 잔상 판단과 앱 그리기

**Files:**
- Modify: `ministry_fighter/hud.py`(`counter_glow` 옆), `ministry_fighter/render.py`(`_fighter`·`_fighter_scaled` 833~864, `silhouette` 217 옆)
- Test: `tests/test_ministry_fighter_hud.py`, `tests/test_ministry_fighter_render.py`

**Interfaces:**
- Consumes: Task 1 `Fighter.trail`, `Fighter.run_jumping()`.
- Produces: `hud.GHOST_AGES = (9, 6, 3)`, `hud.GHOST_ALPHA = (48, 88, 128)`(0~255, 같은 순서 = 그리는 순서, 옅은 것부터); `hud.Ghost(NamedTuple)`: `x, y, anim, frame, facing, alpha`; `hud.run_jump_ghosts(fighter, motion: bool = True) -> tuple[Ghost, ...]` — `motion` 거짓이거나 달리기 점프가 아니면 `()`, trail에 그 나이의 칸이 없으면 그 잔상만 뺀다(`trail[-1 - age]`).

- [ ] **Step 1: 시험**

```python
# test_ministry_fighter_hud.py
def test_run_jump_ghosts_follow_ages_and_vanish_without_motion(climate):
    f = <달리다 ↗ 후 15틱 공중인 Fighter>
    ghosts = hud.run_jump_ghosts(f)
    assert [g.alpha for g in ghosts] == list(hud.GHOST_ALPHA)
    assert [(g.x, g.y) for g in ghosts] == [f.trail[-1 - a][:2] for a in hud.GHOST_AGES]
    assert hud.run_jump_ghosts(f, motion=False) == ()

def test_early_run_jump_shows_only_the_ghosts_it_has(climate):
    f = <달리다 ↗ 후 공중 5틱>          # trail 5칸 → 3틱 전 하나만
    assert [g.alpha for g in hud.run_jump_ghosts(f)] == [hud.GHOST_ALPHA[-1]]

# test_ministry_fighter_render.py
def test_run_jump_paints_accent_ghosts_behind_the_body(...):
    # 같은 match를 motion=True/False로 paint → True 그림에서 몸 뒤쪽(진행 반대쪽) 화소 중 accent 색조가 있고 False에는 없다.
    # paint와 paint_scaled 둘 다.

def test_run_jump_ghost_is_clipped_at_the_water_line(...):
    # 물 무대(wade 있는 arena)에서 낮게 뜬 달리기 점프: 수면 줄 아래 행에 잔상 색이 없다.
```

- [ ] **Step 2: 실패 확인** — `pytest tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_render.py -k ghost -q` FAIL.

- [ ] **Step 3: 구현**
  - `hud.run_jump_ghosts` 위 계약대로.
  - `render`: `_paint_ghosts(painter, fighter, camera, unit, fine, wade, motion)`를 `_fighter`·`_fighter_scaled`의 빛 테두리 앞(맨 밑)에서 부른다. 잔상마다 그 칸의 장(도트는 `atlas.frame`, 키운 화면은 `fine.frame`/`upscale`, 자리 계산은 본체와 같은 식)을 `silhouette(frame, fighter.shown.accent)`로 칠해 `setOpacity(alpha / 255)`로 그린다. 물 무대는 `_paint_glow`와 같은 수면 위 자름.
  - 실루엣은 `(frame.cacheKey(), color)` 열쇠의 작은 캐시(최대 32개, 넘치면 비움)로 틱마다 새로 만들지 않는다.

- [ ] **Step 4: 통과 확인** — 같은 명령 PASS, 두 파일 전체 PASS.

- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 달리기 점프 대표색 잔상 셋(움직임 끄기면 없음)`

### Task 3: 기술표 한 줄과 계약

**Files:**
- Modify: `ministry_fighter/labels.py:66`, `ministry_fighter/screens.py`(66~68 `_ARROWS`, 636~662 `_movelist_basics`), `docs/MINISTRY_FIGHTER.md`('화면에서 지키는 것' 절)
- Test: `tests/test_ministry_fighter_movelist.py`(또는 기본 조작을 보는 기존 시험 파일)

**Interfaces:**
- Produces: `labels.BASIC_RUN_JUMP = "달리기 점프"`, `screens._ARROWS["ur"]` = `dr`의 행 순서를 뒤집은 그림.

- [ ] **Step 1: 시험**

```python
def test_basics_show_the_run_jump_line():
    # 기본 조작 그림의 글자에 labels.BASIC_RUN_JUMP가 있고, 그 줄 키가 r, r, ur 세 개
def test_basics_five_lines_do_not_overlap():
    # 다섯 줄(막기·달리기·달리기 점프·빠지기·잡기)의 키 상자 y가 서로 10 이상 떨어지고, 마지막 줄 아래 끝 < 97(강화판 줄),
    # 이름 글자 폭 < 132 - DETAIL_X, 조작키를 바꾼 game(잡기 키 'Space')에서도 같다
```

- [ ] **Step 2: 실패 확인** — `pytest tests/test_ministry_fighter_movelist.py -k basics -q` FAIL.

- [ ] **Step 3: 구현** — 줄 순서 막기·달리기·달리기 점프(`("r", "r", "ur")`)·빠지기·잡기, 줄 간격 12 → 10(47·57·67·77·87). 계약 문서에 "달리다 ↗는 달리기 점프: 가로 1.2배, 대표색 잔상 셋(3·6·9틱 전), 움직임 끄기면 잔상만 없음" 한 줄.

- [ ] **Step 4: 통과 확인** — 같은 명령 PASS, 파일 전체 PASS.

- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 기술표 기본 조작에 달리기 점프 줄`

### Task 4: 체험판(저장소 밖)

**Files:**
- Modify: `output/design/ministry-fighter-20261113/web/glue.py`(186줄 fighters 사전), `template.html`(`drawFightersBig` 455~)

**Interfaces:**
- Consumes: Task 2 `hud.run_jump_ghosts`.
- Produces: 사전 항목 `"accent": f.shown.accent`, `"ghosts": [{"x","y","anim","frame","facing","alpha"}]`(`run_jump_ghosts(f, True)`).

- [ ] **Step 1: 구현** — `drawFightersBig`의 장 고르기(새 그림·도트, 뒤집기, 기준점)를 함수로 빼 본체와 잔상이 같이 쓰고, 잔상은 몸보다 먼저 임시 캔버스에 그린 뒤 `source-atop`으로 accent를 칠해 `globalAlpha = alpha/255`로 놓는다. 물 무대는 `drawGlow`와 같은 수면 위 자름.
- [ ] **Step 2: 확인** — `rebuild_local.sh`로 로컬 묶음 → 미리보기에서 `local.html` 시작, 연습 모드에서 달리기 점프 때 잔상 보임·콘솔 오류 0. 게시하지 않는다(사용자 "올려줘" 때만).

### Task 5: 시험 영상과 마무리

- [ ] **Step 1: 영상** — `tools/dev_ministry_fighter_reel.py`(또는 같은 방식의 scratchpad 스크립트)로 기후부·외교부 달리기 점프 두 번·보통 점프 한 번을 나란히 담은 짧은 mp4를 `output/design/ministry-fighter-run-jump-20261128/`에 만들어 SendUserFile로 보낸다. 잔상 진하기는 사용자 의견으로 `GHOST_ALPHA`만 고친다.
- [ ] **Step 2: 검증** — `.\.venv\Scripts\python.exe tools/verify.py quick --tests tests/test_ministry_fighter_fighter.py tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_movelist.py tests/test_ministry_fighter_cpu.py tests/test_ministry_fighter_tournament.py` → 실행 ID와 `output/harness/<run-id>/summary.md`의 통과 수. CPU·대회 시험(보스 하한 23 등)이 바뀌면 숫자를 고치지 말고 사용자에게 알린다.
- [ ] **Step 3: 최종 검토** — 새 문맥 opus 검토자 하나(브랜치 `b087747..HEAD`), 중요는 고치고 다시 관련 시험.
- [ ] **Step 4: 기록** — `docs/work/2026-11-13-ministry-fighter.md`에 '2026-11-28 달리기 점프' 절(설계·실행 ID·검토·영상), 커밋.
