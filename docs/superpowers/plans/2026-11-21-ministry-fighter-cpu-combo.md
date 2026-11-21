# 정부대전 콤보 셋째 묶음(컴퓨터 콤보) 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 컴퓨터 상대가 난이도마다 단계적으로 콤보를 쓴다. 쉬움은 안 쓰고, 보통은 가끔 약 → 강 → 끝 특수기, 어려움은 22명의 보기 콤보(올려치기 공중 콤보)까지 쓴다. 단계마다 맞았는지 보고, 막히거나 빗나가면 멈춘다.

**Architecture:** 캐릭터마다 끝 특수기·짧은 꼴·단계별 누르는 틱을 담은 작은 표 `ministry_fighter/cpu_combo.py`를 새로 두고, 콤보 재기 도구가 그 표를 읽고 다시 찍는다. `cpu.Cpu`에 콤보 진행 상태(`_combo`)를 더한다. 이 상태는 도구의 `play()`와 같은 순서로 장을 낸다: 기다림 → 단계 입력 → 맞음 확인. 콤보가 진행되는 동안에는 평소 판단(`_next`)을 건너뛴다. 맞았는지는 `match.combos[side]`가 올랐는지로 바로 안다.

**Tech Stack:** Python 3.13, pytest, `tools/verify.py`.

**Spec:** [콤보·공중 콤보 설계](../specs/2026-11-20-ministry-fighter-combo-design.md) 14절(셋째 묶음), 문맥은 4.1~4.6·7·12·13절.

## Global Constraints

- 작업 폴더는 `.claude/worktrees/ministry-fighter`(브랜치 `ministry-fighter`). 파이썬은 `../../../.venv/Scripts/python.exe -X utf8`(Git Bash). 작업 폴더에 `.venv` 없음.
- 기존 동작의 틱·피해·범위, 띄우는 세기·다시 뜨는 표·피해 보정, 캐릭터 자료 JSON, `match.py`·`fighter.py`·`inputs.py`의 규칙, 저장·소리·설정은 바꾸지 않는다(설계 14.3).
- 컴퓨터는 사람이 낼 수 있는 입력으로만 친다. 올려치기는 →↓→ + 강이고, 끝 특수기는 강 판(`("main_heavy",)`) 하나다. 강화판·초필살기로 바꾸지 않는다.
- 쉬움은 콤보를 일부러 쓰지 않는다. 쉬움·보통은 올려치기를 내지 않는다. 결승 팀 보정(`boosted`)은 0인 확률을 올리지 않는다.
- 확률이 0인 난이도는 주사위를 굴리지 않는다(쉬움의 씨앗 결과가 그대로여야 한다).
- 보안 점검 규칙: `random` import 금지(주사위는 주입한 `dice.randbelow`만), 문자열 변수·상수 이름 끝에 `ip` 금지, `bare except`·이유 없는 `except/pass` 금지.
- 게임 코드는 `tools/`를 import하지 않는다. 도구가 게임 표를 import한다.
- 균형 시험이 한계를 넘으면 넘은 한계만 임시로 넓히고, 실측값·이유를 시험 설명과 작업 기록에 적는다(사용자 결정 2026-11-21, 설계 14.4). 콤보 확률을 거의 0으로 내려서 맞추지 않는다.
- 빌드·main 합치기·push·체험판 게시는 사용자가 요청할 때만 한다. 묶음 `quick`은 혼자 백그라운드로 돌리고, 도는 동안 추적 파일을 고치지 않는다.

## Review Focus

