# 정부대전 콤보·공중 콤보 첫 묶음(규칙 + 기후부·국방부) 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 기본기 사슬, 올려치기(→↘→ + 강), 뜬 상대 받아치기, 콤보 수·피해 보정, `N HIT` 표시를 넣고 기후부·국방부 두 명으로 해 볼 수 있게 한다.

**Architecture:**
- 규칙은 Qt 없는 세 모듈에 나눠 넣는다. `inputs`가 새 커맨드를 읽고, `fighter`가 사슬과 뜬 상태를 맡고, `match`가 콤보 수·피해 보정·받아치기 받을지를 맡는다.
- 올려치기는 캐릭터 자료의 새 커맨드(`launch`, 강 판만)와 새 동작(`launch`)이다. 지금의 "커맨드 기술 고르기·닿은 기본기에서 잇기"를 그대로 탄다.
- 표시는 `hud`가 글 목록으로 내고 앱·체험판이 같은 목록을 칠한다.
- 숫자는 실제 규칙을 돌리는 계산 도구로 잡고, 잡힌 보기 콤보를 입력 대본 시험으로 고정한다.

**Tech Stack:** Python 3.13, pytest, PySide6(이번 묶음에서 고치지 않음), Pyodide 체험판(다시 묶기만)

**Spec:** `docs/superpowers/specs/2026-11-20-ministry-fighter-combo-design.md` (아래 "설계 N절"은 이 문서)

**둘째 묶음으로 미룬 것**(이 계획에 없음): 나머지 18명의 `launch` 자료, `launch` 필수 승격, 기술표 올려치기 줄(설계 6.2절), 게임 설계 4절·16절 정리.

## Global Constraints

- 작업 폴더는 `D:\04_Project\GC\MyDesktopCalendar\.claude\worktrees\ministry-fighter`(브랜치 `ministry-fighter`). 이 폴더에는 `.venv`가 없다. Python은 `D:/04_Project/GC/MyDesktopCalendar/.venv/Scripts/python.exe`를 쓴다. `cd`로 다른 폴더에 들어가지 않는다.
- 시험 한 파일: `D:/04_Project/GC/MyDesktopCalendar/.venv/Scripts/python.exe -m pytest tests/<파일> -q`. 아래 단계의 `pytest ...`는 모두 이 Python으로 돈다.
- `ministry_fighter/`의 `inputs`·`content`·`fighter`·`match`·`hud`·`labels`·`cpu`는 Qt를 import하지 않는다. `random`·시계를 쓰지 않는다. 같은 입력이면 같은 결과다.
- 기존 동작의 틱·피해·경직·범위는 바꾸지 않는다. 바꾸는 자료는 기후부·국방부의 새 `launch` 동작·커맨드·이름뿐이다.
- `cpu.py`의 판단은 바꾸지 않는다. 넣는 것은 "올려치기를 고를 목록에서 빼기"와 상태 목록 한 줄뿐이다.
- 저장(`savefile.py`), 소리(`sfx.py`·`sound.py`), 일정 DB·설정 키, `build.spec`은 건드리지 않는다. 새 효과음·새 그림 파일이 없다.
- 화면 글은 `labels.py`에 둔다. 주석·문서·커밋 메시지는 한국어다. 이유 없는 `except`/`pass` 금지.
- 설계 4절의 숫자는 시작값이다. Task 8에서 바꾼 값은 설계 4절에 고쳐 적는다.
- 검증은 정부대전 가벼운 검증 방침이다: 과제마다 바꾼 파일의 시험, 묶음 끝에 `tools/verify.py quick --tests ...` 한 번(Task 9). 승률 시험은 켜지 않는다.
- 피해 보정·사슬 때문에 기존 시험의 고정값(피해·틱)이 달라지면 값을 고치고 이유를 작업 기록에 적는다. 시험을 지우거나 건너뛰게 하지 않는다.
- 커밋은 과제마다 한다. push와 main 합치기는 하지 않는다(사용자가 말할 때만).

## Review Focus

1. **앞으로 걷다가 넣은 ↓↘→, 레버를 →에서 ↓로 돌려 넣은 ↓↘→**가 올려치기로 바뀌지 않고 전과 같은 기술이 나간다. → Task 2 `test_walking_quarter_circle_is_still_qcf`, `test_lever_swing_through_down_is_not_launch`
2. **뜬 채 판이 끝남**(KO, 시간 끝, 3대3의 다음 사람 등장 전): 멈추지 않고 떨어져 끝난 자세가 된다. → Task 5 `test_ko_while_launched_falls_then_sits`, `test_time_runs_out_while_launched`
3. **벽 구석의 받아치기**: 뜬 상대가 벽에 붙어 있어도 정해진 틱 안에 땅에 닿고, 닿은 뒤 두 몸이 한 번에 튕기지 않는다. → Task 5 `test_juggle_at_the_wall_ends_and_bodies_settle`
4. **둘이 같은 틱에 올려치기를 맞음**: 둘 다 뜨고, 둘 다 눕고, 콤보 수가 서로 1이다. → Task 5 `test_both_launched_on_the_same_tick`
5. **여러 번 치는 기술·여러 번 맞는 탄을 뜬 상대에게**: 모든 타격이 맞고 받아치기는 한 번으로 센다. → Task 4 `test_multi_hit_move_holds_then_pops_once`, Task 8 `test_defense_super_lands_every_hit_on_a_launched_rival`

---

### Task 1: 자료 — 띄우는 타격, 장 고르기, 올려치기 커맨드

**Files:**
- Modify: `ministry_fighter/content.py`
- Modify: `ministry_fighter/data/2026/characters/climate.json`, `ministry_fighter/data/2026/characters/defense.json`
- Test: `tests/test_ministry_fighter_content.py`

**Interfaces:**
- Produces:
  - `content.LAUNCH = "launch"` — 동작 이름이자 커맨드 이름.
  - `Hit.launch: int = 0` — 맞으면 띄우는 올라가는 속도(1/16 도트/틱). 자료 키 `"launch"`.
  - `Move.frames: tuple | None = None` — 그림의 몇 번째 장을 차례로 쓸지. 자료 키 `"frames"`. `Move.frame_at(tick)`은 `frames`가 있으면 `frames[장 차례]`를 돌려준다.
  - `Character.commands["launch"] == {"heavy": "launch"}`, `Character.command_names["launch"] == "올려치기"`(두 명만).

- [ ] **Step 1: 실패하는 시험을 쓴다**(`tests/test_ministry_fighter_content.py` 끝. 나쁜 자료는 기존 `copy`·`_edit`·`_problems` 도우미로 본다)

```python
def test_climate_and_defense_have_the_launcher(edition):
    for who in ("climate", "defense"):
        character = edition.characters[who]
        move = character.moves[content.LAUNCH]
        assert character.commands[content.LAUNCH] == {"heavy": content.LAUNCH}
        assert character.command_names[content.LAUNCH] == "올려치기"
        assert move.total == 30 and move.cancel == 0 and move.invulnerable is None
        assert [hit.launch for hit in move.hits] == [53]
        assert move.hits[0].active[0] == 8 and move.hits[0].guard == "any" and not move.hits[0].knockdown
        assert move.hits[0].blockstun == 10


def test_other_fighters_have_no_launcher_yet(edition):
    assert content.LAUNCH not in edition.characters["finance"].commands


def test_frames_pick_cells_of_the_animation(edition):
    move = edition.characters["climate"].moves[content.LAUNCH]
    assert move.frames is not None and len(move.frames) == len(move.ticks)
    assert move.frame_at(0) == move.frames[0] and move.frame_at(move.total + 5) == move.frames[-1]


def test_frames_outside_the_animation_are_reported(copy):
    _edit(copy, "2026/characters/climate.json", lambda raw: raw["moves"]["launch"].update(frames=[0, 1, 2, 99, 2, 1]))
    assert "frames" in _problems(copy)


def test_launch_hit_belongs_to_the_launch_move_only(copy):
    _edit(copy, "2026/characters/climate.json",
          lambda raw: raw["moves"]["stand_main_light"]["hits"][0].update(launch=53))
    assert "launch" in _problems(copy)


def test_launch_command_has_only_the_heavy_version(copy):
    _edit(copy, "2026/characters/climate.json",
          lambda raw: raw["commands"]["launch"].update(light="launch"))
    assert "launch" in _problems(copy)


def test_launch_move_without_a_launching_hit_is_reported(copy):
    _edit(copy, "2026/characters/climate.json", lambda raw: raw["moves"]["launch"]["hits"][0].pop("launch"))
    assert "launch" in _problems(copy)
```

