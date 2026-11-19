# 정부대전 받아넘기기 표시 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 받아넘기기의 받는 창 동안 캐릭터 둘레가 금빛으로 깜빡이고, 받으면 받은 쪽 머리 위에 금색 '회수!'가 1초 뜨며, 기술표가 받아넘기기를 한 줄로 설명한다. 대전 규칙은 그대로다.

**Architecture:** 규칙 쪽(`match`)은 받은 순간만 그리기용으로 적는다(`super_finish`와 같은 방식). '빛나는가'와 '회수!' 글은 Qt를 쓰지 않는 `hud`가 정하고, 앱 그리기(`render`, 녹화 도구가 같이 씀)와 브라우저 체험판(`glue.py`·`template.html`)이 같은 판단을 쓴다. 기술표 줄은 `labels`가 자료에서 만든다.

**Tech Stack:** Python 3.13, PySide6(QImage·QPainter), pytest, numpy(그리기 시험), 체험판 Pyodide + 캔버스 JS.

**Spec:** [docs/superpowers/specs/2026-11-19-ministry-fighter-counter-cue-design.md](../specs/2026-11-19-ministry-fighter-counter-cue-design.md)

## Global Constraints

- 작업 폴더 `.claude/worktrees/ministry-fighter`(브랜치 `ministry-fighter`), Python은 `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`(아래 `PY`). 앱 모듈을 import하는 스크립트는 `LOCALAPPDATA`를 합성 폴더로.
- 자료(틱·받는 창·피해)·판정·컴퓨터 판단을 바꾸지 않는다. 판정·컴퓨터·균형 시험이 그대로 통과해야 한다.
- 빛 조건은 `Fighter.catching()`이 참인 틱만. 빛 색 `#ffec96`, 둘레 1도트(여덟 방향), 창 첫 틱부터 **4틱 켬·2틱 끔**, 애니메이션 효과 끔(`motion=False`)이면 창 동안 늘 켬. 캐릭터 밑에 깐다. 128 새 그림·옛 도트 둘 다.
- '회수!': 금색(`hud.GOLD`)·먹 테두리(`hud.INK`) 9도트, 60틱. 처음 6틱 동안 3도트 떠오르고 마지막 12틱 동안 옅어진다. `motion=False`면 그 자리에 가만히(떠오름·옅어짐 없음). 판이 끝났거나(`phase == "over"`) 초필살기 컷인이 보이는 틱이면 숨긴다.
- 기술표 줄 글은 정확히 `받아넘기기 — 몸이 빛날 때 닿은 타격을 되받아친다`. 받아넘기기가 있는 캐릭터(기획처·법무부·보훈부·최종 보스 기획처)에만. 꼬리표 `(받아넘기기)`는 그대로.
- 받을 때의 기존 효과(`block_puff`·멈춤, 필살기 받기의 마무리 별·터짐)는 그대로.
- 검증은 '가볍게': 과제마다 바꾼 파일의 시험, 끝에 게임 시험 **전부**(`tests/test_ministry_fighter_*.py`)로 `quick` 한 번. 커밋은 경로를 지정해 `git add`(작업 폴더에 다른 세션의 추적 안 된 문서가 있다). 커밋 꼬리 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. push·main 병합 없음.

## Review Focus

1. **빛나는 동안 탄에 맞기**: 탄은 받지 못하므로 맞는 순간 빛이 꺼져야 한다(빛이 남으면 '받는 중'으로 거짓 안내) → 과제 2 시험 `test_a_shot_ends_the_counter_glow`.
2. **벽 앞에서 받기**: '회수!'가 화면 밖으로 잘리지 않는다 → 과제 1 시험 `test_caught_text_stays_inside_the_screen`.
3. **연습 판에서 연달아 받기**: 새로 받으면 '회수!'가 처음부터 다시 뜬다(앞 글의 옅어지는 끝을 잇지 않는다) → 과제 1 시험 `test_a_new_catch_restarts_the_caught_text`.
4. **오른쪽(왼쪽을 보는) 사람의 빛**: 뒤집힌 그림 둘레에 붙는다 → 과제 2 시험 `test_glow_hugs_a_fighter_facing_left`.
5. **강가(물) 무대**: 수면 아래 몸 둘레에는 빛을 그리지 않는다 → 과제 2 시험 `test_glow_is_not_drawn_under_the_water`.

---

### Task 1: 받은 순간 기록과 '회수!' 글

