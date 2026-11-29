# 잡기가 진짜 붙잡아 던지게 — 실행 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 잡기·붙잡기 특수기·받아넘기기에서 잡힌 쪽이 잡은 손 앞에 붙들려 따라 움직이다가 놓을 때 높은 포물선으로 앞에 떨어지게 하고, 외교부 반갑게 악수는 머리 위로 휘돌려 앞에 메치게 한다.

**Architecture:** 경로 계산은 Qt 없는 새 모듈 `ministry_fighter/throws.py`(순수 함수). 겨루기(`match.py`)가 틱마다 붙든 상대의 자리를 그 함수로 정하고, 싸움꾼(`fighter.py`)은 놓을 때 '던져진 넘어지기'(떨어지는 x를 정해 둔 포물선)로 간다. 외교부는 넘기기 동작 자료의 `swing` 표시로 휘돌림 경로를 쓰고, 넘기기 그림은 특수기 다시 그리기 도구로 덮어쓴다.

**Tech Stack:** Python 3.13, pytest, 기존 게임 모듈(Qt 없음), 그림은 Codex `gpt-6.2-sol`/medium + `tools/ministry_fighter_art/special_art.py`.

**Spec:** `docs/superpowers/specs/2026-11-27-ministry-fighter-throw-carry-design.md`

## Global Constraints

- 피해·틱·`hold`·기력·콤보 보정·잡기 판정·받는 판정은 바꾸지 않는다. 22명 일반 잡기 그림은 그대로(외교부 `special_handshake_toss` 하나만 다시 그림).
- 떨어지는 x = 잡힌 순간 자리 x0 + toward × `FALL_TICKS` × `FALL_SPEED`(벽에서 멈춤), 땅에 닿는 틱 = 놓은 뒤 `FALL_TICKS`(30). 지금과 같다.
- 승률은 지금 승률 시험(`tests/test_ministry_fighter_cpu.py`) 범위 안. 벗어나면 멈추고 사용자에게 알린다(수치 맞추기 금지).
- 무대 밖(`WALL`) 금지, 붙든 동안 한 틱에 튀지 않기.
- 시작 제안 값: `CARRY_PULL = 4`틱, `CARRY_LIFT = 6`도트, `CARRY_DROP = 3`도트/틱(공중에서 받힌 쪽 높이 내림), `SWING_TOP = 6`도트(잡은 쪽 키 위), `THROW_RISE = 22`도트. 영상 보고 조정은 과제 5에서.
- 그림은 기준 일러스트(`tools/ministry_fighter_art/reference/foreign.png`)를 보고, 여성 단정함(다리 벌리지 않음·허리 굽히지 않음), 사용자 승인 뒤 넣기.
- 계획을 쓰며 바꾼 설계 한 곳(제 판단): 그리기 순서는 지금대로(공격하는 쪽을 앞에) 둔다. 잡힌 쪽이 머리 위에 있을 땐 겹치는 곳이 적고, 바꾸려면 앱 `render._order`와 체험판 `template.html` 둘을 함께 고쳐야 해서다. 끊긴 넘기기의 떨어지는 x도 늘 x0 기준(설계 5.6은 '그때 자리 기준')으로 둬 떨어진 자리를 지금과 같게 한다.

## Review Focus

1. 벽에 붙은 상대를 잡았을 때(붙는 자리가 벽 밖) — 무대 안에 남고 떨어지는 x가 지금과 같아야 한다 → 과제 3 `test_carry_stays_inside_the_walls`.
2. 서로 잡기·잡히는 틱에 잡은 쪽이 탄에 맞음 — 잡힌 쪽은 따라가기를 멈추고 지금 규칙대로 넘어진다 → 과제 3 `test_carry_stops_when_the_thrower_is_hit`.
3. 공중 공격이 받아넘기기에 받힘(높이 30도트 넘음) — 한 틱에 `CARRY_DROP`보다 내려가지 않는다 → 과제 3 `test_airborne_catch_comes_down_slowly`.
4. 붙든 중 체력이 다함(KO) — 지금처럼 넘어진 뒤 지쳐 주저앉고 판이 끝난다 → 과제 3 `test_ko_during_a_carried_throw_still_ends_the_round`.
5. 받아넘기기가 뒤에서 받음(뒤돌아 넘기는 기존 시험) — 붙는 자리가 돌아선 쪽 앞이다 → 과제 3 `test_counter_from_behind_carries_in_front_after_turning`.

