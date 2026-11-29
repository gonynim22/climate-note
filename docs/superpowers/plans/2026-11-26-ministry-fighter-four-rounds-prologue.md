# 정부대전 4판 대회와 주장 첫판 이야기 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 새 대회를 일반 4회전 + 보스 둘로 줄이고(옛 5회전 저장은 그대로 끝까지), 새 대회를 시작하면 1회전 대진 소개 앞에 주장의 첫판 이야기(그림 한 장·대사 세 줄)를 보인다.

**Architecture:** 회전 수는 상수 대신 대회 자신(`Tournament.team_stages`, 저장된 세 명 팀의 수)에게 묻는다. 첫판 이야기는 엔딩의 결을 따라 자료 모듈(`prologue.py`, Qt 없음) → 장면 모듈(`prologue_scenes.py`, 엔딩 장면 도우미를 함께 씀) → 흐름 화면 `prologue` → 그리기(`render.GamePainter`)로 나눈다. 그림은 Codex로 그려 엔딩과 같은 WebP로 줄인다.

**Tech Stack:** Python 3.13, PySide6(그리기만), pytest, Pillow(개발 도구만), Codex CLI(`gpt-6.2-sol`/`medium`, 그림).

**Spec:** [docs/superpowers/specs/2026-11-26-ministry-fighter-four-rounds-prologue-design.md](../specs/2026-11-26-ministry-fighter-four-rounds-prologue-design.md)

## Global Constraints

- 작업 폴더는 `.claude/worktrees/ministry-fighter`(브랜치 `ministry-fighter`). 시험은 Bash에서 본 저장소의 `.venv`로: `cd <작업 폴더> && /d/04_Project/GC/MyDesktopCalendar/.venv/Scripts/python.exe -X utf8 -m pytest <파일> -q < /dev/null`.
- 일정 DB·Export·salt·앱 설정 키를 건드리지 않는다. 게임 저장 형식(키·`SAVE_VERSION`)을 바꾸지 않는다. 저장을 다시 쓰지 않는다.
- 새 대회: 세 명 팀 `TEAM_STAGES = 4`, 저장에서 받는 세 명 팀 수 `(4, 5)`. 모양이 틀린 대회는 지금처럼 ProgressError(저장 전체 '읽지 못함').
- 첫판 이야기: 대사 세 줄, 그림 1344×756 WebP 품질 75, 그림 전체 상한 5MB(5 × 1024 × 1024 B), 처음 60틱은 키를 받지 않음, Z 다음 줄, Esc 확인 없이 전체 건너뛰기, 위 왼쪽 글 `대회 전날 밤 · <약칭>`, 안내 `Z: 다음 · Esc: 건너뛰기`.
- 대사 문구는 설계 6.6절 표 그대로(뜻·말투를 지키는 작은 다듬기만, 바꾸면 기록).
- 그림은 대표 일러스트 README 규칙 1~8과 엔딩 설계 6.2를 따른다. 기준 그림을 `-i`로 붙인다.
- `bare except`·이유 없는 `except/pass` 금지, `random` import 금지(`secrets`·주입한 주사위만).
- 정부대전 검증 규칙: 과제마다 바꾼 파일 시험, 묶음 끝 `tools/verify.py quick --tests <바꾼 시험들>` 한 번. `full`은 main 합치기 전(사용자 요청 때). 무거운 평가(다른 세션의 글자 따기 `ev.py` 등)와 겹치지 않게 한다.
- push·main 합치기·release는 하지 않는다(사용자 요청 때).

## Review Focus

- 팀을 확정한 Z를 누른 채이거나 곧바로 다시 누름 → 첫 줄이 넘어가지 않는다(과제 5 `test_prologue_ignores_keys_for_the_first_second`).
- 이야기 도중 창 숨김(PIN 잠금·트레이) → 다시 보이면 오프닝·제목, 이어 하기는 이야기 없이 1회전 대진 소개(과제 5 `test_hidden_during_prologue_resumes_without_it`).
- 업데이트 전의 5회전 저장을 보스 회전 직전·보스 회전 중에 이어 하기 → '5회전'·'중간 보스' 이름과 진화 장면이 제때(과제 1 `test_old_five_round_save_reaches_the_bosses`, 과제 5 `test_old_save_evolves_after_the_fifth_round`).
- 첫판 이야기 자료가 깨졌거나 한 주장의 그림이 없음 → 게임은 열리고 이야기 없이 대진 소개(과제 2 `test_bad_prologue_data_are_problems`, 과제 5 `test_no_prologue_data_goes_straight_to_versus`).
- '움직임 끄기'(Windows 애니메이션 효과 끔) → 그림이 흐르지 않고 글이 끊어서 바뀐다(과제 4 `test_motion_off_holds_the_picture_still`).