1. 구석(벽 앞)에서 시작한 콤보: 되밀림이 달라 중간 단계가 빗나간다. 컴퓨터는 멈추고 곧 평소대로 움직여야 한다(콤보 상태에 갇히지 않음). Task 3의 `test_hard_route_stops_cleanly_at_the_wall`.
2. 첫 약이 상대 공격과 맞바뀜(서로 맞음): 컴퓨터가 맞는 중이면 콤보를 버려야 한다. 일어선 뒤 남은 단계를 누르면 안 된다. Task 2의 `test_combo_is_dropped_when_the_cpu_gets_hit`.
3. 콤보 도중 KO·시간 끝·다음 사람(3대3): 콤보 상태가 다음 판으로 넘어가면 안 된다. Task 2의 `test_combo_state_does_not_leak_into_the_next_match`.
4. 기력 가득에서 어려움 공중 콤보: 올려치기 →↓→ 뒤의 끝 특수기 ↓↘→ 가 초필살기로 읽히면 안 된다(설계 12.3). 콤보가 같은 단계·같은 콤보 수로 끝나야 한다. Task 3의 `test_hard_route_with_full_meter_is_the_same_route`.
5. 키·몸이 다른 상대(같은 캐릭터 표로 잰 틱): 중간에 끊기면 멈추고, 엉뚱한 기술이 새지 않아야 한다. Task 3의 `test_hard_route_against_other_bodies_never_strays`와 작업 기록의 끝까지 간 비율.

---

### Task 1: 콤보 순서표 `cpu_combo.py`와 도구 연결

**Files:**
- Create: `ministry_fighter/cpu_combo.py`
- Modify: `tools/dev_ministry_fighter_combo.py`(`SPECIAL`·`SHORT`·`EARLY`·`example`을 표에서, `--table` 출력)
- Test: `tests/test_ministry_fighter_combo.py`

**Interfaces:**
- Produces(모두 `ministry_fighter.cpu_combo`):
  - 단계 상수: `LIGHT = ("normal", "stand_main_light")`, `SUB_LIGHT = ("normal", "stand_sub_light")`, `HEAVY = ("normal", "stand_main_heavy")`, `LAUNCH_STEP = ("launch",)`. 단계 꼴은 도구와 같다: `("normal", 동작)` · `("launch",)` · `("command", 커맨드, 단추들)`.
  - `ENDER: dict[str, str]`: 지금 도구 `SPECIAL` 22명 값 그대로. `SHORT: frozenset[str]`: `{"finance", "unification", "veterans", "culture"}`.
  - `def ender_step(who: str) -> tuple`: `("command", ENDER[who], ("main_heavy",))`.
  - `def route(who: str, launch: tuple = LAUNCH_STEP) -> tuple`: 지금 도구 `example()`과 같다. `(LIGHT, SUB_LIGHT, launch, LIGHT, HEAVY, ender_step)`이고, `SHORT`는 `HEAVY`를 뺀다.
  - `def chain(who: str) -> tuple`: `(LIGHT, HEAVY, ender_step(who))`.
  - `CHAIN_DELAYS = (0, 2, 0)`(보통, 22명 공통. 계획 전 실측에서 22명 모두 세 단계가 맞았다).
  - `ROUTE_DELAYS: dict[str, tuple]`(어려움. 단계마다 '앞 단계가 맞은 뒤 기다리는 틱', 도구 `_search`의 가운데 값. 첫 칸은 0). 계획 전 실측값:
    - 기획처·과기·법무·행안·농식품·산업·기후·국토·해수: `(0, 6, 3, 33, 9, 4)`
    - 교육: `(0, 6, 3, 33, 9, 5)`, 외교: `(0, 6, 3, 34, 12, 4)`, 국방: `(0, 6, 3, 33, 15, 5)`, 복지: `(0, 6, 3, 35, 12, 7)`, 고용: `(0, 6, 3, 34, 12, 7)`, 성평등: `(0, 6, 3, 35, 9, 4)`, 중기: `(0, 6, 3, 33, 8, 4)`
    - 진화 재경·진화 기획처: `(0, 6, 3, 29, 14, 4)`
    - 짧은 꼴: 재경 `(0, 6, 3, 33, 11)`, 통일 `(0, 6, 3, 35, 9)`, 보훈 `(0, 6, 3, 35, 8)`, 문체 `(0, 6, 3, 34, 8)`