**Files:**
- Modify: `ministry_fighter/match.py` (머리 설명 '초필살기' 줄 뒤, `__init__`의 `super_finish` 뒤, `_catch`)
- Modify: `ministry_fighter/hud.py` (문구 상수 31~34줄 근처, 시간 상수 52~59줄 근처, `Hud.layout`, 새 함수 `_caught_texts`)
- Test: `tests/test_ministry_fighter_match.py`(4단계 받아넘기기 절), `tests/test_ministry_fighter_hud.py`

**Interfaces:**
- Produces: `Match.caught: tuple | None` — `(틱, 받은 사람 번호 0|1, 받은 사람 x 도트)`, 받을 때마다 덮어쓴다. `hud.TEXT_CAUGHT = "회수!"`, `hud.CAUGHT_TICKS = 60`, `hud.CAUGHT_RISE_TICKS, hud.CAUGHT_RISE = 6, 3`, `hud.CAUGHT_FADE = 12`, `hud.CAUGHT_Y = 62`(글 위 끝 = `GROUND_Y − CAUGHT_Y`), `hud.CAUGHT_PX = 9`, `hud.CAUGHT_MARGIN = 16`(글 가운데 x는 `[16, VIEW_W − 16]` 안). `hud._caught_texts(match, motion: bool) -> list[Text]`.

- [ ] **Step 1: 실패하는 시험을 쓴다**

`test_ministry_fighter_match.py`(4단계 절, `_counter_game`·`_both`·`QCB_LIGHT`·`until` 사용):

```python
def test_counter_records_who_caught_for_drawing(climate):
    """받은 순간(틱·받은 사람·x)을 그리기용으로 적는다. 규칙에는 쓰지 않는다."""
    game = _counter_game(climate, climate)
    left, right = game.fighters
    assert game.caught is None
    _both(game, (NEUTRAL, NEUTRAL, tap(5, "main_heavy")), QCB_LIGHT)
    until(game, lambda: left.state == "held", limit=20)
    assert game.caught == (game.tick, 1, right.x // SUB)
```

`test_ministry_fighter_hud.py`(`game` 고정 함수 그대로. `game.caught`를 직접 적어 배치만 본다):

```python
def caught_texts(game, motion=True):
    return [t for t in hud.Hud().layout(game, motion=motion).texts if t.text == hud.TEXT_CAUGHT]

def middle(game):                                  # 두 사람 가운데(무대 x 도트): 화면 안쪽 자리
    a, b = game.fighters
    return (a.x + b.x) // (2 * SUB)

def test_caught_text_floats_over_the_catcher_for_one_second(game):
    at = middle(game)
    game.caught = (game.tick, 1, at)
    first, = caught_texts(game)
    assert (first.x, first.y, first.px, first.color, first.outline, first.align) == (
        at - hud.stage_camera(game), GROUND_Y - hud.CAUGHT_Y, 9, hud.GOLD, hud.INK, "center")
    game.caught = (game.tick - 6, 1, at)
    assert caught_texts(game)[0].y == GROUND_Y - hud.CAUGHT_Y - 3
    game.caught = (game.tick - 59, 1, at)
    assert caught_texts(game)[0].alpha < 255
    game.caught = (game.tick - 60, 1, at)
    assert caught_texts(game) == []

def test_caught_text_stays_still_without_motion(game):
    seen = set()
    for age in (0, 6, 30, 59):
        game.caught = (game.tick - age, 1, middle(game))
        text, = caught_texts(game, motion=False)
        seen.add((text.y, text.alpha))
    assert seen == {(GROUND_Y - hud.CAUGHT_Y, 255)}

def test_caught_text_hides_for_results_and_the_cutin(game):
    game.caught = (game.tick, 1, middle(game))
    game.super_from = (0, game.tick, 36)          # 컷인이 보이는 틱
    assert caught_texts(game) == []
    game.super_from = None
    game.phase, game.result, game.reason, game.over_tick = "over", "right", "ko", game.tick   # 받아서 판이 끝났다
    assert caught_texts(game) == []

def test_caught_text_stays_inside_the_screen(game):            # Review Focus 2
    for x in (0, STAGE_W):
        game.caught = (game.tick, 0, x)
        text, = caught_texts(game)
        assert hud.CAUGHT_MARGIN <= text.x <= VIEW_W - hud.CAUGHT_MARGIN

def test_a_new_catch_restarts_the_caught_text(game):           # Review Focus 3
    game.caught = (game.tick - 59, 1, middle(game))
    fading, = caught_texts(game)
    game.caught = (game.tick, 1, middle(game))
    fresh, = caught_texts(game)
    assert fading.alpha < 255 == fresh.alpha
```