---

### Task 1: 4회전 대회와 옛 5회전 저장

**Files:**
- Modify: `ministry_fighter/tournament.py`(머리 설명, `TEAM_STAGES`, `Tournament`, `new_tournament`, `_arena_rounds`, `arena_of`, `from_dict`)
- Modify: `ministry_fighter/progress.py:90-91`, `ministry_fighter/labels.py:123-127`, `ministry_fighter/flow.py:237`(`stage_name`)·`:803`(`bossed`), `ministry_fighter/screens.py:430`
- Modify: `tools/dev_ministry_fighter_balance.py:519`, `tools/dev_ministry_fighter_reel.py:786-823`(+ 머리 설명 `--stage 4` 예)
- Modify: `ministry_fighter/content.py:231·234·858` 주석의 '1~5회전'·'6·7회전'
- Test: `tests/test_ministry_fighter_tournament.py`, `tests/test_ministry_fighter_labels.py`, `tests/test_ministry_fighter_flow.py`

**Interfaces:**
- Produces: `tournament.TEAM_STAGES = 4`, `tournament.SAVED_TEAM_STAGES = (4, 5)`, `Tournament.team_stages -> int`(앞에서부터 세 명짜리 상대의 수), `labels.stage_name(stage: int, teams: int) -> str`.

- [ ] **Step 1: 실패하는 시험 쓰기** (`tests/test_ministry_fighter_tournament.py`)

```python
def test_new_tournament_has_four_team_rounds_then_the_bosses():
    t = new_tournament(ROSTER, TEAM, SeededDice(1), bosses=BOSSES, arenas=ARENAS, boss_arena="cyber")
    assert t.team_stages == 4 and t.stages == 6
    assert t.opponents[4:] == (("boss_finance",), ("boss_budget",))
    met = [ident for team in t.opponents[:4] for ident in team]
    assert len(met) == len(set(met)) == 12 and not set(met) & set(TEAM)
    assert len(set(t.arenas[:4])) == 4 and set(t.arenas[:4]) <= set(ARENAS) and t.arenas[4:] == ("cyber", "cyber")

def test_old_five_round_save_reaches_the_bosses():
    raw = {"team": list(TEAM), "opponents": [list(team) for team in FIVE_TEAMS] + [["boss_finance"], ["boss_budget"]],
           "stage": 4, "beaten": 0, "arenas": []}
    t = tournament.from_dict(raw)
    assert t.team_stages == 5 and not t.is_boss and t.won().is_boss
    assert labels.stage_name(4, t.team_stages) == "5회전" and labels.stage_name(5, t.team_stages) == "중간 보스"

def test_saved_team_counts_four_and_five_load_but_three_does_not():
    for count in (4, 5):
        assert tournament.from_dict(_raw(teams=count, bosses=2)).team_stages == count
    with pytest.raises(TournamentError):
        tournament.from_dict(_raw(teams=3, bosses=2))
```

`ROSTER`·`TEAM`·`BOSSES`·`ARENAS`·`SeededDice`는 이 파일에 이미 있는 것을 쓰고, 없으면 같은 파일의 기존 시험 준비물을 따른다. `FIVE_TEAMS`·`_raw(teams, bosses)`는 이 파일에 작은 도우미로 만든다. 기존 시험 가운데 '상대 넷이면 오류'(172~191행 근처)는 '넷은 받는다'로, `TEAM_STAGES`·`7`·`len(ARENAS)`를 다섯 회전으로 가정한 단언은 새 값으로 고친다.

- [ ] **Step 2: 시험이 실패하는지 확인**

Run: `… -m pytest tests/test_ministry_fighter_tournament.py -q`
Expected: 새 시험 셋 FAIL(`team_stages` 없음, 상대 4팀 오류).