- 도구는 `SPECIAL = cpu_combo.ENDER`, `SHORT = cpu_combo.SHORT`, `EARLY = cpu_combo.LAUNCH_STEP`, `example(who, launch=EARLY) = cpu_combo.route(who, launch)`로 바뀐다. 다른 이름은 그대로다. `--table`은 22명의 `_search(...)[1]`을 `ROUTE_DELAYS` 꼴로 출력한다.

- [ ] **Step 1: 시험** — `tests/test_ministry_fighter_combo.py`에 더한다(`from ministry_fighter import cpu_combo`).

```python
def test_cpu_tables_cover_every_fighter(edition):
    assert set(cpu_combo.ENDER) == set(cpu_combo.ROUTE_DELAYS) == set(edition.fighters) == set(combo.WHO)
    for who in combo.WHO:
        assert len(cpu_combo.ROUTE_DELAYS[who]) == len(cpu_combo.route(who)) and cpu_combo.ROUTE_DELAYS[who][0] == 0
    assert combo.SPECIAL is cpu_combo.ENDER and combo.example("climate") == cpu_combo.route("climate")

@pytest.mark.parametrize("who", WHO)
def test_cpu_route_delays_land_the_whole_route(edition, who):
    character = edition.fighters[who]
    run = combo.play(character, cpu_combo.route(who), cpu_combo.ROUTE_DELAYS[who])
    assert run.landed == len(cpu_combo.route(who))

@pytest.mark.parametrize("who", WHO)
def test_cpu_chain_lands_for_everyone(edition, who):
    run = combo.play(edition.fighters[who], cpu_combo.chain(who), cpu_combo.CHAIN_DELAYS)
    assert run.landed == 3
```