---

### Task 1: 경로 계산 모듈

**Files:**
- Create: `ministry_fighter/throws.py`
- Test: `tests/test_ministry_fighter_throws.py`

**Interfaces:**
- Produces:
  - 상수 `CARRY_PULL = 4`, `CARRY_LIFT = 6 * SUB`, `CARRY_DROP = 3 * SUB`, `SWING_TOP = 6 * SUB`
  - `grip_distance(attacker_width: int, defender_width: int) -> int` — 1/16 도트, `(a + b) * SUB // 2 - 2 * SUB`
  - `carry_point(tick: int, hold: int, start: tuple[int, int], grip: tuple[int, int], *, center: int, swing: bool = False, top: int = 0, back: int = 0) -> tuple[int, int]` — 붙든 지 tick틱째 목표 (x, y), 1/16 도트. `grip`은 앞 붙는 자리(x, `CARRY_LIFT`), `center`는 잡은 쪽 x, `top`은 휘돌림 꼭대기 높이, `back`은 꼭대기에서 잡은 쪽 x에서 더하는 x(부호 포함, 뒤쪽).
    - 보통: `tick < CARRY_PULL`이면 start→grip 사이(코사인 감속), 그 뒤 grip.
    - 휘돌림: 끌어오기는 같고, 그 뒤 남은 틱의 비율 u = (tick − CARRY_PULL) / (hold − CARRY_PULL)로 키 프레임 u=0 grip → u=0.55 (center + (grip x − center) × 0.25, top) → u=0.75 (center + back, top) → u=1 grip, 키 프레임 사이 코사인 보간.

- [ ] **Step 1: 실패하는 시험**

```python
from ministry_fighter import throws
from ministry_fighter.view_math import SUB

def test_grip_distance_overlaps_the_bodies_by_two_dots():
    assert throws.grip_distance(13, 13) == 11 * SUB

def test_plain_carry_reaches_the_grip_in_carry_pull_ticks():
    start, grip = (100 * SUB, 0), (120 * SUB, throws.CARRY_LIFT)
    points = [throws.carry_point(t, 8, start, grip, center=110 * SUB) for t in range(8)]
    assert points[0] != grip and points[throws.CARRY_PULL] == grip and points[-1] == grip
    assert all(abs(b[0] - a[0]) <= 20 * SUB // 2 for a, b in zip(points, points[1:]))   # 4틱에 20도트, 한 틱 반 넘게 안 튐

def test_swing_goes_over_the_head_and_comes_back_to_the_grip():
    start, grip, center = (100 * SUB, 0), (120 * SUB, throws.CARRY_LIFT), 105 * SUB
    top = 40 * SUB
    points = [throws.carry_point(t, 18, start, grip, center=center, swing=True, top=top, back=-6 * SUB)
              for t in range(19)]
    assert max(y for _x, y in points) == top
    highest = [x for x, y in points if y == top]
    assert min(highest) <= center - 6 * SUB + SUB                     # 꼭대기에서 조금 뒤까지
    assert points[18] == grip                                         # 놓는 틱에 앞 붙는 자리
```

