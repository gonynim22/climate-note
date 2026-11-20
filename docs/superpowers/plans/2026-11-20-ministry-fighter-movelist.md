# 정부대전 기술표 C안 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 기술표를 '왼쪽 목록 + 고른 기술을 실제 대전 그림으로 되풀이하는 오른쪽 판'으로 바꾼다. 종류·막는 법 딱지와 키 모양 커맨드를 함께 보인다.

**Architecture:**
- Qt 없는 새 모듈 `ministry_fighter/movelist.py`가 두 가지를 계산한다.
  - 기술표 줄: 종류·딱지·설명
  - 시범 칸의 한 틱 모습: 시계만 받는 순수 함수
- `flow`는 커서·시범 시계를 들고, `screens`가 층(`hud.Layout`)을 짠다.
- 앱(`render.paint_layers`)과 체험판(`glue`·`template`)이 같은 층을 그린다.
- 시범 그림은 판 화면에 이미 펼친 대전 새 그림(`sheet_hd`)으로 그린다.

**Tech Stack:** Python 3.13, PySide6(앱 그리기만), pytest, Pyodide 체험판(JS 캔버스)

**Spec:** `docs/superpowers/specs/2026-11-20-ministry-fighter-movelist-design.md`

## Global Constraints

- 기술 자료(틱·피해·판정)와 균형은 바꾸지 않는다. 표시만 바꾼다.
- `movelist.py`·`screens.py`·`labels.py`·`hud.py`·`flow.py`는 Qt를 import하지 않는다(체험판이 그대로 쓴다).
- 화면 글은 `labels.py`에 둔다. 글자 크기는 5·6·8(그리고 `회수!` 9)만 쓰고, 배율 3~6에서 판 안에 든다.
- 화살표·아이콘은 글자가 아니라 상자(`hud.Box`) 조각이다. 게임 글꼴에 화살표가 없다(`render.FALLBACK_OK`). `×`·`·`는 글꼴에 있다.
- 종류는 강 판으로 가르고, 막는 법은 약·강 판의 `guard`를 모은다. 초필살기는 판이 하나다.
- 시범은 강 판·오른쪽 보기·상대 없음이고 초당 `FIGHT_TICK_RATE`(48)로 돈다. 애니메이션 효과를 끄면 멈춘 장이다.
- 기술표 동안 `Match`는 나아가지 않고 음악은 일시정지 그대로다.
- 이유·처리 없는 `except`/`pass`와 `random`은 쓰지 않는다. 주석·문서는 한국어다.
- 검사는 바꾼 파일의 시험(`pytest tests/<파일> -q`)으로 하고, 끝에 `tools/verify.py quick --tests <바꾼 시험들>`을 한 번 돌린다(정부대전 가벼운 검증 결정 2026-11-14).

## Review Focus

1. **기술표에 있는 동안 애니메이션 효과를 바꾸고 다시 보이기** (`show(False)`): 시범이 멈춘 장이 되고, 창 타이머가 서고, 판은 그대로다. → Task 3 `test_movelist_stops_when_motion_turns_off`
2. **오래 멈췄다 돌아온 창**(`catch_up`이 `MAX_CATCH_UP` 틱을 한꺼번에 돌림): 판 시계·체력·자리는 그대로이고 시범 시계만 돈다. → Task 3 `test_movelist_ticks_never_move_the_match`
3. **보스(진화 기획처·재경부)와 이름이 가장 긴 캐릭터의 모든 줄**이 배율 3~6에서 판 안에 든다. 커서 기본 줄만 보지 않는다. → Task 4 `test_every_movelist_row_fits_at_scales_3_to_6`
4. **포물선 탄·빠른 탄이 시범 칸을 벗어나는 순간**: 시범 칸 밖은 칠하지 않는다. → Task 4 `test_demo_items_are_clipped_to_the_demo_box`, Task 5 `test_paint_layers_clips_battle_figures`
5. **받아넘기기 초필살기(법무부)·붙잡기 초필살기(해수부)**: 초필살기 줄도 종류가 보인다. 시범에 받은·잡은 뒤 동작이 이어진다. → Task 1·2 시험

---

### Task 1: 기술표 줄 자료(종류·막는 법·설명)

**Files:**
- Create: `ministry_fighter/movelist.py`
- Modify: `ministry_fighter/labels.py`(새 글 상수)
- Test: `tests/test_ministry_fighter_movelist.py`