(`GROUND_Y`·`SUB`는 `ministry_fighter.view_math`에서 import를 더한다.)

- [ ] **Step 2: 실패를 본다** — `PY -m pytest tests/test_ministry_fighter_match.py tests/test_ministry_fighter_hud.py -q -k "caught or catch"` → FAIL(`caught` 속성·`TEXT_CAUGHT` 없음).

- [ ] **Step 3: `match.py`** — `__init__`에 `self.caught: tuple | None = None   # (틱, 받은 사람 번호, x 도트): 마지막 받아넘기기(그리기용)`, `_catch`에서 `self.caught = (self.tick, self.fighters.index(defender), defender.x // SUB)`(돌아서기 뒤, 그 틱의 자리). 머리 설명에 한 줄: 받아넘기기는 받은 순간(`caught`)을 적고 그리기(hud '회수!')만 쓴다.

- [ ] **Step 4: `hud.py`** — 위 상수와 `_caught_texts(match, motion)`. 나이 `age = match.tick − caught[0]`가 `0 ≤ age < CAUGHT_TICKS`일 때만, 숨김 조건은 Global Constraints. x는 `caught[2] − stage_camera(match, motion)`를 `[CAUGHT_MARGIN, VIEW_W − CAUGHT_MARGIN]`로 자른다. 떠오름 `min(age, CAUGHT_RISE_TICKS) * CAUGHT_RISE // CAUGHT_RISE_TICKS`, 옅어짐은 `age ≥ CAUGHT_TICKS − CAUGHT_FADE`부터 `round(255 * (CAUGHT_TICKS − age) / CAUGHT_FADE)`(motion이면). `Hud.layout`에서 `texts += _caught_texts(match, motion)`를 `_result_texts` 앞에 둔다.

- [ ] **Step 5: 통과를 본다** — Step 2 명령 → PASS. 이어서 `PY -m pytest tests/test_ministry_fighter_match.py tests/test_ministry_fighter_hud.py -q` → 전부 통과.

- [ ] **Step 6: 커밋** — `git add ministry_fighter/match.py ministry_fighter/hud.py tests/test_ministry_fighter_match.py tests/test_ministry_fighter_hud.py` → `feat: 정부대전 받아넘기기로 받으면 '회수!'`.

### Task 2: 받는 창 빛 판단과 앱 그리기

**Files:**
- Modify: `ministry_fighter/hud.py` (`stage_camera` 근처에 `counter_glow`, 상수)
- Modify: `ministry_fighter/render.py` (`silhouette` 근처에 `glow_outline`, `ScenePainter._fighter`·`_fighter_scaled`)
- Test: `tests/test_ministry_fighter_hud.py`, `tests/test_ministry_fighter_render.py`, `tests/test_ministry_fighter_match.py`

**Interfaces:**
- Consumes: `Fighter.catching()`, `Fighter.move.counter.window`, `Fighter.move_tick`.
- Produces: `hud.GLOW = "#ffec96"`, `hud.GLOW_ON, hud.GLOW_OFF = 4, 2`, `hud.counter_glow(fighter, motion: bool = True) -> bool`(창 안이고 `not motion` 또는 `(move_tick − window[0]) % (GLOW_ON + GLOW_OFF) < GLOW_ON`). `render.glow_outline(frame: QImage, unit: int) -> QImage` — 크기 `(w + 2·unit, h + 2·unit)`, `silhouette(frame, hud.GLOW)`를 여덟 방향으로 `unit`씩 민 합(가운데 자리는 비워 두지 않아도 된다: 캐릭터가 위에 그려진다). 그리기는 `hud.counter_glow`를 **모듈 이름으로** 부른다(시험이 바꿔 끼운다).

- [ ] **Step 1: 실패하는 시험을 쓴다**

`test_ministry_fighter_hud.py`(실제 기획처, `↓↙← + 약` = `(hold(2), hold(1), tap(4, "main_light"))`. `from ministry_fighter.inputs import InputFrame, hold, tap`를 더한다):