- [ ] **Step 2: 실행해 실패 확인** — `D:/04_Project/GC/MyDesktopCalendar/.venv/Scripts/python.exe -m pytest tests/test_ministry_fighter_throws.py -q -p no:cacheprovider` → `ModuleNotFoundError: ministry_fighter.throws`
- [ ] **Step 3: `throws.py` 구현**(위 시그니처, Qt·random 없음, 머리말에 설계 링크)
- [ ] **Step 4: 통과 확인** — 같은 명령, 3 passed
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 잡기 경로 계산(throws.py)`

### Task 2: 던져진 넘어지기·자료의 휘돌림 표시

**Files:**
- Modify: `ministry_fighter/fighter.py`(`take_throw`, `_in_held`, `_launch`, `_in_fall`, 그릴 장의 `held` 줄 ~700, 상수 줄 24)
- Modify: `ministry_fighter/content.py`(`Move`에 `swing: bool = False`, `_move` 읽기 ~638)
- Modify: `ministry_fighter/data/2026/characters/foreign.json`(`special_handshake_toss`에 `"swing": true`)
- Test: `tests/test_ministry_fighter_fighter.py`, `tests/test_ministry_fighter_content.py`

**Interfaces:**
- Consumes: 없음
- Produces:
  - `fighter.THROW_RISE = 22 * SUB`
  - `Fighter.lofted: bool` — match가 쓰는 표시(머리 위에 들림). True면 `held`의 그림이 (`"fall"`, 0), 아니면 지금처럼 (`"hit_high"`, 1). `take_throw`가 False로 돌린다.
  - `Fighter.thrown_from: int` — `take_throw` 때의 x(x0)
  - `Fighter._launch(toward, *, land: int | None = None, rise: int = FALL_RISE)` — land가 있으면 x를 놓은 자리에서 land까지 `FALL_TICKS`에 고르게, 높이는 `from·left/T + 4·rise·t·left/T²`
  - `_in_held`가 놓을 때 `self._launch(self._fall_dir, land=self.thrown_from + self._fall_dir * FALL_TICKS * FALL_SPEED, rise=THROW_RISE)`
  - `Move.swing: bool`; 자료 `"swing"`은 bool이어야 하고(아니면 문제 목록에 `"{where}: 휘돌림(swing)은 참·거짓입니다"`), 잡기의 넘기기 동작이든 아니든 읽는다.

- [ ] **Step 1: 실패하는 시험**

```python
def test_thrown_fall_lands_where_the_old_throw_landed(me, climate):     # fighter 시험 파일의 기존 고정물
    me.x = 100 * SUB
    me.take_throw(10, toward=1, hold=8)
    me.x, me.y = 112 * SUB, 6 * SUB                    # match가 붙는 자리로 옮겨 둔 셈
    for _ in range(8):
        me.step(InputFrame())
    assert me.state == "fall"
    peak = 0
    for tick in range(FALL_TICKS):
        me.step(InputFrame())
        peak = max(peak, me.y)
    assert me.x == 100 * SUB + FALL_TICKS * FALL_SPEED and me.y == 0 and me.state != "fall"
    assert peak > FALL_RISE                               # 보통 넘어지기보다 높이 솟는다

def test_lofted_held_fighter_shows_the_air_pose(me):
    me.take_throw(5, toward=1)
    assert (me.anim, me.anim_frame) == ("hit_high", 1)
    me.lofted = True
    assert (me.anim, me.anim_frame) == ("fall", 0)
```

```python
def test_swing_flag_is_read_and_checked(tmp_path): ...    # foreign 자료 사본: true → Move.swing, "yes" → 문제 목록
def test_only_the_foreign_handshake_toss_swings(edition):
    swinging = {(c.id, n) for c in edition.fighters.values() for n, m in c.moves.items() if m.swing}
    assert swinging == {("foreign", "special_handshake_toss")}
```

- [ ] **Step 2: 실패 확인** — `pytest tests/test_ministry_fighter_fighter.py tests/test_ministry_fighter_content.py -q -k "thrown_fall or lofted or swing"`
- [ ] **Step 3: 구현**(위 인터페이스; 넘어지기에 맞은 보통 `_launch(toward)`는 지금 그대로)
- [ ] **Step 4: 통과 확인** — 같은 명령 + `pytest tests/test_ministry_fighter_fighter.py tests/test_ministry_fighter_content.py -q`(기존 시험 모두)
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 던져진 넘어지기와 휘돌림 표시`

### Task 3: 겨루기가 붙든 상대를 끌고 다니기

**Files:**
- Modify: `ministry_fighter/match.py`(잡기 ~404, `_toss` ~500, `_fight`의 `self._carry()` 옆 ~264, 새 `_carry_held`)
- Test: `tests/test_ministry_fighter_match.py`

**Interfaces:**
- Consumes: `throws.grip_distance`, `throws.carry_point`, `throws.CARRY_PULL/CARRY_LIFT/CARRY_DROP/SWING_TOP`, `Fighter.lofted`, `Fighter.thrown_from`, `Move.swing`
- Produces:
  - 잡기·받아넘기기 직후(`begin_toss` 뒤) `self._holds[defender_side] = (self._move_source(attacker), held_tick=0, start=(defender.x, defender.y))`(이름은 자유, match 안에만)
  - `_carry_held()` — 붙든 상대마다: 잡은 쪽이 아직 그 넘기기 동작(표 같음)이고 상대가 `held`면 `carry_point(...)`로 목표를 구해 x는 그대로, y는 한 틱에 `CARRY_DROP`까지만 다가가게, x는 `WALL` 안으로 자름. `swing`이면 `top = (잡은 쪽 hurt_stand 위 + SWING_TOP)`, `back = -facing × 6 × SUB`. `lofted = y > 잡은 쪽 hurt_stand 위 × SUB`. 표가 다르면(끊김) 기록을 지우고 손대지 않는다. 상대가 `held`가 아니면 기록을 지운다.
  - `_fight`에서 `self._carry()` 바로 뒤에 `self._carry_held()`.