- [ ] **Step 2: 돌려 실패 확인** — `../../../.venv/Scripts/python.exe -X utf8 -m pytest tests/test_ministry_fighter_combo.py -q -k "cpu_"`을 돌린다. 기대: `ModuleNotFoundError: ministry_fighter.cpu_combo`로 실패.
- [ ] **Step 3: 구현** — `cpu_combo.py`(모듈 설명: 표의 뜻, 값은 도구 `--table`로 다시 찍는다, 캐릭터 자료·숫자를 바꾸면 이 시험이 알린다)와 도구를 고친다. 도구의 `SPECIAL`·`SHORT` 정의와 그 설명 줄은 표로 옮긴다.
- [ ] **Step 4: 콤보 시험 전부 통과** — `../../../.venv/Scripts/python.exe -X utf8 -m pytest tests/test_ministry_fighter_combo.py -q` → 통과(기존 2 xfail 그대로). 이어서 `--table`을 한 번 돌려 출력이 `ROUTE_DELAYS`와 같은지 본다.
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 컴퓨터 콤보 순서표(cpu_combo)와 도구 연결`.

### Task 2: 콤보 진행과 보통의 사슬

**Files:**
- Modify: `ministry_fighter/cpu.py`
- Test: `tests/test_ministry_fighter_cpu.py`

**Interfaces:**
- Consumes: `cpu_combo.chain(who)`, `cpu_combo.CHAIN_DELAYS`, `cpu_combo.LIGHT`.
- Produces:
  - `Level`에 끝 칸 두 개(기본값 0): `chain: int`(땅 기본기로 칠 때 사슬 콤보로 칠 확률 %), `route: int`(어려움 공중 콤보 확률 %, Task 3). `LEVELS`: 쉬움 `chain=0, route=0`, 보통 `chain=25, route=0`, 어려움 `chain=25, route=50`(시작값).
  - `boosted`: `chain`·`route`도 `more()`로 올린다. 다만 0이면 0으로 둔다.
  - `@dataclass class _Combo`: 단계(`steps`), 기다림(`delays`), 지금 단계 번호, 그 단계의 진행(기다림·입력·지켜봄), 입력을 시작할 때의 콤보 수. 속은 만드는 사람이 정한다.
  - `Cpu._combo: _Combo | None`. `reset()`에서 `None`, `_frame`의 `phase != "fight" or me.state in LOCKED` 갈래에서도 `None`.
  - `Cpu._combo_frame(match, side) -> InputFrame | None`: 진행 중인 콤보의 이번 장. 콤보가 끝났으면(다 맞음·빗나감·막힘·내가 맞음) `_combo`를 `None`으로 두고 `None`을 돌려준다. 그때 그 틱은 평소 판단으로 간다.
- 진행 규칙(도구 `play()`와 같은 차례. 시험이 도구 결과와 같은지 본다):
  1. 단계 `i`: `delays[i]`틱 동안 중립을 낸다.
  2. 단계 입력(도구 `_frames`와 같은 장)을 한 틱에 한 장씩 낸다. 누르는 장은 `_mark(모양, 장들)`로 표시한다. 모양은 기본기 단계면 `"chain"`, 올려치기는 `content.LAUNCH`, 끝 특수기는 그 커맨드다.
  3. 지켜보기는 최대 `SETTLE`(70)틱이다. 맞음은 그 단계 동작이 나왔고, `match.combos[side]`가 입력 전보다 크고, `i > 0`이면 입력 전 콤보 수 > 0일 때다. 맞으면 다음 단계로 간다. 동작이 끝났는데 맞지 않았거나(`me.move is None and match.freeze == 0`) 지켜보기가 다 되면 끝낸다.
  4. 내가 `NEUTRAL + ("attack",)` 밖의 상태(맞음·막음 등)가 되면 끝낸다.
- `_frame`: `_seen`에 넣은 뒤 `_combo`가 있으면 `_combo_frame`을 먼저 쓴다. 그 틱에는 `_next`·위협 판단을 하지 않는다.
- `frame`: 콤보 장 가운데 누르지 않는 장은 `_not_forward_down`·`_no_stray_command`를 건너뛴다. 누르는 장은 `_no_stray_command`를 거친다. 거르개가 단추를 떼면 콤보를 끝낸다. 콤보 장에서도 `_direction`과 `_ahead` 셈은 그대로 갱신한다.
- `_no_stray_command`의 누르는 장 갈래: 고른 모양이 `"chain"`이고 `special_next`가 `None`이면, 지금 동작이 이어 넣을 수 있는 기본기일 때(지금 `combo` 조건) 남긴다. 그 밖은 지금 규칙 그대로다.
- 시작: `_decide`의 `if reachable and self._chance(level.attack):` 바로 안, 특수기 굴리기보다 앞이다. 조건은 상대가 떠 있지 않음(`not airborne`)과 `stand_main_light`가 `reachable` 안에 있음이다. 그때 `level.route > 0`이면 `route`를 먼저 굴리고(Task 3), 아니면 `level.chain > 0`일 때 `chain`을 굴린다. 맞으면 `_combo`를 세운다. 첫 장은 그 틱의 `_combo_frame`이다(`_decide`가 빈 계획을 돌려주지 않게 맞물린다).

- 어려움에 지금 있는 '닿은 기본기 → 특수기 이어 넣기'(`Level.combo`·`COMBO_CHANCE`, 맞았는지 보지 않음)는 콤보로 치지 않을 때 그대로 둔다(설계 14.4).

- [ ] **Step 1: 시험** — 도우미 셋을 이 파일에 둔다(Task 3도 쓴다. `from tools import dev_ministry_fighter_combo as combo`, `from ministry_fighter import cpu_combo`, `WHO = list(combo.WHO)`).
  - `_combo_level(monkeypatch, name, **kw)`: `monkeypatch.setitem(cpu.LEVELS, name, replace(cpu.LEVELS[name], reaction=0, attack=100, special=0, rest=(300, 300), **kw))`.
  - `_touching(character, side=0, meter=(0, 0)) -> Match`: `Match(character, character, intro=False, meter=meter)`. `place(game, 150, 14)`처럼 맞닿게 세우는데, `side=1`이면 자리를 맞바꿔 컴퓨터가 오른쪽에서 왼쪽을 친다.
  - `_run_until_settled(game, players, side=0, ticks=400) -> tuple[int, int]`: `ticks`틱 돌린다(판이 끝나면 멈춤). (컴퓨터 자리 `game.combo_marks[side]`의 가장 큰 콤보 수, 맞은 쪽이 잃은 체력)을 돌려준다.
  - 상대는 `Dummy("stand")`이다.

```python
@pytest.mark.parametrize("who", WHO)          # combo.WHO
def test_normal_cpu_chains_light_heavy_ender(edition, who, monkeypatch):
    _combo_level(monkeypatch, "normal", chain=100)
    expected = combo.play(edition.fighters[who], cpu_combo.chain(who), cpu_combo.CHAIN_DELAYS, tail=90)
    game = _touching(edition.fighters[who]); players = (Cpu("normal", SeededDice(0)), Dummy("stand"))
    peak = _run_until_settled(game, players)       # 콤보 수 최대·잃은 체력
    assert peak == (expected.hits, expected.damage)

