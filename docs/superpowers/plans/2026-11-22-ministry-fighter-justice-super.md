# 법무부 초필살기 '치면서 받기' 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 「법 앞에 평등」을 받기만 하는 자세에서, 앞으로 미끄러져 저울로 치고 그 사이 닿는 타격은 받아넘기는 초필살기로 바꾼다.

**Architecture:** 엔진이 '받는 창'과 '타격'을 한 동작에 함께 허용한다. 받는 창이 있는 동작의 타격이 막히지 않고 맞으면 받아넘김과 같은 마무리(`super_toss`)로 잇는다. 컴퓨터의 받아넘기기 필살기 특례는 쓰는 캐릭터가 없어지므로 지운다. 그림은 `super`·`super_toss` 장면을 그대로 쓴다.

**Tech Stack:** Python 3.13, pytest. 도구: `tools/dev_ministry_fighter_balance.py`(승률 표), `tools/dev_ministry_fighter_combo.py`(`--strongest`).

**Spec:** `docs/superpowers/specs/2026-11-22-ministry-fighter-justice-super-design.md`

명령은 작업 폴더 `.claude/worktrees/ministry-fighter`의 Git Bash에서 `PY=/d/04_Project/GC/MyDesktopCalendar/.venv/Scripts/python.exe`로 실행한다.

## Global Constraints

- 새 그림 없음: `anim`은 `super`, 마무리는 `super_toss` 그대로. 법무부 장비는 저울·법전(대표 일러스트 규칙)
- 바꾸지 않음: 다른 캐릭터 자료, `special_scales_*`(공정한 저울질), 반짝 멈춤 `freeze: 36`, 기력 `cost: 100`
- 승률 기준(사용자): 대역 보통 16~48·어려움 8, 합계 40~60%, 최종 보스 24, 판 20초, 결승 `<`. 한 콤보 72 이하. 기준 밖이면 **법무부 `super`의 수치로만** 맞춘다
- 게임 저장 형식·일정 DB·설정 키를 바꾸지 않는다. `random` 대신 `secrets.choice`, `bare except` 금지, 문자열 변수·상수 이름 끝 `ip` 금지
- 검증은 '가볍게': 과제마다 바꾼 파일의 시험, 묶음 끝 `quick --tests` 한 번, 코드 검토 한 번. 검사가 도는 동안 추적 파일을 고치지 않는다
- `main`(`2912ba5`)은 건드리지 않고 push·빌드하지 않는다. 체험판은 로컬로만 묶는다(게시는 사용자 확인 뒤)

## Review Focus

- 이어 넣은 초필살기: 콤보 중 저울이 맞으면 30이 `combo_damage`로 줄어야 한다(받아넘긴 30은 줄지 않는다) → 과제 1 `test_justice_super_strike_is_scaled_in_a_combo`
- 저울로 KO: 마지막 타격 연출이 나오고 판이 끝나야 한다 → 과제 1 `test_justice_super_strike_can_ko`
- 벽 앞에서 맞힘: 넘긴 뒤 둘 다 무대 안이어야 한다 → 과제 1 `test_justice_super_strike_at_the_wall_stays_on_stage`
- 공중의 상대를 맞힘: 붙들렸다 떨어져 땅에서 다시 움직여야 한다 → 과제 1 `test_justice_super_strike_on_a_jumper_lands_them`

---

### Task 1: 받는 창과 타격을 함께 가진 동작, 새 「법 앞에 평등」 자료

**Files:**
- Modify: `ministry_fighter/content.py:636-645`(받는 동작 검사)
- Modify: `ministry_fighter/fighter.py:470-475`(`catching`)
- Modify: `ministry_fighter/match.py:350-375`(`_resolve_hits`의 막히지 않은 타격), `:412-438`(`_catch`)
- Modify: `ministry_fighter/data/2026/characters/justice.json:47`(`super`)
- Test: `tests/test_ministry_fighter_content.py:504-510, 858-860`, `tests/test_ministry_fighter_match.py:2725-2815`