- [ ] **Step 1: 실패하는 시험**(기존 `game`·`climate`·`foreign` 고정물과 잡기 시험 238줄의 입력 꼴을 따른다)
  - `test_thrown_fighter_is_pulled_to_the_grip_and_lifted`: 잡힌 뒤 `CARRY_PULL`틱째 `abs(defender.x - (attacker.x + facing * grip_distance)) <= SUB` 이고 `defender.y == CARRY_LIFT`; 틱마다 x 변화 ≤ 10도트.
  - `test_thrown_fighter_lands_where_it_did_before`: 22명(편 바꿔 왼·오) 일반 잡기 뒤 땅에 닿은 x가 `min(max(x0 + toward * FALL_TICKS * FALL_SPEED, WALL * SUB), (STAGE_W - WALL) * SUB)`, 잡힌 뒤 `hold + FALL_TICKS`틱에 땅.
  - `test_carry_stays_inside_the_walls`: 잡은 쪽이 오른쪽 벽을 보고 벽 앞 10도트에서 잡음 → 붙든 동안 `defender.x <= (STAGE_W - WALL) * SUB`.
  - `test_carry_stops_when_the_thrower_is_hit`: 붙든 틱에 잡은 쪽 `take_hit`(또는 탄) → 그 뒤 상대 x가 더 바뀌지 않고 `hold` 끝에 넘어짐, 떨어지는 x는 x0 기준.
  - `test_airborne_catch_comes_down_slowly`: 법무부 저울질이 공중 30도트 높이의 기후부를 받음 → 붙든 동안 틱마다 높이 감소 ≤ `CARRY_DROP`.
  - `test_counter_from_behind_carries_in_front_after_turning`: 1235줄 시험 꼴, 붙는 자리가 돌아선 잡은 쪽 facing 앞.
  - `test_ko_during_a_carried_throw_still_ends_the_round`: 체력 1인 상대를 잡음 → 넘어진 뒤 `exhausted`, 판 끝.
  - `test_foreign_handshake_swings_over_the_head_and_slams_in_front`: 강 판 잡기 → 붙든 동안 한 번은 `defender.lofted` 이고 그때 높이가 외교부 키보다 높음, 놓을 때 상대 x가 외교부 앞, 떨어지는 x는 위 공식과 같음(자리 바뀜 없음).