def test_normal_cpu_mirror_is_the_same(edition, monkeypatch):   # 기후부·국방부, 오른쪽 자리에서도 같은 (수, 피해)
    ...

def test_easy_cpu_never_combos_on_purpose():
    assert cpu.LEVELS["easy"].chain == cpu.LEVELS["easy"].route == 0 and cpu.LEVELS["normal"].route == 0
    assert cpu.boosted(cpu.LEVELS["easy"]).chain == cpu.boosted(cpu.LEVELS["easy"]).route == 0
    assert cpu.boosted(cpu.LEVELS["normal"]).route == 0

def test_blocked_first_light_does_not_chain(edition, monkeypatch):
    # 상대 Dummy("block") 또는 내내 ↙ 를 쥔 Script: 첫 약이 막히면 강을 누르지 않는다(컴퓨터 쪽 강 동작 0번)
    ...

def test_combo_is_dropped_when_the_cpu_gets_hit(edition, monkeypatch):
    # 상대 Script: 컴퓨터가 첫 약을 내는 틱에 상대도 빠른 약 → 서로 맞음. 그 뒤 컴퓨터의 _combo는 None,
    # 일어선 뒤 60틱 동안 stand_main_heavy가 사슬로 나오지 않는다
    ...

def test_combo_state_does_not_leak_into_the_next_match(edition, monkeypatch):
    # 콤보 도중 상대 체력을 1로 두어 KO → 같은 Cpu로 새 Match 첫 틱에 _combo is None, 첫 장은 평소 판단
    ...
```

  기존 `test_cpu_never_launches`의 매개는 `["easy", "normal"]`으로 좁힌다(어려움은 Task 3에서 따로 본다).
- [ ] **Step 2: 돌려 실패 확인** — `../../../.venv/Scripts/python.exe -X utf8 -m pytest tests/test_ministry_fighter_cpu.py -q -k "chain or combo"`. 기대: `Level`에 `chain`이 없어 실패.
- [ ] **Step 3: 구현** — 위 Interfaces대로 한다. 모듈 설명(맨 위 독스트링)에서 "올려치기는 고르지 않는다" 줄을 고쳐 콤보 규칙 한 단락을 넣는다(맞았는지는 콤보 수로 바로 안다, 보통 사슬, 어려움 순서표, 막히면 멈춤).
- [ ] **Step 4: 컴퓨터 시험 전부 통과** — `../../../.venv/Scripts/python.exe -X utf8 -m pytest tests/test_ministry_fighter_cpu.py -q -k "not masher and not boss and not band and not pair"`. 기존 시험이 씨앗 값만 바뀌어 실패하면(보통·어려움은 주사위를 한 번 더 굴린다) 이유를 커밋 메시지와 작업 기록에 적고 값을 고친다. 행동이 바뀐 실패면 원인을 찾는다.
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 컴퓨터 콤보 진행과 보통의 사슬`.

### Task 3: 어려움의 공중 콤보(보기 콤보 순서)

**Files:**
- Modify: `ministry_fighter/cpu.py`
- Test: `tests/test_ministry_fighter_cpu.py`