**Interfaces:**
- Produces: 검사 문구 `"받는 동작은 탄을 쏘거나 잡지 않습니다"`(받는 창 + `hits`는 허용). `Fighter.catching()`은 이번 동작이 한 번이라도 닿았으면(`self.connected`가 비어 있지 않으면) False. `Match._toss(catcher: Fighter, caught: Fighter, damage: int) -> None`: `caught.take_throw(damage, toward=catcher.facing, hold=catcher.move.counter.hold or HELD_TICKS)` 뒤 `catcher.begin_toss(catcher.move.counter.toss)`. `_catch`와 새 타격 길이 함께 쓴다.
- 새 `super` 자료(정본):
  ```json
  "super": {"anim": "super", "ticks": [6, 10, 10, 16], "cost": 100, "freeze": 36, "invulnerable": [0, 12],
            "advance": [[6, 22, 48]],
            "hits": [{"active": [10, 22], "box": [8, 10, 22, 28], "damage": 30, "chip": 1, "guard": "any",
                      "hitstun": 24, "blockstun": 16, "push": 4}],
            "counter": {"window": [13, 22], "damage": 30, "toss": "super_toss", "hold": 24}}
  ```
  나가는 거리는 17틱 × 48 = 51도트(컴퓨터 `RUSH_GAP + 10` = 50과 맞춤). 받는 창은 무적 다음 틱(13)부터 타격 끝(22)까지다.

- [ ] **Step 1: 실패하는 시험 쓰기**

  `test_ministry_fighter_content.py`:
  - `test_counter_stance_has_no_hits`를 `test_counter_stance_does_not_shoot_or_grab`로 바꾼다. 매개변수는 `{"throw": True}`와 `{"projectile": <climate.json의 qcf 약 판 projectile 원본 사본>}`. 단언: `"동작 special_spin_light: 받는 동작은 탄을 쏘거나 잡지 않습니다" in _problems(copy)`.
  - `test_counter_stance_may_also_strike`: 같은 받는 자세에 `{"hits": [{"active": [3, 5], "box": [0, 0, 10, 10], "damage": 1, "guard": "any"}]}`를 더해도 `"special_spin_light: 받는 동작" not in _problems(copy)`.
  - `test_justice_joins_the_roster_with_its_moves`의 860째 줄을 바꾼다: `len(final.hits) == 1 and final.hits[0].damage == 30 and final.hits[0].chip == 1`, `final.invulnerable == (0, 12)`, `final.counter.window == (13, final.hits[0].active[1])`, `final.counter.damage == 30`, `final.advance`.

  `test_ministry_fighter_match.py`(법무부 시험 묶음, 2725째 줄 근처):
  - `test_justice_super_strike_tosses_an_idle_opponent`: 기력 100 법무부가 gap 40에서 `SUPER_INPUT`, 상대는 가만히. 단언: 상대 `FULL - 30`, 법무부 `FULL`, 법무부가 `super_toss`를 거쳤고 `game.caught is None`(받아넘김이 아니다).
  - `test_justice_super_blocked_costs_only_chip`: 상대가 뒤로 막고 있다. 단언: 상대 `FULL - 1`, `super_toss`를 거치지 않음, 막힌 틱 뒤 동작이 끝날 때까지 `me.catching()`이 한 번도 True가 아님.
  - `test_justice_super_strike_is_scaled_in_a_combo`: 저울이 닿기 전에 `game.combos[0], game._combo_moves[0], game._combo_source[0] = 1, 1, ("move", 0, -1)`로 콤보 한 동작을 세워 둔다. 단언: 상대가 잃은 체력 == `combo_damage(30, 2)`.
  - `test_justice_super_strike_can_ko`: 상대 체력 10에서 맞힘. 단언: 상대 체력 0, 이후 300틱 안에 `game.phase`가 겨루기에서 바뀐다.
  - `test_justice_super_strike_at_the_wall_stays_on_stage`: 상대가 벽에 붙은 자리에서 맞힘. 단언: 200틱 동안 두 캐릭터 `x`가 `WALL * SUB` ~ `(STAGE_W - WALL) * SUB` 안.
  - `test_justice_super_strike_on_a_jumper_lands_them`: 상대가 앞으로 뛰어 저울 타격 틱(10~22)에 공중에 있게 맞춘다. 단언: 상대 `FULL - 30`, 200틱 안에 `grounded()`이고 다시 `actionable()`.
  - 기존 받아넘김 시험 셋은 '받아넘김'을 `game.caught is not None`으로 가려 다시 맞춘다:
    `test_justice_super_catches_a_strike_after_the_freeze`(상대 강의 첫 타격이 13~22틱에 닿게 누르는 틱을 맞춘다, 단언 `caught`·법무부 `FULL`·상대 `FULL - 30`, 좌우 같음),
    `test_justice_super_stops_the_rest_of_a_caught_super`(국방부 첫 타격이 받는 창에 닿게 맞춘다, 단언은 그대로 + `caught`),
    `test_justice_super_does_not_catch_grabs_or_shots`(잡기·만선 귀항·바람이 `me.catching()`이 True인 틱에 닿게 맞추고, 단언 `game.caught is None`·법무부 체력 < `FULL`).
  - `test_justice_super_whiffs_with_a_long_recovery`의 단언을 바꾼다: `final.counter.window[0] == final.invulnerable[1] + 1` 그리고 `final.total - 1 - final.counter.window[1] >= 16`. 상대를 gap 120에 두고 헛치면 상대 `FULL`·`super_toss` 없음.

