# 정부대전 콤보 둘째 묶음(나머지 20명 올려치기) 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 기후부·국방부만 가진 올려치기(`launch`)를 나머지 명단 18명과 진화 보스 둘에 넣고, 22명 모두의 필수 동작으로 올린다.

**Architecture:** 새 규칙은 없다. 캐릭터 자료(`characters/<id>.json`)에 `launch` 동작·커맨드·이름을 더하고, 그림은 이미 있는 동작 그림에서 `frames`로 장을 고른다. 콤보 재기 도구(`tools/dev_ministry_fighter_combo.py`)와 콤보 시험을 22명으로 넓혀 보기 콤보가 모두 들어가는지 고정하고, 녹화 도구에 올려치기 모음 영상을 더해 사용자 확인을 받는다.

**Tech Stack:** Python 3.13, PySide6(녹화 도구만), pytest, `tools/verify.py`.

**Spec:** [콤보·공중 콤보 설계](../specs/2026-11-20-ministry-fighter-combo-design.md) 4.2·5·7절(둘째 묶음), 12절(사용자 답).

## Global Constraints

- 작업 폴더는 `.claude/worktrees/ministry-fighter`(브랜치 `ministry-fighter`). 파이썬은 `../../../.venv/Scripts/python.exe`(작업 폴더에 `.venv` 없음), Git Bash에서 `-X utf8`.
- 올려치기 수치는 22명 같다: 첫 타격 틱 7(`active` [7, 10]), 전체 30틱, 피해 8, `guard` "any", `blockstun` 10, `push` 4, `launch` 56, `cancel` 없음, 무적 없음, 강 판만(`"commands": {"launch": {"heavy": "launch"}}`), 이름 `"올려치기"`.
- 기존 동작의 틱·경직·범위·피해는 바꾸지 않는다(설계 7절). 바꿀 수 있는 것은 새 `launch` 동작의 `frames`·`ticks` 나눔·`box`·`advance`뿐이다.
- 새 그림을 굽지 않는다. `frames`는 한 동작 그림(`anim`) 안의 장 번호다.
- 컴퓨터는 올려치기를 쓰지 않고, 솟구치는 기술 강 판을 전처럼 쓴다(사용자 2026-11-21 "그대로").
- 승률 시험 임시 한계 `NORMAL_HIGH, HARD_LIMIT = 54, 16`은 건드리지 않는다(사용자: 마지막에 한 번).
- 빌드·main 합치기·push·체험판 게시는 하지 않는다(사용자가 요청할 때).
- 캐릭터 자료를 바꾸면 `tests/test_ministry_fighter_tools.py`도 돌린다. 묶음 `quick`은 혼자 백그라운드로 돌리고 그동안 추적 파일을 고치지 않는다.

## Review Focus

1. 약 사슬에 밀려난 뒤 올려치기 범위가 닿지 않는 캐릭터(보기 콤보 단계 틱 0) — Task 2의 22명 매개 시험이 잡는다.
2. 연습에서 고른 진화 보스로 →↓→ + 강을 넣었을 때 올려치기가 나가야 한다 — Task 2의 보스 포함 매개 시험.
3. 고른 장이 타격 틱(7~10)에 위로 치는 모습이 아니다(그림만 어긋남) — 시험으로 못 잡는다. Task 4 영상으로 사용자 확인.
4. 기력 가득에서 새 캐릭터의 가장 센 콤보가 최대 체력 절반(72)을 넘는다 — Task 3의 탐색·시험.
5. 올려치기가 생겨 기술표가 다섯 줄이 된 캐릭터의 줄이 판 밖으로 나간다 — 기존 `test_every_movelist_row_fits_at_scales_3_to_6`(전원)이 잡는다. Task 2 과제별 시험에 넣는다.

---

### Task 1: 콤보 도구를 22명으로

**Files:**
- Modify: `tools/dev_ministry_fighter_combo.py`
- Test: `tests/test_ministry_fighter_combo.py`