- [ ] **Step 3: 구현**
  - `Tournament.team_stages`: 앞에서부터 `len(team) == TEAM_SIZE`인 상대 수. `is_boss`는 `self.stage >= self.team_stages`.
  - `new_tournament`·`_arena_rounds`는 새 대회라 `TEAM_STAGES`(4)를 그대로 쓴다. `arena_of`의 대체 길은 `t.team_stages`.
  - `from_dict`: 앞의 세 명 팀 수가 `SAVED_TEAM_STAGES` 안이고 뒤가 한 명짜리 0~`MAX_BOSSES`개일 때만 받는다(그 밖은 지금처럼 TournamentError).
  - `progress.py:90-91`은 `saved.team_stages`로 자른다. `flow.py:803`은 `advanced.stages > advanced.team_stages`. `Game.stage_name`은 `labels.stage_name(saved.stage, saved.team_stages)`, `screens.py:430`도 `saved.team_stages`를 넘긴다.
  - `labels.stage_name(stage, teams)`: `teams`를 받는다(tournament import를 뺀다). 개발 도구는 새 대회 기준 `tournament.TEAM_STAGES`를 넘긴다. `tests/test_ministry_fighter_labels.py:103-108`을 새 서명으로 고친다.
  - 주석의 '1~5회전'·'6·7회전'·'다섯 판'을 '1~4회전(옛 저장은 1~5)'·'보스 회전'으로.

- [ ] **Step 4: 흐름 시험 하나 더** (`tests/test_ministry_fighter_flow.py`)

`test_old_save_evolves_after_the_fifth_round`: 옛 모양(세 명 팀 다섯 + 보스 둘, stage 4) 저장으로 연 `Game`이 5회전을 이기면 진화 장면(`mode == "evolve"`)으로, 4회전짜리 새 대회는 stage 3을 이기면 진화 장면으로 간다. 이 파일의 기존 '이기고 다음 회전' 시험 도우미를 쓴다. `tests/test_ministry_fighter_flow.py:1171`의 '다섯 판' 단언은 `tournament.TEAM_STAGES`(4) 그대로 통과하는지 확인한다.

- [ ] **Step 5: 바꾼 시험 통과 확인**

Run: `… -m pytest tests/test_ministry_fighter_tournament.py tests/test_ministry_fighter_labels.py tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_savefile.py tests/test_ministry_fighter_tools.py -q`
Expected: PASS(실패가 '다섯 회전 가정'이면 그 단언을 고치고, 저장 판정이 바뀐 것이면 멈추고 다시 본다).

- [ ] **Step 6: 커밋** — `feat(ministry-fighter): 새 대회는 일반 4회전 + 보스 둘(옛 5회전 저장은 그대로 끝까지)`

---

### Task 2: 첫판 이야기 자료(`prologue.py`)와 대사

**Files:**
- Create: `ministry_fighter/prologue.py`, `ministry_fighter/data/2026/prologue/prologue.json`
- Test: `tests/test_ministry_fighter_prologue.py`

**Interfaces:**
- Consumes: `content.ContentError`, `content._read`, `content.webp_size`, `ending.PICTURE_SIZE`, 오프닝 출전 순서 `opening.Opening.roll_call`(RollEntry: `id`·`short_name`·`accent`).
- Produces:
  - `prologue.LINES = 3`, `prologue.LIMIT_BYTES = 5 * 1024 * 1024`
  - `@dataclass(frozen=True) class Prologue: lines: dict` (식별자 → 세 줄 tuple) `names: dict` (식별자 → (약칭, 대표색)) `pictures: dict` (식별자 → Path)
  - `load_prologue(folder: Path, roll_call: tuple, year: int = 2026) -> Prologue` — 문제가 하나라도 있으면 `ContentError(problems)`.
  - `picture_name(captain: str) -> str` → `"prologue:<captain>"`(render가 푼다).

`prologue.json` 모양: `{"captains": {"climate": {"scene": "<그림 설명, 개발용>", "lines": ["…", "…", "…"]}, …}}` 스무 명, 문구는 설계 6.6절 표 그대로.

