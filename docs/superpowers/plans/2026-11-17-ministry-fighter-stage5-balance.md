# 「정부대전 2026」 5단계 ① 구현 계획: 선택판 순서·컴퓨터 규칙 정리·대회 길이·스무 명 균형

> **상태(2026-11-17):** 사용자 승인("추천대로" = Native) 뒤 과제 1~6 구현. 결과는 [작업 기록](../../work/2026-11-13-ministry-fighter.md) '5단계 ①'.
>
> **작업자에게:** 필수 하위 기술: superpowers:subagent-driven-development(권장) 또는 superpowers:executing-plans로 과제 순서대로 실행한다. 단계는 체크박스(`- [ ]`)로 추적한다. **관문이 둘 있다: 과제 1에서 선택판 순서, 과제 4에서 대회 길이를 사용자가 고른 뒤에만 다음 단계로 간다.**

**목표:** 스무 명이 다 들어온 명단의 승률을 한 번에 맞추고(사용자 결정 2026-11-14), 대회 한 번을 목표 20~30분 안으로 줄이고, 선택판 순서를 정한다. 기후노트 앱에 붙이는 일은 다음 계획(5단계 ②)이다.

**구조:**
- 순서가 중요하다. 선택판 순서(명단 순서)는 승률표의 짝 순서와 대회 상대 뽑기를 바꾸므로 맨 먼저 정한다 → 결과를 바꾸는 컴퓨터·엔진 결함을 고친다 → 판 길이를 정한다(체력·시간을 바꾸면 균형을 다시 재야 하므로 균형 전에) → 스무 명 승률을 맞춘다 → 대회 길이를 다시 재고 마무리한다.
- 균형 도구(`tools/dev_ministry_fighter_balance.py`)는 씨앗 넷으로만 나눠 돌아 열두 코어 중 넷만 쓴다. 스무 명이면 짝 승률 시험이 하네스의 시험당 120초를 넘으므로 일을 더 잘게 나눈다(결과는 한 프로세스와 비트 단위로 같다).
- 엔진·그림은 그대로다. 손대는 것은 캐릭터 자료의 수치, 컴퓨터 규칙, 판 길이 상수(관문에서 고른 것만)다.
- 시험은 가볍게 한다(사용자 결정 2026-11-14): 과제마다 바꾼 파일의 시험만, 계획 끝에 quick 한 번. `full`은 앱 코드를 바꾸는 5단계 ②에서 돌린다.

**기술:** Python 3.13, PySide6 6.11.2, pytest. 새 의존성 없음.

**설계 문서:** [게임 설계](../specs/2026-11-12-ministry-fighter-design.md) 2절(서열·정책 평가로 읽히는 강약 금지), 3절(20~30분, 일곱 판, 진 겨루기 이어 하기), 4절(3대3, 60초 판, 컴퓨터 상대, '쉬움은 처음 하는 사람이 끝까지'), 5절(명단 — 정부조직법 순서), 12절(균형 검사), 14절 4·5단계, 18절. [진화 보스 설계](../specs/2026-11-15-ministry-fighter-evolved-bosses-design.md) 5절(보스 세기는 결승 보정과 보스 자료로, 승률 맞추기 때 정한다). [오프닝 설계](../specs/2026-11-15-ministry-fighter-opening-design.md)(출전 순서 `roll_call`은 이미 정부조직법 순서). 미룬 결함 목록은 [작업 기록](../../work/2026-11-13-ministry-fighter.md) '미해결과 인계'의 '20명이 다 들어온 뒤 한 번에 할 균형'과 각 묶음의 '미룬 사소'.

## 다음 계획(5단계 ②, 이 계획이 끝난 뒤 따로 쓴다)

앱에 붙이기: **우리 기관 고르기**(설계 3절 2번. 저장 필드 `Progress.home`만 있고 화면·커서는 아직 없다, 5단계 ① 과제 1에서 확인) → 진화 보스·엔딩·오프닝·3단계 사소 가운데 화면·저장에 닿는 것 정리 → 선택형 미니앱 공용 연결에 '초기화 성공 때 자기 데이터 지우기'(선택 항목) → 아이콘 시안 2~3개 관문 → 주머니 등록 줄 → 라이선스 창에 Neo둥근모(OFL) → `build.spec` 폴더 조건 묶기·excludes 대조 → 문구·그림 전체 훑어보기 관문(설계 2절 위험) → `docs/MINISTRY_FIGHTER.md`·AGENTS.md·ARCHITECTURE·UI_PATTERNS·TESTING → `full`·PowerShell `release`·EXE 크기·시작 시간·메모리·`exe_handoff_check`. main 병합·push는 그 뒤 사용자가 요청할 때만.

## Global Constraints