```python
def test_counter_glow_follows_the_window_and_blinks(edition):
    game = Match(edition.characters["budget"], edition.characters["climate"], intro=False)
    me = game.fighters[0]
    for frame in (hold(2), hold(1), tap(4, "main_light")):
        game.step(frame, InputFrame())
    first, last = me.move.counter.window
    seen, still = {}, {}
    while me.move is not None and me.move.counter is not None:
        seen[me.move_tick] = hud.counter_glow(me)
        still[me.move_tick] = hud.counter_glow(me, motion=False)
        game.step(InputFrame(), InputFrame())
    assert not seen.get(first - 1, False) and not seen.get(last + 1, False)
    assert [seen[t] for t in range(first, first + 6)] == [True] * 4 + [False] * 2
    assert all(still[t] for t in range(first, last + 1))
    assert not any(still[t] for t in still if not first <= t <= last)
```

`test_ministry_fighter_match.py`(Review Focus 1, `test_counter_does_not_catch_projectiles_or_throws`의 'shot' 준비를 그대로 쓴다):

```python
def test_a_shot_ends_the_counter_glow(climate):
    ...  # 같은 준비로 탄이 다가오는 동안 받는 자세
    assert hud.counter_glow(right, motion=False)        # 창이 열려 빛난다
    until(game, lambda: right.health < FULL, limit=60)
    assert not hud.counter_glow(right, motion=False)    # 맞으면 바로 꺼진다
```

`test_ministry_fighter_render.py`(`rgb`·`color`·`render.screen_x` 사용. 받는 자세 판은 위 hud 시험처럼 기획처에게 `↓↙← + 약`을 넣고 `me.move_tick == window[0]`까지 진행하는 도우미 `_budget_in_window(edition, *, flip=False, arena=None)`를 둔다. `flip`이면 기획처를 오른쪽에 둔다):

```python
def glow_pixels(image) -> int:
    return int(np.all(rgb(image) == color(hud.GLOW), axis=2).sum())

@pytest.mark.parametrize("hd", [True, False])
def test_counter_window_paints_a_gold_outline(edition, hd, monkeypatch):
    game = _budget_in_window(edition)
    scene = render.ScenePainter(edition, hd=hd)
    lit = scene.paint_scaled(game, 3)
    monkeypatch.setattr(hud, "counter_glow", lambda fighter, motion=True: False)
    plain = scene.paint_scaled(game, 3)
    assert glow_pixels(lit) > 50 and glow_pixels(plain) == 0

def test_glow_leaves_frames_outside_the_window_alone(edition, monkeypatch):
    game = Match(edition.characters["budget"], edition.characters["climate"], intro=False)   # 서 있기
    scene = render.ScenePainter(edition, hd=True)
    before = rgb(scene.paint_scaled(game, 3))
    monkeypatch.setattr(hud, "counter_glow", lambda fighter, motion=True: False)
    assert np.array_equal(before, rgb(scene.paint_scaled(game, 3)))

def test_glow_hugs_a_fighter_facing_left(edition):            # Review Focus 4
    game = _budget_in_window(edition, flip=True)                # 기획처가 오른쪽(왼쪽을 본다)
    scene = render.ScenePainter(edition, hd=True)
    image = rgb(scene.paint_scaled(game, 3))
    fighter, atlas = game.fighters[1], scene.hd_atlas("budget")
    frame = atlas.frame(fighter.anim, fighter.anim_frame, fighter.facing, 3)
    left, _top = atlas.place(render.screen_x(game, fighter.x), GROUND_Y - fighter.y // SUB, fighter.facing, 3)
    xs = np.flatnonzero(np.all(image == color(hud.GLOW), axis=2).any(axis=0))
    assert xs.size and left - 3 <= xs.min() and xs.max() < left + frame.width() + 3

def test_glow_is_not_drawn_under_the_water(edition):          # Review Focus 5
    game = _budget_in_window(edition)
    image = rgb(render.ScenePainter(edition, hd=True).paint_scaled(game, 3, arena="river"))
    surface = (GROUND_Y - edition.arenas["river"].wade.depth) * 3
    assert np.all(image[:surface] == color(hud.GLOW), axis=2).sum() > 0
    assert np.all(image[surface:] == color(hud.GLOW), axis=2).sum() == 0
```

(빛 색과 같은 화소가 무대에 원래 있어 0이 되지 않으면, 같은 판을 `counter_glow`를 끈 그림과 뺀 차이로 잰다.)

- [ ] **Step 2: 실패를 본다** — `PY -m pytest tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_match.py -q -k "glow"` → FAIL(`counter_glow`·`GLOW` 없음).

- [ ] **Step 3: `hud.counter_glow`와 상수** — Interfaces대로.