**Interfaces:**
- Produces:
  - `movelist.MOTIONS = ("qcf", "qcb", "charge_up", "super")`
  - `movelist.FAMILIES = {"shot": "attack", "rush": "attack", "hit": "attack", "grab": "grab", "counter": "counter"}`
  - `movelist.kind_of(move: Move) -> str`: `counter`·`grab`·`shot`·`rush`·`hit` 가운데 하나
  - `@dataclass(frozen=True) movelist.Entry`, 필드:
    - `motion: str`, `title: str`, `kind: str`, `family: str`
    - `tags: tuple`: 딱지 글, 순서대로
    - `text: str`: 종류 설명
    - `guard_text: str`: 막는 법 설명, 없으면 `""`
    - `move: str`: 시범할 강 판 동작 이름
    - `is_super: bool`
  - `movelist.entries(character: Character) -> tuple[Entry, ...]`: `MOTIONS` 차례로 가진 것만
- labels 새 상수:
  - `KIND_NAMES = {"shot": "날리기", "rush": "돌진", "hit": "치기", "grab": "붙잡기", "counter": "받아넘기기"}`
  - `KIND_TEXT`:
    - `shot`: `"멀리 날려 맞힌다 · 화면에 하나만"`
    - `arc`: `"포물선으로 던져 멀리서 맞힌다"`
    - `rush`: `"앞으로 달려들며 친다"`
    - `hit`: `"그 자리에서 크게 친다"`
    - `grab`: `"붙어서 잡아 던진다 · 막을 수 없다"`
    - `counter`: `"빛나는 동안 닿은 타격을 되받아친다"`
  - 딱지 글:
    - `TAG_LOW, TAG_HIGH, TAG_MIXED = "앉아 막기", "서서 막기", "아래·위 섞임"`
    - `TAG_GRAB, TAG_COUNTER, TAG_INVINCIBLE, TAG_SUPER = "못 막음", "탄은 못 받음", "무적", "기력 가득"`
  - `GUARD_TEXT = {TAG_LOW: "앉아서만 막힌다", TAG_HIGH: "서서만 막힌다", TAG_MIXED: "아래·위를 섞어 친다"}`
  - `SUPER_NAME, SUPER_TEXT = "초필살기", "기력이 가득일 때만"`

- [ ] **Step 1: 실패하는 시험 쓰기** (`edition = content.load_edition(content.data_folder())`, 보스는 `edition.fighters`)
  - `test_every_fighter_lists_specials_then_super`
    - 22명 모두 `[e.motion for e in entries(c)]`가 `MOTIONS` 가운데 가진 것을 그 차례로 낸다.
    - 마지막만 `is_super`다.
    - `title == c.command_names[motion]`이다.
  - `test_counters_and_grabs_are_named_from_the_data`
    - `kind == "counter"`: budget·justice·veterans·boss_budget의 qcb, justice의 super
    - `kind == "grab"`: foreign·unification qcf, ocean qcf·super
  - `test_kind_follows_the_heavy_version_shown_in_the_demo`
    - defense qcb, culture qcb, industry qcf, land qcb는 `"rush"`다.
    - 각 `move == c.commands[motion]["heavy"]`다.
  - `test_guard_tags_follow_both_versions`
    - agriculture qcf `tags[0] == TAG_MIXED`, `guard_text == "아래·위를 섞어 친다"`
    - education qcb `TAG_HIGH`, finance qcb `TAG_LOW`
    - foreign qcf `TAG_GRAB`, budget qcb `TAG_COUNTER`
  - `test_invincible_special_gets_a_tag_but_super_gets_meter`
    - climate charge_up `TAG_INVINCIBLE in tags`
    - 모든 super는 `tags[0] == TAG_SUPER`이고 `TAG_INVINCIBLE not in tags`다.
  - `test_arc_projectile_uses_the_arc_text`
    - finance qcf `text == KIND_TEXT["arc"]`, climate qcf `text == KIND_TEXT["shot"]`

- [ ] **Step 2: 시험이 실패하는지 확인**
  - Run: `D:/04_Project/GC/MyDesktopCalendar/.venv/Scripts/python.exe -m pytest tests/test_ministry_fighter_movelist.py -q`
  - Expected: `ModuleNotFoundError: movelist`