- [ ] **Step 2: 실패 확인**

  Run: `"$PY" -m pytest tests/test_ministry_fighter_content.py tests/test_ministry_fighter_match.py -k "counter_stance or justice" -q`
  Expected: 새 시험·바꾼 시험이 FAIL(자료가 아직 받는 자세뿐이고, 검사가 타격을 막는다)

- [ ] **Step 3: 구현**

  - `content.py`: 받는 창이 있으면 `projectile`·`throw`만 막고 문구를 위 Interfaces대로. 무적과 받는 창이 겹치면 막는 검사는 그대로.
  - `fighter.py` `catching()`: 창 안이고 `not self.connected`일 때만 True.
  - `match.py`: `_toss`를 만들어 `_catch`가 쓴다. `_resolve_hits`의 잡기가 아닌 타격에서 `attacker.move.counter is not None and not blocked`이면 `dealt = combo_damage(hit.damage, self._count(side, source))`를 계산하고 `take_hit` 대신 `self._toss(attacker, defender, dealt)`를 부른다. 그 타격은 `last=True`, `strong=True`로 `_impact`하고 소리는 `"counter"`·`"crash"`(받아넘겼을 때와 같다). 벽 되밀림은 더하지 않는다.
  - `justice.json`: `super`를 Interfaces의 자료로 바꾼다.

- [ ] **Step 4: 통과 확인**

  Run: `"$PY" -m pytest tests/test_ministry_fighter_content.py tests/test_ministry_fighter_match.py tests/test_ministry_fighter_fighter.py tests/test_ministry_fighter_hud.py -q`
  Expected: PASS

- [ ] **Step 5: 커밋**

  ```bash
  git add ministry_fighter/content.py ministry_fighter/fighter.py ministry_fighter/match.py ministry_fighter/data/2026/characters/justice.json tests/test_ministry_fighter_content.py tests/test_ministry_fighter_match.py
  git commit -m "feat(ministry-fighter): 법 앞에 평등을 치면서 받기로 — 받는 창과 타격을 한 동작에"
  ```

### Task 2: 컴퓨터가 다른 돌진 초필살기처럼 쓴다

**Files:**
- Modify: `ministry_fighter/cpu.py:222`(`_Kit.counter_super`), `:261-263`(`_kit`), `:805-813`(`_super_now`), `:852-870`(`_air_counter_input`), `:872-890`(`_counter_input`)
- Test: `tests/test_ministry_fighter_cpu.py:1271-1364`, `:1473` 근처