- 일정 DB(v19)·Export(v4)·salt·암호문·설정 키·자동백업에 손대지 않는다. 게임 저장 형식(`savefile.SAVE_VERSION = 1`)을 바꾸지 않고, 이 계획 전에 만든 저장도 그대로 읽고 이어 한다.
- `random`을 import하지 않는다(주사위는 `secrets` 기반 객체 주입, 시험은 `SeededDice`). 문자열을 넣는 변수·상수 이름을 `ip`로 끝내지 않는다. `bare except`·이유 없는 `except/pass` 금지([보안 코딩](../../CODING_STANDARDS.md)).
- 승인된 겉모습·배색·자세·그림은 바꾸지 않는다(설계 13절). 굽기 `tools/dev_ministry_fighter_bake.py --check`가 0이어야 한다.
- 능력치 총량은 스무 명이 같다(설계 2절). 기획처·재경부를 다른 캐릭터보다 세게 만들지 않는다(보스 세기는 보스 자료와 보정으로만).
- 기술 이름·커맨드 모양·기본기 수·특수기 수를 바꾸지 않는다.
- 작업은 브랜치 `ministry-fighter`(작업 폴더 `.claude/worktrees/ministry-fighter`)에서만. main 병합·push 금지.
- Git Bash에서는 `D:/04_Project/GC/MyDesktopCalendar/.venv/Scripts/python.exe`만 쓴다(그냥 `python`은 멈춘다).
- 커밋 꼬리: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## 이 계획에서 제가 정한 것 (뒤집을 수 있음)

| 항목 | 정한 값 | 이유 |
|---|---|---|
| 계획 나누기 | 5단계를 ①게임 안(이 계획)·②앱에 붙이기로 나눈다 | 둘은 서로의 결과를 쓰지 않는다. ①은 게임 폴더·도구·시험만, ②는 기후노트 공용 파일(`src/`·`build.spec`)을 바꾸고 `full`·`release`가 따른다 |
| 선택판 순서(추천) | **정부조직법 순서**: 오프닝 출전 순서 `roll_call`과 같다(`budget, finance, science, education, foreign, unification, justice, defense, interior, veterans, culture, agriculture, industry, welfare, climate, labor, family, land, ocean, sme`). 과제 1 관문에서 지금 순서(만든 순서)와 그림으로 비교해 고른다 | 설계 5절 명단이 이 순서이고 오프닝이 이미 쓴다. 만든 순서는 묶음 순서라 뜻이 없다 |
| 제목 화면 양옆 | 그대로(`screens.TITLE_PAIR` = 기후부·국방부) | 명단 순서와 무관하게 고정해 두었다 |
| 판 길이 후보(과제 4 관문) | 가 그대로(60초·체력 그대로) / 나 판 시간 45초 / 다 체력 0.8배(스무 명·보스 모두) / 라 나+다 | 보통 컴퓨터끼리 판의 약 80%가 시간 끝이라 시간이 가장 직접 듣는다. 체력만 줄이면 시간 끝 판이 덜 줄어든다. 넷을 재어 숫자로 보여 준다 |
| 균형 목표(스무 명) | 지금 시험 그대로: 아무 단추 대역이 이기는 판 쉬움 85% 이상·쉬움 결승 60% 이상·보통 25~55%·어려움 10% 이하(40판 기준 34·24·10~22·4), 난이도가 오를수록 줄어듦, 보통 컴퓨터끼리 캐릭터마다 합계 40~60%·어느 짝도 25~75% | 열 명 때 맞춘 기준(작업 기록 '몸 다양화·2묶음' 과제 8) |
| 보스 목표(새로) | 보스 3:1 겨루기에서 내 쪽 대역이 이긴 수: **쉬움**에서 아무 단추 대역이 중간·최종 보스 모두 50% 이상, **보통**에서 보통 컴퓨터 대역이 중간 40~70%·최종 30~60%, 아무 단추 대역이 최종 5~35%. 어려움은 재지 않는다 | 설계 4절 '쉬움은 처음 하는 사람이 끝까지'. 보통은 특수기를 익힌 사람이 몇 번 안에 넘는 벽(지금 보통 컴퓨터 대역 중간 17/20·최종 14/20, 아무 단추 7/20·1/20) |
| 씨앗 | 시험 씨앗 0~3, 확인 씨앗 4~7. 확인 씨앗은 여덟 합으로 보고 목표에서 5%p 안쪽 벗어남은 작업 기록에 남긴다 | 열 명 때와 같다 |
| 손대는 것 | 캐릭터·보스 자료의 수치(피해·시동·전진·판정 상자·경직·밀어내기·걷기·달리기·보스 체력), 컴퓨터 키트(`cpu._Kit`)·난이도 표(`cpu.LEVELS`)·보스 보정(`cpu.BOOST`) | 겉모습·그림은 승인된 것이다 |
| 몸 크기 상수 | `cpu.HALF_BODY`·`BODY_TOP`·`match.SPARK_HEIGHT` 그대로 | 캐릭터마다 읽게 하면 모든 컴퓨터 판단이 흔들린다(몸 다양화 과제 8). 맞추다 이것 때문에 안 되면 멈추고 사용자에게 알린다 |
| 우연한 커맨드 | 법무부에만 있던 `_no_stray_super`를 모든 캐릭터·모든 커맨드 기술로 넓힌다(`_no_stray_command`) | 막기(↙)→물러서기(←)→단추가 ↓↙←+단추로, 앉았다 달려 ↓↘→가 필살기로 읽혀 고르지 않은 기술이 나간다(작업 기록 '20명 뒤 균형', 4묶음 과제 1) |
| 하트 불씨 | 성평등부 따뜻한 안부 `life` 약 140·강 120·강화판 120 → 100·90·90 | 맞지 않으면 다 살 때까지 다음 ↓↘→가 기본기로 나간다. 기후부 바람은 최대 거리에서도 약 95틱(4묶음 사소 ④) |
| 이번에 넣지 않는 것 | 앱 등록·라이선스·빌드·문서(5단계 ②), 화면·저장 사소(진화 보스 ①~⑧·엔딩 ①~⑥·오프닝 ①~⑧·3단계 사소, 5단계 ②), 판정이 그림보다 큰 특수기(4묶음 사소 ③, 그림을 바꿔야 해 승인된 겉모습에 닿는다), `sound_low` 그림(3묶음 사소 3, 같은 이유) | 설계 14절 |

