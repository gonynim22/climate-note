# 맞수 가운데 번개 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 맞수 연출 가운데의 1~2도트 불꽃 점을, 두 사람 사이에서 갈라지며 움직이는 도트 번개(말풍선이 뜰 때 섬광·불티·흔들림)와 '지지직' 소리로 바꾼다.

**Architecture:** `hud.prelude_layers`의 `_sparks`를 `_bolt`로 바꾼다. 번개 모양은 틱·번호를 섞는 정수 해시로만 정하고(난수 모듈 없음) 상자(Box)로 그린다. 흔들림은 `stage_camera`에 `prelude_shake`를 더해 몸·번개가 함께 흔들린다. 소리는 `sfx._taunt` 조리법에 잡음 '지지직'을 섞는다(이름 `taunt` 그대로).

**Tech Stack:** Python 3.13, 기존 hud 상자 그리기(앱 render·체험판 공용), numpy 합성기(`sfx`).

**Spec:** `docs/superpowers/specs/2026-11-25-ministry-fighter-playtest-polish-design.md` 6.4절

## Global Constraints

- 맞수 짝 여섯·대사·길이(`RIVAL_TICKS` 150)는 그대로. 무대 변신(`evolve`) 연출은 바꾸지 않는다.
- 새 그림 파일 없음. 모양은 틱·번호로만 정하고 `random`을 import하지 않는다(AGENTS.md).
- 번개·섬광·불티 상자는 말풍선 아래(꼬리 끝 `BUBBLE_TOP + BUBBLE_H + 4` 아래), `GROUND_Y` 위, 화면(0~`VIEW_W`) 안.
- 화면 전체 번쩍 없음. 움직임 끄기: 고정된 번개 한 줄기만(바뀌지 않고 번쩍·불티·흔들림 없음).
- 효과음 끔이면 조용(지금 sfx 경로 그대로).
- 번개 높이: 새 그림 시트(`sheet_hd`)에 얼굴 기준점이 없어 모든 캐릭터에 같은 높이 `GROUND_Y - 34`(얼굴~목, 지금 `SPARK_Y`와 같은 줄). 설계 6.4의 '얼굴 기준점'을 이렇게 고쳐 적는다(내 판단).

## Review Focus

1. 두 사람이 아주 가까이 서 있을 때(앞 끝 사이가 0 이하): 번개 없이 가운데 섬광만, 오류 없음.
2. 화면 가장자리 근처(카메라가 무대 끝에 붙음): 모든 상자가 화면 안.
3. 말풍선과 겹침: 번개·불티가 말풍선·꼬리를 덮지 않는다.
4. 체험판(브라우저 Python)에서 느려짐: 한 틱 상자 수 500 미만.
5. 무대 변신 연출에는 흔들림·번개가 없다.

---

### Task 1: 번개 그리기와 흔들림(hud)

**Files:**
- Modify: `ministry_fighter/hud.py` (407~496줄 근처: `SPARK_Y`·`SPARKS`·`_sparks` 자리, 399~403줄 `stage_camera`)
- Test: `tests/test_ministry_fighter_hud.py` (`test_rival_sparks_fly_only_with_motion` 바꿈, 새 시험 더함)
- Modify: `docs/superpowers/specs/2026-11-25-ministry-fighter-playtest-polish-design.md` 6.4 높이 줄, `docs/MINISTRY_FIGHTER.md` 89줄 '꾸밈 … 끄면 빠진다'에 '맞수 번개는 고정 한 줄기로 남는다'

**Interfaces:**
- Produces: `hud.prelude_shake(match, motion: bool = True) -> int`(도트, 카메라 x에 더함), 상수 `BOLT_Y`, `BOLT_GAP`, `BOLT_TICKS`, `BURST_TICKS`, `FLASH_R`, 내부 `_bolt(match, show, motion, boxes)`.

상수(처음 값, 영상 보며 조정 가능): `BOLT_Y = GROUND_Y - 34`, `BOLT_GAP = 10`(몸 가운데에서 상대 쪽으로 띄운 시작 도트), `BOLT_TICKS = 2`(모양 바뀌는 틱), `BOLT_STEP = 4`(꺾이는 점 가로 간격), `BOLT_JAG = 5`(꺾임 최대 위아래), `BRANCHES = 4`, 잔가지 길이 5~12, `BURST_TICKS = 8`, `FLASH_R = 10`, `EMBERS = 12`, `EMBER_TICKS = 14`, `PRELUDE_SHAKE = 3`, `PRELUDE_SHAKE_TICKS = 8`, 깜빡임 한 박에 1/7.

- [ ] **Step 1: 실패하는 시험을 쓴다** (`_rival_between(edition, rival, swap)`·`run(match, n)` 기존 도우미 사용, `x0/x1 = 각 사람 화면 x ± BOLT_GAP`, 화면 x = `fighter.x // SUB - hud.stage_camera(match, True)`)