`_edit`의 경로 인자 모양은 파일 안 기존 호출을 따라 맞춘다.

- [ ] **Step 2: 돌려서 실패를 확인한다**

Run: `pytest tests/test_ministry_fighter_content.py -q`
Expected: 새 시험이 `AttributeError: module ... has no attribute 'LAUNCH'`로 실패

- [ ] **Step 3: `content.py`를 고친다**

- `LAUNCH = "launch"`.
- `Hit`에 `launch: int = 0`(맨 끝 항목), `_hit`이 `"launch"`를 0 이상 정수로 읽는다(`_amounts`에 이름 추가).
- `Move`에 `frames: tuple | None = None`(맨 끝 항목). `_move`가 읽고 검사한다: 목록, 길이 = `ticks` 길이, 값마다 0 이상이고 그 그림의 장 수 미만. `frames`가 있으면 "틱 수 = 그림 장 수" 검사 대신 이 검사를 한다. 문제 글에 `frames`가 들어간다.
- `_character`의 검사:
  - `launch` 타격 항목(0보다 큼)이 `LAUNCH`가 아닌 동작에 있으면 문제(`동작 <이름>: launch는 올려치기 동작에만 씁니다`).
  - `LAUNCH` 동작이 있으면 띄우는 타격이 하나 이상 있어야 하고 그 타격은 `knockdown`이 아니어야 한다.
  - 커맨드 수 규칙: `super` + 특수기 셋은 그대로, `LAUNCH` 커맨드는 있어도 없어도 된다(있으면 5개).
  - `LAUNCH` 커맨드는 정확히 `{"heavy": "launch"}`여야 하고 `names`에 이름이 있어야 한다. 약·강 판 필수 검사와 받아넘기기 짝 검사는 `LAUNCH`를 건너뛴다.
- 모듈 머리말의 자료 설명에 `launch`·`frames` 한 줄씩.

- [ ] **Step 4: 두 캐릭터 자료에 올려치기를 넣는다**

`climate.json` `moves`에(그림은 `special_rise` 7장 가운데 앞 4장을 쓰고 되돌아온다):

```json
"launch": {"anim": "special_rise", "frames": [0, 1, 2, 3, 2, 1], "ticks": [3, 3, 2, 6, 8, 8],
           "hits": [{"active": [8, 11], "box": [4, 8, 24, 40], "damage": 8, "guard": "any",
                     "blockstun": 10, "push": 4, "launch": 53}]}
```

`defense.json` `moves`에(`special_knee` 7장, 무릎이 짧아 조금 나가며 친다):

```json
"launch": {"anim": "special_knee", "frames": [0, 1, 2, 3, 2, 1], "ticks": [3, 3, 2, 6, 8, 8],
           "advance": [[1, 6, 24]],
           "hits": [{"active": [8, 11], "box": [2, 8, 18, 36], "damage": 8, "guard": "any",
                     "blockstun": 10, "push": 4, "launch": 53}]}
```

두 파일 모두 `commands`에 `"launch": {"heavy": "launch"}`, `names`에 `"launch": "올려치기"`.
범위·전진·장 번호는 시작값이다. Task 8에서 닿는지 재고, Task 9에서 그림을 본다.

- [ ] **Step 5: 통과를 확인한다**

Run: `pytest tests/test_ministry_fighter_content.py -q`
Expected: 모두 통과

- [ ] **Step 6: 커맨드 목록을 도는 다른 곳이 깨지지 않는지 본다**

Run: `pytest tests/test_ministry_fighter_movelist.py tests/test_ministry_fighter_labels.py tests/test_ministry_fighter_screens.py -q`
Expected: 통과(`movelist.MOTIONS`에 `launch`가 없어 기술표는 그대로다). `tests/test_ministry_fighter_cpu.py`는 `roles`가 약 판을 찾다 실패할 수 있다. Task 6에서 고친다(여기서는 돌리지 않는다).

- [ ] **Step 7: 커밋**

```bash
git add ministry_fighter/content.py ministry_fighter/data/2026/characters/climate.json ministry_fighter/data/2026/characters/defense.json tests/test_ministry_fighter_content.py
git commit -m "feat(ministry-fighter): 올려치기 자료(띄우는 타격·장 고르기·launch 커맨드, 기후부·국방부)"
```

---

### Task 2: 입력 — →↘→ 커맨드 읽기

**Files:**
- Modify: `ministry_fighter/inputs.py`
- Test: `tests/test_ministry_fighter_inputs.py`

**Interfaces:**
- Produces:
  - `inputs.LAUNCH_SPAN = 14` — ↘가 시작된 뒤 단추(또는 마지막 →)까지의 틱 한도.
  - `History.commands(button, *, reuse=False)`가 내는 차례: `super`, `charge_up`, `launch`, `qcf`, `qcb`.
  - `_forward_tap(directions: list, pressed_at: int) -> bool`(모듈 함수).

- [ ] **Step 1: 실패하는 시험을 쓴다**(파일의 `run((방향, 틱, 단추), ...)` 도우미 사용. 단추는 그 구간 첫 틱에 눌린다)

```python
H = "main_heavy"


def test_forward_downforward_forward_is_launch():
    assert run((6, 5), (3, 3), (6, 2, H)).commands(H) == ("launch",)


def test_launch_works_after_a_long_walk():
    assert run((6, 60), (3, 2), (6, 1, H)).commands(H) == ("launch",)


def test_plain_quarter_circle_is_still_qcf():
    assert run((2, 3), (3, 3), (6, 2, H)).commands(H) == ("qcf",)


def test_walking_quarter_circle_is_still_qcf():
    assert run((6, 10), (2, 3), (3, 3), (6, 2, H)).commands(H) == ("qcf",)
    assert run((6, 10), (5, 1), (2, 3), (6, 2, H)).commands(H) == ("qcf",)


def test_lever_swing_through_down_is_not_launch():
    assert "launch" not in run((6, 5), (3, 2), (2, 3), (3, 2), (6, 2, H)).commands(H)


def test_ending_on_the_diagonal_is_not_launch():
    assert run((6, 5), (3, 2, H)).commands(H) == ()


def test_neutral_inside_the_motion_breaks_it():
    assert "launch" not in run((6, 5), (5, 1), (3, 3), (6, 2, H)).commands(H)
    assert "launch" not in run((6, 5), (3, 3), (5, 1), (6, 2, H)).commands(H)


def test_from_a_crouch_launch_ranks_above_qcf():
    assert run((2, 5), (6, 2), (3, 2), (6, 2, H)).commands(H) == ("launch", "qcf")


def test_slow_diagonal_is_not_launch():
    assert "launch" not in run((6, 5), (3, inputs.LAUNCH_SPAN + 2), (6, 2, H)).commands(H)


def test_late_button_is_not_launch():
    assert "launch" not in run((6, 5), (3, 3), (6, 1), (5, inputs.BUTTON_GAP + 1), (5, 1, H)).commands(H)


def test_button_first_then_motion_is_read_again():
    history = run((6, 5), (3, 2, H), (6, 2))
    assert "launch" in history.commands(H, reuse=True)


def test_back_side_motion_is_not_launch():
    assert "launch" not in run((4, 5), (1, 3), (4, 2, H)).commands(H)
```

- [ ] **Step 2: 실패를 확인한다**