- [ ] **Step 3: `movelist.py` 구현**
  - `kind_of`의 차례: `counter is not None` → `"counter"`, `throw` → `"grab"`, `projectile is not None` → `"shot"`, `advance` → `"rush"`, 그 밖 → `"hit"`
  - 막는 법 딱지는 하나만 붙인다. 차례는 grab → `TAG_GRAB`, counter → `TAG_COUNTER`, 약·강 판 `guard` 집합에서 `any`·`none`을 뺀 뒤 low+high → MIXED, low → LOW, high → HIGH다.
  - 탄은 `projectile.guard`다.
  - 특수기 강 판 `invulnerable`이면 `TAG_INVINCIBLE`을 뒤에 붙인다. super는 `TAG_SUPER`를 맨 앞에 둔다.
  - `text`는 shot이고 `projectile.drop`이면 `KIND_TEXT["arc"]`다.

- [ ] **Step 4: 시험 통과 확인**(같은 명령, 전부 PASS)

- [ ] **Step 5: 커밋** `feat(ministry-fighter): 기술표 줄 자료(종류·막는 법 딱지·설명)`

### Task 2: 시범 칸 시간표

**Files:**
- Modify: `ministry_fighter/movelist.py`
- Test: `tests/test_ministry_fighter_movelist.py`

**Interfaces:**
- Consumes: `Entry` (Task 1)
- Produces:
  - `movelist.LEAD_TICKS, TAIL_TICKS, IDLE_FRAME_TICKS = 18, 30, 5`
  - `@dataclass(frozen=True) movelist.Shot`: `effect: str`, `frame: int`, `x: int`, `y: int`. 좌표는 시작 발 자리에서 앞(+)·위(+)로 잰 도트다.
  - `@dataclass(frozen=True) movelist.DemoFrame`:
    - `anim: str`, `frame: int`
    - `x: int`: 앞으로 나간 도트
    - `glow: bool`, `caught: bool`
    - `note: str`: `""`·`labels.DEMO_STANCE`·`labels.DEMO_CAUGHT`
    - `shots: tuple`
  - `movelist.demo_length(character, entry) -> int`
  - `movelist.demo(edition, character, entry, clock: int, motion: bool = True) -> DemoFrame`
- labels: `DEMO_STANCE, DEMO_CAUGHT = "받는 자세", "닿으면 되받아침"`

- [ ] **Step 1: 실패하는 시험 쓰기**
  - `test_demo_length_is_lead_move_after_and_tail`
    - climate qcf의 길이는 `18 + heavy.total + 30`이다.
    - budget qcb는 `18 + heavy.total + moves[counter.toss].total + 30`이다.
    - ocean qcf는 `18 + heavy.total + moves[heavy.toss].total + 30`이다.
  - `test_demo_is_a_pure_function_of_the_clock`: 모든 entry, clock 0..length+5에서 두 번 부른 값이 같고, `clock`과 `clock + length`가 같다.
  - `test_demo_plays_idle_then_the_move`
    - clock 0은 `anim == "idle"`이다.
    - clock 18은 `anim == heavy.anim`, `frame == heavy.frame_at(0)`이다.
    - clock `18 + t`의 frame은 `heavy.frame_at(t)`다.
  - `test_rush_moves_forward_with_the_advance_data`
    - industry qcf 끝 x는 `sum((last-first+1)*speed for first,last,speed in heavy.advance) // SUB`다. 이 값은 fighter.py와 같은 틱 규칙으로 잰다(move_tick 1부터 센다).
    - 다음 되풀이의 clock 0에서 x는 0이다.
  - `test_counter_glows_only_in_its_window_and_then_shows_caught`
    - budget qcb의 move tick t에서 `glow == (w0 <= t <= w1 and (t - w0) % 6 < 4)`다.
    - 받은 뒤 동작 동안 `caught`이고 `note == DEMO_CAUGHT`다. 받는 자세 동안 `note == DEMO_STANCE`다.
  - `test_shot_appears_at_its_tick_and_flies`
    - climate qcf: move tick `< at`이면 shots가 비어 있다. tick `at`에 `Shot.x == proj.x`, `y == proj.y`다.
    - 그 뒤 틱마다 x가 `proj.speed / SUB`씩 는다. 정수 도트는 `(proj.x*SUB + n*speed)//SUB`다.
    - finance qcf(포물선): n틱 뒤 `y*SUB`가 `proj.y*SUB + n*rise - drop*n*(n-1)//2`이고, 음수가 되면 사라진다.
  - `test_still_demo_when_motion_is_off`
    - `motion=False`면 clock과 상관없이 같은 값이다.
    - 장은 `heavy.frame_at(key)`다. key는 첫 타격 활성 시작 / 탄 `at` / 받는 창 첫 틱이다.
    - 받아넘기기는 `glow`다. 탄은 age 0의 탄 하나가 있다.

- [ ] **Step 2: 실패 확인**(같은 명령, `AttributeError: demo`)