## Review Focus

- **옛 저장 이어 하기**: 이 계획 전 순서로 만든 진행 중 대회 저장을 열면 같은 내 팀·같은 남은 상대·같은 `beaten`으로 이어진다(저장은 식별자로 남는다고 믿지 말고 시험으로 고정). → 과제 1 단계 4.
- **우리 기관 커서**: '우리 기관'을 고른 사람이 순서가 바뀐 뒤 팀 짜기를 열면 커서가 그 부처 칸에 놓인다. → 과제 1 단계 4.
- **고른 커맨드는 그대로**: 우연한 커맨드를 막는 규칙이 컴퓨터가 고른 특수기·필살기·이어 넣기(기본기가 닿은 뒤 특수기)를 막지 않는다. → 과제 3 단계 1.
- **판 시간을 줄였을 때**: 시계 숫자가 새 시간에서 시작하고, 연습 판은 여전히 ∞이며, 보통 컴퓨터끼리 비기는 판이 5% 이하다(시간 끝 판정이 늘면 같은 비율로 비기는 판이 는다). → 과제 4 단계 4.
- **처음 하는 사람이 쉬움에서 끝까지**: 아무 단추 대역이 쉬움에서 두 보스(3:1)를 넘는다. → 과제 5 단계 2.

---

### Task 1: 선택판 순서 (관문)

**Files:**
- Modify: `ministry_fighter/data/2026/edition.json`(`characters` 순서만, 관문에서 정부조직법 순서를 고른 경우)
- Modify: 명단의 자리(첫째·둘째)를 기대던 시험들(아래 단계 5에서 찾는다)
- Test: `tests/test_ministry_fighter_content.py`, `tests/test_ministry_fighter_flow.py`

**Interfaces:**
- Produces: 명단 순서 `tuple(edition.characters)`. 과제 2~6의 승률표·대회 어림이 이 순서를 쓴다.

- [ ] **Step 1: 두 순서의 팀 짜기 화면 그림을 만든다** — `tools/dev_ministry_fighter_reel.py --screens`(엔딩 과제 1에서 만든 정지 화면 도구)로 팀 짜기 화면을 배율 4로 두 장: 지금 순서, 명단을 `roll_call` 순서로 바꾼 임시 판(자료 파일을 고치지 않고 도구 안에서 `dataclasses.replace(edition, characters=…)`). 연습 고르기(보스 두 칸이 명단 뒤)와 엔딩 모음 5×4도 같은 두 순서로 한 장씩. 그림은 `output/design/ministry-fighter-20261117-s5/order/`(추적하지 않음).
- [ ] **Step 2: 사용자에게 보내고 고르게 한다** — SendUserFile로 그림을 보내고 "선택판 순서를 어느 쪽으로 할까요?"를 묻는다. 선택지: **정부조직법 순서(오프닝과 같음, 추천)** / 지금 순서(만든 순서). 답을 장부 `Ruling:` 줄로 남긴다. **답을 받기 전에는 단계 3으로 가지 않는다.** 지금 순서를 고르면 단계 3·5는 건너뛰고 단계 4의 시험만 넣는다.
- [ ] **Step 3: 순서 시험을 먼저 쓴다**

```python
def test_the_pick_board_follows_the_government_organization_act(edition):
    """선택판·연습·엔딩 모음은 명단 순서이고, 명단은 오프닝 출전 순서(정부조직법)와 같다(5단계 ① 과제 1 사용자 결정)."""
    from ministry_fighter.opening import load_opening
    opening = load_opening(data_folder(), edition)          # data_folder: 이 시험 파일이 edition을 읽는 폴더와 같은 도우미
    assert tuple(edition.characters) == tuple(entry.id for entry in opening.roll_call)
```
(실행해 실패를 본다.)

