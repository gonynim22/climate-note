# 정부대전 첫판 이야기 두 컷 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 첫판 이야기를 그림 한 장에서 두 컷으로 바꾼다: 1컷(지금 그림·첫째 대사·옆으로 흐름) → 둘째 대사에서 2컷(가까이 잡은 새 그림·둘째·셋째 대사·다가감).

**Architecture:** 자료는 주장마다 `prologue_<id>.webp`(1컷, 그대로)와 `prologue_<id>_2.webp`(2컷)를 읽고, 그림 열쇠는 `<id>`·`<id>_2`라 그리기의 `prologue:` 이름 풀기는 그대로다. 장면 모듈이 시간표에 따라 두 컷을 겹쳐 바꾼다. 흐름·저장·대회 규칙은 바뀌지 않는다.

**Tech Stack:** Python 3.13, PySide6(그리기만), pytest, Pillow(개발 도구), Codex CLI(그림).

**Spec:** [설계 6.7절](../specs/2026-11-26-ministry-fighter-four-rounds-prologue-design.md)

## Global Constraints

- 작업 폴더 `.claude/worktrees/ministry-fighter`(브랜치 `ministry-fighter`). 시험은 Bash에서 `/d/04_Project/GC/MyDesktopCalendar/.venv/Scripts/python.exe -X utf8 -m pytest <파일> -q -p no:cacheprovider < /dev/null`.
- 전체 길이 690틱 그대로. 2컷은 둘째 대사 시작(`line_start(1)`)에 들어오고 12틱 겹쳐 바뀐다(흰 번쩍 없음). 1컷 옆으로 흐름, 2컷 다가감(줌 1.0 → 1.06). 움직임 끄기면 끊어서 바뀌고 두 컷 모두 제자리.
- 2컷 파일 `prologue_<id>_2.webp`(1344×756, WebP 품질 75), 1컷 이름 그대로. 스무 명 모두 두 장이 있어야 읽힌다. 그림 전체 상한 6MB(6 × 1024 × 1024 B).
- 원본 해시 표 `prologue_art.json`은 `<id>`·`<id>_2` 마흔 칸, release 묶음 검사 첫판 이야기 WebP 마흔 장.
- 그림 규칙: 대표 일러스트 README 1~8, 2컷 요청서에 같은 주장의 1컷 원본을 붙인다. 모델은 비교(Sol medium / Astra high) 뒤 사용자가 정한다.
- 일정 DB·저장·대회 규칙·흐름(`flow.py`) 변경 없음. push·main 합치기·release 없음.

## Review Focus

- 2컷 그림 하나만 빠진 자료 → 이야기 전체가 꺼지고 게임은 열린다(과제 1 `test_bad_prologue_data_are_problems`에 2컷 빠짐 경우).
- 겹쳐 바뀌는 12틱 동안 Z로 다음 줄을 넘김 → 2컷으로 곧바로(과제 2 `test_skip_lands_on_the_second_cut`).
- 움직임 끄기 → 겹침 없이 `line_start(1)`에서 끊어서 바뀜(과제 2 `test_motion_off_cuts_without_overlap`).
- 2컷을 미리 풀지 않아 넘어가는 순간 멈춤 → 첫 틱에 두 장 모두 미리 풀기 요청(과제 3 `test_prologue_preloads_both_cuts`).
- 체험판이 2컷 경로를 모름 → `template.html`의 `prologue_([^/]+)\.webp` 규칙이 `climate_2`도 잡는지(과제 5 로컬 확인).

---

### Task 1: 자료 두 장과 그림 도구

**Files:**
- Modify: `ministry_fighter/prologue.py`, `tools/dev_ministry_fighter_prologue_art.py`, `tools/verify.py:572`
- Create: `ministry_fighter/data/2026/prologue/prologue_<id>_2.webp` 스물(임시 그림)
- Test: `tests/test_ministry_fighter_prologue.py`, `tests/test_ministry_fighter_tools.py`, `tests/test_verify.py`

**Interfaces:**
- Produces: `prologue.CUTS = 2`, `prologue.LIMIT_BYTES = 6 * 1024 * 1024`, `prologue.picture_key(captain: str, cut: int) -> str`(1 → `"climate"`, 2 → `"climate_2"`), `prologue.picture_name(captain: str, cut: int = 1) -> str`(`"prologue:" + picture_key`), `Prologue.pictures`는 열쇠 `<id>`·`<id>_2` → Path(마흔 칸). 도구 CLI `<원본> --name <id> [--cut 2]`(→ `prologue_<id>_2.webp`, 표 열쇠 `<id>_2`), `--placeholder`는 두 컷 모두. `verify.MINISTRY_FIGHTER_PROLOGUE_PICTURES = 40`.

