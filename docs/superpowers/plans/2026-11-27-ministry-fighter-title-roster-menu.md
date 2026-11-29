# 정부대전 제목 메뉴 '명단 띠' Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 제목 화면을 빨강·파랑 사선 바탕 + 스무 명 얼굴 띠 둘 + 가운데 로고 + 회전식 메뉴로 바꾼다.

**Architecture:** 바탕과 띠는 개발 도구가 미리 만든 **오프닝 그림 두 장**(`title_backdrop`, `title_band`)이라 앱(render)과 웹 체험판(template.html이 오프닝 그림을 같은 이름으로 읽음)이 그대로 그린다. 띠는 그 그림을 -8° 돌린 `hud.Picture`의 `source` 창을 틱마다 옮겨 흐르게 한다. 회전식 메뉴·설명은 Qt 없는 `screens._title`이 층으로 낸다.

**Tech Stack:** Python 3.13, Pillow(도구), PySide6(render), pytest.

**Spec:** `docs/superpowers/specs/2026-11-27-ministry-fighter-title-roster-menu-design.md`

## Global Constraints

- 저장 형식·설정 키 변화 없음. 메뉴 줄의 종류·차례·동작·키는 그대로.
- 다른 화면(팀 짜기·멈춤 메뉴·엔딩 모음) 모양은 그대로. '새 대회 확인' 판 모양도 그대로.
- 움직임 끄기(`game.motion()` 거짓)면 띠가 멈추고 메뉴 회전이 바로 바뀐다.
- 화면 224×126 도트. 바탕 빨강 `#7d1a28`, 파랑 `#1a3474`, 경계 위 x≈134 → 아래 x≈90, 흰 선 약 2도트(불투명 약 85%), 대회장 그림 약 14%.
- 띠: 검은 띠 높이 18도트(위아래 금색 1도트 + 얼굴 16도트), -8°, 가운데에서 위 띠 y≈8·아래 띠 y≈114, 위 띠는 왼쪽으로·아래 띠는 오른쪽으로, 스무 명 한 바퀴 2400틱(40초).
- 로고 상자 (62, 23, 100, 25), 연도 (95, 47, 34, 10). 오프닝 끝 로고도 이 자리로 간다.
- 웹 체험판 게시는 사용자가 말할 때만(로컬 빌드·확인만).

## Review Focus

- 메뉴 여섯 줄(이어 하기 있음)·설정 세 줄에서 글자가 띠에 가리거나 화면 밖 → 모든 글자 상자가 두 띠 사이(Task 2 `test_title_text_keeps_clear_of_the_bands`).
- 오프닝 마지막 틱 → 제목 첫 틱에서 바탕·띠·로고가 툭 바뀜(Task 3 `test_opening_ends_on_the_title_backdrop`).
- 오프닝 자료가 없는 환경(그림 없음) → 글자 이름으로 제목이 뜨고 오류 없음(Task 2, 기존 시험 고침).
- 제목에 오래 머묾(틱 수만) → 띠 `source`가 그림 밖으로 나가지 않음(Task 2 `test_title_bands_scroll_and_stop_without_motion`에 큰 틱).
- 오프닝 뒤 그림 버리기 → 제목 그림 둘·로고 둘은 남고 다른 오프닝 그림은 버림(Task 3).

---

### Task 1: 제목 그림 두 장(도구·자료)

**Files:**
- Create: `tools/dev_ministry_fighter_title_art.py`, `ministry_fighter/data/2026/opening/title_backdrop.png`, `title_band.png`
- Modify: `ministry_fighter/data/2026/opening/opening.json`(pictures), `ministry_fighter/opening.py`(`PICTURES`)
- Test: `tests/test_ministry_fighter_tools.py`, `tests/test_ministry_fighter_opening.py`

**Interfaces:**
- Produces: 오프닝 그림 `title_backdrop`(1344×756), `title_band`(5760×108: 스무 명 × 16도트 × 3바퀴 × 6배, 높이 18도트 × 6). 모듈 상수 `BAND_SCALE = 6`, `BAND_FACE = 16`, `BAND_H = 18`(도트)는 Task 2가 `screens`에 같은 값으로 둔다.
- 도구 `build(out: Path, roll_call: tuple, hall: Path, faces: Path) -> tuple[Path, Path]`.

- [ ] **Step 1: 실패하는 시험**
  - `test_title_art_tool_builds_the_backdrop_and_band(tmp_path)`: `build`가 두 PNG를 쓰고 크기 (1344, 756)·(5760, 108). 띠 그림은 1920px마다 같다(`band.crop((0,0,1920,108)) == band.crop((1920,0,3840,108))`), 맨 위 6px 줄(0~5)과 맨 아래 6px 줄(102~107)은 금색, 6~101px 줄의 첫 96px는 출전 순서 첫 사람 얼굴(`faces/<id>.png`을 NEAREST로 96px). 바탕 (20, 600) 화소는 빨강 쪽, (1300, 100)은 파랑 쪽(대회장이 14%만 섞여 순색에 가깝다: 각 채널 차 ≤ 40).
  - `test_shipped_title_art_matches_the_tool(tmp_path)`: 도구를 임시 폴더로 돌린 결과와 저장소 두 PNG의 화소가 같다.
  - `test_opening_has_the_title_pictures`: `load_opening(DATA, edition).pictures`에 두 이름, `sizes`가 위 크기.
