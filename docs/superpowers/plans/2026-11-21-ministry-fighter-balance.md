# 정부대전 승률 다시 맞추기(콤보 뒤) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 콤보 세 묶음 동안 임시로 넓힌 균형 시험 한계를 모두 사용자 기준으로 되돌린다(보통 사슬 15%, 캐릭터 피해 손질, 한 콤보 72 이하).

**Architecture:** 컴퓨터 규칙은 `cpu.LEVELS["normal"].chain` 하나만 바꾼다. 나머지는 캐릭터 자료(`ministry_fighter/data/2026/characters/*.json`)의 타격·탄 피해만 손본다. 시험의 임시 상수를 지우는 것이 RED이고, 자료 손질이 GREEN이다.

**Tech Stack:** Python 3.13, pytest, `tools/dev_ministry_fighter_balance.py`(승률 표), `tools/dev_ministry_fighter_combo.py`(`--strongest`).

**Spec:** `docs/superpowers/specs/2026-11-21-ministry-fighter-balance-design.md`

## Global Constraints

- 체력 144(보스 372)·판 시간 45초·결승 보정 +5%p·`COMBO_SCALE`·시동·판정·경직 틱·타수는 바꾸지 않는다.
- 승인된 성격을 지킨다:
  - 복지부 건강 검진 약 시동 3틱, 약 4타·강 6타
  - 해수부 그물 한가득 강이 붙잡기 특수기 강 가운데 가장 크게
  - 국민 건강이 가장 많은 타수
- 기술마다 강화판 피해 합 ≥ 강판 피해 합(`tests/test_ministry_fighter_content.py` 1276째 줄 시험)이고, 약 ≤ 강이다.
- 어려움(사슬 25·보기 콤보 50)과 쉬움(0)의 콤보 확률은 그대로다.
- 균형은 씨앗 0~7로 잰다(`SEEDS`).
- 명령의 `"$PY"`는 `PY="D:/04_Project/GC/MyDesktopCalendar/.venv/Scripts/python.exe"`다. 작업 폴더에는 `.venv`가 없어 본 폴더 가상환경을 쓴다. 작업 폴더에서 Git Bash로 돌린다.
- 보스 표는 `balance.boss_table(...)`을 부르는 장부 쪽 스크립트로 잰다(도구 CLI는 표 ①·②만 찍는다).
- 승률 시험이 돌아가는 동안 추적 파일을 고치지 않는다. 묶음 끝 quick은 혼자 백그라운드로 돌린다.
- main 합치기·push·빌드·체험판 게시는 하지 않는다(로컬 `rebuild_local.sh`만).

## Review Focus

1. **씨앗 과맞춤**: 씨앗 0~7에 맞춘 피해가 다른 씨앗에서 크게 벗어날 수 있다. 끝에 씨앗 8~15로 대역 표·보스·짝 합계를 한 번 재어 기록한다(단언 없음, 과제 5).
2. **피해를 올린 캐릭터의 새 가장 센 콤보**: 시험은 `STRONGEST`에 적힌 길만 잰다. 피해를 올린 캐릭터는 `--strongest`로 다시 찾아 72 이하인지 보고 `STRONGEST`를 고친다(과제 4).
3. **약 > 강 뒤집힘**: 자료 시험은 강화판 ≥ 강만 본다. 손본 기술마다 약 ≤ 강 ≤ 강화판을 확인한다(과제 3·4의 확인 단계).
4. **체험판 자료**: 체험판은 묶을 때 자료를 복사한다. `rebuild_local.sh` 뒤 브라우저(Pyodide)에서 손본 기술 하나의 피해가 새 값인지 본다(과제 5).
5. **사람의 손맛**: 복지부 건강 검진 강이 19 → 13으로 크게 준다. 손본 기술 목록과 전후 값을 작업 기록의 '사용자 확인 목록'에 올린다(과제 5).

---

### Task 1: 대회 어림을 실제 보스로

**Files:**
- Modify: `tests/test_ministry_fighter_tools.py` (`test_tournament_estimate_runs_seven_rounds`, 1107째 줄 근처)

**Interfaces:**
- Consumes: `balance.tournament_minutes(count, seed=0) -> list[TournamentRun]`(바꾸지 않음)
- Produces: 없음(시험 정정)

- [ ] **Step 1: 시험을 실제 연도판으로 바꾼다**

  `variants.with_bosses`·`monkeypatch.setattr(balance, "edition", ...)`를 지운다. 씨앗 0~3을 돈다.