- [ ] **Step 2: 실패 확인** — `pytest tests/test_ministry_fighter_match.py -q -k "thrown_fighter or carry or airborne_catch or carries_in_front or carried_throw or handshake_swings"`
- [ ] **Step 3: 구현**(위 인터페이스)
- [ ] **Step 4: 통과 확인** — 같은 명령, 그리고 `pytest tests/test_ministry_fighter_match.py tests/test_ministry_fighter_fighter.py tests/test_ministry_fighter_cpu.py -q`(기존 잡기·받아넘기기·승률 시험 모두). 승률 시험이 깨지면 멈추고 사용자에게 알린다.
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 잡힌 쪽이 잡은 손에 붙들려 따라가다 던져진다`

### Task 4: 외교부 넘기기 그림 다시 그리기

**Files:**
- Modify: `tools/ministry_fighter_art/special_art.py`(다시 그릴 일 하나에 캐릭터와 동작을 따로: `Redraw.character: str = ""`, 키 `foreign_toss`, 판정 없는 동작도 준비물·비교판이 되게), `tools/dev_ministry_fighter_special_art.py`(키를 그대로 받음)
- Modify: `ministry_fighter/data/2026/sprites_hd/foreign.png`(고른 후보만, 사용자 승인 뒤)
- Test: `tests/test_ministry_fighter_special_art.py`

**Interfaces:**
- Produces: `REDRAWS["foreign_toss"] = Redraw(character="foreign", anim="special_handshake_toss", poses=(5개), ...)`; 함수들은 키를 받고 시트·기준 그림은 `redraw.character or 키`로 찾는다. 판정이 없는 동작이면 안내 그림(`guide.png`)에 상자를 그리지 않고 요청서 GUIDE는 "no red outline (no hit box for this move)".
- 동작안(설계 5.3, 영어로): ① `ht_grip` 오른손으로 보이지 않는 상대의 손을 악수하듯 맞잡음 ② `ht_pull` 맞잡은 손을 당기며 몸을 돌림 ③ `ht_swing` 맞잡은 손을 머리 위로 크게 휘돌림(두 손이 머리 위) ④ `ht_slam` 앞쪽 아래로 내려 메침, 상체는 곧게 ⑤ `ht_settle` 옷매무새 정리. 상대는 그리지 않는다(게임이 그린다). 효과 없음. 여성 단정함(WOMAN).

- [ ] **Step 1: 실패하는 시험** — `test_redraw_plan_matches_the_sheet`가 `foreign_toss`를 포함해 통과해야 함(키를 캐릭터와 분리), `test_request_lists_every_pose_then_idle_fillers`(foreign_toss: 5장 + 대기 다시 2), `test_prepare_draws_no_box_for_a_move_without_hits`.
- [ ] **Step 2: 실패 확인** — `pytest tests/test_ministry_fighter_special_art.py -q`
- [ ] **Step 3: 구현** 후 통과 확인, 커밋 `feat(ministry-fighter): 특수기 그림 도구가 넘기기 동작도 다시 그린다`
- [ ] **Step 4: 그리기** — `--prepare foreign_toss --out <메인 output/design/ministry-fighter-sprite-redraw/throw-carry-20261127>` → Codex A·B(과제 패턴은 특수기 그림 때 명령 그대로) → `--board toss foreign_toss` → 비교판·확대를 사용자에게 보내고 **고르기 대기**.
- [ ] **Step 5: 넣기** — `--adopt foreign_toss:<후보>`, `tools/dev_ministry_fighter_hd.py --menu --check`, 넣은 그림 시험(`REDRAWN`에 `foreign_toss`: 끝 장 키 0.93~1.07·얼굴 1.2 이하·벽 0) 더해 통과, 커밋.

### Task 5: 영상·값 다듬기·기록

**Files:**
- Modify: `docs/MINISTRY_FIGHTER.md`(잡기 줄에 '붙들려 따라가다 던져짐, 외교부 휘돌림' 한 줄), `docs/work/2026-11-13-ministry-fighter.md`(새 절)
- 영상 도구는 scratchpad 스크립트 또는 `tools/dev_ministry_fighter_reel.py --match --left <id> --right <id>`

- [ ] **Step 1: 영상** — 일반 잡기 모음(22명, 앞뒤 비교: `git stash`는 쓰지 않고 바꾸기 전 커밋 `6f8e7b3`을 `git worktree add`한 임시 폴더에서 '전' 영상을 렌더한 뒤 그 폴더를 지운다), 붙잡기·받아넘기기 열하나, 외교부 강 판 실제 빠르기 + 1/2 속도. 사용자에게 보냄.
- [ ] **Step 2: 값 다듬기** — 사용자 의견대로 상수만 조정(시험은 상수 이름으로 쓰여 있어 그대로 통과해야 함).
- [ ] **Step 3: 묶음 끝 quick** — `tools/verify.py quick --tests tests/test_ministry_fighter_throws.py tests/test_ministry_fighter_fighter.py tests/test_ministry_fighter_match.py tests/test_ministry_fighter_cpu.py tests/test_ministry_fighter_content.py tests/test_ministry_fighter_special_art.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_hud.py tests/test_source_layout.py` → 실행 ID 기록
- [ ] **Step 4: 문서·기록 커밋** — 계약 문서 한 줄, 작업 기록 절(결정·실행 ID·영상 경로), 체험판은 로컬만 다시 묶음(게시는 요청 때).
- [ ] **Step 5: 최종 검토** — opus 검토(브랜치 diff 전체, 이 계획과 설계 첨부) 한 몫 + 필요하면 Codex 한 몫(다른 파일 묶음), 지적 판정·고침·관련 시험 다시.