- [ ] **Step 1: 실패하는 시험 쓰기**
  - `test_shipped_lines_cover_the_roll_call`: 실제 `prologue.json`의 식별자 집합이 실제 오프닝 출전 순서 스무 명과 같고, 모두 세 줄이며 빈 줄이 없다(그림은 보지 않는다: json만 읽는다).
  - `test_each_line_fits_the_band`: 스무 명 × 세 줄 모두 `screens.text_width(f"{약칭} {줄}", ending_scenes.TEXT_PX) <= VIEW_W - 8`.
  - `test_loads_with_pictures(tmp_path)`: 실제 json을 복사하고 Pillow로 1344×756 WebP 스무 장(`prologue_<id>.webp`)을 만든 폴더에서 `load_prologue`가 스무 명·이름·그림 경로를 낸다.
  - `test_bad_prologue_data_are_problems(tmp_path, change)`: 매개변수 — 주장 하나 빠짐, 두 줄, 빈 줄, 출전 순서에 없는 식별자, 그림 하나 없음, 그림 크기 1280×720, 그림 합계가 `LIMIT_BYTES` 초과(크기 검사는 머리만 읽으므로 큰 파일은 끝에 0바이트를 붙여 만든다) → 모두 `ContentError`.
- [ ] **Step 2: 실패 확인** — `… -m pytest tests/test_ministry_fighter_prologue.py -q` → FAIL(모듈 없음).
- [ ] **Step 3: `prologue.py`·`prologue.json` 쓰기** — 엔딩 `_captains`·`_pictures`와 같은 결로 problems를 모은다. 머리 설명에 설계 링크와 '엔딩과 따로 읽는 까닭(4.4절)'.
- [ ] **Step 4: 통과 확인** — 같은 명령 → PASS.
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 첫판 이야기 자료와 스무 명 대사`

---

### Task 3: 그림 정리 도구·임시 그림·묶음 검사

**Files:**
- Create: `tools/dev_ministry_fighter_prologue_art.py`, `tools/ministry_fighter_art/prologue_art.json`(빈 표 `{}`), `tools/ministry_fighter_art/prologue_prompt.md`
- Create: `ministry_fighter/data/2026/prologue/prologue_<id>.webp` 스물(임시 그림)
- Modify: `tools/verify.py:571`·`:605-609`(release 묶음의 첫판 이야기 WebP 수 검사)
- Test: `tests/test_ministry_fighter_prologue.py`, `tests/test_ministry_fighter_tools.py`

**Interfaces:**
- Consumes: `tools/dev_ministry_fighter_ending_art.py`의 `_crop_to_wide`·`_digest`·`SIZE`·`QUALITY`·`ROLL_CALL`(import해서 쓴다, 복사하지 않는다).
- Produces: CLI `dev_ministry_fighter_prologue_art.py <원본 PNG> --name <id>`(→ `data/2026/prologue/prologue_<id>.webp`, 원본 SHA-256 앞 16자를 `prologue_art.json`에), `--placeholder`(임시 그림 스물: 밤색 그라데이션과 도형, 글자 없음), `--contact <PNG>`(스무 장 모아 보기); `tools.verify.MINISTRY_FIGHTER_PROLOGUE_PICTURES = 20`.

- [ ] **Step 1: 실패하는 시험 쓰기**
  - `tests/test_ministry_fighter_prologue.py::test_shipped_prologue_loads`: 실제 자료 폴더에서 `load_prologue(content.data_folder(), 실제 roll_call)`가 스무 명을 낸다.
  - `tests/test_ministry_fighter_tools.py::test_prologue_art_placeholder_and_prepare(tmp_path)`: `placeholder`가 1344×756 WebP를 쓰고, 2000×1200 PNG를 `prepare`하면 1344×756 WebP와 표의 해시가 생긴다(엔딩 도구 시험이 있으면 그 모양을 따른다).
- [ ] **Step 2: 실패 확인** — 두 시험 FAIL.
- [ ] **Step 3: 도구 쓰기, `--placeholder` 돌려 임시 그림 스물 만들기, `verify.py`에 엔딩과 같은 모양의 수 검사 더하기.** `prologue_prompt.md`는 `ending_prompt.md`의 틀에 설계 6.6·7절(겨울밤·주장 혼자·맞은편 창의 두 그림자·기획처·재경부는 창에 비친 낯선 얼굴, 진화한 모습은 그리지 않음, 아래 25% 조용히)을 채운다.
- [ ] **Step 4: 통과 확인** — `… -m pytest tests/test_ministry_fighter_prologue.py tests/test_ministry_fighter_tools.py -q` → PASS.
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 첫판 이야기 그림 도구와 임시 그림, release 묶음 검사`

---

### Task 4: 첫판 이야기 장면(`prologue_scenes.py`)

