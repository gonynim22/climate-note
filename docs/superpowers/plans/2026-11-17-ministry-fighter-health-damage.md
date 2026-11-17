# 정부대전 손질 2묶음(체력·약강 피해) 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 체력을 0.6배(144·보스 372)로, 강 기본기 피해를 1.5배·특수기 강판 피해를 1.25배로 캐릭터 자료에 직접 바꾸고, 판이 대부분 KO로 끝나면서 5단계 ① 균형 기준을 지키게 다시 잰다.

**Architecture:** 한 번 쓰는 스크립트가 22개 캐릭터 JSON에서 해당 숫자만 글자 단위로 바꾸고(손으로 맞춘 서식 유지), 다시 읽어 바꾸기 전 값 × 배율과 같은지 스스로 확인한다. 그 뒤 숫자에 기대는 시험을 새 값으로 고치고, 균형 도구로 다시 재어 기준을 벗어난 캐릭터만 가장 적게 손본다.

**Tech Stack:** Python 3.13, pytest, `tools/dev_ministry_fighter_balance.py`.

**Spec:** [docs/superpowers/specs/2026-11-17-ministry-fighter-health-damage-design.md](../specs/2026-11-17-ministry-fighter-health-damage-design.md)

## Global Constraints

- 작업 폴더 `.claude/worktrees/ministry-fighter`(브랜치 `ministry-fighter`), Python은 `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`(아래 `PY`). 앱 모듈을 import하는 스크립트는 `LOCALAPPDATA`를 합성 폴더로.
- 바꾸는 값(설계 3절): 체력 명단 240 → **144**, 보스 620 → **372**. 강 기본기(`stand|crouch|jump` × `main|sub` × `_heavy`, 캐릭터마다 여섯)의 `hits[].damage` × **1.5**. 특수기 강판(`commands`의 `heavy`가 가리키는 동작, `super` 빼고)의 `hits[].damage`·`hits[].chip`·`projectile.damage`·`projectile.chip`·`counter.damage` × **1.25**. 반올림은 `floor(x + 0.5)`. 그 밖의 숫자(약 기본기·약판·강화판 `ex`·필살기·잡기·판정·틀·경직)는 그대로.
- 판 시간 45초(`ROUND_TICKS` 2700), 기력 규칙, 판 사이 되찾기(1/8), 결승 보정, 컴퓨터 난이도 값(`cpu.LEVELS`)은 그대로. 바꾸려면 사용자에게 먼저 묻는다.
- 균형 기준(설계 4절, 씨앗 0~7): 보통끼리 캐릭터 합계 40~60%·짝 15~85%, 아무 단추 대역 쉬움 68·쉬움 결승 48 이상·보통 16~48·어려움 8 이하(80판), 보스 쉬움 40↑·보통 대역 중간 32~56·최종 24~48·아무 단추 각 28↓(80번), 비김 40판 중 2↓, **새로** 보통끼리 스무 명 40판 시간 끝 10↓·기준 짝(`climate`·`defense`) 12판 평균 20~32초. 기준을 넓히지 않는다(넓혀야 하면 멈추고 묻는다).
- 대회 한 번 어림(`--tournament 6`)이 20~30분 밖이면 고치지 않고 멈춰 사용자에게 묻는다.
- 시험을 고칠 때 숫자에서 나온 기대값은 새 숫자로 바꾸고, 판정을 느슨하게 하지 않는다(4절 '행동 횟수 시험' 규칙만 예외).
- 검증은 '가볍게': 과제마다 바꾼 파일의 시험, 끝에 `PY tools/verify.py quick --tests <게임 시험>` 한 번. 커밋 꼬리 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. push·main 병합 없음.

## Review Focus