```python
def test_tournament_estimate_runs_seven_rounds():
    """진화 보스 설계 14절: 실제 연도판(보스 체력 372)으로 대회 어림이 일곱 판을 끝낸다. ..."""
    from tools import dev_ministry_fighter_balance as balance
    assert balance.edition().bosses                       # 실제 보스(edition.json)로 잰다(대역 보스 아님)
    for seed in range(4):
        run = balance.tournament_minutes(1, seed=seed)[0]
        assert run.finished and len(run.by_stage) == 7 and all(run.by_stage), (seed, run)
        assert run.by_stage[6] <= 6, (seed, run)          # 최종 보스에서 다시 겨루기 6번 이하(실측 1·4·1·1)
```

  설명에는 정정을 적는다. 셋째 묶음의 '벽(4~93번)'은 대역 보스(체력 600)로 잰 값이었다. 실제 보스로는 씨앗 0~7에서 모두 우승했고, 최종 보스 1~6번(평균 2.8), 중간 보스 1~6번(평균 1.8), 대회 19~34분이었다.

- [ ] **Step 2: 돌려 본다**

  Run: `"$PY" -m pytest tests/test_ministry_fighter_tools.py -k "tournament" -q`

  Expected: PASS. 기록 정정이라 RED가 없다. 지금 코드에서 통과해야 정정이 맞다.

- [ ] **Step 3: Commit**

```bash
git add tests/test_ministry_fighter_tools.py
git commit -m "test(ministry-fighter): 대회 어림은 실제 보스로 — 셋째 묶음의 보스 벽은 대역 보스(체력 600)로 잰 값"
```

### Task 2: 보통 사슬 콤보 15%와 판 길이·결승 보정 기준

**Files:**
- Modify: `ministry_fighter/cpu.py`(`LEVELS["normal"]`, 86째 줄 주석)
- Modify: `tests/test_ministry_fighter_cpu.py`(`ROUND_LOW`, `test_the_final_is_a_little_stronger_not_a_wall`)

**Interfaces:**
- Produces: `cpu.LEVELS["normal"].chain == 15`. `boosted`는 그대로라 결승은 20이다.

- [ ] **Step 1: 시험을 사용자 기준으로 되돌린다(RED)**

  - `ROUND_LOW` 상수와 그 '임시' 문단을 지우고 단언을 `20 <= seconds <= 32`로 쓴다.
  - 결승 보정 단언을 `10 <= final < plain`으로 쓴다.
  - 두 설명의 '임시' 문단은 결과 기록으로 바꾼다(값은 Step 4에서 채운다).

- [ ] **Step 2: 실패를 본다**

  Run: `"$PY" -m pytest tests/test_ministry_fighter_cpu.py -k "rounds_mostly_end_by_ko or final_is_a_little_stronger" -q`

  Expected: FAIL 둘 — `(18.3..., 0)`과 `(23, 23)`.

- [ ] **Step 3: `LEVELS["normal"]`의 `chain=25` → `chain=15`**

  86째 줄 주석을 바꾼다: 보통 15%는 승률 묶음(2026-11-21 사용자 결정)이 정한 값이다.

- [ ] **Step 4: 통과를 본다**

  Run: Step 2와 같은 명령.

  Expected: PASS. 실측(설계 4절)은 판 20.2초·시간 끝 0, 보통 24·결승 15다. 실제 값을 설명에 적는다.

- [ ] **Step 5: Commit**

```bash
git add ministry_fighter/cpu.py tests/test_ministry_fighter_cpu.py
git commit -m "feat(ministry-fighter): 보통 컴퓨터 사슬 콤보 25% → 15%, 판 길이 20초·결승 보정 '<' 기준 되돌림"
```

### Task 3: 복지부·성평등부 한 콤보 72 이하

**Files:**
- Modify: `ministry_fighter/data/2026/characters/welfare.json`(`special_checkup_heavy` hits damage)
- Modify: `ministry_fighter/data/2026/characters/family.json`(`special_regards_ex` projectile damage)
- Modify: `tools/dev_ministry_fighter_combo.py`(`STRONGEST["welfare"]`·`["family"]`와 피해 주석)
- Modify: `tests/test_ministry_fighter_combo.py`(`OVER_HALF`, xfail, `test_known_overshoot_*` 둘)