- [ ] **Step 2: 실패 확인** — `… pytest tests/test_ministry_fighter_tools.py tests/test_ministry_fighter_opening.py -k title -q`
- [ ] **Step 3: 구현** — 도구는 Pillow만(Qt 없음). 얼굴은 출전 순서(`opening.json`의 `roll_call`) 스무 명. 바탕: 빨강·파랑 다각형, 흰 선, 대회장(`hall.png`)을 가운데 맞춰 덮어 자르고 14%로 섞음. `opening.json`·`opening.PICTURES`에 두 이름(파일 `title_backdrop.png`·`title_band.png`). 개발 도구는 `build.spec`에 넣지 않는다.
- [ ] **Step 4: 통과 확인** — 같은 명령 PASS, 그리고 `tests/test_ministry_fighter_pack.py tests/test_verify.py`(묶음 계획에 새 그림이 들어가는지) PASS.
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 제목 그림 두 장(사선 바탕·얼굴 띠)과 만드는 도구`

### Task 2: 제목 화면 층(바탕·띠·로고·회전식 메뉴)

**Files:**
- Modify: `ministry_fighter/screens.py`(`_title`, 상수, `LOGO_BOX`·`YEAR_BOX`, `title_pair`·`TITLE_PAIR` 없앰), `ministry_fighter/labels.py`(설명 문구), `ministry_fighter/flow.py`(메뉴 이동 시각)
- Test: `tests/test_ministry_fighter_screens.py`, `tests/test_ministry_fighter_flow.py`

**Interfaces:**
- Consumes: Task 1의 그림 이름·`BAND_*` 값.
- Produces:
  - `screens.title_backdrop(layer: _Layer, clock: int, motion: bool) -> None` — 바탕 그림(0, 0, 224, 126)과 띠 둘. 띠 상자 길이 `BAND_LEN = 260`, 가운데 `MIDDLE`, y는 `BAND_Y = (8, 114)`, `angle=BAND_ANGLE(-8.0)`, `source=(offset·6, 0, 260·6, 108)`. 한 바퀴 `BAND_CYCLE = 320`도트, `BAND_TICKS = 2400`. 위 띠 offset = `clock·320/2400 mod 320`, 아래 띠 = `(320 − 그 값) mod 320`. motion이 거짓이면 offset 0.
  - `screens.band_edges(x: float) -> tuple[float, float, float]` — x에서 (위 띠 아래 가장자리, 아래 띠 위 가장자리, 아래 띠 아래 가장자리) 도트 y. 시험과 `_title`이 함께 쓴다.
  - `labels.TITLE_NOTES: dict` — 줄 종류(이어 하기·새 대회·연습·엔딩 모음·난이도·설정) → 설명 한 줄. 설정 화면의 줄은 설명 없음.
  - `Game.menu_turn: tuple[int, int]` — (메뉴 줄을 옮긴 틱, 방향 ±1). `_menu_key`가 줄을 옮길 때 적는다(저장하지 않는다).
  - 고른 줄 글자는 `f"▶ {line} ◀"`(px 9, 금색), 설명 px 4, 이웃 줄 px 5 흰색, 두 칸 떨어진 줄 px 4 `#9aa3c0`, 그보다 먼 줄은 그리지 않음. 쉴 때 y: −2칸 60, −1칸 65, 고른 줄 71, 설명 82, +1칸 88, +2칸 95. 줄을 옮긴 뒤 `WHEEL_SLIDE = 6`틱 동안 y가 이전 자리에서 새 자리로 옮겨 간다(움직임 끄기면 바로).
  - 안내 `HINT_TITLE`·`HINT_SETTINGS`는 오른쪽 맞춤 (220, 121), px 5.
  - 오프닝 자료가 없으면 로고 그림 대신 지금처럼 글자 이름·연도(로고 상자 자리), 바탕·띠 그림은 그대로 그린다(그림이 없으면 render가 빈칸으로 둔다).
  - 부제 `SUBTITLE`과 양옆 캐릭터는 그리지 않는다.