**Files:**
- Create: `ministry_fighter/prologue_scenes.py`
- Modify: `ministry_fighter/labels.py`(문구 둘)
- Test: `tests/test_ministry_fighter_prologue.py`

**Interfaces:**
- Consumes: Task 2 `Prologue`·`picture_name`; `ending_scenes`의 `_Layer`·`_fade`·`_picture`(kind `"captain"`, 옆으로 흐름)·`_pair`·`speaker_color`·`BAND_Y`·`BAND_H`·`BAND_ALPHA`·`TEXT_PX`; `opening_scenes.Scene`.
- Produces:
  - `FADE_IN = 30`, `LINE_TICKS = 210`, `FADE_OUT = 30`, `LENGTH = FADE_IN + LINES * LINE_TICKS + FADE_OUT`(720틱 = 12초, 화면 흐름 60틱/초)
  - `line_start(index: int) -> int` = `FADE_IN + index * LINE_TICKS`
  - `skip_to(clock: int) -> int`: 지금 줄의 다음 줄 시작, 마지막 줄이면 `LENGTH`
  - `pictures(captain: str) -> tuple` = `(picture_name(captain),)`
  - `scene(prologue, captain: str, clock: int, motion: bool = True) -> Scene`: 무대 없음(검은 바탕), 층 = 그림(처음 `FADE_IN` 동안 떠오르고 끝 `FADE_OUT` 동안 어두워짐), 위 왼쪽 판(대표색 점 + `labels.PROLOGUE_TAG · 약칭`, 엔딩 `_tag` 모양), 글 띠(줄 i는 `[line_start(i), line_start(i+1))` 동안 `_fade`, 말하는 사람 약칭을 대표색으로 앞에).
  - `labels.PROLOGUE_TAG = "대회 전날 밤"`, `labels.PROLOGUE_SKIP_TEXT = "Z: 다음 · Esc: 건너뛰기"`

- [ ] **Step 1: 실패하는 시험 쓰기**
  - `test_prologue_timeline`: `LENGTH == 720`, `line_start(0) == 30`, `skip_to(30) == 240`, `skip_to(450) == LENGTH`.
  - `test_one_line_at_a_time_with_the_captain_name(shipped_prologue)`: 각 줄 가운데 틱에서 글 띠의 글이 그 줄 하나뿐이고 앞 글(lead)이 주장 약칭이다.
  - `test_tag_names_the_night_and_the_captain(shipped_prologue)`: 위 왼쪽 글이 `PROLOGUE_TAG`와 약칭이다.
  - `test_picture_fades_in_and_out`: 틱 0의 그림 알파 < 255, 틱 100은 255, 틱 `LENGTH - 1`은 < 255.
  - `test_motion_off_holds_the_picture_still`: `motion=False`면 틱 100과 600의 그림 상자가 같고 글 알파가 255다.
  - `test_every_prologue_tick_stays_on_screen`: 엔딩의 같은 이름 시험처럼 모든 틱의 글이 화면 안.