- [ ] **Step 4: 옛 저장·우리 기관 시험을 쓴다** (`tests/test_ministry_fighter_flow.py`)

```python
def test_a_tournament_saved_in_the_old_order_continues_the_same(edition, app_dir):
    """만든 순서 명단에서 저장한 진행 중 대회(2회전, beaten 1)를 새 순서 명단으로 열면 같은 팀·같은 남은 상대·같은 beaten."""

def test_our_ministry_cursor_lands_on_its_cell_after_reordering(edition, app_dir):
    """우리 기관 = 'labor'이면 팀 짜기 첫 커서가 명단에서 labor의 자리(새 순서 15번째 칸)에 놓인다."""
```
옛 순서의 저장은 시험 안에서 `progress.to_dict()`로 만든 사전을 `savefile.write`로 쓴다(파일 고정본을 넣지 않는다).

- [ ] **Step 5: `edition.json`의 `characters`를 `roll_call` 순서로 바꾸고 게임 시험 전부를 돌린다** — `quick --tests tests/test_ministry_fighter_*.py`. 명단의 앞 둘·앞 셋을 기대던 시험(예: `balance.character_wins`의 기본 짝, `tournament_minutes`의 '명단 앞 셋')은 기대값을 고치지 말고 식별자를 이름으로 주게 고친다(`ids=("climate", "defense")`). 대회 어림 도구의 팀은 `MY_TEAM`처럼 이름으로 고정한다.
- [ ] **Step 6: 커밋** — `feat: 정부대전 선택판을 정부조직법 순서로(오프닝 출전 순서와 같다)`.

### Task 2: 균형 도구를 열두 갈래로, 판 길이 후보를 재는 옵션

**Files:**
- Modify: `tools/dev_ministry_fighter_balance.py`
- Modify: `ministry_fighter/match.py`(상수 `ROUND_TICKS = 3600`), `ministry_fighter/team.py`·`ministry_fighter/flow.py`(기본값을 그 상수에서 읽기)
- Test: `tests/test_ministry_fighter_tools.py`, `tests/test_ministry_fighter_match.py`

**Interfaces:**
- Produces: `match.ROUND_TICKS: int`(모듈 상수, 판 시간 틱). `Match(..., round_ticks: int | None = None)`·`TeamBout(..., round_ticks: int | None = None)`는 `None`이면 부를 때의 `match.ROUND_TICKS`를 쓴다.
- Produces: `masher_wins_by_cpu(level, matches, seed=0, *, final=False, ids=None, indices: range | None = None) -> dict`, `win_table(level, matches, seed=0, ids=None, pairs: range | None = None) -> dict`(짝 번호 범위만 돈다, 주사위 씨앗은 원래 짝 번호를 쓴다), `masher_table(..., jobs)`·`win_tables(..., jobs)`는 일을 `jobs`개보다 많게(씨앗 × 범위 조각) 나눠 돈다. `jobs` 기본값은 1 그대로, 시험의 `JOBS`는 `os.cpu_count()`까지.
- Produces: `scaled_edition(factor: float) -> Edition`(캐릭터·보스 `stats.health`를 `round(health * factor)`로), `bout_wins(stand_in, bouts, seed=0, *, final=False, boss=None, level="normal") -> int`(상대 컴퓨터 난이도), `boss_table(stand_in, bouts, seeds, *, boss, level="normal", jobs=1) -> int`(씨앗마다 `bout_wins`를 더한 수, 씨앗 × 겨루기 번호 범위로 나눠 돈다).
- Produces: `round_lengths(...)`가 `(평균 초, 시간 끝 판 수, 비긴 판 수)` 세 값을 돌려준다(부르는 곳은 앞 둘만 쓰던 것을 고친다).
- Produces: 명령줄 `--round-ticks N`, `--health-scale F`(표·대회 어림·결승 측정 모두에 적용), `--level LEVEL`(`--finals`의 상대 난이도).

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
def test_finer_jobs_give_the_same_numbers():
    trio = ("climate", "defense", "budget")       # 짝 셋: 조각 경계가 짝 사이에 걸린다
    assert balance.win_tables("normal", 2, (0, 1), ids=trio, jobs=5) == balance.win_tables("normal", 2, (0, 1), ids=trio, jobs=1)
    assert balance.masher_table("normal", 6, (0, 1), ids=trio, jobs=5) == balance.masher_table("normal", 6, (0, 1), ids=trio, jobs=1)

def test_round_ticks_default_follows_the_module_constant(monkeypatch, climate):
    monkeypatch.setattr(match_module, "ROUND_TICKS", 2700)
    assert Match(climate, climate, intro=False).round_ticks == 2700

def test_health_scale_scales_every_fighter():
    plain, smaller = balance.edition(), balance.scaled_edition(0.8)
    assert all(smaller.fighters[i].stats.health == round(plain.fighters[i].stats.health * 0.8) for i in plain.fighters)