- [ ] **Step 3: 구현**
  - 시간표: `[LEAD 서 있기] [강 판 total틱] [받은·잡은 뒤 동작 total틱(counter.toss·move.toss가 동작에 있을 때)] [TAIL 서 있기]`
  - 서 있기 장은 `(clock // IDLE_FRAME_TICKS) % len(idle 장)`이다. 장 수는 `character.sheet.animations["idle"]`에서 센다.
  - 탄 장은 `age // 4 % len(edition.effects.animations[effect])`다. 4는 `render.EFFECT_FRAME_TICKS`와 같은 값이다(Qt 의존을 피해 상수로 둔다).
  - 탄은 시범 칸 폭을 모르므로 `life`가 끝나거나 포물선이 땅 아래로 가면 뺀다. 칸 밖은 그리기가 자른다.

- [ ] **Step 4: 통과 확인**

- [ ] **Step 5: 커밋** `feat(ministry-fighter): 기술표 시범 시간표(순수 함수)`

### Task 3: 기술표 흐름(커서·시범 시계·움직임)

**Files:**
- Modify: `ministry_fighter/flow.py` (`animating`, `tick_rate`, `tick`, `show`, `_key_paused`의 기술표 진입, `_key_movelist`)
- Test: `tests/test_ministry_fighter_flow.py`(기존 `test_move_list_follows_the_fighter_now_on_screen`의 `animating` 기대값 고침 + 새 시험)

**Interfaces:**
- Consumes: `movelist.entries`
- Produces:
  - `Game.move_list() -> tuple[Entry, ...]`: 지금 판의 내 사람(`match.fighters[0].character`)의 줄이다. 판이 없으면 `()`다.
  - `Game.movelist_cursor: int`: 0은 `기본 조작`, i ≥ 1은 `move_list()[i-1]`다.
  - `Game.movelist_clock: int`

- [ ] **Step 1: 실패하는 시험 쓰기**(기존 `make`·`to_fight`·`press`·`choose` 도우미 사용)
  - `test_movelist_opens_on_the_first_special`: 기술표에 들어가면 `movelist_cursor == 1`, `movelist_clock == 0`이다.
  - `test_movelist_up_down_wraps_and_resets_the_demo`
    - down 네 번이면 cursor가 1→2→3→4→0이다. up이면 4다.
    - 고를 때마다 clock은 0이다. left·right·sub_light는 아무것도 바꾸지 않는다.
  - `test_movelist_back_keys_return_to_pause`: main_light·main_heavy·menu 각각 `mode == "paused"`가 된다.
  - `test_movelist_animates_at_fight_speed_when_motion_is_on`
    - show(True)이면 `animating`이고 `tick_rate == FIGHT_TICK_RATE`다.
    - tick 10번이면 `movelist_clock == 10`이다.
  - `test_movelist_ticks_never_move_the_match`
    - 기술표에서 `tick()`을 300번 돌려도 `match.tick`, 두 사람 `health`·`x`·`y`, `game.clock`이 그대로다(Review Focus 2).
  - `test_movelist_stops_when_motion_turns_off`
    - 기술표에서 `show(False)`면 `animating`이 거짓이다.
    - `tick()` 뒤에도 clock은 그대로다(Review Focus 1).
  - `test_hiding_in_movelist_keeps_the_cursor_and_restarts_the_demo`
    - 커서를 3에 두고 clock을 10만큼 돌린 뒤 `lose_focus(); hidden(); show(True)`를 한다.
    - mode는 movelist, cursor는 3, clock은 0이다.
  - 기존 시험 924줄은 `(game.mode, game.animating) == ("movelist", True)`로 고친다(`make`는 `show(True)`를 부른다. 아니면 `game.show(True)`를 먼저 부른다).

- [ ] **Step 2: 실패 확인** `pytest tests/test_ministry_fighter_flow.py -q -k movelist`

- [ ] **Step 3: 구현**
  - `animating`: `mode not in ("paused", "notice") and (mode != "movelist" or self._motion)`
  - `tick_rate`: `mode in ("fight", "movelist")`이면 FIGHT_TICK_RATE다.
  - `tick()`: `self.clock += 1` 앞에서 movelist면 `movelist_clock += 1` 하고 돌아간다.
  - 들어갈 때(`_key_paused`의 MENU_MOVES)는 cursor `1 if move_list() else 0`, clock 0이다.
  - `show()`: 맨 앞에서 movelist면 clock을 0으로 둔다.
  - `move_list_lines`는 Task 4에서 지운다(그때까지 screens가 쓴다).