- [ ] **Step 1: 실패하는 시험** — `_folder`가 두 컷을 모두 만들게 고치고(`cut2=True` 기본), `test_loads_with_pictures`에 `loaded.pictures["climate_2"].name == "prologue_climate_2.webp"`와 `prologue.picture_name("climate", 2) == "prologue:climate_2"`, `test_bad_prologue_data_are_problems`에 `{"skip_cut2": "labor"}`(2컷 하나 빠짐), 상한 시험은 `pad=prologue.LIMIT_BYTES`(6MB) 그대로. 도구 시험: `--placeholder`가 마흔 장, `prepare(source, out, "climate", cut=2)` → `prologue_climate_2.webp`와 표 열쇠 `climate_2`. `test_verify`의 첫판 이야기 WebP 스물 → 마흔.
- [ ] **Step 2: 실패 확인** — FAIL(`picture_name` 인자, 2컷 없음).
- [ ] **Step 3: 구현** — 로더는 주장마다 `CUTS`장을 열쇠로 모은다. 도구 `prepare(source, out, ident, cut=1)`·`placeholder(out, ident, cut=1)`. 임시 2컷 스물을 만든다.
- [ ] **Step 4: 통과 확인** — `… tests/test_ministry_fighter_prologue.py tests/test_ministry_fighter_tools.py tests/test_verify.py -q` → PASS. `test_prologue_art_table_covers_the_roll_call`은 1컷 스물만 보도록 그대로 둔다(2컷 표 확인은 과제 4).
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 첫판 이야기 2컷 자료와 그림 도구, release 마흔 장`

### Task 2: 장면 두 컷

**Files:**
- Modify: `ministry_fighter/prologue_scenes.py`, `ministry_fighter/prologue.py`(시간표 상수 `CUT_AT`·`CUT_FADE`)
- Test: `tests/test_ministry_fighter_prologue.py`

**Interfaces:**
- Consumes: 과제 1 `picture_name(captain, cut)`.
- Produces: `prologue.CUT_FADE = 12`, `prologue.CUT_AT = line_start(1)`(240), `prologue_scenes.pictures(captain) -> (picture_name(c, 1), picture_name(c, 2))`, `prologue_scenes.ZOOM_CUT2 = (1.0, 1.06)`.

- [ ] **Step 1: 실패하는 시험**
  - `test_first_line_shows_the_first_cut`: 틱 100·`CUT_AT - 1`의 그림 이름이 `["prologue:climate"]`.
  - `test_second_cut_from_the_second_line`: 틱 `CUT_AT + CUT_FADE`·450·600의 그림 이름이 `["prologue:climate_2"]`, 틱 `CUT_AT + 6`에는 두 장(1컷 알파 > 2컷 알파 > 0).
  - `test_second_cut_zooms_in`: 2컷 상자 넓이가 틱 300보다 600에서 크다(가운데 기준).
  - `test_motion_off_cuts_without_overlap`: 움직임 끄기면 `CUT_AT - 1`은 1컷만, `CUT_AT`은 2컷만, 2컷 상자가 300·600에서 같다.
  - `test_skip_lands_on_the_second_cut`: `skip_to(60) == CUT_AT`이고 그 틱의 장면에 2컷이 있다(겹침 시작).
  - `test_prologue_pictures_are_the_captains_two`: `pictures("labor") == ("prologue:labor", "prologue:labor_2")`(옛 `..._one` 시험을 바꾼다).
  - 기존 `test_picture_fades_in_and_out`은 끝 틱(`LENGTH - 1`)의 그림 이름을 `prologue:climate_2`로 고친다(끝 어두워짐은 2컷에). `test_every_prologue_tick_stays_on_screen`은 그대로 통과해야 한다.
- [ ] **Step 2: 실패 확인.**
- [ ] **Step 3: 구현** — 그림 층에 1컷(`_picture("captain", …)` 옆으로 흐름)과 2컷(가운데 기준 `_cover` 줌 `ZOOM_CUT2`, 2컷이 보이는 동안의 비율)을 알파로 겹친다. 끝 `FADE_OUT`은 보이는 컷에 곱한다.
- [ ] **Step 4: 통과 확인** — `… tests/test_ministry_fighter_prologue.py tests/test_ministry_fighter_ending.py -q` → PASS.
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 첫판 이야기 두 컷 전환(1컷 흐름·2컷 다가감)`