```
- [ ] **Step 2: 실행해 실패를 본다** — `.venv/Scripts/python.exe -m pytest tests/test_ministry_fighter_tools.py tests/test_ministry_fighter_match.py -q -k "finer_jobs or round_ticks_default or health_scale"`.
- [ ] **Step 3: 구현한다** — 조각은 `masher`는 판 번호 범위, `win`은 짝 번호 범위로 자른다(씨앗 식 `seed*1000+index`·`seed*100000+pair_index*1000+index`를 그대로 써서 결과가 같다). `--health-scale`은 도구의 `edition()` 대신 `scaled_edition`을 쓰게 하는 모듈 값으로, `--round-ticks`는 `match.ROUND_TICKS`를 바꿔 넣는다(도구 안에서만, 게임 코드는 상수를 읽기만 한다).
- [ ] **Step 4: 실행해 통과를 보고, 스무 명 기준 표를 잰다** — `--seeds 0-3 --jobs 12`로 표 ①·②와 `--finals 20`(보통·쉬움 둘)을 한 번 돌려 걸린 시간과 숫자를 장부에 남긴다(과제 3 뒤에 다시 재므로 기록만). 짝 승률 표 하나가 100초를 넘으면 장부에 적고 과제 5의 판 수를 그에 맞춘다.
- [ ] **Step 5: 커밋** — `feat: 정부대전 균형 도구를 잘게 나눠 돌리고 판 길이 후보 옵션(--round-ticks·--health-scale·--level)`.

### Task 3: 결과를 바꾸는 컴퓨터·엔진 결함 고치기

**Files:**
- Modify: `ministry_fighter/cpu.py`, `ministry_fighter/match.py`(넘어지는 상대 겹침), `ministry_fighter/data/2026/characters/family.json`(하트 불씨), `advance` 첫 틱이 0인 캐릭터 자료들
- Modify: `ministry_fighter/content.py`(`advance` 첫 틱 검사)
- Test: `tests/test_ministry_fighter_cpu.py`, `tests/test_ministry_fighter_match.py`, `tests/test_ministry_fighter_content.py`

**Interfaces:**
- Consumes: 과제 2의 `balance` 도구(실측 확인).
- Produces: `Cpu._planned: str | None` — 지금 계획이 커맨드 기술이면 그 모양 이름(`"qcf"`·`"qcb"`·`"charge_up"`·`"super"`), 기본기·움직임이면 `None`. `Cpu._no_stray_command(me, frame) -> InputFrame`가 `_no_stray_super`를 대신한다.

- [ ] **Step 1: 우연한 커맨드 시험을 쓴다**

```python
@pytest.mark.parametrize("who", ROSTER_AND_BOSSES)        # 명단 스무 명과 보스 둘: tuple(load_edition(...).fighters)
def test_a_computer_starts_only_the_command_moves_it_chose(edition, who):
    """보통 컴퓨터가 기력 가득(판마다 meter 100으로 채움)으로 보통 컴퓨터와 1,800틱 × 씨앗 2개를 겨루는 동안
    시작한 특수기·필살기·강화판은 모두 그때의 _planned와 같은 모양이다(막기→물러서기→단추, 앉았다 달려 ↓↘→)."""

def test_chosen_cancels_still_come_out(edition):
    """기본기가 닿은 뒤 고른 특수기로 잇는 수가 고치기 전과 같다(기후부·국방부 보통끼리 씨앗 0~3, 고치기 전 수를 먼저 재어 적는다)."""
```
- [ ] **Step 2: 나머지 결함 시험을 쓴다**

```python
def test_calm_does_not_count_while_the_other_is_down_held_or_getting_up(edition):
    """상대가 넘어짐·잡힘·일어서기인 틱에는 Cpu._calm이 늘지 않는다(몸 다양화 사소 4: 늘 막는 상대를 일어선 뒤 40틱 안에 25→73번 잡았다)."""

def test_grab_reach_counts_the_grab_advance(edition):
    """통일부 보통 컴퓨터: 약 붙잡기는 닿지 않고 강 붙잡기가 전진까지 더해 닿는 거리에서 _grab_input이 강을 고른다(3묶음 사소 2)."""

def test_a_full_meter_counter_super_waits_for_an_approaching_jump(edition):
    """법무부 보통 컴퓨터(기력 가득)는 거리 70에서 제자리 점프만 되풀이하는 상대에게 900틱 × 씨앗 4개 동안 법 앞에 평등을 쓰지 않는다
    (5묶음 사소 ③). 뛰어드는 상대를 받는 기존 시험은 그대로 통과한다."""

def test_every_advance_starts_from_tick_one(edition):
    """엔진은 동작 틱 1부터 민다. 모든 캐릭터·보스 동작의 advance 구간 첫 틱은 1 이상이다(3묶음 사소 4: 질서 있는 대피 [0, 9, -23])."""

def test_heart_embers_do_not_linger(edition):
    """성평등부 따뜻한 안부 약·강·강화판의 탄 life는 100·90·90 이하다(4묶음 사소 ④)."""