**Interfaces:**
- Consumes: Task 2의 `_Combo`·`_combo_frame`·`Level.route`, `cpu_combo.route(who)`·`cpu_combo.ROUTE_DELAYS[who]`·`cpu_combo.LAUNCH_STEP`.
- Produces: 시작 갈래에서 `level.route`가 맞으면 `_Combo(route(who), ROUTE_DELAYS[who])`. 올려치기 단계는 도구의 이른 꼴이다. 앞 단계 동작이 나온 틱부터 `EARLY_TAP`(2)틱 동안 →, 그 뒤 ↓ 를 쥔다. 앞 단계가 맞은 뒤 기다리는 동안 ↓ 를 쥐고, `tap(6, "main_heavy")`를 누른다. 이 → ↓ 장은 누르지 않는 콤보 장이라 거르개를 건너뛴다(Task 2). 앞 단계가 맞지 않으면 → + 강을 누르지 않는다.
- `EARLY_TAP`은 도구와 같은 값이어야 한다. 표 모듈에 `EARLY_TAP = 2`를 두고 도구가 읽는다.

- [ ] **Step 1: 시험**

```python
@pytest.mark.parametrize("who", WHO)
def test_hard_cpu_lands_the_whole_route(edition, who, monkeypatch):
    _combo_level(monkeypatch, "hard", route=100, combo=False)
    expected = combo.play(edition.fighters[who], cpu_combo.route(who), cpu_combo.ROUTE_DELAYS[who], tail=90)
    peak = _run_until_settled(_touching(edition.fighters[who]), (Cpu("hard", SeededDice(0)), Dummy("stand")))
    assert peak == (expected.hits, expected.damage)

def test_hard_route_mirror_is_the_same(edition, monkeypatch): ...      # 기후부·국방부·복지부, 오른쪽 자리

def test_hard_route_with_full_meter_is_the_same_route(edition, monkeypatch):
    # 기후부·국방부·외교부, Match(meter=(100, 0)): 콤보 수·피해가 기력 0과 같고 컴퓨터 쪽 초필살기 동작 0번
    ...

def test_hard_route_stops_cleanly_at_the_wall(edition, monkeypatch):
    # 상대를 벽에 붙여(match.WALL) 시작: 끝까지 가든 끊기든 300틱 안에 _combo is None, 그 뒤 컴퓨터가 다시 움직인다(rest 짧게)
    ...

def test_hard_route_against_other_bodies_never_strays(edition, monkeypatch):
    # 공격자 22명 × 상대 기후부·국방부: 콤보 중 컴퓨터 쪽에 나온 동작이 모두 그 순서의 단계 동작이다(엉뚱한 특수기·초필살기 없음).
    # 끝까지 간 짝 수를 세어 하한을 실측으로 고정한다(작업 기록에 짝별 결과)
    ...

@pytest.mark.parametrize("seed", [0, 1, 2])
def test_hard_cpu_does_launch_in_real_matches(climate, defense, seed):
    # 어려움 컴퓨터끼리 한 판(기본 확률): 올려치기 동작이 한 번 이상 나온다(Task 2에서 좁힌 test_cpu_never_launches의 짝)
    ...
```