**Interfaces:**
- Consumes: 과제 1의 `super`(hits가 있는 받는 동작)
- Produces: `_Kit(normals, roles, shot_super, grab_super)`(필드 `counter_super` 없음). `_super_now`는 탄이면 어디서든, 붙잡기면 잡는 거리, 그 밖은 `gap <= RUSH_GAP + 10`.

- [ ] **Step 1: 실패하는 시험 쓰기**

  - 지운다: `_counter_supers_chosen`, `test_cpu_saves_a_counter_super_for_an_incoming_strike`, `test_a_full_meter_justice_computer_keeps_its_counter_super`, `test_a_full_meter_counter_super_waits_for_an_approaching_jump`.
  - 그대로 둔다: `test_a_normal_justice_computer_counters_in_real_matches`(공정한 저울질).
  - 새로 `test_a_full_meter_justice_computer_rushes_with_its_super`: 씨앗 0~5, 보통, `Dummy("stand")`, `place(game, 40, 50)`, 900틱 동안 `super`·`super_toss`가 아니면 기력 100으로 채운다. 단언: `super`를 시작한 횟수 > 0, 시작한 틱마다 둘 사이 거리(도트) ≤ `cpu.RUSH_GAP + 10`.
  - 새로 `test_justice_kit_has_no_counter_super_path`: `not hasattr(cpu._kit(edition.characters["justice"]), "counter_super")`, `Cpu._super_now(None, kit, None, cpu.RUSH_GAP + 10)`가 True.

- [ ] **Step 2: 실패 확인**

  Run: `"$PY" -m pytest tests/test_ministry_fighter_cpu.py -k "justice" -q`
  Expected: 새 두 시험 FAIL

- [ ] **Step 3: 구현**: `counter_super` 필드와 세 곳의 그 분기를 지운다. 받아넘기기(`role == "counter"`) 특수기 읽기는 그대로다.

- [ ] **Step 4: 통과 확인**

  Run: `"$PY" -m pytest tests/test_ministry_fighter_cpu.py -k "justice or counter or super" -q`
  Expected: PASS

- [ ] **Step 5: 커밋**: `cpu.py`·`test_ministry_fighter_cpu.py`, 메시지 `feat(ministry-fighter): 법무부 컴퓨터가 초필살기를 돌진 거리에서 쓴다`

### Task 3: 기술표에 '돌진'으로, 새 설명

**Files:**
- Modify: `ministry_fighter/movelist.py:35-42`(`kind_of`), `:80-82`(설명 고르기)
- Modify: `ministry_fighter/labels.py:67-69`(`KIND_TEXT`)
- Test: `tests/test_ministry_fighter_movelist.py:33-40`

**Interfaces:**
- Produces: `kind_of(move)`는 받는 창이 있어도 `hits`가 있으면 받아넘기기가 아니라 `"rush"`(앞으로 나감) 또는 `"hit"`. `labels.KIND_TEXT["rush_counter"] = "달려들며 치고 닿으면 받아친다"`. `_entry`는 종류가 `rush`이고 `heavy.counter`가 있으면 이 설명을 쓴다. 시범 칸(받는 자세 글·빛·마무리)은 `move.counter`로 가르므로 그대로다.

- [ ] **Step 1: 실패하는 시험 쓰기**: `test_counters_and_grabs_are_named_from_the_data`의 받아넘기기 집합에서 `("justice", "super")`를 뺀다. 새 `test_justice_super_is_listed_as_a_rush_that_catches`: 법무부 `super` 줄의 `kind == "rush"`, `family == "attack"`, `text == labels.KIND_TEXT["rush_counter"]`, `tags == (labels.TAG_SUPER,)`.
- [ ] **Step 2: 실패 확인**: `"$PY" -m pytest tests/test_ministry_fighter_movelist.py -q` → 두 시험 FAIL
- [ ] **Step 3: 구현**: 위 Interfaces대로.
- [ ] **Step 4: 통과 확인**: `"$PY" -m pytest tests/test_ministry_fighter_movelist.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_screens.py -q` → PASS(설명 글이 오른쪽 판 폭에 드는 기존 시험 포함)
- [ ] **Step 5: 커밋**: `movelist.py`·`labels.py`·`test_ministry_fighter_movelist.py`, 메시지 `feat(ministry-fighter): 기술표에 법 앞에 평등을 돌진으로`