**Interfaces:**
- Consumes: `combo.search_strongest(character, width=6) -> ((lead, steps, delays), damage)`, `combo.strongest_damage(who) -> int`
- Produces: 22명 모두 `strongest_damage(who) <= 72`

- [ ] **Step 1: xfail을 걷는다(RED)**

  - 지울 것: `OVER_HALF`, `test_strongest_known_combos_stay_under_half_health`의 xfail 매개변수, `test_known_overshoot_is_the_only_failure_the_xfail_accepts`, `test_known_overshoot_stays_as_recorded`
  - 남길 것: 매개변수는 `WHO` 그대로

- [ ] **Step 2: 실패를 본다**

  Run: `"$PY" -m pytest tests/test_ministry_fighter_combo.py -k "strongest_known" -q`

  Expected: FAIL 둘 — welfare `84`, family `76`.

- [ ] **Step 3: 자료를 고친다**

  - `welfare.json` `special_checkup_heavy` 타격 피해 `[3,3,3,3,3,4]` → `[2,2,2,2,2,3]`(합 19 → 13). 약 8 ≤ 강 13 ≤ 강화판 25.
  - `family.json` `special_regards_ex` 탄 피해 `8` → `6`(2타 16 → 12). 강 10 ≤ 강화판 12.
  - 메모리 실험값: 복지부 가장 센 길 72, 성평등부 72(새 길: 강 → 올려치기 → 강 → 앉아 강 → 약 → 강 → 초필살기).

- [ ] **Step 4: 가장 센 길을 다시 찾아 적는다**

  Run: `"$PY" tools/dev_ministry_fighter_combo.py --strongest --who welfare --who family`(약 1분 반)

  Expected: 둘 다 `피해 72` 이하. 찍힌 길로 `STRONGEST`의 두 항목과 `# 피해 N` 주석, 위 설명 주석(2026-11-21 사용자 '마지막 균형 때')을 고친다.

- [ ] **Step 5: 통과를 본다**

  Run: `"$PY" -m pytest tests/test_ministry_fighter_combo.py tests/test_ministry_fighter_content.py -q`

  Expected: PASS(xfail 0).

- [ ] **Step 6: Commit**

```bash
git add ministry_fighter/data/2026/characters/welfare.json ministry_fighter/data/2026/characters/family.json tools/dev_ministry_fighter_combo.py tests/test_ministry_fighter_combo.py
git commit -m "fix(ministry-fighter): 복지부 건강 검진 강·성평등부 따뜻한 안부 강화판 피해 — 한 콤보 84·76 → 72"
```

### Task 4: 남은 캐릭터 손질과 임시 한계 되돌리기

**Files:**
- Modify: `tests/test_ministry_fighter_cpu.py`(`NORMAL_LOW`·`HARD_LIMIT`·`FINAL_BOSS_LOW`·`TOTAL_SHARE`와 세 시험의 설명)
- Modify: `ministry_fighter/data/2026/characters/<손볼 캐릭터>.json`(타격·탄 `damage`만), 보스는 `boss_budget.json`·`boss_finance.json`
- Modify: `tools/dev_ministry_fighter_combo.py`(피해를 올린 캐릭터의 `STRONGEST`)

**Interfaces:**
- Consumes: Task 2·3의 상태
- Produces: 임시 상수 없음

- [ ] **Step 1: 한계를 사용자 기준으로 되돌린다(RED)**

  - 아무 단추 대역: 보통 `16 <= wins <= 48`, 어려움 `<= 8`
  - 보통끼리 합계: `0.4 * games <= total <= 0.6 * games`
  - 최종 보스: `24 <= final <= 48`
  - 임시 상수 넷과 '임시' 문단을 지운다(이력은 결과 기록 한 줄로 남긴다).

- [ ] **Step 2: 실패를 본다**

  Run: `"$PY" -m pytest tests/test_ministry_fighter_cpu.py -k "masher_beats_easy or every_character_is_even or bosses_sit_in" -q`(약 6분)

  Expected: FAIL. 설계 5절의 넷이 밖이다: 행안부 대역 보통 15, 기획처 합계 554, 법무·복지부 어려움 대역 10·9, 최종 보스 22. Task 3 뒤라 숫자가 조금 다를 수 있다. 실제 값을 장부에 적는다.