- [ ] **Step 4: 통과 확인** `pytest tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_cues.py -q`

- [ ] **Step 5: 커밋** `feat(ministry-fighter): 기술표 커서·시범 시계·애니메이션 효과 따라 움직임`

### Task 4: 기술표 화면 배치(screens)와 층 요소(hud)

**Files:**
- Modify: `ministry_fighter/hud.py`
  - `Figure`에 기본값 필드를 더한다: `glow: bool = False`, `clip: tuple | None = None`, `battle: bool = False`
  - 새 `@dataclass(frozen=True) EffectCell(x: int, y: int, effect: str, frame: int, facing: int = 1, clip: tuple | None = None)`
  - `Layout`에 `effects: tuple = ()`
- Modify: `ministry_fighter/screens.py`: 기술표 절을 다시 쓴다. `_Layer`에 `effects` 목록·`effect()`·`bitmap()`을 더한다.
- Modify: `ministry_fighter/labels.py`
  - 지운다: `move_list_lines`, `_use`, `_has_counter`, `COUNTER_HELP`, `MOTION_GLYPHS`
  - `MOVES_FACING`은 `"오른쪽 볼 때"`로 바꾼다.
  - 더한다:
    - `MOVES_BASICS = "기본 조작"`, `MOVES_PICK = "고르기"`
    - `BASIC_BLOCK, BASIC_RUN, BASIC_BACK, BASIC_THROW, BASIC_NEAR = "막기", "달리기", "빠지기", "잡기", "붙어서"`
    - `BASIC_EX, BASIC_EX_TEXT = "강화판", "약·강 함께 · 기력 절반"`
    - `BASIC_LINK, BASIC_LINK_TEXT = "이어 넣기", "기본기 닿을 때 커맨드"`
    - `BASIC_POSTURES = "앉아서·점프해서 누르면 다른 기본기"`
    - `BUTTON_STRENGTHS, BUTTON_ANY, TIMES_TWO = "약·강", "단추", "×2"`
- Modify: `ministry_fighter/flow.py`(`move_list_lines` 지움), `ministry_fighter/window.py`(`move_list_lines` 지움)
- Test:
  - `tests/test_ministry_fighter_screens.py`: 434~436줄 고침, 새 시험
  - `tests/test_ministry_fighter_labels.py`: move_list_lines 시험 44~183줄을 지우거나 Task 1 시험으로 옮긴 것을 확인
  - `tests/test_ministry_fighter_window.py`: 219·323·760~794줄을 `screens.layers` 글이나 `game.move_list()`로 고침

**Interfaces:**
- Consumes: Task 1 `Entry`, Task 2 `demo`, Task 3 `move_list`·`movelist_cursor`·`movelist_clock`·`motion`
- Produces: 아래 상수와, 층의 `Figure(battle=True, clip=DEMO_BOX)`·`EffectCell`. Task 5·6이 이것을 그린다.
  - `LIST_PANEL, DETAIL_PANEL = (4, 3, 90, 120), (96, 3, 124, 120)`
  - `DEMO_BOX = (99, 6, 118, 54)`, `DEMO_FEET_Y = 54`, `DEMO_X, DEMO_RUSH_X = 135, 121`
  - `LIST_TOP, LIST_STEP = 32, 14`
  - 오른쪽 줄 y: 딱지 62, 이름 73(8도트), 커맨드 84, 설명 97(5도트), 막는 법·초필살 설명 104, 딱지 줄 111