- [ ] **Step 4: `render.glow_outline`과 두 그리기 길** — `_fighter`(도트 판, unit 1)와 `_fighter_scaled`(새 그림은 `fine.frame(...)`·`fine.place(...)`, 옛 도트는 k배, unit = k)에서 `hud.counter_glow(fighter, motion)`이 참이면 캐릭터를 그리기 전에 `glow_outline(frame, unit)`을 `(left − unit, top − unit)`에 그린다. 물 무대(`wade`가 있으면)는 수면 줄 `(GROUND_Y − wade.depth) * unit` 위로 자른다(`painter.save()`·`setClipRect`·`restore()`). 그 뒤 캐릭터는 지금 그대로(`drawImage` 또는 `wade_fighter`).

- [ ] **Step 5: 통과를 본다** — Step 2 명령 → PASS. 이어서 `PY -m pytest tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_match.py -q` → 전부 통과.

- [ ] **Step 6: 커밋** — `git add ministry_fighter/hud.py ministry_fighter/render.py tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_match.py` → `feat: 정부대전 받아넘기기 받는 창 동안 몸 테두리 금빛`.

### Task 3: 기술표 받아넘기기 설명 줄

**Files:**
- Modify: `ministry_fighter/labels.py` (`move_list_lines`, 새 상수)
- Test: `tests/test_ministry_fighter_labels.py`, `tests/test_ministry_fighter_window.py`

**Interfaces:**
- Produces: `labels.COUNTER_HELP = "받아넘기기 — 몸이 빛날 때 닿은 타격을 되받아친다"`. `move_list_lines`는 받아넘기기가 있으면(특수기 셋·필살기의 약 판 가운데 `counter`가 있는 것) 특수기 줄들 바로 뒤, `강화판` 줄 앞에 이 줄을 한 번 넣는다.

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
# test_ministry_fighter_labels.py
@pytest.mark.parametrize("ident", ["budget", "justice", "veterans", "boss_budget"])
def test_counter_fighters_explain_the_counter_once(ident):
    lines = labels.move_list_lines(content.load_edition(DATA).characters[ident])
    assert lines.count(labels.COUNTER_HELP) == 1
    assert lines[lines.index(labels.COUNTER_HELP) + 1].startswith("강화판 — ")

@pytest.mark.parametrize("ident", ["climate", "ocean", "foreign"])
def test_other_fighters_have_no_counter_line(ident):
    assert labels.COUNTER_HELP not in labels.move_list_lines(content.load_edition(DATA).characters[ident])

# test_ministry_fighter_window.py — 기존 11줄 배치 시험(330줄 근처)과 같은 검사를 기획처로
def test_a_counter_fighters_move_list_fits_between_title_and_hint(make):
    win = fighting(make(player="budget"))
    ...  # 멈춤 → 기술표, texts = screens.layers(win.game)[0].texts
    assert len(lines) == 12
    assert lines[-1].y + lines[-1].px <= hint.y
```

(폭은 기존 `test_every_move_list_line_fits_the_screen`이 모든 캐릭터를 본다.)

- [ ] **Step 2: 실패를 본다** — `PY -m pytest tests/test_ministry_fighter_labels.py tests/test_ministry_fighter_window.py -q -k "counter"` → FAIL.
- [ ] **Step 3: 구현** — Interfaces대로(`_use`처럼 약 판 자료로 가른다).
- [ ] **Step 4: 통과를 본다** — `PY -m pytest tests/test_ministry_fighter_labels.py tests/test_ministry_fighter_window.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_flow.py -q` → 전부 통과(폭 시험 포함).
- [ ] **Step 5: 커밋** — `git add ministry_fighter/labels.py tests/test_ministry_fighter_labels.py tests/test_ministry_fighter_window.py` → `feat: 정부대전 기술표에 받아넘기기 설명 줄`.

### Task 4: 브라우저 체험판에 같은 빛

**Files (추적 안 함, 커밋 없음):**
- Modify: `output/design/ministry-fighter-20261113/web/glue.py` (`snapshot`의 `fighters` 사전)
- Modify: `output/design/ministry-fighter-20261113/web/template.html` (`drawFightersBig`)

**Interfaces:**
- Consumes: `hud.counter_glow(fighter, True)`(체험판은 늘 움직임 켬, `stage_camera(match, True)`와 같다), `hud.GLOW`.
- Produces: `fighters[i].glow: bool`. '회수!'는 `HUD.layout`의 글로 이미 넘어간다(고칠 것 없음).

- [ ] **Step 1: `glue.py`** — `fighters` 사전에 `"glow": hud.counter_glow(f, True)`.
- [ ] **Step 2: `template.html`** — `drawFightersBig`에서 `f.glow`면 캐릭터를 그리기 전에, 같은 `source`·자르기·뒤집기로 그린 그림을 오프스크린 캔버스에서 `source-in`으로 `#ffec96`(상수 `GLOW`, 앱 `hud.GLOW`와 같다고 주석)으로 칠해 여덟 방향 `k`화소씩 밀어 그린다. 물 무대면 수면 줄 `(GROUND_Y − water.depth) * k` 위로 `ctx.rect` 자르기. (모든 캐릭터에 새 그림이 있어 작은 도트 판 길은 고치지 않는다.)
- [ ] **Step 3: 확인** — `build_web.py`로 로컬 페이지를 다시 만들고 내장 브라우저로 연다. `javascript_tool`로 glue의 `start_free("budget", "climate")` 뒤 `key_down`/`key_up`으로 ↓↙←+Z를 넣고 받는 창 틱까지 `advance`한 화면을 찍어 금빛 테두리를 본다. 콘솔 오류 0. 결과(찍은 그림 경로)를 작업 기록에 적는다. 체험판 아티팩트는 다시 올리지 않는다(사용자가 원할 때).