def test_a_falling_fighter_does_not_bounce_off_an_overlapping_dasher(edition):
    """중기부 스타트업 강(넘어뜨리는 돌진)이 넘어지는 상대와 겹친 채 상대가 땅에 닿을 때, 그 틱에 둘 중 누구의 x도
    평소 몸 밀어내기 한 틱 값보다 크게 변하지 않는다(4묶음 사소 ①). 밀어내기 한 틱 값은 match.py에서 읽어 단언에 쓴다."""
```
`content.py`에는 `advance` 첫 틱이 0이면 `ContentError`를 내는 검사를 더한다(자료 검사가 다시 막는다).
- [ ] **Step 3: 실행해 모두 실패하는 것을 본다** — 바꾼 세 시험 파일을 `-k`로 돌린다. `test_chosen_cancels_still_come_out`의 기준 수는 이 단계에서 고치기 전 코드로 재어 시험에 적는다.
- [ ] **Step 4: 고친다** — `_no_stray_command`: 단추를 누르기 직전 입력 기록 사본으로 미리 읽어 `probe.commands(button)`의 첫 기술이 커맨드 기술인데 `_planned`와 다르면(기본기 계획이면 어느 커맨드든) 단추를 떼고 계획을 버린다. 받아넘기기 필살기는 '상대가 공중이고 내 쪽으로 다가오며 착지 전에 내 판정 거리 안에 들 때'만 쓴다. 넘어지는 동안(`state`가 넘어짐)은 몸이 부딪히지 않고 땅에 닿은 뒤 평소 밀어내기로 떨어진다. 자료 `advance`의 첫 틱 0은 1로, 하트 불씨 `life`는 표대로.
- [ ] **Step 5: 실행해 통과를 본다** — 바꾼 세 파일 전체(`-k` 없이)와 굽기 `--check`.
- [ ] **Step 6: 커밋** — `fix: 정부대전 컴퓨터의 우연한 커맨드·붙잡기 거리·쉬는 틱 세기·받아넘기기 필살기 헛쓰기, 전진 첫 틱·하트 불씨·넘어지는 상대 튕김`.

### Task 4: 대회 길이 (관문)

**Files:**
- Modify: 관문 결과에 따라 `ministry_fighter/match.py`(`ROUND_TICKS`) 그리고/또는 캐릭터·보스 자료의 `health`
- Modify: `tests/test_ministry_fighter_cpu.py::test_rounds_last_about_fifty_seconds_at_normal`, `tests/test_ministry_fighter_team.py::test_a_normal_bout_takes_two_and_a_half_to_four_minutes`(문턱을 새 길이에 맞춤)
- Test: `tests/test_ministry_fighter_match.py`, `tests/test_ministry_fighter_hud.py`(시계)

**Interfaces:**
- Consumes: 과제 2의 `--round-ticks`·`--health-scale`.
- Produces: 확정된 판 시간·체력. 과제 5의 모든 승률 측정이 이 값으로 잰다.

- [ ] **Step 1: 네 후보를 잰다** — 후보마다 `--tournament 6 --seed 0`(대회 어림 평균·범위·겨루기 수)과 `round_lengths("normal", 40, 0)`(스무 명 한 판 평균 초·시간 끝 비율·비긴 판)을 잰다: 가 `(그대로)`, 나 `--round-ticks 2700`, 다 `--health-scale 0.8`, 라 `--round-ticks 2700 --health-scale 0.8`. 표는 장부에 남긴다.
- [ ] **Step 2: 사용자에게 고르게 한다** — "대회 길이를 어떻게 줄일까요?"를 화면 결과로 묻는다: 후보마다 '한 판 약 N초(시간 끝 P%)·대회 약 M분'. 대회 어림은 보통 컴퓨터가 대신 친 값이고 사람이 더 자주 이기면 짧아진다는 것(모두 이기면 약 19분, 3단계 기록)과, 과제 5의 균형으로 다시 조금 바뀐다는 것을 한 줄로 붙인다. 추천은 25~30분에 드는 후보 가운데 바꾸는 것이 적은 쪽(가→나→다→라 순). **답을 받기 전에는 단계 3으로 가지 않는다.** 답은 장부 `Ruling:` 줄.
- [ ] **Step 3: 고른 값을 넣는다** — 시간은 `ROUND_TICKS`, 체력은 캐릭터·보스 자료의 `health`를 `round(health × 0.8)`로(자료만 고치는 일회성 스크립트는 장부 폴더에 둔다). '가'면 넣을 것이 없다.
- [ ] **Step 4: 시험을 고친다** — 판 길이 두 시험의 문턱을 새 값에 비례해(예: 45초면 한 판 30~42초, 한 겨루기 6750~10800틱) 고치고 독스트링에 결정 날짜를 적는다. 시험을 더한다:

```python
def test_the_clock_starts_from_the_round_time(climate):
    assert Match(climate, climate, intro=False).seconds_left() == match_module.ROUND_TICKS // TICKS_PER_SECOND

def test_practice_rounds_stay_endless(climate):
    """연습 판 시계는 판 시간과 무관하게 ∞다."""