- [ ] **Step 2: 실패 확인** — FAIL(모듈 없음).
- [ ] **Step 3: 구현** — 엔딩 도우미를 import해 쓴다(새로 베끼지 않는다).
- [ ] **Step 4: 통과 확인** — `… -m pytest tests/test_ministry_fighter_prologue.py tests/test_ministry_fighter_ending.py -q` → PASS.
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 첫판 이야기 장면(그림 흐름·위 왼쪽 판·글 띠)`

---

### Task 5: 흐름 화면 `prologue`

**Files:**
- Modify: `ministry_fighter/flow.py`(머리 설명, 상수, `Game.__init__`, `_picked`, `_key_prologue`, `skip_hint`, `tick`), `ministry_fighter/cues.py`(`MODES`)
- Test: `tests/test_ministry_fighter_flow.py`, `tests/test_ministry_fighter_cues.py`

**Interfaces:**
- Consumes: Task 4 `LENGTH`·`skip_to`; `flow.SKIP_HINT_TICKS`.
- Produces: `Game(..., prologue=None)`(자료 없음이면 이야기 없이), `Game.prologue`, `Game.prologue_captain: str | None`, `flow.PROLOGUE_GUARD = 60`, `skip_hint`가 `mode in ("ending", "prologue")`에서 참, `cues.MODES["prologue"] = "pick"`.

- [ ] **Step 1: 실패하는 시험 쓰기**
  - `test_new_tournament_opens_with_the_captains_prologue`: 팀을 확정하면 `mode == "prologue"`, `prologue_captain == team[0]`, 대회는 이미 저장됐다(저장 함수가 불렸다).
  - `test_prologue_ends_on_the_first_versus`: `LENGTH`틱 뒤 `mode == "versus"`, 1회전.
  - `test_prologue_ignores_keys_for_the_first_second`: 59틱까지 확인·Esc를 눌러도 `mode == "prologue"`이고 시계가 뛰지 않는다.
  - `test_confirm_skips_a_line_and_menu_skips_all`: 60틱 뒤 확인 → `clock == skip_to(이전)`, 마지막 줄에서 확인 → `versus`; 새로 시작해 Esc → 곧바로 `versus`.
  - `test_other_keys_show_the_hint`: 60틱 뒤 방향키 → `skip_hint`가 참, 120틱 뒤 거짓.
  - `test_resume_and_rematch_skip_the_prologue`: 저장에서 이어 하기, 진 뒤 다시 겨루기·순서 바꾸기는 곧바로 `versus`.
  - `test_same_captain_sees_it_again`: 같은 주장으로 대회를 새로 시작하면 다시 `prologue`.
  - `test_no_prologue_data_goes_straight_to_versus`: `prologue=None`이거나 주장이 자료에 없으면 `versus`.
  - `test_hidden_during_prologue_resumes_without_it`: `play_opening` 게임에서 이야기 도중 `hidden()` → `show(True)` → 오프닝, 제목의 이어 하기 → 이야기 없이 1회전 대진 소개.
  - `tests/test_ministry_fighter_cues.py::test_prologue_keeps_the_pick_song`: `track_for`(mode `prologue`) == `"pick"`.
- [ ] **Step 2: 실패 확인** — FAIL.
- [ ] **Step 3: 구현** — `_picked`(team)에서 `save_now()` 뒤, 자료에 주장이 있으면 `prologue_captain`을 정하고 `_go("prologue")`, 아니면 `_versus()`. `_key_prologue`: `clock < PROLOGUE_GUARD`면 무시, `"menu"`면 `_versus()`, 확인이면 `skip_to`(LENGTH면 `_versus()`), 그 밖은 `_hint_until = clock + SKIP_HINT_TICKS`. `tick`: `clock >= LENGTH`면 `_versus()`. `hidden()`은 손대지 않는다(겨루는 화면이 아니라 다음 보임에 오프닝).
- [ ] **Step 4: 통과 확인** — `… -m pytest tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_cues.py -q` → PASS.
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 새 대회 첫판 앞에 주장 이야기 화면`

---

### Task 6: 그리기·창·녹화 도구

**Files:**
- Modify: `ministry_fighter/render.py`(`GamePainter.__init__`, `_picture_path`, `frame`, 새 `_prologue_frame`), `ministry_fighter/screens.py`(`layers`에 prologue 안내), `ministry_fighter/window.py`(`_read_prologue`, Game·GamePainter에 넘김)
- Modify: `tools/dev_ministry_fighter_reel.py`(`--prologue ID [--still]` → `<out>/prologue_frames/`·`prologue.mp4`, 초당 30장)
- Test: `tests/test_ministry_fighter_render.py`, `tests/test_ministry_fighter_screens.py`, `tests/test_ministry_fighter_window.py`, `tests/test_ministry_fighter_tools.py`

**Interfaces:**
- Consumes: Task 2 `load_prologue`·`picture_name`, Task 4 `scene`·`pictures`, Task 5 `Game.prologue_captain`·`skip_hint`.
- Produces: `GamePainter(edition, opening, ending, *, prologue=None, hd=False)`; 그림 이름 `prologue:<id>` → `prologue.pictures[id]`; `window` 자료 읽기 실패는 앱 오류 기록 + 이야기 없음(엔딩 `_read_ending`과 같다).