### Task 3: 그리기 미리 풀기

**Files:**
- Modify: `ministry_fighter/render.py`(`_prologue_frame`)
- Test: `tests/test_ministry_fighter_render.py`

- [ ] **Step 1: 실패하는 시험** — `test_prologue_preloads_both_cuts`: 이야기 첫 틱을 그린 뒤 `painter.loading()`이나 그림 캐시에 `prologue:climate`·`prologue:climate_2`가 모두 있다. `test_prologue_frame_paints_with_and_without_the_picture`에 틱 450 프레임이 틱 100 프레임과 다르다(평균 차 > 5). `test_leaving_the_prologue_forgets_its_picture`는 떠나기 전 캐시 2장으로.
- [ ] **Step 2: 실패 확인.** (지금 `load_ahead(pictures())`가 이미 두 장을 부르면 첫 시험은 통과할 수 있다 — 그때는 시험만 남기고 장부에 적는다.)
- [ ] **Step 3: 구현** — 필요한 것만.
- [ ] **Step 4: 통과 확인** — `… tests/test_ministry_fighter_render.py -q -k prologue` → PASS.
- [ ] **Step 5: 커밋** — `test(ministry-fighter): 첫판 이야기 두 컷 그리기`

### Task 4: 2컷 그림 스무 장 — **사용자 승인 관문**

**Files:**
- Create(추적 안 함): `output/design/ministry-fighter-prologue/<id>_2/`(요청서·붙인 그림·원본)
- Modify: `prologue_<id>_2.webp` 스물, `tools/ministry_fighter_art/prologue_art.json`, `tests/test_ministry_fighter_prologue.py`(표 시험 마흔 칸)

- [ ] **Step 1: 요청서 스물** — 설계 6.7 표의 2컷을 영어로, 비교에서 승인된 요청서 틀(`output/design/ministry-fighter-prologue/cut2_compare/`)을 따른다. 붙이는 그림: `<id>_reference.png`, 1컷 원본 `<id>_cut1.png`.
- [ ] **Step 2: Codex로 그리기** — 사용자가 고른 모델·생각 깊이, 여섯 장씩 백그라운드.
- [ ] **Step 3: 확인** — 대표 일러스트 규칙·1컷과의 이어짐(옷·장소·빛)·손·아래 25%.
- [ ] **Step 4: 자료로** — `--name <id> --cut 2`, `--contact`(2컷 모아 보기, 도구에 `--cut 2` 선택), `manifest.json`.
- [ ] **Step 5: 표 시험을 마흔 칸으로 고치고 통과** — `test_prologue_art_table_covers_the_roll_call`: 열쇠가 `{id, id + "_2"}` 마흔.
- [ ] **Step 6: 모아 보기·영상 둘을 보내고 사용자 승인을 기다린다.** 고칠 장은 다시 그린다.
- [ ] **Step 7: 커밋** — `art(ministry-fighter): 첫판 이야기 2컷 스무 장`

### Task 5: 체험판·문서·quick·검토

- [ ] **Step 1: 체험판 로컬 다시 묶고 미리보기** — 새 대회 → 1컷 → Z → 2컷이 보이는지, 콘솔 오류 0. 게시는 요청 때.
- [ ] **Step 2: 문서** — 계약 문서 첫판 이야기 줄(두 컷·마흔 장·6MB), TESTING.md 마흔 장, 설계 6.7 상태 줄, 작업 기록 절.
- [ ] **Step 3: quick** — `tools/verify.py quick --tests tests/test_ministry_fighter_prologue.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_tools.py tests/test_verify.py tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_window.py tests/test_ministry_fighter_pack.py tests/test_ministry_fighter_ending.py` → 통과, 실행 ID 기록.
- [ ] **Step 4: 최종 검토 하나**(Claude opus, 브랜치 이 묶음 범위) → 중요 지적은 고치고 시험 다시.
- [ ] **Step 5: 커밋** — `docs(ministry-fighter): 첫판 이야기 두 컷 계약·작업 기록`