- [ ] **Step 1: 실패하는 시험**(기존 제목 시험을 새 배치로 고치고 아래를 더한다)
  - `test_title_draws_backdrop_bands_logo_and_wheel`: 그림 이름이 순서대로 `title_backdrop`, `title_band`, `title_band`, …, `logo_title`, `logo_year`, 캐릭터 0, `SUBTITLE` 없음, `HINT_TITLE` 있음, 고른 줄 `"▶ 이어 하기 · 5회전 ◀"` px 9.
  - `test_title_bands_scroll_and_stop_without_motion`: clock 0과 600에서 위 띠 source x 차 480, 아래 띠 −480(mod 1920), clock 10⁶에서도 `0 ≤ source x ≤ 1920` 그리고 `source x + 1560 ≤ 5760`, 움직임 끄기면 모든 clock에서 0.
  - `test_title_text_keeps_clear_of_the_bands`(title_full 여섯 줄·각 줄을 고른 경우·설정 세 줄): 안내를 뺀 모든 글자 상자(x는 정렬에 따른 `text_width`)가 양 끝 x에서 `band_edges`의 위 띠 아래 ≤ y, y + px ≤ 아래 띠 위. 안내는 양 끝 x에서 아래 띠 아래 ≤ y, y + px ≤ 126.
  - `test_title_wheel_notes`: 여섯 줄 각각 고르면 그 설명(`TITLE_NOTES`)이 y 82에 한 줄, 설정 화면은 설명 없음.
  - `test_title_wheel_slides_after_a_move`(flow 시험 파일): 아래 키 뒤 1틱에 고른 줄 y ≠ 71, `WHEEL_SLIDE`틱 뒤 71, 움직임 끄기면 바로 71.
  - 로고 시험: `logo_title` 상자 = `fit_box((62, 23, 100, 25), …)`. 그림 없는 시험: 로고 그림 없음·글자 이름 있음.
- [ ] **Step 2: 실패 확인** — `… pytest tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_flow.py -k "title or wheel" -q`
- [ ] **Step 3: 구현** — 위 Interfaces 그대로. `_confirm_new`는 새 `_title` 위에 지금 판 그대로. `title_pair`를 쓰는 곳이 제목뿐이면 없앤다(시험도).
- [ ] **Step 4: 통과 확인** — screens·flow·ending(로고 상자를 쓰는 엔딩 크레디트) 시험 파일 전체 PASS.
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 제목 화면 명단 띠와 회전식 메뉴`

### Task 3: 오프닝 끝 이어짐과 그림 보존(render)

**Files:**
- Modify: `ministry_fighter/opening_scenes.py`(`_title` 장면), `ministry_fighter/render.py`(`LOGOS` → 남기는 그림에 제목 그림 둘)
- Test: `tests/test_ministry_fighter_opening.py`, `tests/test_ministry_fighter_render.py`

**Interfaces:**
- Consumes: `screens.title_backdrop`.
- Produces: `render.KEEP_AFTER_OPENING = ("logo_title", "logo_year", "title_backdrop", "title_band")`(옛 `LOGOS` 대신, `forget_opening`과 버리기 조건이 이 길이를 쓴다).

- [ ] **Step 1: 실패하는 시험**
  - `test_opening_ends_on_the_title_backdrop`: 오프닝 마지막 장면의 층 맨 아래에 `title_backdrop`과 띠 둘이 있고 상자·각도·source가 `screens.title_backdrop(_, 0, True)`와 같다(단체 그림은 그 위).
  - render: 제목 틱 0과 600의 그림이 띠 자리에서 다르고(평균 차 > 3, 움직임 켬) 움직임 끄기면 같다. 오프닝 마지막 틱 그림과 제목 0틱 그림의 띠 영역(위 20도트) 평균 차 < 8.
  - 기존 `test_leaving_the_prologue_forgets_its_picture`: 제목 화면 캐시 2 → 4(로고 둘·제목 그림 둘).
- [ ] **Step 2: 실패 확인** — `… pytest tests/test_ministry_fighter_opening.py tests/test_ministry_fighter_render.py -k "title or opening_ends or prologue" -q`
- [ ] **Step 3: 구현** — 오프닝 `_title` 장면에 단체 그림 아래 층으로 `title_backdrop(layer, 0, motion)`(띠 offset 0). render의 남기는 그림 목록을 넷으로.
- [ ] **Step 4: 통과 확인** — opening·render 시험 파일 전체 PASS.
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 오프닝 끝이 새 제목 바탕으로 이어짐`

### Task 4: 창 시험·체험판 로컬 확인·문서·quick·검토

**Files:**
- Modify: 실패하는 창 시험(`tests/test_ministry_fighter_window.py` 등, 제목 글자·고른 줄 형식), `docs/MINISTRY_FIGHTER.md`(제목 화면), `docs/work/2026-11-13-ministry-fighter.md`, 설계 상태 줄
- 저장소 밖: 체험판 로컬 빌드(`output/design/ministry-fighter-20261113/web/rebuild_local.sh`)

- [ ] **Step 1:** ministry_fighter 시험 파일 전체를 돌려 실패를 고친다(새 배치에 맞추기만, 동작 바꾸지 않음).
- [ ] **Step 2:** 체험판 로컬 빌드·미리보기: 제목에 바탕·띠·회전 메뉴, 띠가 흐름, 콘솔 새 오류 0. **게시하지 않는다.**
- [ ] **Step 3:** 문서(계약의 제목 화면 줄, 작업 기록 절, 설계 상태).
- [ ] **Step 4:** `tools/verify.py quick --tests <ministry_fighter 시험 파일들>` 통과, 실행 ID 기록.
- [ ] **Step 5:** 최종 검토 하나(Claude opus) → 중요 지적 고치기 → 커밋 `docs(ministry-fighter): 제목 명단 띠 계약·작업 기록`.