- [ ] **Step 1: 실패하는 시험 쓰기**
  - render: `test_prologue_frame_paints_with_and_without_the_picture` — 임시 그림이 있는 자료와 그림 경로가 없는 자료 둘 다 `frame(game, 3)`이 오류 없이 화면 크기 그림을 낸다(움직임 켬·끔).
  - render: `test_leaving_the_prologue_forgets_its_picture` — 대진 소개로 넘어간 뒤 그림 캐시에 `prologue:` 이름이 남지 않는다.
  - screens: `test_prologue_hint_text_fits` — `text_width(labels.PROLOGUE_SKIP_TEXT, 5) <= VIEW_W - 8`, 안내가 참일 때 그 글이 오른쪽 아래에 있다.
  - window: `test_window_reads_the_prologue`(실제 자료로 창의 `game.prologue`가 스무 명) 와 `test_broken_prologue_still_opens_the_game`(자료 폴더의 `prologue.json`을 깨뜨린 사본으로 창이 열리고 `game.prologue is None`). 이 파일의 엔딩 자료 시험 모양을 따른다.
  - tools: `test_reel_writes_prologue_frames(tmp_path)` — `--prologue climate`가 장을 쓴다(영상 인코딩은 빼고).
- [ ] **Step 2: 실패 확인** — FAIL.
- [ ] **Step 3: 구현** — `_prologue_frame`은 `_ending_frame`과 같은 순서(`load_ahead` → `scene` → `_scene_frame` → `screens.layers`). 엔딩 모음 밖에서 캐시를 비우는 지금 길(`forget_opening`)이 이야기 그림도 버리는지 확인한다.
- [ ] **Step 4: 통과 확인** — `… -m pytest tests/test_ministry_fighter_render.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_window.py tests/test_ministry_fighter_tools.py -q` → PASS.
- [ ] **Step 5: 화면 확인** — `--prologue climate`로 장을 뽑아 몇 장을 직접 본다(임시 그림 위 글 띠·위 왼쪽 판·안내 자리). 기록만, 사용자에게 보내지 않는다.
- [ ] **Step 6: 커밋** — `feat(ministry-fighter): 첫판 이야기 그리기·창 연결·녹화 도구`

---

### Task 7: 견본 그림 셋 — **사용자 승인 관문**