```python
def test_rival_bolt_links_the_two_fighters(edition):
    # 30틱: x0~x1 사이 모든 열에 흰 상자가 있고, 모든 앞 연출 상자는 말풍선 꼬리 아래·GROUND_Y 위·화면 안
    ...
    assert all(any(b.color == hud.WHITE and b.x <= x < b.x + b.w for b in bolt) for x in range(x0, x1 + 1))
    assert all(b.y > hud.BUBBLE_TOP + hud.BUBBLE_H + 3 for b in boxes if b not in bubble_boxes)

def test_rival_bolt_halves_take_each_sides_accent(edition):
    # 왼쪽 반 빛 테는 왼쪽 사람 accent, 오른쪽 반은 오른쪽 사람 accent, 먹 그림자(INK, 알파 < 255)가 있다
    assert left_accent in colors_left and right_accent in colors_right
    assert any(b.color == hud.INK and b.alpha < 255 for b in boxes)

def test_rival_bolt_changes_shape_every_two_ticks(edition):
    # 같은 틱 두 번 = 같다, 30·31틱 = 같다, 30·32틱 = 다르다(깜빡임 박이 아닌 틱을 골라 비교)

def test_rival_bolt_grows_from_both_ends(edition):
    # 5틱: 가운데 열에는 흰 상자가 없고 양 끝 열에는 있다. 15틱 이후: 다 있다

def test_rival_clash_bursts_when_a_bubble_opens(edition):
    # FIRST_FROM+1·SECOND_FROM+1: 가운데 ±2 안에 폭 ≥ 15인 흰 상자(섬광)가 있다, 40틱: 폭 ≥ 15인 흰 상자 없음

def test_rival_shake_only_at_bubble_open_with_motion(edition):
    # prelude_shake: FIRST_FROM·SECOND_FROM 직후 ≠ 0, 40틱 0, motion False면 늘 0, 무대 변신 앞 연출은 늘 0
    # stage_camera(match, True) - stage_camera(match, False) == prelude_shake(match, True) (무대 가운데라 끝에 안 걸림)

def test_rival_bolt_stands_still_without_motion(edition):
    # motion False: 20·60·120틱 번개 상자가 같고 섬광(폭 ≥ 15 흰 상자) 없음, 145틱 이후 없음, 글은 한 번에(기존 단언 유지)

def test_rival_bolt_when_fighters_stand_close(edition):
    # 두 사람 x를 같은 자리로 옮겨도 오류 없고, 상자는 화면 안, 번개 열은 없다

def test_rival_bolt_box_count_stays_small(edition):
    # 여섯 쌍 × 0~149틱: len(boxes) < 500
```

- [ ] **Step 2: 시험이 실패하는지 본다**

Run: `.venv/Scripts/python.exe -m pytest tests/test_ministry_fighter_hud.py -k "bolt or clash or shake" -q`
Expected: FAIL(`BOLT_GAP`·`prelude_shake` 없음)

- [ ] **Step 3: `hud.py`에 구현한다**

  - `_mix32(*values: int) -> int`: 정수 섞기(곱셈·xorshift, 32비트). 모든 모양 값의 근원.
  - `_bolt_path(x0, x1, y, seed) -> list[tuple[int, int, int]]`: 열마다 (x, 위, 아래). 아래 뼈대대로(꺾이는 점 사이를 이어 열마다 끊김 없는 세로 줄).

```python
knots = [(x0, y)] + [(x, y + _mix32(seed, i) % (2 * BOLT_JAG + 1) - BOLT_JAG)
                     for i, x in enumerate(range(x0 + BOLT_STEP, x1, BOLT_STEP))] + [(x1, y)]
for (xa, ya), (xb, yb) in zip(knots, knots[1:]):
    for x in range(xa, xb):          # 이 열의 y와 다음 열의 y 사이를 세로로 채운다
        a = ya + (yb - ya) * (x - xa) // (xb - xa); b = ya + (yb - ya) * (x + 1 - xa) // (xb - xa)
        yield x, min(a, b), max(a, b)
```

  - `_bolt(match, show, motion, boxes)`: `tick >= BUBBLE_TO`면 없음. 화면 x는 `stage_camera(match, motion)` 기준(흔들림과 함께). `seed = tick // BOLT_TICKS`(움직임 끄기면 0). 자라기: `tick < FIRST_FROM`이고 움직임이면 양 끝에서 `(mid - x0) * tick // FIRST_FROM`까지만. 열마다 먹 그림자(위아래 2, 알파 70) → 그 반 사람 대표색 빛 테(위아래 1, 알파 170) → 흰 심. 말하는 사람 반과 터짐 틱(`BURST_TICKS` 안)은 심을 1 더 굵게. 잔가지 `BRANCHES`개는 꺾이는 점에서 가운데 쪽으로 열마다 위나 아래로 한 칸씩(흰 심 + 대표색 테). 깜빡임: 움직임이고 터짐이 아니며 `_mix32(seed) % 7 == 0`이면 번개를 건너뛴다. 가운데에는 늘 작은 반짝(십자 반지름 2~3, 박마다 흰·금 번갈아). 터짐(말풍선 시작에서 `BURST_TICKS` 안, 움직임만): 반지름 `FLASH_R - age`의 흰 십자(굵기 3)·대각 점·금 고리 8점, 불티 `EMBERS`개(`EMBER_TICKS` 동안 해시 속도로 퍼지고 조금 떨어짐, 1도트 금·흰). 모든 상자는 Global Constraints의 범위로 자른다. `x1 <= x0`이면 번개·잔가지 없이 가운데 반짝·터짐만.
  - `prelude_shake(match, motion=True) -> int`: 맞수 앞 연출이고 움직임이면, 말풍선 시작 뒤 `PRELUDE_SHAKE_TICKS` 동안 `round(PRELUDE_SHAKE * (1 - age / PRELUDE_SHAKE_TICKS))`를 틱마다 부호를 바꿔. 아니면 0.
  - `stage_camera`: `camera_x(...) + super_shake(...) + prelude_shake(...)`.
  - `prelude_layers`: rival이면 `_bubble` 뒤에 `_bolt`를 움직임과 상관없이 부른다(상자 순서: 번개가 말풍선보다 먼저 = 아래).
  - `SPARK_Y`·`SPARKS`·`_sparks` 지움.