def test_draws_stay_rare_at_normal():
    """보통 컴퓨터끼리 스무 명 40판에서 비긴 판이 2판 이하(5%)다."""
```
(`Match.seconds_left()`는 연습 판에서 `None`을 돌려준다(∞ 표시). 비긴 판은 과제 2의 `round_lengths` 셋째 값.)
- [ ] **Step 5: 바꾼 파일의 시험을 돌려 통과를 본다.**
- [ ] **Step 6: 커밋** — `feat: 정부대전 판 길이 <고른 후보>(대회 어림 M분)`.

### Task 5: 스무 명 승률 맞추기

**Files:**
- Modify: `tests/test_ministry_fighter_cpu.py`(`BALANCE_LATER`·`test_balance_tests_wait_only_until_twenty` 지우기, `TUNED` = 명단 전체, 보스 시험 둘)
- Modify: `ministry_fighter/data/2026/characters/*.json`(보스는 같은 폴더의 `boss_finance.json`·`boss_budget.json`), `ministry_fighter/cpu.py`(키트·난이도 표·보정)
- Test: `tests/test_ministry_fighter_cpu.py`, `tests/test_ministry_fighter_tools.py`, 자료를 바꾸면 `tests/test_ministry_fighter_content.py`·`test_ministry_fighter_fighter.py`·`test_ministry_fighter_match.py`·`test_ministry_fighter_team.py`(실패하면 문턱보다 원인을 먼저 본다)

**Interfaces:**
- Consumes: 과제 1 명단 순서, 과제 2 도구(`jobs`·`level`), 과제 3 규칙, 과제 4 판 길이.
- Produces: 스무 명·보스 둘의 최종 수치. 승률 시험 다섯(매개변수 포함)과 보스 시험 둘이 켜진 채 통과한다.

- [ ] **Step 1: 균형 시험을 켠다** — `BALANCE_LATER`와 그 다섯 표시, 지킴 시험 `test_balance_tests_wait_only_until_twenty`를 지운다. `TUNED = tuple(load_edition().characters)`(명단 전체, 이름은 그대로 두고 주석을 '스무 명 모두'로). `TUNED`를 상대 목록으로 쓰던 컴퓨터 시험(기획처 받아넘기기 횟수·통일부·해수부·법무부·보스 시작 수)은 상대가 스무 명으로 바뀌어 수가 달라질 수 있다: 문턱을 낮추기 전에 그 기술이 실제로 덜 나오는지(규칙이 깨졌는지) 먼저 본다. `JOBS = os.cpu_count() or 1`.
- [ ] **Step 2: 보스 시험 둘을 쓴다**

```python
def test_a_masher_gets_past_both_bosses_on_easy():
    """설계 4절: 쉬움은 처음 하는 사람이 끝까지. 아무 단추 대역이 쉬움 중간·최종 보스 3:1 겨루기 각각 씨앗 4개 × 10번 중 20번 이상."""
    for boss in ("boss_finance", "boss_budget"):
        assert balance.boss_table("masher", 10, tuple(SEEDS), boss=boss, level="easy", jobs=JOBS) >= 20

def test_bosses_sit_in_the_normal_band():
    """보통: 보통 컴퓨터 대역이 중간 보스 16~28/40, 최종 보스 12~24/40, 아무 단추 대역이 최종 보스 2~14/40."""
    assert 16 <= balance.boss_table("normal", 10, tuple(SEEDS), boss="boss_finance", jobs=JOBS) <= 28
    assert 12 <= balance.boss_table("normal", 10, tuple(SEEDS), boss="boss_budget", jobs=JOBS) <= 24
    assert 2 <= balance.boss_table("masher", 10, tuple(SEEDS), boss="boss_budget", jobs=JOBS) <= 14
```
- [ ] **Step 3: 재기 전 표를 남긴다** — `--seeds 0-3 --jobs 12`와 `--seeds 4-7 --jobs 12`로 표 ①(대역 승, 난이도 넷)·②(보통끼리 짝)·⑤(`--finals 10 --level easy`·`--level normal`)를 잰다. 장부에 캐릭터별 '대역 승 보통·어려움·보통끼리 승률' 표(작업 기록 '몸 다양화·2묶음' 과제 8의 표 모양)와 목표 밖 칸을 적는다.
- [ ] **Step 4: 맞춘다(되풀이)** — 한 번에 목표에서 가장 먼 캐릭터 둘~셋만 고치고 시험 씨앗으로 다시 잰다. 차례마다 장부에 '무엇을 왜 몇에서 몇으로'와 새 표를 남긴다. 원칙:
  - 먼저 원인을 본다(어느 기술에 지는지, 시간 끝인지 KO인지, 컴퓨터가 그 기술을 고르는지). 열 명 때처럼 컴퓨터 규칙 결함이면 규칙을 고치고 시험으로 지킨다.
  - 수치는 그 캐릭터의 기술 안에서 바꾸고, 한 캐릭터를 세게 할 때는 그만큼 다른 곳을 덜어 총량을 지킨다(피해 합·시동·사거리·빈틈).
  - 이미 맞춘 열 명은 많이 움직이지 않는다(문체부 대역·노동부 대역·국방부 대 문체부의 작은 벗어남은 이번에 함께 맞춘다).
  - 보스는 체력(지금 600 가안)과 `cpu.BOOST`로 맞추고 명단 캐릭터 수치는 보스 때문에 바꾸지 않는다.
  - 판 길이 두 시험(과제 4 문턱)도 깨지지 않게 한다.
  - 열두 차례를 넘겨도 목표 밖이 남으면 멈추고, 남은 칸과 원인을 사용자에게 알린다(목표를 넓힐지 사용자가 정한다).
- [ ] **Step 5: 확인 씨앗으로 다시 잰다** — 시험 씨앗이 모든 목표 안이면 확인 씨앗 4~7을 재고, 여덟 합으로 목표에서 5%p 넘게 벗어난 칸이 있으면 단계 4로 돌아간다. 그 안쪽 벗어남은 장부에 남긴다.
- [ ] **Step 6: 시험을 돌린다** — `tests/test_ministry_fighter_cpu.py`·`tests/test_ministry_fighter_tools.py`와 자료를 바꾼 캐릭터의 시험 파일 전부, 굽기 `--check` 0. 균형 시험 하나하나의 시간(`--durations=10`)이 100초 아래인지 본다.
- [ ] **Step 7: 커밋** — 맞추는 동안 차례마다 커밋해도 된다(`tune: 정부대전 균형 N차 — <캐릭터>`). 마지막은 `feat: 정부대전 스무 명 승률 맞추기와 보스 세기(균형 시험 다시 켬)`.

### Task 6: 다시 재기·영상·기록·최종 검토·quick

**Files:**
- Modify: `docs/work/2026-11-13-ministry-fighter.md`('5단계 ①' 절, '미해결과 인계'에서 고친 줄 지우기·옮기기, '검증 증거' 줄), `docs/superpowers/specs/2026-11-12-ministry-fighter-design.md`(3절 길이 줄, 4절 판 시간(바꿨다면), 5절 선택판 순서, 14절 5단계 ① 줄, 16절 결정 줄), `docs/superpowers/specs/2026-11-15-ministry-fighter-evolved-bosses-design.md`(보스 체력·세기 목표), 이 계획의 상태 줄

- [ ] **Step 1: 대회 어림을 다시 잰다** — `--tournament 6 --jobs 12`. 20~30분 밖이면 숫자와 함께 사용자에게 알린다(고치지 않고 묻는다).
- [ ] **Step 2: 영상** — 보통 컴퓨터끼리 대전 둘을 MP4로: 균형 전 가장 기울었던 짝 하나(5묶음 기록의 농식품부 대 복지부 1:5 또는 재기 전 표에서 가장 먼 짝)와 최종 보스전 하나(`--tour --stage 6`). `output/design/ministry-fighter-20261117-s5/`.
- [ ] **Step 3: 브라우저 확인판을 다시 묶는다** — 작업 폴더 `output/design/ministry-fighter-20261113/web/build_web.py`. 로컬 서버(작업 폴더 `.claude/launch.json`의 `ministry-fighter-web`)와 내장 브라우저로 팀 짜기(새 순서)·대전 한 판·시계를 보고 콘솔 오류가 없는지 확인한다.
- [ ] **Step 4: 기록을 쓴다** — 작업 기록 '5단계 ①' 절: 한 일(과제마다 커밋), 계획과 달라진 판단(장부 `Ruling:`), 재기 전·뒤 표, 보스 숫자, 대회 어림, 남긴 벗어남, 사용자 확인 목록(새 순서·판 길이·세기). 설계 문서 줄들. 기록만 바꾼 커밋 `docs: 정부대전 5단계 ① 작업 기록과 설계 반영`.
- [ ] **Step 5: 최종 검토** — 새 문맥의 가장 좋은 모델에게 `04cf427..HEAD`를 맡긴다(초점: 위 Review Focus 다섯, 우연한 커맨드 규칙이 사람 입력·연습 상대에 영향이 없는지, 수치 변경이 기술 설명(기술표 문구)과 맞는지). 치명·중요는 재현 시험을 먼저 넣고 고친다. 사소는 작업 기록 '미해결과 인계'로.
- [ ] **Step 6: quick** — `D:/04_Project/GC/MyDesktopCalendar/.venv/Scripts/python.exe tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py`. 통과·실행 ID를 작업 기록 '검증 증거'에 남기고 기록 커밋. 이 시험이 도는 동안 추적 파일을 고치지 않는다.
- [ ] **Step 7: 사용자에게 보낸다** — 영상 둘(SendUserFile), 표 요약(대회 어림·보스 세기·남긴 벗어남), 다음은 5단계 ② 계획이라는 것. 메모(`project_ministry_fighting_game.md`)의 '최신 재개 지점' 줄을 갱신한다.