Run: `pytest tests/test_ministry_fighter_inputs.py -q`
Expected: 새 시험이 `()`·`("qcf",)`와 견주다 실패

- [ ] **Step 3: `_forward_tap`과 차례를 넣는다**

`_forward_tap(directions, pressed_at)`의 규칙(설계 4.2절 '엄격하게'):
- `pressed_at` 뒤까지 포함해 가장 최근의 앞쪽 방향(3·6)을 찾고, 거기서 거슬러 3·6만 이어진 구간을 잡는다.
- 구간이 `6이 1틱 이상 → 3이 1틱 이상 → 6이 1틱 이상` 꼴 그대로여야 한다(3 구간이 정확히 하나).
- `pressed_at - 구간 끝 <= BUTTON_GAP`(단추가 먼저면 음수라 통과).
- `max(pressed_at, 구간 끝) - 3 구간 첫 자리 <= LAUNCH_SPAN`.

`History.commands`에서 `charge_up` 다음, `qcf` 앞에 `"launch"`를 넣는다. 바로 기술(`shortcut`)은 지금처럼 맨 앞이다. 모듈 머리말에 "→↘→는 넉넉히 읽지 않는다(다른 커맨드와 겹치지 않게)" 한 줄.

- [ ] **Step 4: 통과를 확인한다**

Run: `pytest tests/test_ministry_fighter_inputs.py -q`
Expected: 모두 통과(기존 커맨드 시험 포함)

- [ ] **Step 5: 커밋**

```bash
git add ministry_fighter/inputs.py tests/test_ministry_fighter_inputs.py
git commit -m "feat(ministry-fighter): →↘→ 커맨드 읽기(엄격 판정, qcf 앞 급)"
```

---

### Task 3: 싸움꾼 — 올려치기 나가기와 기본기 사슬

**Files:**
- Modify: `ministry_fighter/fighter.py`
- Test: `tests/test_ministry_fighter_fighter.py`

**Interfaces:**
- Consumes: Task 1 `content.LAUNCH`, Task 2 `History.commands`의 `"launch"`.
- Produces:
  - `Fighter.serial: int` — 동작을 시작할 때마다(`_begin`·`begin_toss`) 1씩 는다. Task 5가 "어느 동작이 때렸나"의 표로 쓴다.
  - 사슬: 닿은 땅 약 기본기의 이어 넣기 창에서 다른 기본기로 넘어간다.

- [ ] **Step 1: 실패하는 시험을 쓴다**(파일의 `me`·`run`·`tap`·`hold`·`motion` 도우미 사용. `me.landed(0)`으로 닿은 것을 흉내 낸다)

```python
def _light_connected(me, button="main_light", direction=5):
    run(me, tap(direction, button))
    run(me, hold(direction), 4)
    me.landed(0)


def test_forward_downforward_forward_heavy_launches(me):
    motion(me, 6, 6, 3, 3, 6, button="main_heavy")
    assert me.move.name == "launch"


def test_launch_motion_with_a_light_button_is_a_normal(me):
    motion(me, 6, 6, 3, 3, 6, button="main_light")
    assert me.move.name == "stand_main_light"


def test_launch_beats_the_throw_at_close_range(me):
    motion(me, 6, 6, 3, 3, 6, button="main_heavy", throwable=True)
    assert me.move.name == "launch"


def test_connected_light_chains_into_a_heavy(me):
    _light_connected(me)
    run(me, tap(5, "main_heavy"))
    assert me.move.name == "stand_main_heavy" and me.move_tick == 0


def test_connected_light_chains_into_another_light_once(me):
    _light_connected(me)
    run(me, tap(5, "sub_light"))
    assert me.move.name == "stand_sub_light"
    run(me, hold(), 3)
    me.landed(0)
    run(me, tap(5, "main_light"))            # 이 사슬에서 이미 쓴 기본기
    assert me.move.name == "stand_sub_light"


def test_whiffed_light_does_not_chain(me):
    run(me, tap(5, "main_light"))
    run(me, hold(), 4)
    run(me, tap(5, "main_heavy"))
    assert me.move.name == "stand_main_light"


def test_heavy_does_not_chain_into_a_normal(me):
    run(me, tap(5, "main_heavy"))
    run(me, hold(), 9)
    me.landed(0)
    run(me, tap(5, "sub_heavy"))
    assert me.move.name == "stand_main_heavy"


def test_chain_reads_the_posture_from_the_direction(me):
    _light_connected(me)
    run(me, tap(2, "sub_heavy"))
    assert me.move.name == "crouch_sub_heavy"


def test_chain_never_throws(me):
    _light_connected(me)
    run(me, tap(6, "main_heavy"), throwable=True)
    assert me.move.name == "stand_main_heavy"


def test_connected_light_cancels_into_the_launcher(me):
    run(me, tap(6, "main_light"))
    run(me, hold(6), 3)
    me.landed(0)
    run(me, hold(3), 2)
    run(me, tap(6, "main_heavy"))
    assert me.move.name == "launch"


def test_chain_starts_over_from_neutral(me):
    _light_connected(me)
    run(me, tap(5, "main_heavy"))
    run(me, hold(), 60)
    _light_connected(me)
    run(me, tap(5, "main_heavy"))
    assert me.move.name == "stand_main_heavy"


def test_unusable_shortcut_press_does_not_leak_into_a_chain(me):
    _light_connected(me)
    pressed = frozenset({"main_heavy"})
    run(me, InputFrame(5, pressed, pressed, "super"))     # 휴대폰 [초필살], 기력이 없어 낼 수 없다
    assert me.move.name == "stand_main_light"


def test_serial_counts_every_started_move(me):
    before = me.serial
    run(me, tap(5, "main_light"))
    assert me.serial == before + 1
```

`motion` 도우미가 `throwable` 같은 `step` 선택 인자를 넘기는지 확인하고, 안 넘기면 시험 안에서 `run`으로 푼다.

- [ ] **Step 2: 실패를 확인한다**

Run: `pytest tests/test_ministry_fighter_fighter.py -q`
Expected: 사슬 시험과 `serial` 시험이 실패한다. 올려치기 세 시험은 Task 1·2만으로 이미 통과할 수 있다(통과하면 그대로 둔다. 회귀를 막는 시험이다)

- [ ] **Step 3: `fighter.py`를 고친다**

- `self.serial = 0`. `_begin`과 `begin_toss`에서 1씩 더한다.
- `self._chain: set[str]` — 이 사슬에서 쓴 기본기 이름. `_begin(name, button, *, chained: bool = False)`로 바꿔 `chained`가 거짓이면 비우고, 시작하는 동작이 기본기면 이름을 넣는다.
- `_in_attack`의 이어 넣기 창 안에서, 커맨드 기술을 찾지 못한 다음에 `_chain_next(frame)`를 부른다. 참이면 그 틱은 끝이다.
- `_chain_next(self, frame) -> bool`의 규칙(설계 4.1절):
  - 지금 동작이 땅 약 기본기일 때만(`stand_`·`crouch_`로 시작하고 `STRENGTH[self._button] == "light"`).
  - `_ORDER` 차례로 새로 누른 단추를 본다. 바로 기술 누름(`history.shortcut_press`)은 건너뛴다.
  - 나갈 동작 이름은 `crouch_<단추>`(방향 1·2·3) 또는 `stand_<단추>`. 잡기는 없다.
  - 그 이름이 `self._chain`에 있으면 건너뛴다.
  - 찾으면 `_begin(이름, 단추, chained=True)`.
- 올려치기는 따로 넣을 것이 없다(`_special_for`가 `commands["launch"]["heavy"]`를 찾는다). 약 단추는 `versions.get("light")`가 없어 다음 커맨드·기본기로 넘어간다.
- 모듈 머리말에 사슬 한 줄.

- [ ] **Step 4: 통과를 확인한다**

Run: `pytest tests/test_ministry_fighter_fighter.py -q`
Expected: 모두 통과. 기존 이어 넣기·강화판·다시 읽기 시험이 그대로 통과한다