- 배치(시안 C, spec '자리' 절):
  - 뒤는 `dim(PAUSE_ALPHA)`이다. 두 판은 `_Layer.panel`이다.
  - 왼쪽 판:
    - 제목 `MENU_MOVES` 8도트 GOLD (10, 6)
    - `MOVES_FACING` 5도트 MUTED 오른쪽 맞춤 (90, 8)
    - 대표색 막대 (10, 18, 2, 7)과 `labels.fighter_name` 6도트 (15, 18)
    - 줄 나누는 선 (6, 28, 86, 1) `PLATE_LIGHT`
    - 줄 i는 y = 32 + 14i다. 아이콘 칸은 (9, y, 9, 9) INK 위에 (10, y+1, 7, 7) 종류 색과 7×7 아이콘이고, 글은 6도트 (21, y+1)다.
    - 고른 줄은 띠 (6, y-2, 86, 13) PLATE_LIGHT + 왼쪽 금색 선 1도트 + GOLD 글이다.
    - 아래에 ↑·↓ 키 (10, 103)·(20, 103)과 `MOVES_PICK` 5도트 (32, 105), `MOVES_HINT` 5도트 (10, 114)를 둔다.
  - 오른쪽 판, 기술 줄:
    - 시범 칸 상자 `#1f2850`, 발 줄 1도트는 대표색 알파 200, 그 아래는 `#18203f`다.
    - 대전 그림은 `Figure(DEMO_X 또는 DEMO_RUSH_X + d.x, DEMO_FEET_Y, id, d.anim, d.frame, 1, glow=d.glow, clip=DEMO_BOX, battle=True)`다.
    - 탄은 `EffectCell(시작 x + s.x, DEMO_FEET_Y - s.y, …, clip=DEMO_BOX)`다.
    - `caught`면 `hud.TEXT_CAUGHT`를 `CAUGHT_PX` GOLD 외곽 INK로 (시작 x + 20, 8) 가운데에 둔다.
    - `note`가 있으면 5도트로 (214, 9) 오른쪽 맞춤에 둔다. 색은 caught면 GOLD, 아니면 GLOW다.
    - 딱지 줄: 초필살기면 금색 `SUPER_NAME` 칩(번개 아이콘)을 두고 2도트 띄워 종류 칩을 둔다.
    - 이름 8도트(초필살 GOLD), 커맨드 키, `text`(5도트 WHITE), 둘째 줄 `guard_text` 또는 초필살기면 `SUPER_TEXT`, 딱지들을 둔다.
  - 오른쪽 판, `기본 조작`:
    - 제목 8도트 GOLD (100, 7)
    - 단추 넷은 2×2(x 100·158, y 21·33)다. 키 글자는 `KEY_NAMES`, 이름은 `button_label`이다.
    - 막기·달리기·빠지기·잡기 줄은 y 47부터 12 간격이고 키는 x 132부터다.
    - 강화판 (100, 97)·설명 (132, 97), 이어 넣기 (100, 104)·설명 (132, 104), `BASIC_POSTURES` (100, 111), 모두 5도트다.
  - 키(9×9): INK 상자, 안 (x+1, y+1, 7, 7) PLATE_LIGHT, 아랫줄 (x+1, y+7, 7, 1) FACE_BG, 5×5 흰 화살표나 5도트 글자(`KEY_NAMES`)를 둔다.
    - 모으기는 ↓ 키 아래 (x, y+10, 9, 2) INK 위 (x+1, y+10, 6, 1) GOLD다.
    - 초필살기는 qcf 키 셋 뒤 `TIMES_TWO`(6도트 GOLD)다. 그다음 `+`(5도트)와 `BUTTON_STRENGTHS`/`BUTTON_ANY` 칩을 둔다.
  - 칩: 높이 9, INK 테 + 안쪽 색, 7×7 아이콘(1, 1), 글 5도트 (x+10, y+2)다.
    - 색: 공격 `#e2574c`, 잡기 `#9a6ad8`, 반격 `hud.GLOW`(글 INK), 초필살 GOLD(글 INK)
  - 딱지: 1도트 테가 딱지 색이고 안은 `#1f2850`, 글 5도트도 딱지 색이다.
    - 앉아 `#6fd3ff`, 서서 `#ffa94d`, 섞임 `#ff8fd0`, 못 막음 `#c9a6ff`, 탄은 못 받음 GLOW, 무적 WHITE, 기력 가득 GOLD
  - 그림 조각: 화살표 `r`·`dr` 5×5에서 회전·뒤집기로 여덟 방향을 만든다. 아이콘 `shot·rush·hit·grab·counter·bolt·pad` 7×7은 시안 `index.html`의 `BMP`를 그대로 쓴다.
    - 줄마다 이어진 칸을 한 상자로 합친다(`_Layer.bitmap(rows, x, y, color)`).