**Files:**
- Create(추적 안 함): `D:\04_Project\GC\MyDesktopCalendar\output\design\ministry-fighter-prologue\<id>\`(요청서 `codex_prompt.md`, 기준 그림 사본, 원본, `manifest.json`)
- Modify: `ministry_fighter/data/2026/prologue/prologue_{climate,budget,labor}.webp`, `tools/ministry_fighter_art/prologue_art.json`

- [ ] **Step 1: 요청서 셋** — `prologue_prompt.md` 틀에 설계 6.6 표의 그림 칸을 영어로 채운다. 붙일 그림: 주장 `reference/<id>.png`, 맞은편 그림자용 `reference/budget.png`·`reference/finance.png`(기획처·재경부 주장이면 그 주장 것만), 품질 기준 `data/2026/ending/captain_<id>.webp`를 PNG로 바꾼 사본.
- [ ] **Step 2: Codex로 그리기** — 그림마다 별도 폴더에서 `codex exec -m gpt-6.2-sol -c model_reasoning_effort="medium" -s workspace-write -C <폴더> -i <그림>… < codex_prompt.md`(백그라운드, 다른 무거운 작업과 겹치지 않게). 다시 그리기는 한 장당 한 번까지 묻지 않고.
- [ ] **Step 3: 확인** — 원본을 직접 보고 README 규칙(옷·색·머리·장비·안경류·3.5등신·단정함·글자 없음·손)과 설계 6.6(주장 왼쪽 2/3, 오른쪽 위 그림자 창, 아래 25% 조용함, 기획처의 낯선 얼굴은 진화한 모습이 아님)을 본다. 어기면 그 한 번의 다시 그리기를 쓴다.
- [ ] **Step 4: 자료로 바꾸기** — `dev_ministry_fighter_prologue_art.py <원본> --name <id>`.
- [ ] **Step 5: 견본 영상** — `dev_ministry_fighter_reel.py --prologue <id>` 셋을 mp4로 만들어 `output/design/ministry-fighter-prologue/samples/`에 두고 SendUserFile로 보낸다.
- [ ] **Step 6: 사용자 승인을 기다린다.** 고칠 점이 오면 그대로 다시 그린다(이 단계에서 끝나지 않으면 다음 과제로 가지 않는다).
- [ ] **Step 7: 커밋** — `art(ministry-fighter): 첫판 이야기 견본 그림 셋(기후부·기획처·노동부)` (`prologue_art.json` 포함)

---

### Task 8: 나머지 열일곱 — **사용자 승인 관문**

**Files:** Task 7과 같다(나머지 열일곱).

- [ ] **Step 1: 요청서 열일곱** — 승인된 견본 요청서를 틀로 쓴다(견본에서 고친 점을 모두 반영).
- [ ] **Step 2: Codex로 그리기** — Task 7 Step 2와 같다. 한도가 모자라면 돌아온 뒤 이어 그리고 그 사실을 기록한다.
- [ ] **Step 3: 확인** — Task 7 Step 3과 같다.
- [ ] **Step 4: 자료로 바꾸기**, 그리고 `--contact`로 스무 장 모아 보기를 만든다.
- [ ] **Step 5: 용량·자료 시험** — `… -m pytest tests/test_ministry_fighter_prologue.py -q` → PASS(그림 합계 5MB 이하).
- [ ] **Step 6: 모아 보기와 영상 둘(제가 고른 둘)을 SendUserFile로 보내고 사용자 승인을 기다린다.** 고칠 장은 다시 그린다.
- [ ] **Step 7: 커밋** — `art(ministry-fighter): 첫판 이야기 그림 열일곱(스무 장 완성)`

---

### Task 9: 웹 체험판 로컬 묶음 (추적 안 함)

**Files:**
- Modify(추적 안 함): `output/design/ministry-fighter-20261113/web/build_web.py`(`RULES`에 `prologue.py`·`prologue_scenes.py`·`data/2026/prologue/`), `glue.py`(`snapshot`에 `prologue` 화면·그림 이름)

- [ ] **Step 1: 묶음 규칙과 snapshot에 첫판 이야기를 더한다.** 그림은 엔딩 그림과 같은 방식(쓸 때 읽고 끝나면 버림).
- [ ] **Step 2: 로컬로 다시 묶고 미리보기에서 새 대회 → 첫판 이야기 → 대진 소개를 한 번 지나 본다**(Esc·Z, 콘솔 오류 없음). 게시하지 않는다(사용자 요청 때).

---

### Task 10: 문서·대회 길이·quick·최종 검토

**Files:**
- Modify: `docs/MINISTRY_FIGHTER.md`, `docs/superpowers/specs/2026-11-12-ministry-fighter-design.md`(3절 4번·대회 시간 어림에 이 설계를 가리키는 한 줄), `docs/superpowers/specs/2026-11-15-ministry-fighter-evolved-bosses-design.md`('6·7회전'에 한 줄), `docs/work/2026-11-13-ministry-fighter.md`(이 묶음 절), 설계 문서 상태 줄

- [ ] **Step 1: 대회 길이 재기** — `.\.venv\Scripts\python.exe tools/dev_ministry_fighter_balance.py --tournament 10`(PowerShell, 다른 무거운 작업 없을 때) → 6판 평균 시간을 작업 기록에 남긴다(통과 기준 아님).
- [ ] **Step 2: 문서 고치기** — 위 파일들. 설계 6.6의 대사를 다듬었으면 표를 맞춘다.
- [ ] **Step 3: quick** — `cd <작업 폴더> && /d/04_Project/GC/MyDesktopCalendar/.venv/Scripts/python.exe -X utf8 tools/verify.py quick --tests tests/test_ministry_fighter_tournament.py tests/test_ministry_fighter_labels.py tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_prologue.py tests/test_ministry_fighter_ending.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_window.py tests/test_ministry_fighter_tools.py tests/test_ministry_fighter_cues.py tests/test_ministry_fighter_savefile.py tests/test_ministry_fighter_pack.py < /dev/null` → `output/harness/<run-id>/summary.md` 통과, 실행 ID를 작업 기록에.
- [ ] **Step 4: 최종 검토 둘(CLAUDE.md 'Codex 함께 쓰기')** — Claude 검토자(브랜치 전체 diff, 저장 보존·흐름)와 Codex `gpt-6.2-astra`/`xhigh` read-only(`prologue*.py`·`render.py`·`tournament.py`)를 따로 돌리고 두 결과를 함께 판정한다. 중요 지적은 고치고 바뀐 파일 시험을 다시 돌린다.
- [ ] **Step 5: 커밋** — `docs(ministry-fighter): 4판 대회·첫판 이야기 계약과 작업 기록`
- [ ] **Step 6: 사용자에게 보고** — 바뀐 것, 실행 ID, 남은 것(main 합치기 전 `full`, v5.0 release 다시·교대 실행, 체험판 게시, 문구 훑어보기)을 짧게.