- [ ] **Step 5: 커밋**

```bash
git add ministry_fighter/fighter.py tests/test_ministry_fighter_fighter.py
git commit -m "feat(ministry-fighter): 기본기 사슬(약 → 약·강)과 동작 번호"
```

---

### Task 4: 싸움꾼 — 뜬 상태와 받아치기

**Files:**
- Modify: `ministry_fighter/fighter.py`
- Test: `tests/test_ministry_fighter_fighter.py`

**Interfaces:**
- Consumes: Task 1 `Hit.launch`.
- Produces:
  - 상수 `LAUNCH_GRAVITY = 2`, `LAUNCH_DRIFT = 6`(1/16 도트/틱), `JUGGLE_POP = (45, 40, 35, 30, 25)`(올려치기 속도의 %), `JUGGLE_MAX = 5`.
  - 상태 `"launched"`: `LOCKED`에 넣는다(입력 없음). `UNTOUCHABLE`에는 넣지 않는다.
  - `Fighter.take_hit(hit, *, blocked: bool, toward: int, damage: int | None = None, source=None, final: bool = True) -> None` — `damage`는 보정된 피해(없으면 `hit.damage`), `source`는 때린 동작·탄의 표(견줄 수 있는 값), `final`은 그 동작·탄의 마지막 타격인가.
  - `Fighter.accepts(source) -> bool` — 이 표의 타격을 지금 맞을 수 있는가(뜬 상태에서 상한을 채웠으면 지금 맞고 있는 표만 참).
  - `Fighter.juggles: int` — 이번에 뜬 뒤 받아치기 수(동작 단위).

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
def _hit(climate, **changes):
    return replace(climate.moves["stand_main_light"].hits[0], **changes)


def _launch(me, climate, toward=1):
    me.take_hit(_hit(climate, launch=53), blocked=False, toward=toward)


def test_launching_hit_floats_the_body_and_keeps_it_hittable(me, climate):
    _launch(me, climate)
    assert me.state == "launched" and me.hurtbox() is not None and not me.grounded()
    heights = []
    for _ in range(80):
        run(me, tap(5, "main_heavy"))        # 입력은 먹지 않는다
        heights.append(me.y)
        if me.state == "down":
            break
    assert me.state == "down" and me.y == 0
    assert 40 * SUB <= max(heights) <= 48 * SUB and 50 <= len(heights) <= 58
    assert me.x > START                      # 맞은 반대쪽으로 조금 밀린다


def test_blocked_launcher_does_not_float(me, climate):
    me.take_hit(_hit(climate, launch=53), blocked=True, toward=1)
    assert me.state == "block_stand"


def test_launcher_floats_a_jumping_body_but_a_plain_hit_knocks_it_down(me, climate):
    run(me, hold(8), 12)
    assert me.state == "air"
    _launch(me, climate)
    assert me.state == "launched"
    other = Fighter(climate, START, 1)
    run(other, hold(8), 12)
    other.take_hit(_hit(climate), blocked=False, toward=1)
    assert other.state == "fall" and other.hurtbox() is None