- [ ] **Step 1: 실패하는 시험 쓰기**(`more_states`의 `movelist_<id>`를 쓴다)
  - `test_movelist_shows_the_list_and_the_picked_detail`
    - climate 기술표 글에 `MENU_MOVES`, `MOVES_BASICS`, `command_names` 넷, `KIND_NAMES["shot"]`, `KIND_TEXT["shot"]`, `MOVES_HINT`가 있다.
    - 고른 줄 글은 GOLD다.
  - `test_movelist_basics_page`: cursor 0이면 `MOVES_BASICS` 제목이 GOLD 8도트이고 `BASIC_EX_TEXT`·`BASIC_LINK_TEXT`·`button_label` 넷이 있다.
  - `test_no_arrow_letters_are_drawn_in_the_movelist`: 기술표 층의 글 어디에도 `←↑→↓↘↙`가 없다.
  - `test_demo_figure_is_a_clipped_battle_figure`
    - 층의 `figures`가 정확히 하나다.
    - 그 `Figure`는 `battle`이고 `clip == DEMO_BOX`, `facing == 1`, 발 y가 `DEMO_FEET_Y`다.
  - `test_demo_items_are_clipped_to_the_demo_box`
    - finance qcf로 커서를 옮겨 탄이 나온 뒤 30틱 동안 본다.
    - 모든 `EffectCell.clip == DEMO_BOX`다(Review Focus 4).
  - `test_every_movelist_row_fits_at_scales_3_to_6`(Review Focus 3)
    - `edition.fighters` 22명마다 cursor를 0..len(move_list)로 옮긴다.
    - 각 줄에서 시범 시계를 받은 뒤 동작이 보이는 틱으로 둔다.
    - 그 `screens.layers`를 `_misfits(name, _all_layers(game), k)`로 k = 3~6마다 잰다.
  - 434~436줄 시험은 새 구조로 고친다. 기존 판 맞춤 시험(`test_every_screen_text_fits_its_panel_at_scales_3_to_6`)은 그대로 통과해야 한다.

- [ ] **Step 2: 실패 확인** `pytest tests/test_ministry_fighter_screens.py -q -k "movelist or fits"`

- [ ] **Step 3: 구현**: hud 필드·`EffectCell`·`Layout.effects`, `_Layer` 도우미, `_movelist` 새로 쓰기, labels 정리, `move_list_lines` 지우기.

- [ ] **Step 4: 통과 확인**
  - `pytest tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_labels.py tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_window.py tests/test_ministry_fighter_flow.py -q`
  - `test_every_game_string_is_in_the_font`(render 시험)도 이 단계에서 돌린다.

- [ ] **Step 5: 커밋** `feat(ministry-fighter): 기술표 C안 화면 배치(목록·시범 칸·딱지·키 모양)`

### Task 5: 앱 그리기(대전 새 그림·빛·자르기·탄)

**Files:**
- Modify: `ministry_fighter/render.py`
  - `paint_layers(..., sprites=None, battle=None)`: `battle`은 `ScenePainter`다.
  - `ScenePainter._usable_hd`를 공개 이름 `usable_hd`로 바꾼다(부르는 곳 함께).
  - `GamePainter`의 세 곳이 `battle=self.scene`을 넘긴다.
- Test: `tests/test_ministry_fighter_render.py`

**Interfaces:**
- Consumes: `hud.Figure.battle/glow/clip`, `hud.EffectCell`, `Layout.effects`
- 그리기 규칙:
  - `figure.battle`이고 `battle.usable_hd(id)`가 있으면 그 `HdAtlas.frame/place`로 그린다(`_fighter_scaled`와 같은 자리 식). 없으면 지금 길(메뉴 시트 → 옛 도트)이다.
  - `glow`면 `_paint_glow(painter, frame, left, top, k, None)`을 먼저 그린다.
  - `clip`이면 `painter.setClipRect`(도트×k)로 자른다.
  - `layout.effects`는 몸 그림 다음에 그린다. `battle.effects`(도트 Atlas)의 `frame(effect, frame, facing)`을 `upscale(…, k)` 해서 `(x − origin_x)·k, (y − origin_y)·k`에 clip 안으로 그린다.

- [ ] **Step 1: 실패하는 시험 쓰기**
  - `test_movelist_demo_uses_the_battle_sheet`: budget 기술표(qcb)를 k=3 `GamePainter(edition, hd=True).frame`로 그린다. 그동안 `ScenePainter.usable_hd`가 `"budget"`으로 불리고 `MenuSprites.figure`는 `special_review`로 불리지 않는다(감시 래퍼).
  - `test_counter_demo_paints_the_glow`
    - budget qcb의 받는 창 첫 틱(`movelist_clock = LEAD_TICKS + window[0]`)과 빛이 꺼진 틱의 그림을 비교한다.
    - 시범 칸 안에 `hud.GLOW` 색 화소가 앞 그림에만 있다.
  - `test_paint_layers_clips_battle_figures`(Review Focus 5 앱 쪽)
    - `Layout`에 시범 칸 밖으로 반쯤 나간 `Figure(battle=True, clip=(10, 10, 20, 20))`과 `EffectCell`을 넣고 빈 그림에 칠한다.
    - clip 밖 화소가 모두 투명이다.