- [ ] **Step 4: 시험이 통과하는지 본다**

Run: `.venv/Scripts/python.exe -m pytest tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_prelude.py tests/test_ministry_fighter_render.py -q`
Expected: 모두 PASS(기존 말풍선·무대 변신 시험 포함)

- [ ] **Step 5: 커밋**

```bash
git add ministry_fighter/hud.py tests/test_ministry_fighter_hud.py docs/superpowers/specs/2026-11-25-ministry-fighter-playtest-polish-design.md docs/MINISTRY_FIGHTER.md
git commit -m "feat(ministry-fighter): 맞수 연출 가운데를 갈라지며 움직이는 도트 번개로(말풍선마다 섬광·불티·흔들림)"
```

### Task 2: '지지직' 소리(sfx)

**Files:**
- Modify: `ministry_fighter/sfx.py` (`_taunt`, 105~111줄)
- Test: `tests/test_ministry_fighter_sfx.py`

**Interfaces:**
- Consumes: 없음(이름 `taunt`·우선 2 그대로, `prelude.sounds`는 바꾸지 않음)

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
def test_taunt_crackles_like_lightning():
    """맞수 말풍선 소리: 앞 0.15초에 잡음 '지지직'이 섞여 영점 교차가 많고(초당 6,000 넘게) 0.3초 이상 간다."""
    wave = _samples(sfx.render("taunt").intro).astype(float)
    head = wave[: int(0.15 * RATE)]
    crossings = np.count_nonzero(np.diff(np.signbit(head))) / 0.15
    assert crossings > 6000 and sfx.seconds(sfx.render("taunt")) >= 0.3
```

- [ ] **Step 2: 실패를 본다** — Run: `.venv/Scripts/python.exe -m pytest tests/test_ministry_fighter_sfx.py -q` / Expected: 새 시험 FAIL

- [ ] **Step 3: `_taunt`를 바꾼다**: 길이 0.35초. `_bright(np, t, 새 씨앗)` 잡음을 3~4번 끊어 터지는 포락(지지직)으로 0~0.25초, 거기에 지금의 두 음 '톡톡'을 그대로 얹는다. 끝 0.05초 안에 0으로(기존 '딸깍 없음' 시험).

- [ ] **Step 4: 통과를 본다** — 같은 명령, Expected: 전부 PASS(최고 크기·길이 ≤ 0.8초·서로 다른 바이트 포함)

- [ ] **Step 5: 커밋** — `git commit -m "feat(ministry-fighter): 맞수 말풍선 소리에 번개 '지지직'을 섞음"`

### Task 3: 영상·기록·검토·quick

- [ ] **Step 1: 영상** — `tools/dev_ministry_fighter_reel.py --prelude climate:industry --out output/design/ministry-fighter-polish-20261125/rival-climate-industry-bolt --ffmpeg <ffmpeg>`와 `welfare:budget` 같은 방식, 몇 장을 직접 보고 상수를 맞춘다(말풍선 가림·눈 아픔이 없는지). 사용자에게 두 영상을 보낸다.
- [ ] **Step 2: 작업 기록** — `docs/work/2026-11-13-ministry-fighter.md` 끝에 '2026-11-25 맞수 가운데 번개' 절(의견·고른 방법·상수·영상 위치·시험 실행 ID).
- [ ] **Step 3: 검토** — 새 검토자(가장 좋은 모델) 한 명에게 브랜치 차이 검토, 중요 이상 고침.
- [ ] **Step 4: quick** — Run(Bash, 작업 폴더): `../../../.venv/Scripts/python.exe tools/verify.py quick --tests tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_sfx.py tests/test_ministry_fighter_prelude.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_match.py` / Expected: 통과, 실행 ID와 `output/harness/<run-id>/summary.md` 기록
- [ ] **Step 5: 커밋**(기록·조정값)