def test_each_juggle_pops_lower(me, climate):
    _launch(me, climate)
    run(me, hold(), 30)
    pops = []
    for number in range(1, 5):
        me.take_hit(_hit(climate), blocked=False, toward=1, source=("move", number))
        pops.append(me._vy)
        assert me.state == "launched" and me.juggles == number
    assert pops == [53 * share // 100 for share in fighter_module.JUGGLE_POP[:4]]


def test_fifth_juggle_closes_the_combo(me, climate):
    _launch(me, climate)
    for number in range(1, 6):
        me.take_hit(_hit(climate), blocked=False, toward=1, source=("move", number))
    assert me.state == "fall" and me.hurtbox() is None


def test_multi_hit_move_holds_then_pops_once(me, climate):
    _launch(me, climate)
    run(me, hold(), 30)
    me.take_hit(_hit(climate), blocked=False, toward=1, source=("move", 1), final=False)
    assert me._vy == 0 and me.juggles == 1
    me.take_hit(_hit(climate), blocked=False, toward=1, source=("move", 1), final=True)
    assert me._vy == 53 * fighter_module.JUGGLE_POP[0] // 100 and me.juggles == 1


def test_full_juggle_only_accepts_the_move_already_hitting(me, climate):
    _launch(me, climate)
    for number in range(1, 5):
        me.take_hit(_hit(climate), blocked=False, toward=1, source=("move", number))
    me.take_hit(_hit(climate), blocked=False, toward=1, source=("move", 5), final=False)
    assert me.state == "launched"
    assert me.accepts(("move", 5)) and not me.accepts(("move", 6))


def test_knockdown_hit_finishes_the_juggle(me, climate):
    _launch(me, climate)
    me.take_hit(_hit(climate, knockdown=True), blocked=False, toward=1, source=("move", 1))
    assert me.state == "fall"


def test_second_launcher_is_just_a_juggle(me, climate):
    _launch(me, climate)
    run(me, hold(), 30)
    me.take_hit(_hit(climate, launch=53), blocked=False, toward=1, source=("move", 1))
    assert me._vy == 53 * fighter_module.JUGGLE_POP[0] // 100


def test_scaled_damage_is_what_the_body_loses(me, climate):
    me.take_hit(_hit(climate, damage=14), blocked=False, toward=1, damage=11)
    assert me.health == FULL - 11


def test_exhausted_while_launched_falls_then_sits(me, climate):
    _launch(me, climate)
    me.health = 0
    me.exhaust()
    run(me, hold(), 80)
    assert me.state == "exhausted" and me.y == 0


def test_launched_body_draws_the_fall_frames(me, climate):
    _launch(me, climate)
    assert (me.anim, me.anim_frame) == ("fall", 0)
    run(me, hold(), 40)                      # 내려오는 중
    assert (me.anim, me.anim_frame) == ("fall", 1)
```

- [ ] **Step 2: 실패를 확인한다**

Run: `pytest tests/test_ministry_fighter_fighter.py -q`
Expected: 새 시험이 `state == "launched"`에서 실패

- [ ] **Step 3: `fighter.py`를 고친다**

- 위 상수와 상태. 새 속성: `self._vy = 0`, `self._launch_speed = 0`, `self.juggles = 0`, `self._juggle_source = None`.
- `take_hit`:
  - 피해는 `hit.damage if damage is None else damage`.
  - 막았으면 지금 그대로다(막은 피해는 보정하지 않는다).
  - 뜬 상태에서 맞았을 때: `knockdown`이면 `_launch(toward)`(지금의 `fall`). 아니면 `source`가 지금 표와 다르면 `juggles += 1`하고 표를 바꾼다. `final`이면 `_vy = _launch_speed * JUGGLE_POP[juggles - 1] // 100`, 아니면 `_vy = 0`. `final`이고 `juggles >= JUGGLE_MAX`이면 `_launch(toward)`.
  - 뜬 상태가 아닐 때: `hit.launch > 0`이면 땅이든 공중이든 `"launched"`로 간다(`_vy = _launch_speed = hit.launch`, `juggles = 0`, 표 없음, 밀림 끔, 밀리는 쪽 기억). 그 밖은 지금 그대로(공중이거나 `knockdown`이면 `fall`).
  - `source`가 `None`인 타격(기존 시험·도구의 호출)은 타격마다 새 표로 본다.
- `accepts(source)`: 뜬 상태가 아니면 참. 뜬 상태면 `juggles < JUGGLE_MAX or source == self._juggle_source`.
- `_in_launched`: `y += _vy`, `_vy -= LAUNCH_GRAVITY`, `x += 밀리는 쪽 * LAUNCH_DRIFT`. `y <= 0`이면 `y = 0`이고 `"down"`(체력이 다했으면 `"exhausted"`)으로 간다. 지금 `_in_fall`의 끝과 같은 모양이다.
- `hurtbox`: 뜬 상태는 `hurt_air`. `grounded()`: 뜬 상태는 거짓. `exhaust()`: 뜬 상태는 `fall`·`held`처럼 그대로 두고 떨어진 뒤 주저앉게 한다. `_frame`: `("fall", 0 if self._vy > 0 else 1)`.
- 모듈 머리말의 상태 목록에 `launched`를 넣는다.

- [ ] **Step 4: 통과를 확인한다**

Run: `pytest tests/test_ministry_fighter_fighter.py -q`
Expected: 모두 통과

- [ ] **Step 5: 커밋**

```bash
git add ministry_fighter/fighter.py tests/test_ministry_fighter_fighter.py
git commit -m "feat(ministry-fighter): 뜬 상태와 받아치기(맞을수록 덜 뜸, 동작 단위 5번)"
```

---

### Task 5: 대전 — 콤보 수, 피해 보정, 뜬 상대 다루기

**Files:**
- Modify: `ministry_fighter/match.py`
- Test: `tests/test_ministry_fighter_match.py`

**Interfaces:**
- Consumes: Task 3 `Fighter.serial`, Task 4 `take_hit(..., damage, source, final)`·`accepts`·상태 `"launched"`.
- Produces:
  - `match.COMBO_SCALE = (100, 100, 85, 75, 65, 55)`, `match.COMBO_FLOOR = 50`.
  - `match.combo_damage(damage: int, nth: int) -> int` — 콤보의 `nth`번째(1부터) 타격의 피해. `max(1, damage * 비율 // 100)`.
  - `Match.combos: list[int]` — 공격자 자리(0·1)마다 지금 이어지는 콤보 수.
  - `Match.combo_marks: list[tuple | None]` — 공격자 자리마다 `(콤보 수, 마지막으로 맞힌 틱)`. Task 7이 그린다. 규칙에는 쓰지 않는다.
  - `Shot.serial: int` — 탄마다 다른 번호.

- [ ] **Step 1: 실패하는 시험을 쓴다**(파일의 `game`·`run`·`place`·`until`·`tap`·`hold` 도우미 사용)

```python
def test_combo_damage_table():
    assert [match_module.combo_damage(20, nth) for nth in range(1, 9)] == [20, 20, 17, 15, 13, 11, 10, 10]
    assert match_module.combo_damage(1, 7) == 1


def _launcher(game, side=0):
    """side 쪽이 →↘→ + 강을 넣는다(5틱)."""
    for frame in (hold(6), hold(6), hold(3), hold(3), tap(6, "main_heavy")):
        game.step(*((frame, NEUTRAL) if side == 0 else (NEUTRAL, frame)))


def test_chained_hits_count_as_one_combo(game):
    place(game, 20)
    left, right = game.fighters
    game.step(tap(5, "main_light"), NEUTRAL)
    until(game, lambda: right.state == "hit_high")
    until(game, lambda: left.move is not None and left.move.name == "stand_main_heavy", left=tap(5, "main_heavy"))
    until(game, lambda: game.combos[0] == 2)
    assert game.combo_marks[0][0] == 2
    assert right.health == FULL - 4 - 14          # 둘째까지는 100%


def test_combo_ends_when_the_rival_can_move_again(game):
    place(game, 20)
    game.step(tap(5, "main_light"), NEUTRAL)
    until(game, lambda: game.combos[0] == 1)
    until(game, lambda: game.fighters[1].actionable())
    run(game, 1)
    assert game.combos[0] == 0
    game.step(tap(5, "main_light"), NEUTRAL)
    until(game, lambda: game.combos[0] == 1)       # 다시 1부터


def test_blocked_hit_breaks_the_count(game):
    place(game, 20)
    game.step(tap(5, "main_light"), hold(4))
    run(game, 12, right=hold(4))
    assert game.combos[0] == 0 and game.combo_marks[0] is None


def test_launcher_then_juggle_counts_and_scales(game):
    place(game, 18)
    left, right = game.fighters
    _launcher(game)
    until(game, lambda: right.state == "launched")
    assert game.combos[0] == 1
    until(game, lambda: left.actionable() and right.y < 12 * SUB and right._vy < 0)
    game.step(tap(5, "main_light"), NEUTRAL)
    until(game, lambda: game.combos[0] == 2)
    assert right.state == "launched" and right.juggles == 1
    assert right.health == FULL - 8 - 4


def test_launched_body_is_not_solid_and_cannot_be_thrown(game):
    place(game, 18)
    left, right = game.fighters
    _launcher(game)
    until(game, lambda: right.state == "launched" and right.y > 30 * SUB)
    run(game, 12, left=hold(6))
    assert not game._throwable(left, right)
    assert abs(right.x - left.x) < (left.stats.width + right.stats.width) * SUB // 2    # 밑으로 들어갔다


def test_ko_while_launched_falls_then_sits(game):
    place(game, 18)
    left, right = game.fighters
    right.health = 5
    _launcher(game)
    until(game, lambda: game.phase == "over")
    assert game.result == "left" and game.reason == "ko"
    until(game, lambda: right.state == "exhausted", limit=200)
    assert right.y == 0


def test_time_runs_out_while_launched(climate):
    game = Match(climate, climate, intro=False, round_ticks=40)
    place(game, 18)
    _launcher(game)
    until(game, lambda: game.phase == "over", limit=200)
    until(game, lambda: game.fighters[1].y == 0 and game.fighters[1].state != "launched", limit=200)


def test_juggle_at_the_wall_ends_and_bodies_settle(game):
    left, right = game.fighters
    wall = (STAGE_W - match_module.WALL) * SUB
    left.x, right.x = wall - 18 * SUB, wall
    _launcher(game)
    until(game, lambda: right.state == "launched")
    jumps = []
    for _ in range(400):
        before = (left.x, right.x)
        game.step(tap(5, "sub_light") if game.tick % 2 else NEUTRAL, NEUTRAL)
        jumps.append(max(abs(left.x - before[0]), abs(right.x - before[1])))
        if right.state == "getup":
            break
    assert right.state == "getup"                      # 무한이 아니다
    assert max(jumps[-30:]) <= 8 * SUB                 # 땅에 닿은 뒤 한 번에 튕기지 않는다


def test_both_launched_on_the_same_tick(game):
    place(game, 18)
    for frame in (hold(6), hold(6), hold(3), hold(3), tap(6, "main_heavy")):
        game.step(frame, frame)
    until(game, lambda: all(fighter.state == "launched" for fighter in game.fighters))
    assert game.combos == [1, 1]
    until(game, lambda: all(fighter.state == "down" for fighter in game.fighters), limit=200)


def test_shot_juggles_once_per_shot(game):
    place(game, 18)
    left, right = game.fighters
    _launcher(game)
    until(game, lambda: right.state == "launched")
    until(game, lambda: left.actionable())
    qcf(game, "main_light")
    until(game, lambda: right.juggles == 1 or right.state == "down")
    assert right.juggles == 1


def test_combo_mirrors_when_sides_swap(climate):
    def play(side):
        game = Match(climate, climate, intro=False)
        place(game, 18)
        _launcher(game, side)
        until(game, lambda: game.fighters[1 - side].state == "launched")
        until(game, lambda: game.fighters[side].actionable() and game.fighters[1 - side].y < 12 * SUB)
        game.step(*((tap(5, "main_light"), NEUTRAL) if side == 0 else (NEUTRAL, tap(5, "main_light"))))
        run(game, 120)
        return game.fighters[1 - side].health, game.combo_marks[side]
    assert play(0)[0] == play(1)[0]
    assert play(0)[1][0] == play(1)[1][0]


def test_throw_and_counter_start_a_combo_at_one(game):
    place(game, 12)
    game.step(tap(6, "main_heavy"), NEUTRAL)
    until(game, lambda: game.fighters[1].state == "held")
    assert game.combos[0] == 1
```

거리(`place`의 18·20)와 기다리는 조건은 올려치기·약 기본기가 닿게 잡은 어림이다. 구현하며 닿지 않으면 거리만 고친다(숫자가 뜻하는 규칙은 그대로 둔다). 탄 시험은 탄이 뜬 몸 높이를 지나가지 못하면 `until` 조건을 "탄이 맞았거나 땅에 누웠다"로 두고 맞은 경우에만 수를 본다.

- [ ] **Step 2: 실패를 확인한다**

Run: `pytest tests/test_ministry_fighter_match.py -q`
Expected: 새 시험이 `combo_damage`·`combos` 없음으로 실패

- [ ] **Step 3: `match.py`를 고친다**

- `COMBO_SCALE`·`COMBO_FLOOR`·`combo_damage`.
- `Match.__init__`: `self.combos = [0, 0]`, `self.combo_marks = [None, None]`, `self._shot_serial = 0`. `Shot`에 `serial: int = 0`. 탄을 만들 때 번호를 매긴다.
- 콤보가 이어지는 상태 `_COMBO_STATES = ("hit_high", "hit_low", "launched", "held")`. `_fight`에서 두 사람이 한 틱 움직인 뒤, 판정 전에: 맞는 쪽 상태가 이 목록에 없으면 그 공격자의 `combos`를 0으로 한다(설계 4.5절 "직전 타격 뒤로 한 번도 움직일 수 없었으면"). 화면이 멈춘 틱에는 아무도 움직이지 않으므로 그대로다.
- `_resolve_hits`:
  - 타격을 모을 때 `defender.accepts(("move", 공격자 자리, attacker.serial))`가 거짓이면 건너뛴다.
  - 맞았을 때(막히지 않음): `combos[공격자] += 1`, `nth = combos[공격자]`, `dealt = combo_damage(hit.damage, nth)`, `combo_marks[공격자] = (nth, self.tick)`.
  - `defender.take_hit(hit, blocked=..., toward=..., damage=dealt, source=표, final=이 동작의 마지막 타격인가)`.
  - 막혔으면 `combos[공격자] = 0`이고 `combo_marks`는 건드리지 않는다.
  - `_reward`에는 막히지 않았으면 `dealt`, 막혔으면 `hit.damage`를 넘긴다(기력은 보정된 피해로).
  - 잡기: `combos = 1`, 표시 `(1, tick)`. 피해는 보정하지 않는다(콤보의 첫 타격이다).
  - 벽 앞 되밀림: 맞은 쪽이 뜬 상태로 갔으면 더하지 않는다(뜬 상대는 벽에서 공격자를 밀어내지 않는다).
- `_catch`: 받은 쪽의 `combos = 1`, 표시 `(1, tick)`.
- `_move_shots`: 탄도 `accepts(("shot", shot.serial))`, `combo_damage`, `source`, `final=last`를 쓴다. 마지막이 아닌 타격의 `knockdown` 끄기는 지금 그대로다.
- `_keep_apart`: 몸이 부딪히지 않는 상태와 "넘어지는 중"에 `"launched"`를 넣는다.
- 먼지와 쿵: `before`가 `"launched"`인 경우를 `"fall"`과 같이 다룬다(`_fight`의 먼지, `_note_landing`).
- `_hit_sound`와 `HEAVY_DAMAGE`는 보정 전 피해 그대로 쓴다(소리가 콤보 길이에 따라 바뀌지 않게).
- 모듈 머리말에 콤보 수·피해 보정·뜬 상대 세 줄. `snapshot`은 바꾸지 않는다(기존 비교 시험을 지킨다. 콤보 수는 체력으로 드러난다).

- [ ] **Step 4: 통과를 확인한다**

Run: `pytest tests/test_ministry_fighter_match.py tests/test_ministry_fighter_fighter.py -q`
Expected: 모두 통과. 기존 시험의 고정 피해가 달라졌으면(기본기 → 여러 번 치는 특수기의 3번째 타격부터) 값을 고치고 무엇을 왜 고쳤는지 적어 둔다(Task 9 작업 기록)

- [ ] **Step 5: 대전을 쓰는 다른 시험을 본다**

Run: `pytest tests/test_ministry_fighter_team.py tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_render.py -q`
Expected: 통과(같은 이유로 고정값이 달라졌으면 같은 방식으로 고친다)

- [ ] **Step 6: 커밋**

```bash
git add ministry_fighter/match.py tests/
git commit -m "feat(ministry-fighter): 콤보 수·피해 보정과 뜬 상대 판정"
```

---

### Task 6: 컴퓨터 — 올려치기를 고르지 않는다

**Files:**
- Modify: `ministry_fighter/cpu.py`
- Test: `tests/test_ministry_fighter_cpu.py`

**Interfaces:**
- Consumes: Task 1 `content.LAUNCH`, Task 4 상태 `"launched"`.
- Produces: `cpu.roles(character)`에 `"launch"`가 없다.

- [ ] **Step 1: 실패하는 시험을 쓴다**(컴퓨터끼리 판은 파일의 기존 도우미·`SeededDice` 쓰는 방식을 따른다)

```python
def test_roles_leave_the_launcher_out(climate, defense):
    assert content.LAUNCH not in cpu.roles(climate) and content.LAUNCH not in cpu.roles(defense)


@pytest.mark.parametrize("level", ["easy", "normal", "hard"])
@pytest.mark.parametrize("seed", [0, 1, 2])
def test_cpu_never_launches(climate, defense, level, seed):
    game = Match(climate, defense, intro=False)
    players = (cpu.Cpu(level, SeededDice(seed)), cpu.Cpu(level, SeededDice(seed + 100)))
    for _ in range(match_module.ROUND_TICKS + 200):
        game.step(players[0].frame(game, 0), players[1].frame(game, 1))
        for fighter in game.fighters:
            assert fighter.state != "launched"
            assert fighter.move is None or fighter.move.name != content.LAUNCH
        if game.phase == "over":
            break
```

`SeededDice`·`match_module`의 import 이름은 파일 머리의 것을 쓴다.

- [ ] **Step 2: 실패를 확인한다**

Run: `pytest tests/test_ministry_fighter_cpu.py -q`
Expected: `roles`가 `versions["light"]`에서 `KeyError`(파일의 많은 시험이 함께 실패한다)

- [ ] **Step 3: `cpu.py`를 고친다**

- `roles()`: `motion == content.LAUNCH`를 `super`와 같이 건너뛴다. `from ministry_fighter.content import LAUNCH, NORMALS`.
- `_DOWNED`에 `"launched"`를 넣는다(잡을 수 없는 상대).
- `_threat_of`의 "넘어져 떠 있는 상대(fall)는 위협이 아니다" 갈래에 `"launched"`를 함께 넣는다.
- 모듈 머리말에 "올려치기는 고르지 않는다(콤보 설계 4.6절)" 한 줄.
- 컴퓨터가 걷다가 우연히 →↘→ + 강을 넣을 길은 `_no_stray_command`(`Fighter.special_next`)가 막는다. 위 시험이 실패하면 그 길을 먼저 본다.

- [ ] **Step 4: 통과를 확인한다**

Run: `pytest tests/test_ministry_fighter_cpu.py -q`
Expected: 모두 통과(시간이 걸리는 파일이다. 몇 분)

- [ ] **Step 5: 커밋**

```bash
git add ministry_fighter/cpu.py tests/test_ministry_fighter_cpu.py
git commit -m "feat(ministry-fighter): 컴퓨터는 올려치기를 고르지 않는다"
```

---

### Task 7: 화면 — `N HIT`

**Files:**
- Modify: `ministry_fighter/hud.py`, `ministry_fighter/labels.py`
- Test: `tests/test_ministry_fighter_hud.py`

**Interfaces:**
- Consumes: Task 5 `Match.combo_marks`.
- Produces: `labels.COMBO_HIT = "HIT"`. `hud.COMBO_TICKS = 60`, `COMBO_X = 4`, `COMBO_Y = 30`, `COMBO_PX = 8`, `COMBO_BUMP_TICKS, COMBO_BUMP = 6, 2`. `Hud.layout(...)`의 `texts`에 콤보 글이 든다.

- [ ] **Step 1: 실패하는 시험을 쓴다**(파일의 기존 `Match`·`Hud` 만드는 방식을 따른다)

```python
def _combo_texts(game, motion=True):
    return [text for text in hud.Hud().layout(game, motion=motion).texts if text.text.endswith(labels.COMBO_HIT)]


def test_combo_text_shows_from_two_hits_on_the_attacker_side(game):
    game.combo_marks[0] = (3, game.tick)
    (text,) = _combo_texts(game)
    assert text.text == "3 HIT" and text.align == "left" and text.x == hud.COMBO_X and text.y == hud.COMBO_Y
    game.combo_marks[0], game.combo_marks[1] = None, (2, game.tick)
    (text,) = _combo_texts(game)
    assert text.text == "2 HIT" and text.align == "right" and text.x == VIEW_W - hud.COMBO_X


def test_single_hit_shows_nothing(game):
    game.combo_marks[0] = (1, game.tick)
    assert _combo_texts(game) == []


def test_combo_text_fades_out_after_a_second(game):
    game.combo_marks[0] = (4, game.tick)
    game.tick += hud.COMBO_TICKS
    assert _combo_texts(game) == []


def test_combo_text_bumps_only_with_motion(game):
    game.combo_marks[0] = (4, game.tick)
    assert _combo_texts(game, motion=True)[0].px == hud.COMBO_PX + hud.COMBO_BUMP
    assert _combo_texts(game, motion=False)[0].px == hud.COMBO_PX
    game.tick += hud.COMBO_BUMP_TICKS
    assert _combo_texts(game, motion=True)[0].px == hud.COMBO_PX


def test_combo_text_is_hidden_after_the_match_and_during_the_cutin(game):
    game.combo_marks[0] = (4, game.tick)
    game.phase = "over"
    assert _combo_texts(game) == []
```

컷인 중 숨김은 파일의 기존 컷인 시험이 판을 만드는 방식(`super_from`을 채운 판)으로 한 줄 더한다. `VIEW_W`·`labels` import는 파일 머리에 맞춘다.

- [ ] **Step 2: 실패를 확인한다**

Run: `pytest tests/test_ministry_fighter_hud.py -q`
Expected: `labels.COMBO_HIT` 없음으로 실패

- [ ] **Step 3: `hud.py`·`labels.py`를 고친다**

- `labels.COMBO_HIT = "HIT"`(콤보 수 뒤의 글. 게임 글꼴에 로마자가 있다: 키 이름 Z·X).
- `hud._combo_texts(match, motion: bool) -> list`: 자리마다 `combo_marks`가 있고 수가 2 이상이며 `0 <= tick - 맞힌 틱 < COMBO_TICKS`이면 `Text(f"{수} {labels.COMBO_HIT}")`. 금색 `GOLD`, 테두리 `INK`. 왼쪽 사람은 `x = COMBO_X`·왼쪽 맞춤, 오른쪽 사람은 `x = VIEW_W - COMBO_X`·오른쪽 맞춤, `y = COMBO_Y`(이름판·팀 얼굴 칸 아래).
- `motion`이 참이고 맞힌 뒤 `COMBO_BUMP_TICKS` 안이면 글자 높이를 `COMBO_PX + COMBO_BUMP`로 한다. 마지막 12틱은 `alpha`를 줄인다(`motion`일 때만. '회수!'와 같은 방식).
- 판이 끝났거나(`phase == "over"`) 컷인이 보이면(`_cutin_age`) 내지 않는다.
- `Hud.layout`에서 `_caught_texts` 다음에 더한다.
- 그리기(`render.py`)와 체험판은 고치지 않는다(같은 `Layout.texts`를 칠한다).

- [ ] **Step 4: 통과를 확인한다**

Run: `pytest tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_labels.py tests/test_ministry_fighter_render.py -q`
Expected: 모두 통과

- [ ] **Step 5: 커밋**

```bash
git add ministry_fighter/hud.py ministry_fighter/labels.py tests/test_ministry_fighter_hud.py
git commit -m "feat(ministry-fighter): 콤보 수 표시(N HIT)"
```

---

### Task 8: 숫자 잡기 — 계산 도구와 보기 콤보 고정

설계 7절은 계산 도구를 첫 과제로 적었다. 도구가 따로 산수를 하지 않고 **실제 규칙을 돌려** 재도록 규칙 과제 뒤에 둔다(같은 식을 두 번 쓰지 않는다).

**Files:**
- Create: `tools/dev_ministry_fighter_combo.py`
- Create: `tests/test_ministry_fighter_combo.py`
- Modify(숫자만, 필요할 때): `ministry_fighter/fighter.py`(`JUGGLE_POP`·`LAUNCH_GRAVITY`·`LAUNCH_DRIFT`), 두 캐릭터 자료의 `launch` 동작, `docs/superpowers/specs/2026-11-20-ministry-fighter-combo-design.md` 4절

**Interfaces:**
- Consumes: Task 1~5 전부.
- Produces:
  - `dev_ministry_fighter_combo.EXAMPLE` — 보기 콤보의 단계 목록: `("stand_main_light", "stand_sub_light", "launch", "stand_main_light", "stand_main_heavy", <그 캐릭터의 특수기 커맨드>)`.
  - `dev_ministry_fighter_combo.windows(character_id: str) -> list[int]` — 단계마다 "앞 단계를 가운데 틱에 누른 채로 이 단계가 콤보로 맞는 누름 틱의 수"(첫 단계 제외, 5개).
  - `dev_ministry_fighter_combo.script(character_id: str) -> list[InputFrame]` — 단계마다 가운데 틱에 누른 보기 콤보의 입력 대본(왼쪽 사람, 틱마다 한 장).

- [ ] **Step 1: 도구를 쓴다**

- 머리말·경로 넣기·"개발 도구라 배포에 넣지 않는다"는 `tools/dev_ministry_fighter_balance.py`의 형식을 따른다. 앱 모듈을 import하기 전에 `LOCALAPPDATA`를 임시 폴더로 돌린다(실제 앱 데이터를 건드리지 않게).
- 재는 방법: `Match(character, character, intro=False)`에서 두 사람을 올려치기가 닿는 거리에 세운다. 단계마다 "앞 단계가 맞은 틱부터 0~39틱 뒤에 이 단계의 입력을 넣는다"를 모두 돌려, 그 단계의 타격이 맞고 `combos[0]`이 1 늘어난 지연만 센다. 그 가운데 값을 골라 다음 단계로 간다.
- 올려치기 단계의 입력은 →를 쥔 채 ↘ 2틱, → + 강이다. 특수기 단계는 캐릭터의 커맨드로 넣는다(기후부 `qcb` 강, 국방부 `qcf` 강. `cpu.motion_frames`의 입력 순서를 쓴다).
- `python tools/dev_ministry_fighter_combo.py`는 두 캐릭터의 단계별 틱 수, 보기 콤보의 타격 수·총 피해, "뜬 뒤 가장 빠른 약을 계속 누르면 눕기까지 틱"을 표로 찍는다.

- [ ] **Step 2: 재고, 숫자를 잡는다**

Run: `D:/04_Project/GC/MyDesktopCalendar/.venv/Scripts/python.exe tools/dev_ministry_fighter_combo.py`
목표: 두 캐릭터 모두 다섯 단계가 **4틱 이상**. 모자라면 아래 차례로 고치고 다시 잰다.
1. `JUGGLE_POP`(받아치기 뒤 너무 높이 떠서 강이 헛치면 낮춘다. 값은 내려가는 차례를 지킨다)
2. 올려치기의 `launch` 속도와 `LAUNCH_GRAVITY`(올려치기 회복 뒤 첫 약까지 기다리는 시간)
3. 올려치기의 범위·전진·`push`, `LAUNCH_DRIFT`(가로로 닿지 않을 때)
4. 올려치기의 틱(첫 타격 8·전체 30은 "약에서 이어지고 막히면 12틱 불리"를 지키는 안에서만)
기존 동작의 자료는 고치지 않는다. 잡힌 값이 Task 1·4 시험의 고정값(53, 45·40·35·30·25, 꼭대기·뜬 시간 범위)과 달라지면 그 시험과 설계 4절의 표를 같은 값으로 고친다.

- [ ] **Step 3: 고정하는 시험을 쓴다**(`tests/test_ministry_fighter_combo.py`)

```python
@pytest.mark.parametrize("who", ["climate", "defense"])
def test_every_step_of_the_example_combo_has_room(who):
    assert min(combo.windows(who)) >= 4


@pytest.mark.parametrize("who", ["climate", "defense"])
def test_example_combo_lands_as_one_combo(edition, who):
    character = edition.characters[who]
    game = combo.start(character)
    for frame in combo.script(who):
        game.step(frame, NEUTRAL)
    hits = game.combo_marks[0][0]
    special = character.moves[character.commands[combo.SPECIAL[who]]["heavy"]]
    assert hits == 5 + len(special.hits)                  # 약·약·올려치기·약·강 + 특수기의 타격 수
    assert FULL - game.fighters[1].health <= FULL // 2    # 한 콤보가 체력 절반을 넘지 않는다


@pytest.mark.parametrize("who", ["climate", "defense"])
def test_mashing_the_fastest_light_cannot_keep_a_rival_up(edition, who):
    game = combo.launched(edition.characters[who])        # 올려치기가 막 맞은 판
    for _ in range(300):
        game.step(tap(5, "sub_light") if game.tick % 2 else NEUTRAL, NEUTRAL)
        if game.fighters[1].state in ("down", "getup"):
            break
    assert game.fighters[1].state in ("down", "getup")


def test_defense_super_lands_every_hit_on_a_launched_rival(edition):
    defense = edition.characters["defense"]
    game = combo.launched(defense, meter=100)
    hits = combo.juggle_with(game, "super")               # 눌러서 맞는 지연을 찾아 넣고 맞은 타격 수를 돌려준다
    assert hits == len(defense.moves["super"].hits)


def test_meter_full_best_combo_stays_under_half_health(edition):
    for who in ("climate", "defense"):
        assert combo.best_damage(edition.characters[who]) <= FULL // 2
```

- 도구에 `start(character)`, `launched(character, meter=0)`, `juggle_with(game, command)`, `best_damage(character)`, `SPECIAL = {"climate": "qcb", "defense": "qcf"}`를 함께 둔다. `best_damage`는 보기 콤보의 끝을 강화판·초필살기로 바꾼 것 가운데 가장 큰 피해다(기력 가득에서).
- 특수기가 `knockdown`으로 끝나 타격 수가 다르면 `hits` 식을 실제 규칙에 맞게 고친다(넘어뜨리는 타격은 맞고 끝난다. 수에는 든다).
- `tools/`를 시험이 import하는 방식은 `tests/test_ministry_fighter_tools.py`를 따른다.

- [ ] **Step 4: 통과를 확인한다**

Run: `pytest tests/test_ministry_fighter_combo.py tests/test_ministry_fighter_content.py tests/test_ministry_fighter_fighter.py tests/test_ministry_fighter_match.py tests/test_source_layout.py -q`
Expected: 모두 통과(`test_source_layout`은 새 개발 도구가 배포에 끼지 않는지 본다)

- [ ] **Step 5: 설계 4절을 잡힌 값으로 고치고 커밋한다**

```bash
git add tools/dev_ministry_fighter_combo.py tests/test_ministry_fighter_combo.py ministry_fighter/ docs/superpowers/specs/2026-11-20-ministry-fighter-combo-design.md tests/
git commit -m "feat(ministry-fighter): 콤보 계산 도구와 보기 콤보 고정(기후부·국방부)"
```

---

### Task 9: 묶음 마무리 — 그림 확인, 검증, 검토, 체험판

**Files:**
- Modify: `docs/work/2026-11-13-ministry-fighter.md`(끝에 '콤보 첫 묶음' 절)
- 추적하지 않는 체험판: `D:\04_Project\GC\MyDesktopCalendar\output\design\ministry-fighter-20261113\web\`(`rebuild_local.sh`·`build_web.py`·`glue.py`·`template.html`)

- [ ] **Step 1: 올려치기 그림을 눈으로 본다**

`tools/dev_ministry_fighter_reel.py`(동작 모음)나 `tools/dev_ministry_fighter_preview.py`로 두 캐릭터의 `launch`를 그려 본다. 장 차례(`frames`)가 "위로 치고 돌아오는" 동작으로 읽히지 않으면 장 번호만 고치고 Task 8의 시험을 다시 돌린다(틱·타격 틱은 그대로).

- [ ] **Step 2: 앱 창에서 연습 판을 돌려 본다**

Run: `D:/04_Project/GC/MyDesktopCalendar/.venv/Scripts/python.exe tools/dev_ministry_fighter_preview.py --player climate --rival defense --opponent stand --show-input`
확인: →↘→ + X로 올려치기가 나간다. 상대가 뜬다. 약·강으로 받아칠 수 있다. `N HIT`가 왼쪽 체력 줄 아래에 뜬다. ↓↘→ + Z·X는 전과 같은 기술이다. 도구의 인자 이름은 `--help`로 맞춘다.

- [ ] **Step 3: 묶음 검증**

Run(작업 폴더에서, 약 5분): `D:/04_Project/GC/MyDesktopCalendar/.venv/Scripts/python.exe tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py`
Expected: 통과. 실행 ID와 `output/harness/<run-id>/summary.md` 경로를 적는다. 도는 동안 추적 파일을 고치지 않는다(입력이 바뀌면 실패로 본다).

- [ ] **Step 4: 코드 검토**

`superpowers:requesting-code-review`로 이 묶음의 커밋 전체(설계 커밋 다음부터)를 검토받는다. 검토자에게 줄 것: 설계 문서, 이 계획의 Review Focus 다섯 줄. 치명·중요 지적은 고치고 해당 시험을 다시 돌린다. 미룬 사소 지적은 작업 기록에 적는다.

- [ ] **Step 5: 체험판을 다시 묶는다**

- `build_web.py`의 묶는 규칙 목록(RULES)은 모듈 단위라 새 모듈이 없으면 고칠 것이 없다(이번 묶음은 새 `ministry_fighter/*.py`가 없다).
- `rebuild_local.sh`로 다시 묶고, 브라우저(`ministry-fighter-web.html`)에서 연습 판을 열어 Step 2의 다섯 가지를 다시 본다. 휴대폰 크기(`#touch`)에서 레버 →↘→ + 강이 나가는지도 본다.
- 올린 판 번호(19판)와 버전 id를 작업 기록에 적는다. 올리기는 지금까지와 같은 아티팩트(`HHk9hpZL8wfRM6jdG3y2CP`)에 한다.

- [ ] **Step 6: 작업 기록과 커밋**

`docs/work/2026-11-13-ministry-fighter.md` 끝에 '콤보 첫 묶음(2026-11-20~)' 절: 한 것, 잡힌 숫자(Task 8 표), 고친 기존 시험 고정값과 이유, 검증 실행 ID, 검토 결과, 체험판 판 번호, 사용자 확인 목록(띄우는 높이·줄어드는 비율·상한·올려치기 틱·피해 보정·입력이 손에 맞는지), 둘째 묶음에 남긴 것.

```bash
git add docs/work/2026-11-13-ministry-fighter.md
git commit -m "docs(ministry-fighter): 콤보 첫 묶음 작업 기록"
```

- [ ] **Step 7: 사용자에게 넘긴다**

체험판 링크와 함께 알려 줄 것: 입력(→ 누른 채 ↓ 톡 + 강), 보기 콤보, 기후부·국방부만 올려치기가 있다는 것, 컴퓨터는 콤보를 쓰지 않는다는 것, 빌드·main 합치기는 하지 않았다는 것.