**Interfaces:**
- Produces: `combo.WHO`(명단 20명 + 보스 2명의 id 튜플, 연도판 차례), `combo.SPECIAL: dict[str, str]`(보기 콤보를 끝내는 특수기 커맨드, 22명), `combo.ender(character) -> str`(강 기본기 뒤에 이어지는 특수기 커맨드를 qcf·qcb·charge_up 차례로 찾아 처음 맞는 것), `_characters()`는 `edition.fighters`(명단 + 보스)를 돌려준다. `--who`는 22명 가운데서 고르고 없으면 전원.

- [ ] **Step 1: 시험 — 도구의 명단과 끝 특수기**

```python
def test_tool_covers_every_fighter(edition):
    assert set(combo.WHO) == set(edition.fighters)
    assert set(combo.SPECIAL) == set(combo.WHO)
    assert combo.SPECIAL["climate"] == "qcb" and combo.SPECIAL["defense"] == "qcf"
```

- [ ] **Step 2: 돌려 실패 확인** — `../../../.venv/Scripts/python.exe -X utf8 -m pytest tests/test_ministry_fighter_combo.py::test_tool_covers_every_fighter -q` → FAIL(`WHO`가 둘).
- [ ] **Step 3: 구현** — `WHO`를 연도판에서 읽는다. `ender`는 `stand_main_heavy`(맞닿은 거리, 서서) 뒤 지연 0~`DELAYS`-1에 그 커맨드 강 판이 콤보로 맞는지만 본다(올려치기가 필요 없다). 한 번 돌려 찾은 22명 값을 `SPECIAL`에 고정한다(기후부 qcb·국방부 qcf는 그대로, 시험이 탐색에 기대지 않게). 아직 `launch`가 없는 캐릭터는 `report`가 "올려치기 없음" 한 줄만 낸다.
- [ ] **Step 4: 콤보 시험 전부 통과 확인** — `pytest tests/test_ministry_fighter_combo.py -q` → 통과(기존 두 명 값 그대로).
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 콤보 재기 도구를 22명으로`.

### Task 2: 20명 `launch` 자료와 필수 승격

**Files:**
- Modify: `ministry_fighter/data/2026/characters/*.json`(20개), `ministry_fighter/content.py`(필수 동작)
- Test: `tests/test_ministry_fighter_combo.py`, `tests/test_ministry_fighter_content.py`, `tests/test_ministry_fighter_fighter.py`

**Interfaces:**
- Consumes: Task 1의 `combo.WHO`·`combo.SPECIAL`·`combo.windows(who, launch)`.
- Produces: 22명 모두 `character.commands["launch"] == {"heavy": "launch"}`, `content.REQUIRED_MOVES`에 `LAUNCH` 포함.

자료 시작값(그림 장은 사용자 확인 전 제 판단. 틱 나눔은 타격 장이 [7, 10]을 덮게 두 꼴: **A** 타격 장이 둘째 → `ticks` [5, 8, 5, 6, 6](기후부 꼴), **B** 타격 장이 셋째 → [4, 3, 7, 8, 8](국방부 꼴)):

| id | anim | frames | 꼴 |
|---|---|---|---|
| agriculture | special_vigor | 0, 3, 4, 5, 6 | A |
| budget | crouch_sub_heavy | 0, 1, 2, 3, 4 | B |
| culture | special_whirl | 0, 2, 3, 5, 6 | A |
| education | special_promotion | 0, 1, 4, 5, 6 | A |
| family | special_balance | 0, 1, 3, 5, 6 | B |
| finance | special_rebound | 0, 2, 3, 5, 6 | A |
| foreign | special_twirl | 0, 1, 3, 5, 6 | A |
| industry | special_lift | 0, 2, 3, 5, 6 | A |
| interior | special_alert | 0, 2, 3, 4, 5 | A |
| justice | special_upright | 0, 2, 3, 5, 6 | A |
| labor | crouch_main_heavy | 0, 1, 2, 3, 4 | B |
| land | special_signal | 0, 2, 3, 4, 6 | A |
| ocean | crouch_sub_heavy | 0, 1, 2, 3, 4 | B |
| science | special_innovation | 0, 2, 3, 5, 6 | A |
| sme | special_invest | 0, 2, 3, 5, 6 | A |
| unification | special_shoulder | 0, 2, 3, 5, 6 | A |
| veterans | crouch_main_heavy | 0, 1, 2, 3, 4 | B |
| welfare | special_hundred | 0, 2, 3, 4, 7 | A |
| boss_budget | special_vision | 0, 2, 3, 5, 6 | A |
| boss_finance | special_vigor | 0, 2, 3, 4, 6 | A |

- 범위는 자세 벌을 따른다: `equipped`는 기후부의 `box` [4, 8, 24, 40], `advance` 없음. `bare`는 국방부의 `box` [2, 8, 18, 36], `advance` [[1, 6, 24]].
- 도구가 어느 단계를 4틱 아래로 재면 그 캐릭터의 `box` 앞끝(x1)을 2도트씩, 그래도 모자라면 `advance`를 더한다. 바꾼 값과 이유는 작업 기록에 적는다.

- [ ] **Step 1: 시험 — 22명 매개로 바꾸기.** `tests/test_ministry_fighter_combo.py`의 `WHO`를 `combo.WHO`로. `test_every_step_of_the_example_combo_has_room`(≥ 4), `test_example_combo_also_lands_with_the_tapped_launcher`(≥ 3), `test_example_combo_lands_as_one_combo`, `test_example_combo_is_a_true_combo`, `test_mashing_the_fastest_light_cannot_keep_a_rival_up`, `test_meter_full_best_combo_stays_under_half_health`가 22명을 돈다. `test_launcher_numbers_are_the_tuned_ones`도 22명(속도 56, 첫 틱 7, 전체 30, 막히면 -13). `test_strongest_known_combos_stay_under_half_health`는 Task 3까지 `STRONGEST`에 있는 id만 돈다.
- [ ] **Step 2: 시험 — 필수 승격.** `test_other_fighters_have_no_launcher_yet`를 지우고 다음으로:

```python
def test_every_fighter_has_the_launcher(edition):
    for ident, character in edition.fighters.items():
        assert character.commands[content.LAUNCH] == {"heavy": content.LAUNCH}, ident
        assert character.command_names[content.LAUNCH] == "올려치기", ident

def test_missing_launch_move_is_reported(copy):
    _edit(copy, "characters/finance.json", lambda data: (data["moves"].pop("launch"), data["commands"].pop("launch"),
                                                         data["names"].pop("launch")))
    assert "필수 동작" in _problems(copy) and "launch" in _problems(copy)
```

  `tests/test_ministry_fighter_fighter.py`의 `test_rising_family_on_a_fighter_without_the_launcher`는 자료의 재경부 대신 `replace(finance, commands=…launch 뺀 것)`으로 만든 캐릭터를 쓴다(`test_fighter_without_the_launcher_gets_the_heavy_rising_special`과 같은 방식). 엔진의 '올려치기가 없으면 강 = 솟구치는 기술 강 판' 길은 그대로 시험된다.
- [ ] **Step 3: 돌려 실패 확인** — 콤보·자료 시험이 `launch` 없음으로 실패.
- [ ] **Step 4: 자료 넣기** — 표대로 20개 JSON에 `moves.launch`(Global Constraints의 수치), `commands.launch`, `names.launch`. `content.REQUIRED_MOVES`에 `LAUNCH`를 더하고 `LAUNCH` 옆 주석의 '있어도 없어도 된다'를 고친다. 커맨드 검사(`commands`에 `launch`가 꼭 있음)는 `REQUIRED_MOVES`로 동작이 있고 `launch` 커맨드 검사가 이미 있으므로, 동작은 있는데 커맨드가 없을 때도 알리게 한 줄 더한다.
- [ ] **Step 5: 재기** — `../../../.venv/Scripts/python.exe -X utf8 tools/dev_ministry_fighter_combo.py`(22명, 몇 분 걸림). 모자란 단계가 있으면 위 규칙으로 `box`·`advance`를 고쳐 다시 잰다. 표를 작업 기록에 붙인다. 설계 4.1의 '약 → 약 → 강 → 올려치기'가 이어지는지도 캐릭터마다 한 줄 보고한다(요건 아님, 기록만).
- [ ] **Step 6: 과제별 시험** — `pytest tests/test_ministry_fighter_combo.py tests/test_ministry_fighter_content.py tests/test_ministry_fighter_fighter.py tests/test_ministry_fighter_inputs.py tests/test_ministry_fighter_cpu.py tests/test_ministry_fighter_movelist.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_tools.py -q`(승률 시험은 꺼진 채). 기술표 줄 수처럼 '네 줄'을 고정한 값이 깨지면 다섯 줄로 고치고 이유를 작업 기록에 적는다.
- [ ] **Step 7: 커밋** — `feat(ministry-fighter): 나머지 20명 올려치기, launch 필수`.

### Task 3: 가장 센 콤보 다시 찾기

**Files:**
- Modify: `tools/dev_ministry_fighter_combo.py`
- Test: `tests/test_ministry_fighter_combo.py`

**Interfaces:**
- Consumes: Task 1·2의 도구 함수(`play`, `_search` 방식의 지연 찾기, `EX`).
- Produces: `combo.search_strongest(character, width: int = 6, depth: int = 7) -> tuple[tuple, int]`((None, 단계들, 지연들), 피해). `--strongest` 선택지가 22명을 찾아 출력한다. `STRONGEST`는 22명 모두.

- 후보 단계: 땅 기본기 8개(`normal`), 올려치기(`EARLY`), 커맨드마다 강 판과 강화판(`EX`), 초필살기. 지연은 0~`DELAYS`-1 가운데 이어지는 것의 가장 이른 값과 가운데 값 둘만 본다(시간 때문). 넓이 `width`의 빔, 깊이 `depth`, 기력 100, 서서 시작(뛰어들기 시작은 찾지 않는다: 국방부의 찾아 둔 길은 그대로 둔다).
- 기후부·국방부는 찾아 둔 길과 새로 찾은 길 가운데 센 쪽을 둔다.

- [ ] **Step 1: 시험** — `test_strongest_known_combos_stay_under_half_health`를 `combo.WHO` 매개로(아래 Step 3 뒤에 통과). 그리고 `test_search_finds_at_least_the_example_combo`: 기후부에서 `search_strongest(…, width=2, depth=3)`의 피해 ≥ 보기 콤보 앞 세 단계를 `play`로 넣은 피해.
- [ ] **Step 2: 실패 확인** — `search_strongest` 없음.
- [ ] **Step 3: 구현 → 22명 백그라운드로 실행**(`--strongest > output/…/strongest.txt`, 오래 걸리면 한 캐릭터 시간부터 재고 `width`를 줄인다) → 찾은 길을 `STRONGEST`에 고정.
- [ ] **Step 4: 판정** — 22명 모두 72 이하면 통과. 넘는 캐릭터가 있으면 **고치지 말고 멈춘다**: 그 길과 피해를 작업 기록에 적고 사용자에게 묻는다(올려치기 피해만 낮출지, 그대로 둘지. 승률·세기는 마지막에 맞추는 것이 사용자 방침).
- [ ] **Step 5: 과제별 시험·커밋** — `pytest tests/test_ministry_fighter_combo.py -q` → `test(ministry-fighter): 22명 가장 센 콤보 고정`.

### Task 4: 올려치기 모음 영상과 사용자 확인

**Files:**
- Modify: `tools/dev_ministry_fighter_reel.py`
- Test: `tests/test_ministry_fighter_tools.py`

**Interfaces:**
- Consumes: `combo.script(who)`(보기 콤보 입력 대본), `combo.start(character)`, `render.ScenePainter`.
- Produces: `--launch IDS`(쉼표, 없으면 22명): 캐릭터마다 보기 콤보를 실제 게임 그림(새 그림 시트, `write_match`와 같은 `paint_scaled`·`overlay`)으로 돌려 `<out>/launch_frames/`에, 주면 `launch.mp4`(초당 24장)로. 캐릭터 사이 1초는 이름 띠(기관 이름 + '올려치기'). 함수 `write_launch(ids: tuple, out: Path) -> Path`.

- [ ] **Step 1: 시험** — `test_launch_reel_writes_frames_for_each_fighter(tmp_path)`: `write_launch(("climate", "labor"), tmp_path)`가 장을 쓰고, 장 수 = 두 캐릭터 대본 길이 // `MATCH_EVERY` + 이름 띠 장 수.
- [ ] **Step 2: 실패 확인 → 구현 → 통과.**
- [ ] **Step 3: 영상 만들기** — `--launch --out output/design/ministry-fighter-launch-20261121 --ffmpeg D:/04_Project/GC/MyDesktopCalendar/output/design/showreel-20261013/tools/node_modules/ffmpeg-static/ffmpeg.exe`. 내가 먼저 몇 장을 열어 타격 틱에 위로 치는 장이 보이는지 본다.
- [ ] **Step 4: 커밋** — `feat(ministry-fighter): 녹화 도구에 올려치기 모음 영상`.
- [ ] **Step 5: 사용자 확인(관문)** — `SendUserFile`로 `launch.mp4`를 보내고 캐릭터별로 바꿀 장이 있는지 묻는다. 고치라는 캐릭터는 `frames`만 바꿔 Task 2 Step 5·6을 그 캐릭터로 다시 돌리고 영상을 다시 보낸다.

### Task 5: 문서·체험판·묶음 검증

**Files:**
- Modify: `docs/superpowers/specs/2026-11-12-ministry-fighter-design.md`(4·16절), `docs/superpowers/specs/2026-11-20-ministry-fighter-combo-design.md`(7절 상태, 13절 둘째 묶음 기록), `docs/MINISTRY_FIGHTER.md`(올려치기 필수), `docs/work/2026-11-13-ministry-fighter.md`
- 체험판: `web/rebuild_local.sh`(로컬만)

- [ ] **Step 1: 문서** — 게임 설계 4절(커맨드 표: →↓→ 묶음, 모으기 없음, 올려치기 22명)·16절(조작 안내). `rg "모았다|모으기|↓↑" docs README.md ministry_fighter`로 남은 옛 입력 설명을 찾아 고친다(지운 이력 문장은 남긴다). 콤보 설계 13절: 고른 장 표, 고친 범위, 잰 표, 가장 센 콤보, 사용자 확인 결과.
- [ ] **Step 2: 체험판 로컬 묶기** — `web/rebuild_local.sh` → 미리보기 `ministry-fighter-web`의 `/artifact/local.html#free=labor,ocean`에서 →↓→ + 강이 올려치기인지 Pyodide로 확인. 게시는 사용자 요청 때.
- [ ] **Step 3: 묶음 검증(백그라운드, 혼자)** — `../../../.venv/Scripts/python.exe -X utf8 tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py` → 통과, 실행 ID와 `output/harness/<id>/summary.md`를 작업 기록에.
- [ ] **Step 4: 코드 검토** — 새 검토자 한 명(가장 센 모델)에게 `88b8211..HEAD`. 치명·중요는 고치고 과제별 시험을 다시 돌린다(코드가 바뀌면 묶음 `quick`도 다시).
- [ ] **Step 5: 커밋** — `docs(ministry-fighter): 둘째 묶음 기록`.