- [ ] **Step 3: 피해를 손본다(차례마다 재기)**

  - 차례마다 한두 캐릭터의 피해를 ×0.95~1.05 정도로 조금 바꾼다. 기본기 묶음이나 특수기 하나 단위로 바꾸고, 반올림으로 그대로인 값은 1씩 옮긴다.
  - 잰다: `"$PY" tools/dev_ministry_fighter_balance.py --seeds 0-7 --jobs 12`(표 ①·②)와 보스 표.
  - 장부에 '차례 N: 바꾼 것 → 숫자'를 남긴다.
  - 방향:
    - 대역이 너무 못 이기는 캐릭터(보통 16 밑)는 약하게, 너무 이기는 캐릭터(보통 48 위, 어려움 8 위)는 세게 한다.
    - 합계 547 위는 약하게, 365 밑은 세게 한다.
    - 최종 보스 22는 `boss_budget.json`을 약하게 한다. 대회 어림이 끝나는지 함께 본다.
  - **8차례 안에 못 맞추면** 남은 초과를 숫자와 함께 사용자에게 묻는다(5단계 ①처럼 '여기서 확정, 기준 조금 넓힘' 여부).

- [ ] **Step 4: 손본 기술을 확인한다**

  - 손본 기술마다 약 ≤ 강 ≤ 강화판(피해 합)을 확인한다.
  - 피해를 올린 캐릭터는 `--strongest --who <id>`로 다시 찾는다. 72 이하인지 보고 `STRONGEST`를 고친다.

- [ ] **Step 5: 통과를 본다**

  Run: `"$PY" -m pytest tests/test_ministry_fighter_cpu.py tests/test_ministry_fighter_combo.py tests/test_ministry_fighter_content.py tests/test_ministry_fighter_tools.py -q`

  Expected: PASS(균형 시험 모두, xfail 0).

- [ ] **Step 6: Commit**

  손본 캐릭터 자료, 시험, 도구를 커밋한다.

  메시지: `fix(ministry-fighter): 승률 다시 맞추기 — <캐릭터들> 피해 손질, 임시 한계를 사용자 기준으로`

### Task 5: 기록·체험판·검증

**Files:**
- Modify: `docs/superpowers/specs/2026-11-20-ministry-fighter-combo-design.md`(14.4·14.6에 보통 15%·한계 되돌림 한 줄씩)
- Modify: `docs/superpowers/specs/2026-11-12-ministry-fighter-design.md`(4절 컴퓨터 상대 줄, 16절 표 한 줄)
- Modify: `docs/superpowers/specs/2026-11-21-ministry-fighter-balance-design.md`(상태: 구현 끝, 바꾼 수치)
- Modify: `docs/work/2026-11-13-ministry-fighter.md`(새 절 '넷째 묶음 — 승률 다시 맞추기'. 셋째 묶음의 '벽' 줄 뒤에 정정 한 줄)
- 추적 안 함: `output/design/ministry-fighter-20261113/web/rebuild_local.sh`

- [ ] **Step 1: 다른 씨앗으로 잰다(Review Focus 1)**

  씨앗 8~15로 대역 표·보스·짝 합계를 잰다(`--seeds 8-15 --jobs 12`, 보스는 `boss_table`). 실제 보스 대회 어림 씨앗 0~7도 잰다. 단언 없이 작업 기록에 적는다.

- [ ] **Step 2: 문서를 고친다**

  - 작업 기록 새 절:
    - 바꾼 수치 표(5단계 ①의 꼴: 캐릭터·기술·전 → 후)
    - 숫자(씨앗 0~7과 8~15)
    - 판단(Ruling)
    - 사용자 확인 목록(손본 기술, 복지부 건강 검진 강 19 → 13의 손맛)
  - 설계 문서 세 곳을 고친다.

- [ ] **Step 3: 체험판을 로컬로 다시 묶는다(Review Focus 4)**

  - `bash output/design/ministry-fighter-20261113/web/rebuild_local.sh`를 돌린다.
  - 미리보기에서 `py.runPython`으로 복지부 `special_checkup_heavy` 피해 합이 13인지 본다. 콘솔 오류 0도 본다.
  - 게시하지 않는다.

- [ ] **Step 4: 묶음 끝 quick(혼자, 백그라운드)**

  Run: `"$PY" tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py`(약 17분, 도는 동안 추적 파일을 고치지 않는다)

  Expected: 실패 0, xfail 0. 실행 ID와 `output/harness/<run-id>/summary.md`를 작업 기록에 적는다.

- [ ] **Step 5: Commit**

```bash
git add docs/
git commit -m "docs(ministry-fighter): 승률 다시 맞추기 기록(바꾼 수치·숫자·quick)"
```