### Task 5: 문서·확인 사진·묶음 검사·최종 검토

**Files:**
- Modify: `docs/MINISTRY_FIGHTER.md` ('화면에서 지키는 것' 절, 컷인 줄 뒤)
- Modify: `docs/work/2026-11-13-ministry-fighter.md` (끝에 절 하나)
- Modify: `docs/superpowers/specs/2026-11-19-ministry-fighter-counter-cue-design.md` (상태 줄)
- Create(추적 안 함): `output/design/ministry-fighter-counter-cue-20261119/after.py`·`after.png`

- [ ] **Step 1: 확인 사진·영상** — 사진: `mock.py`의 판 만들기를 그대로 쓰되 시안 덧그림 없이 실제 그리기로: 받는 창 켬 틱·끔 틱·받은 뒤 3틱·30틱·강가 무대 받는 창, 배율 3 → `after.png`. 영상: 보통 기획처 컴퓨터가 처음 30초 안에 한 번 넘게 받는 씨앗을 먼저 찾고(`match.caught`가 바뀌는 틱을 세는 짧은 스크립트), `PY tools/dev_ministry_fighter_reel.py --match --cpu normal --left budget --right climate --seed <S> --hd --seconds 30 --out output/design/ministry-fighter-counter-cue-20261119/match --ffmpeg D:\04_Project\GC\MyDesktopCalendar\output\design\showreel-20261013\tools\node_modules\ffmpeg-static\ffmpeg.exe` → `match/match.mp4`. 둘 다 사용자에게 보낸다(SendUserFile).
- [ ] **Step 2: 문서** — 계약에 한 줄: 받아넘기기의 받는 창(`catching`) 동안 몸 둘레 1도트 `#ffec96` 빛 4틱 켬·2틱 끔(애니메이션 효과 끔이면 켜 둠, 물 무대는 수면 위만), 받으면 받은 쪽 머리 위 금색 '회수!' 60틱(컷인·결과 때 숨김), 기술표 설명 줄. 작업 기록 절: 왜(의견 ⑤·사용자 말), 잰 값(100번에 1~7번), 사용자 결정, 커밋, 실행 ID, 남은 수동 확인. 설계 상태 줄을 '구현'으로.
- [ ] **Step 3: 묶음 검사** — `PY tools/verify.py quick --tests` 뒤에 `tests/test_ministry_fighter_*.py` 전부(PowerShell이면 `(Get-ChildItem tests/test_ministry_fighter_*.py).FullName`) → `output/harness/<run-id>/summary.md` 통과. 실행 ID를 작업 기록에.
- [ ] **Step 4: 커밋** — `git add docs/MINISTRY_FIGHTER.md docs/work/2026-11-13-ministry-fighter.md docs/superpowers/specs/2026-11-19-ministry-fighter-counter-cue-design.md` → `docs: 정부대전 받아넘기기 표시 기록`.
- [ ] **Step 5: 최종 검토** — 새 눈 검토자 하나(가장 좋은 모델)가 이 계획의 커밋 범위를 설계와 Review Focus에 비춰 본다. 치명·중요는 고치고 다시 시험, 사소는 작업 기록에 남긴다.