- [ ] **Step 2: 돌려 실패 확인** — `-k "hard_route or hard_cpu"` → 실패(어려움이 사슬만 친다).
- [ ] **Step 3: 구현** — 위대로 한다. 짧은 꼴(`SHORT`)은 표가 이미 단계를 뺀다.
- [ ] **Step 4: 통과 확인** — Task 2 Step 4와 같은 명령, 그리고 `pytest tests/test_ministry_fighter_combo.py -q`.
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 어려움 컴퓨터의 공중 콤보(보기 콤보 순서)`.

### Task 4: 균형 시험과 실측 기록

**Files:**
- Modify(넘을 때만): `tests/test_ministry_fighter_cpu.py`, `tests/test_ministry_fighter_team.py`
- Modify: `docs/work/2026-11-13-ministry-fighter.md`

- [ ] **Step 1: 균형 시험 돌리기** — `../../../.venv/Scripts/python.exe -X utf8 -m pytest tests/test_ministry_fighter_cpu.py tests/test_ministry_fighter_team.py -q`(균형 고정물이 몇 분이 걸린다. 백그라운드로 돌린다). 대상: 아무 단추 대역 승수, 보스 대역, 보통끼리 짝 승률, 판 길이, 3대3 길이, 결승 보정.
- [ ] **Step 2: 넘은 한계만 임시로 넓히기** — 넘은 시험마다 한계 상수나 단언을 실측값이 들어가게 넓힌다. 시험 설명에 '임시(2026-11-21 컴퓨터 콤보): 이전 값 → 실측, 이유'를 `NORMAL_HIGH` 설명과 같은 모양으로 적는다. 넘지 않은 한계는 건드리지 않는다. 콤보 확률은 바꾸지 않는다. 확률을 바꿔야 할 것 같으면 멈추고 보고한다.
- [ ] **Step 3: 실측 기록** — 작업 기록 '셋째 묶음' 절에 다음을 적는다.
  - 보통 사슬 22명 (콤보 수, 피해)
  - 어려움 22명 (콤보 수, 피해)
  - 다른 상대 짝에서 끝까지 간 비율
  - 균형 시험 전후 값(1600판 대역 승수 등)
  - 넓힌 한계
- [ ] **Step 4: 다시 돌려 통과 확인** — Step 1 명령 → 통과.
- [ ] **Step 5: 커밋** — `test(ministry-fighter): 컴퓨터 콤보 뒤 균형 시험 임시 한계와 실측 기록`(넓힌 게 없으면 `docs:`).

### Task 5: 문서·체험판 묶음·묶음 검증

**Files:**
- Modify: `docs/superpowers/specs/2026-11-20-ministry-fighter-combo-design.md`(14절 상태 '구현 끝', 2절·4.6절 첫 줄에 '→ 14절에서 바꿈')
- Modify: `docs/superpowers/specs/2026-11-12-ministry-fighter-design.md`(4절 '컴퓨터 상대'와 92째 줄 콤보 설명, 16절 결정 기록에 한 줄)
- Modify: `docs/MINISTRY_FIGHTER.md`(84째 줄 "컴퓨터는 올려치기를 쓰지 않는다" → 난이도별 콤보 한 문장)
- Modify(추적 안 함): `output/design/ministry-fighter-20261113/web/build_web.py`의 `RULES`에 `"cpu_combo.py"`(`cpu.py` 뒤)
- Modify: `docs/work/2026-11-13-ministry-fighter.md`

- [ ] **Step 1: 문서 고치기** — 위 자리를 사실대로 고친다(난이도별 쓰임, 맞으면 잇고 막히면 멈춤, 표 `cpu_combo.py`).
- [ ] **Step 2: 체험판 로컬 묶음** — `RULES`에 넣고 `sh output/design/ministry-fighter-20261113/web/rebuild_local.sh`. 기대: 터치 판정 통과, `copied`·`total` 출력. 미리보기 `ministry-fighter-web` → `/artifact/local.html#free=climate,defense`로 연다. 어려움 자유 대전에서 컴퓨터 쪽 `N HIT`가 3 이상 나오는지 `py.runPython("GAME.match.combo_marks")`로 확인하고, 콘솔 오류 0을 본다. 게시는 하지 않는다.
- [ ] **Step 3: 묶음 quick(백그라운드, 혼자)** — `../../../.venv/Scripts/python.exe -X utf8 tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py`. 기대: 실패 0, 2 xfail(복지부·성평등부). 실행 ID와 `output/harness/<run-id>/summary.md`를 작업 기록에 적는다.
- [ ] **Step 4: 코드 검토** — 새 검토자(opus)에게 이 묶음의 커밋 범위를 맡긴다. 치명·중요는 고치고, 고친 뒤 관련 시험을 다시 돌린다. 사소한 것은 작업 기록에 미룬 것으로 적는다.
- [ ] **Step 5: 커밋** — `docs(ministry-fighter): 컴퓨터 콤보 문서·검증 기록`. main 합치기·push·체험판 게시는 사용자 요청 때 한다.