- [ ] **Step 2: 실패 확인** `pytest tests/test_ministry_fighter_render.py -q -k "movelist or clips or glow"`

- [ ] **Step 3: 구현**(위 규칙)

- [ ] **Step 4: 통과 확인** `pytest tests/test_ministry_fighter_render.py tests/test_ministry_fighter_hd_menu.py tests/test_ministry_fighter_window.py -q`

- [ ] **Step 5: 커밋** `feat(ministry-fighter): 기술표 시범을 대전 새 그림·빛·자르기로 그리기`

### Task 6: 브라우저 체험판(추적 안 함)

**Files**(모두 `output/design/ministry-fighter-20261113/web/`, git 추적 안 함):
- `build_web.py`: `RULES`에 `"movelist.py"`를 넣는다(`screens.py` 앞).
- `glue.py` `_layout`:
  - `figures`에 `f.glow, list(f.clip) if f.clip else None, f.battle`을 더한다.
  - 새 `"effects": [[e.x, e.y, e.effect, e.frame, e.facing, list(e.clip) if e.clip else None] …]`를 넣는다.
- `template.html` `paintLayer`:
  - figures 구조 분해를 9개로 늘린다.
  - `battle`이면 `hdSheets[id]`를 먼저 쓴다(지금 `fineFigure`는 메뉴 시트를 먼저 본다).
  - `glow`면 `drawGlow`(water null)를 쓰고, `clip`이면 `ctx.save/clip`으로 자른다.
  - 몸 그림 뒤에 `layer.effects`를 `bigCell("effects", …)`로 clip 안에 그린다.

- [ ] **Step 1:** 위 세 파일을 고친다.
- [ ] **Step 2:** `sh output/design/ministry-fighter-20261113/web/rebuild_local.sh`를 돌린다. `touch_test.mjs` 통과와 `copied`·`total` 줄을 기록한다.
- [ ] **Step 3: 로컬 체험판 눈 확인**
  - `ministry-fighter-web` 미리보기(8765, `artifact/local.html#free=budget,climate`)에서 Esc → 기술표로 들어간다.
  - ↑↓로 줄이 바뀌는지, 시범·빛·`회수!`가 나오는지 본다. `#free=climate,budget`의 탄, `#free=ocean,climate`의 붙잡기 초필살기도 본다.
  - 창이 가려져 rAF가 안 돌면 `refresh(call("advance", n)); draw();`로 틱을 넘긴다.
  - 화면 사진을 남긴다.
- [ ] **Step 4:** 커밋 없음(추적 안 함). 확인 결과는 Task 7 작업 기록에 적는다.

### Task 7: 사진·문서·묶음 검사·최종 검토

**Files:**
- Modify: `docs/MINISTRY_FIGHTER.md`의 '화면에서 지키는 것'에 기술표 C안 한 항목을 넣는다.
  - 목록 + 시범, 강 판 기준 종류, 막는 법 딱지
  - 애니메이션 효과를 끄면 멈춘 장
  - 판·음악은 멈춤
- Modify: `docs/work/2026-11-13-ministry-fighter.md` 끝에 '기술표 C안' 절을 둔다. 실행 ID·사진 경로·체험판 확인·미룬 지적을 적는다.
- 사진: `tools/dev_ministry_fighter_reel.py --screens`(movelist.png)를 쓴다. 스크래치 `shoot_movelist.py`를 새 화면에 맞게 써서 budget·climate·justice·ocean·finance 기술표와 basics 줄을 배율 4로 찍어 `output/design/ministry-fighter-movelist-20261120/after/`에 둔다.

- [ ] **Step 1:** 사진을 찍고 눈으로 확인한다(겹침·넘침·빛·탄).
- [ ] **Step 2: 묶음 검사** `.\.venv\Scripts\python.exe tools/verify.py quick --tests tests/test_ministry_fighter_movelist.py tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_labels.py tests/test_ministry_fighter_window.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_cues.py`(메인 venv 경로로, 작업 폴더에서). 실행 ID와 `summary.md`를 기록한다.
- [ ] **Step 3: 최종 검토**
  - 새 눈 검토자(가장 높은 모델)에게 `git diff <설계 커밋>..HEAD`와 spec·plan을 준다. 치명·중요는 고치고 다시 검사한다. 사소한 것은 기록한다.
- [ ] **Step 4:** 문서·기록을 커밋한다 `docs(ministry-fighter): 기술표 C안 계약·작업 기록`. main 합치기·push·빌드는 하지 않는다(사용자 요청 때).