### Task 4: 승률·콤보 다시 재기, 문서

**Files:**
- Modify(기준 밖일 때만): `ministry_fighter/data/2026/characters/justice.json`의 `super`
- Modify: `docs/superpowers/specs/2026-11-12-ministry-fighter-design.md`(356째 줄 5묶음 법무부 설명 끝, 16절 결정 기록 끝 줄), `docs/work/2026-11-13-ministry-fighter.md`(끝에 새 절)

- [ ] **Step 1: 승률 시험**

  Run: `"$PY" -m pytest tests/test_ministry_fighter_cpu.py -k "masher_beats_easy or every_character_is_even or bosses_sit_in or rounds_mostly_end_by_ko or final_is_a_little_stronger" -q`(약 6분)
  Expected: PASS. 실패하면 `"$PY" tools/dev_ministry_fighter_balance.py`로 법무부 줄을 보고 `super`의 피해(둘 다 같은 값)·`advance` 속도·마지막 장 틱만 고쳐 다시 돌린다. 고친 수치와 전·후 숫자를 작업 기록에 남긴다.

- [ ] **Step 2: 콤보·대회 어림**

  Run: `"$PY" -m pytest tests/test_ministry_fighter_combo.py tests/test_ministry_fighter_tools.py -k "strongest_known or tournament" -q`
  Expected: PASS. 법무부 가장 센 콤보가 바뀌어 실패하면 `"$PY" tools/dev_ministry_fighter_combo.py --strongest`(넓이 8)로 다시 찾고, 72 이하일 때만 기록을 고친다. 넘으면 Step 1처럼 `super` 피해를 낮춘다.

- [ ] **Step 3: 문서**: 설계 356째 줄 법무부 설명 끝에 "→ 2026-11-22 치면서 받기로 바꿈([짧은 설계](2026-11-22-ministry-fighter-justice-super-design.md))", 16절 표 끝에 `| 2026-11-22 | **법무부 초필살기**: 24판을 해 본 뒤 "기 모아서 발동했는데 1초 반짝, 공격도 아니고 상대 공격을 가정해야 해 어렵다" → 세 길 가운데 **치면서 받기**(추천안), 짧은 설계 "승인" |`. 작업 기록 끝에 `## 2026-11-22 법무부 초필살기 치면서 받기` 절(한 것·커밋·바꾼 수치·숫자·검증 실행 ID).

- [ ] **Step 4: 커밋**: 바꾼 자료(있으면)·두 문서, 메시지 `docs(ministry-fighter): 법무부 초필살기 승률·콤보 다시 재기 기록`

### Task 5: 묶음 끝 검증, 검토, 체험판

- [ ] **Step 1: quick**

  Run: `"$PY" tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py`(약 18분, 도는 동안 추적 파일을 고치지 않는다)
  Expected: `passed`, 실행 ID와 `output/harness/<run-id>/summary.md`를 작업 기록에

- [ ] **Step 2: 코드 검토**: 새 검토자(opus)에게 과제 1~4 범위(설계 문서 포함)를 맡긴다. 치명·중요는 고치고 해당 시험을 다시 돌린 뒤 Step 1을 다시 실행한다.

- [ ] **Step 3: 체험판 로컬 묶기**: `bash output/design/ministry-fighter-20261113/web/rebuild_local.sh` 뒤 launch `ministry-fighter-web-8767`로 열어 콘솔 오류 0, 법무부 초필살기가 나가 맞고 넘기는지 확인한다. 게시하지 않는다.

- [ ] **Step 4: 기록·커밋**: 작업 기록에 quick·검토·체험판 결과와 '사용자 확인 목록'(손맛, 컴퓨터가 쓰는 빈도, 바뀐 수치)을 적고 커밋한다. 사용자에게 체험판 25판 게시 여부를 묻는다.