1. **3대3 판 사이 체력 이어짐·되찾기**: 최대 144에서 되찾는 양(144 // 8 = 18)과 이어지는 체력이 맞고, 3대1 보스(372)의 체력이 판을 건너 이어진다 → 과제 2 시험 `test_bout_carries_health_with_the_new_maximum`(`test_ministry_fighter_team.py`).
2. **시간 끝 판정은 체력 비율**: 144 대 372처럼 최대가 다른 두 사람에서도 비율로 가린다 → 과제 2에서 `test_ministry_fighter_match.py` 389줄 근처 시험의 숫자를 새 최대로 다시 쓴다(비율 판정이 그대로 시험되게).
3. **필살기가 판마다 모이는 양**: 특수기를 쓸 때 차는 기력(`SPECIAL_METER × 100 / 최대 체력`)이 체력이 줄며 1.67배가 된다 → 과제 3에서 보통끼리 40판의 '판마다 쓴 필살기 수'를 바꾸기 전(과제 1 단계 0)과 견줘 0.7~1.5배 안인지 재고, 밖이면 멈추고 묻는다.
4. **막혀도 깎이는 양으로 쓰러지기**: 강판 chip이 올라도 막기만 하는 상대가 강판 특수기 몇 번에 쓰러지지 않는다 → 과제 2 시험 `test_blocking_heavy_specials_does_not_melt_health`: 기후부가 막는 동안 상대 강판 특수기를 10번 맞아도 체력이 절반 넘게 남는다.
5. **체력 줄 표시**: 최대 144에서 약 한 대(3~5)가 줄 73칸에서 1칸 넘게, 강 한 대가 4칸 넘게 줄어든다(사용자가 보는 차이) → 과제 2 시험 `test_heavy_hit_takes_visibly_more_of_the_bar`(`test_ministry_fighter_hud.py`).

---

### Task 1: 캐릭터 자료 바꾸기

**Files:**
- Create(추적 안 함): `output/design/ministry-fighter-health-20261117/apply.py`, `baseline.txt`
- Modify: `ministry_fighter/data/2026/characters/*.json`(22개)
- Test: `tests/test_ministry_fighter_content.py`

**Interfaces:**
- Produces: 새 자료 값. 뒤 과제는 자료에서 읽는다(시험이 숫자를 직접 적는 곳만 과제 2가 고친다).

- [ ] **Step 0: 바꾸기 전 기준값 남기기** — `baseline.txt`에: `round_lengths("normal", 40, 0)`, 같은 40판의 판마다 쓴 필살기 수 평균(과제 3 Review Focus 3에서 견준다. 스크립트에서 `Match`를 직접 돌려 `super`로 시작한 동작 수를 센다), `--tournament 6` 결과(5단계 ① 기록은 31.6분). 이미 잰 값: 보통 40판 평균 44.6초·시간 끝 37.

- [ ] **Step 1: 시험 쓰기** — `tests/test_ministry_fighter_content.py` 끝에:

```python
def test_health_is_three_fifths_of_before(edition):
    """손질 2묶음(사용자 2026-11-17 '에너지가 너무 많다' → 나안): 명단 144, 보스 372(240·620의 0.6배)."""
    assert {c.stats.health for c in edition.characters.values()} == {144}
    assert {c.stats.health for c in edition.bosses.values()} == {372}

def test_heavy_normals_hit_far_harder_than_light(edition):
    """'약, 강 데미지 차이가 거의 없음'(사용자 2026-11-17): 캐릭터마다 강 기본기 평균 피해가 약의 2.5배 이상."""
    for ident, c in edition.fighters.items():
        def mean(kind):
            values = [sum(h.damage for h in c.moves[f"{p}_{row}_{kind}"].hits)
                      for p in ("stand", "crouch", "jump") for row in ("main", "sub")]
            return sum(values) / len(values)
        assert mean("heavy") >= 2.5 * mean("light"), (ident, mean("light"), mean("heavy"))

def test_heavy_specials_hit_harder_than_light(edition):
    """특수기 강판의 피해 합(타격 + 탄 + 받아넘기기)이 약판보다 크다(super 빼고)."""
    def total(move):
        shot = move.projectile.damage * move.projectile.hits if move.projectile else 0
        back = move.counter.damage if move.counter else 0
        return sum(h.damage for h in move.hits) + shot + back
    for ident, c in edition.fighters.items():
        for motion, versions in c.commands.items():
            if motion != "super" and {"light", "heavy"} <= set(versions):
                light, heavy = total(c.moves[versions["light"]]), total(c.moves[versions["heavy"]])
                assert heavy > light, (ident, motion, light, heavy)
```

  (지금 자료에서 강판 = 약판인 기술이 있으면 이 시험이 바꾸기 전에 실패한다. 실패가 없으면 그대로 두고, 바꾼 뒤에도 통과하는지만 본다.)

  기후부 숫자 단언(115~210줄)은 새 값으로 바꾼다: `stand_main_heavy` 9→14, `jump_main_heavy` 7→11, 강판 특수기 숫자는 ×1.25 반올림 값. 체력 240 단언(106·559·607·645·663·686·703·722·772·841줄)은 144, 보스 620 단언(1090줄)은 372.

- [ ] **Step 2: 실패 확인** — `PY -m pytest tests/test_ministry_fighter_content.py -q` → 위 시험들 FAIL(아직 240).

- [ ] **Step 3: `apply.py` 쓰고 돌리기** — 규칙(Global Constraints의 값):
  - JSON을 다시 쓰지 않는다(손으로 맞춘 한 줄 서식). 파일 글에서 `"stats"` 안 `"health": 240`(보스는 620)을, 그리고 바꿀 동작마다 그 동작 줄(`  "<이름>": {`)부터 다음 같은 들여쓰기 동작 줄 앞까지에서 `"damage": N`·`"chip": N`의 N만 바꾼다(특수기 강판은 그 구간의 `hits`·`projectile`·`counter` 모두, 강 기본기는 `hits`만).
  - 바꾸기 전에 체력이 240(보스 620)인지 보고 아니면 그 파일을 건드리지 않고 알린다(두 번 돌려도 두 번 곱하지 않는다).
  - 다 바꾼 뒤 각 파일을 `json.loads`로 다시 읽어, 바꿀 자리는 `floor(옛값 × 배율 + 0.5)`, 나머지 모든 값은 옛 자료와 같은지 확인하고 다르면 실패로 끝낸다. 바꾼 숫자 수를 캐릭터마다 찍는다.

- [ ] **Step 4: 통과 확인** — `PY -m pytest tests/test_ministry_fighter_content.py -q` PASS. `git diff --stat`이 캐릭터 JSON 22개만, 줄 단위 바꿈이 숫자뿐인지 `git diff --word-diff` 몇 개로 본다.

- [ ] **Step 5: 커밋** — `feat: 정부대전 체력 0.6배·강 기본기 1.5배·특수기 강판 1.25배(자료)`

### Task 2: 숫자에 기대는 시험 고치기

**Files:**
- Modify: `tests/test_ministry_fighter_fighter.py`, `tests/test_ministry_fighter_match.py`, `tests/test_ministry_fighter_cpu.py`, `tests/test_ministry_fighter_team.py`, `tests/test_ministry_fighter_hud.py` 등 실패하는 게임 시험
- Test: 게임 시험 전체(균형 시험 넷 빼고)

**Interfaces:**
- Consumes: 과제 1의 자료 값.

- [ ] **Step 1: 실패 목록 만들기** — `PY -m pytest tests -q -k "ministry_fighter and not every_character_is_even and not button_masher_beats and not bosses_sit and not masher_gets_past and not masher_wins_fall" -p no:cacheprovider > <장부>/t2_before.log` → 실패 목록을 장부에 적는다.
- [ ] **Step 2: Review Focus 시험 셋 쓰기** — `test_bout_carries_health_with_the_new_maximum`(team: 진 쪽 새 사람은 144, 이긴 쪽은 남은 체력 + 18(최대 넘지 않음), 3대1 보스는 되찾지 않고 이어짐), `test_blocking_heavy_specials_does_not_melt_health`(fighter 또는 match: 막는 기후부가 상대 강판 특수기 10번에 체력 > 72), `test_heavy_hit_takes_visibly_more_of_the_bar`(hud: 최대 144에서 기후부 `stand_main_light` 한 대 뒤 `_dots` 차 ≥ 1, `stand_main_heavy` 한 대 뒤 ≥ 4). 새 시험은 자료가 바뀐 지금 통과해야 정상이고, 체력 240으로 되돌린 자료에서는 셋째가 실패함을 한 번 확인한다(`--health-scale`처럼 `replace`로 만든 캐릭터로).
- [ ] **Step 3: 숫자 기대값 고치기** — 실패마다 원인을 셋으로 가른다.
  - **자료 숫자에서 나온 기대값**(예: `FULL - 9` → 강 기본기 14면 `FULL - 14`): 새 숫자로 바꾼다. 기대값을 자료에서 읽어 쓰는 편이 이미 그 파일의 방식이면 그렇게.
  - **판이 짧아져 줄어든 행동 횟수**(N판에서 어떤 동작을 M번 이상): 판 수를 '평균 판 길이 비'만큼 늘려 같은 시간을 보게 하고 하한은 그대로. 시험 시간이 두 배를 넘으면 대신 하한을 같은 비로 줄이고 장부에 Ruling을 남긴다.
  - **그 밖**(규칙이 실제로 달라진 것처럼 보임): 고치지 않고 systematic-debugging으로 원인을 찾아 장부에 적는다.
  - `test_rounds_last_about_forty_seconds_at_normal`(cpu 529줄)은 과제 3에서 새 기준으로 바꾸므로 여기서는 건드리지 않는다(실패로 남겨 둔다).
- [ ] **Step 4: 통과 확인** — Step 1 명령 → 판 길이 시험 하나 말고 PASS.
- [ ] **Step 5: 커밋** — `test: 정부대전 새 체력·피해에 맞춘 시험 기대값과 Review Focus 시험`

### Task 3: 다시 재기

**Files:**
- Create(추적 안 함): `output/design/ministry-fighter-health-20261117/measure.txt`

- [ ] **Step 1: 재기** — 장부 폴더에 기록하며 차례로:
  - `PY tools/dev_ministry_fighter_balance.py --seeds 0-7 --matches 6 --jobs <코어>`(표 ①은 `--matches`가 캐릭터마다 판 수라 시험과 같게 `10 × 스무 명`이 되도록 따로 `masher_table`을 부르는 짧은 스크립트로 잰다. 표 ②는 짝마다 6판 × 씨앗 8).
  - 보스: 시험과 같은 `balance.boss_table(...)` 넷(쉬움 대역 둘, 보통 대역 둘, 아무 단추 둘).
  - 판 길이: `round_lengths("normal", 40, 0)`(시간 끝·비김), 기준 짝 `round_lengths("normal", 12, 0, ids=("climate", "defense"))`.
  - 필살기 수: 과제 1 단계 0과 같은 방법.
  - 대회: `--tournament 6`.
- [ ] **Step 2: 판단** — 결과를 Global Constraints 기준과 대어 `measure.txt`에 표로. 
  - 대회 20~30분 밖, 필살기 수 0.7~1.5배 밖, 또는 셋 넘는 캐릭터가 기준 밖이면 **멈추고 사용자에게 숫자와 함께 묻는다**(설계 2절).
  - 모두 안이면 과제 4를 건너뛰고 과제 5로.
- [ ] **Step 3: 커밋 없음**(재기만).

### Task 4: 기준 밖 캐릭터 손보기 (과제 3에서 밖이 있을 때만)

**Files:**
- Modify: 해당 캐릭터 JSON(그 캐릭터 숫자만), 필요하면 `ministry_fighter/cpu.py`의 그 캐릭터 몫
- Test: `tests/test_ministry_fighter_cpu.py`의 균형 시험 넷 + 그 캐릭터 시험

- [ ] **Step 1**: 기준 밖 캐릭터마다 원인을 진단한다(표 ② 상대별 승수, 판 끝 이유). 진단 스크립트는 장부 폴더에.
- [ ] **Step 2**: 그 캐릭터 숫자부터 가장 적게(한 번에 하나: 피해 한 동작, 또는 체력 ±) 바꾸고 그 캐릭터 줄만 다시 잰다. 컴퓨터 규칙은 숫자로 안 될 때만. 바꿀 때마다 Ruling.
- [ ] **Step 3**: 균형 시험 넷을 돌려 통과 확인: `PY -m pytest tests/test_ministry_fighter_cpu.py -q -k "every_character_is_even or button_masher_beats or bosses_sit or masher_gets_past or masher_wins_fall"`.
- [ ] **Step 4: 커밋** — `fix: 정부대전 새 체력·피해에서 균형 다시 맞춤(<캐릭터들>)`

### Task 5: 판 길이 시험·영상·확인판·문서·검사·검토

**Files:**
- Modify: `tests/test_ministry_fighter_cpu.py`(판 길이 시험), `docs/superpowers/specs/2026-11-12-ministry-fighter-design.md`(74줄 '체력은 캐릭터 240·보스 620'), 설계 상태 줄, `docs/work/2026-11-13-ministry-fighter.md`(새 절 '손질 2묶음')
- Create(추적 안 함): 영상 `output/design/ministry-fighter-health-20261117/`

- [ ] **Step 1: 판 길이 시험** — `test_rounds_last_about_forty_seconds_at_normal`을 `test_rounds_mostly_end_by_ko_at_normal`로: 기준 짝 12판 평균 20~32초, 시간 끝 3판 이하. 새 시험 `test_few_rounds_reach_the_time_limit`: 스무 명 40판(`round_lengths("normal", 40, 0)`) 시간 끝 10판 이하. 옛 240에서 둘째가 실패함은 과제 1 단계 0 값(37판)으로 이미 안다(docstring에 적는다). 돌려 PASS.
- [ ] **Step 2: 영상** — 컴퓨터끼리 한 판 둘(보통, 기후부 대 국방부·농식품부 대 복지부): `PY tools/dev_ministry_fighter_reel.py --match --cpu normal --left climate --right defense --seconds 45 --out <폴더> --ffmpeg <ffmpeg>`. ffmpeg는 main 작업 폴더 `output/design/showreel-20261013/tools/node_modules/ffmpeg-static/ffmpeg.exe`.
- [ ] **Step 3: 확인판** — `PY output/design/ministry-fighter-20261113/web/build_web.py`(자료가 묶여 들어간다).
- [ ] **Step 4: 문서** — 게임 설계 74줄을 '체력은 캐릭터 144·보스 372(사용자 결정 2026-11-17 손질 2묶음, 240·620의 0.6배)'로, 설계 상태 줄, 작업 기록 새 절(왜·바꾼 값·잰 값 전후 표·손본 캐릭터·Ruling·남은 것). 커밋 `docs: 정부대전 손질 2묶음 기록`.
- [ ] **Step 5: 묶음 검사** — `PY tools/verify.py quick --tests tests/test_ministry_fighter_content.py tests/test_ministry_fighter_fighter.py tests/test_ministry_fighter_match.py tests/test_ministry_fighter_cpu.py tests/test_ministry_fighter_team.py tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_tools.py` → 통과, 실행 ID를 작업 기록에.
- [ ] **Step 6: 최종 검토** — 가장 좋은 모델의 새 하위 에이전트(설계·계획·장부 Ruling·Review Focus를 준다). 치명·중요는 재현 시험 먼저 실패시키고 고친 뒤 quick 다시, 사소는 작업 기록.
- [ ] **Step 7: 사용자에게** — 영상 둘·확인판·전후 표(판 길이·시간 끝·대회 길이·필살기 수)를 보내고 직접 해 보시라고, 다음 차례(⑦ 얼굴 칸·⑤ 기술표·① 소리, 세종청사 캡처)를 묻는다.
