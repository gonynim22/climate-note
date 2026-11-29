# 정부대전 조작키 바꾸기 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 설정 → 조작키 화면에서 이동 넷·공격 넷의 키를 바꾸고, 바꾼 키가 입력·안내·기술표·저장에 모두 따라가게 한다.

**Architecture:** 키 표·이름·바꾸기 규칙·저장 정규화는 Qt 없는 새 모듈 `keymap.py`가 맡는다(키는 Windows 가상 키 코드 int). `Progress.keys`에 묶음을 두고, `flow.Game`이 조작키 화면 상태와 새 키 받기(`capture_key`)를, `screens`가 화면과 문구 채우기(`game.key_text`)를, `window`가 Qt 키 → 가상 키 → 동작 바꾸기를 맡는다.

**Tech Stack:** Python 3.13, PySide6(window만), pytest.

**Spec:** `docs/superpowers/specs/2026-11-27-ministry-fighter-key-binding-design.md`

## Global Constraints

- 바꿀 수 있는 동작: `up, down, left, right, main_light, main_heavy, sub_light, sub_heavy`. Esc(메뉴·뒤로)·Enter(확인)·M(음악)은 고정.
- 쓸 수 있는 키(가상 키 코드): A~Z(0x41~0x5A, M 0x4D 제외), 0~9(0x30~0x39), ← 0x25 ↑ 0x26 → 0x27 ↓ 0x28, Space 0x20. 이름: 글자·숫자 그대로, `↑ ↓ ← →`, `Space`.
- 기본 배치: up 0x26, down 0x28, left 0x25, right 0x27, main_light 0x5A(Z), main_heavy 0x58(X), sub_light 0x41(A), sub_heavy 0x53(S).
- 저장 `progress` JSON 새 항목 `keys`(동작 → 가상 키 코드). 없거나 틀리면(빠진 동작·허용 밖·int 아님·겹침) 여덟 모두 기본, 나머지 진행은 그대로. 바꿀 때마다 `save_now`.
- 기본 배치에서 모든 안내 글은 지금과 글자 하나 다르지 않다.
- 겹치면 서로 바꾼다. 조작키 화면에서는 방향키·Enter·Esc가 언제나 먹는다.
- 체험판 게시는 사용자가 말할 때만.

## Review Focus

- 새 키를 기다리는 중 창이 초점을 잃거나 숨김·PIN 잠금 → 기다림이 풀리고 키가 바뀌지 않음(Task 2 `test_losing_focus_cancels_waiting_for_a_key`).
- 기다리는 중 누른 키를 뗄 때 → 그 뗌이 새 동작의 누름 없는 뗌으로 게임에 들어가도 아무 일 없음(Task 4 `test_release_after_capture_is_harmless`).
- 이동 키를 글자로 바꾼 뒤 메뉴(제목·멈춤·팀 짜기)에서 → 바꾼 키로 움직이고 방향키는 조작키 화면에서만(Task 4).
- 한글 입력 상태에서 바꾼 글자 키 → 가상 키로 같은 동작(Task 4).
- 옛 저장(`keys` 없음)과 손으로 망친 `keys` → 기본 배치, 진행 그대로(Task 1).

---

### Task 1: keymap 모듈과 저장

**Files:**
- Create: `ministry_fighter/keymap.py`, `tests/test_ministry_fighter_keymap.py`
- Modify: `ministry_fighter/progress.py`(`Progress.keys`, `to_dict`, `from_dict`), 저장 시험(`tests/test_ministry_fighter_savefile.py` 또는 progress 시험이 있는 곳)

**Interfaces (Produces):**
- `keymap.ACTIONS: tuple`, `keymap.DEFAULT: tuple[tuple[str, int], ...]`(ACTIONS 차례의 (동작, 키)), `keymap.ALLOWED: frozenset[int]`, 상수 `UP, DOWN, LEFT, RIGHT, ENTER(0x0D), ESC(0x1B), MUSIC(0x4D)`.
- `keymap.normalize(raw) -> tuple` — 저장 값(dict) → 묶음, 틀리면 `DEFAULT`.
- `keymap.as_dict(bindings) -> dict`, `keymap.action_for(bindings, vk) -> str | None`, `keymap.key_of(bindings, action) -> int`.
- `keymap.assign(bindings, action, vk) -> tuple` — vk가 ALLOWED가 아니면 그대로, 다른 동작이 쓰면 서로 바꿈.
- `keymap.fixed_action(vk) -> str | None` — ESC → "menu", ENTER → "confirm", MUSIC → "music".
- `keymap.key_name(vk) -> str`, `keymap.fill(template: str, bindings) -> str` — `{up}` 등 여덟 자리표와 `{dirs}`(이동 넷이 기본이면 `방향키`, 아니면 `W A S D`처럼 위·왼쪽·아래·오른쪽 이름을 빈칸으로).
- `Progress.keys: tuple = keymap.DEFAULT`.

- [ ] **Step 1: 실패하는 시험** — `test_default_layout_is_today`(DEFAULT 값·이름 `Z X A S ↑ ↓ ← →`), `test_assign_swaps_a_key_in_use`(main_light에 X → main_heavy가 Z), `test_assign_ignores_keys_outside_the_set`(Enter·Esc·M·F1(0x70)·0x4D), `test_fill_keeps_todays_texts`(기본 배치로 채운 `labels` 틀들이 아래 Task 2의 옛 문구와 같다 — Task 2에서 틀을 만들면 그 목록으로), `test_dirs_name`(기본 `방향키`, WASD면 `W A S D`), `test_normalize_rejects_bad_saves`(None·리스트·빠진 동작·문자열 값·허용 밖·겹침 → DEFAULT), 저장 왕복(`to_dict` → `from_dict`에 `keys`가 남고, `keys` 없는 옛 저장·틀린 저장은 DEFAULT이며 대회·음악은 그대로).
- [ ] **Step 2: 실패 확인** — `… pytest tests/test_ministry_fighter_keymap.py <저장 시험 파일> -q`
- [ ] **Step 3: 구현**
- [ ] **Step 4: 통과 확인**
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 조작키 표·바꾸기 규칙과 저장(keys)`

### Task 2: 흐름(설정 줄·조작키 화면 상태·새 키 받기)과 문구 틀

**Files:**
- Modify: `ministry_fighter/flow.py`, `ministry_fighter/labels.py`
- Test: `tests/test_ministry_fighter_flow.py`

**Interfaces:**
- Consumes: Task 1 전부.
- Produces:
  - `labels.MENU_KEYS = "조작키"`(설정 줄, `돌아가기` 앞), `labels.KEYS_TITLE = "조작키 바꾸기"`, `labels.KEY_DEFAULTS = "기본값으로"`, `labels.KEY_ACTION_NAMES`(동작 → `위·아래·왼쪽·오른쪽·장비 약·장비 강·몸 약·몸 강`), `labels.KEYS_HINT_SCREEN = "방향키 고르기 · Enter 바꾸기 · Esc 돌아가기"`, `labels.KEYS_WAITING = "새 키를 누르세요 · Esc 그만두기"`, `labels.KEYS_REFUSED = "쓸 수 없는 키입니다"`.
  - 키 이름이 든 문구는 틀로 바꾼다: `KEYS_HINT, RESULT_NEXT, TO_TITLE, NOTICE_UNREADABLE, NOTICE_LOCKED, MENU_HINT, MOVES_HINT, HINT_SETTINGS, HINT_MENU, HINT_TITLE, PICK_HINT, PICK_HINT_FULL, PROLOGUE_SKIP_TEXT, GALLERY_HINT`(예: `HINT_TITLE = "{up}{down} 고르기 · {main_light} 확인 · M 음악"`). `labels.KEY_NAMES`는 없앤다.
  - `Game.key_text(template) -> str`, `Game.key_name(action) -> str`.
  - 조작키 화면 상태: `Game.keys_open: bool`, `Game.key_cursor: int`(0~7 동작은 두 열 네 줄 차례 `up, down, left, right, main_light, main_heavy, sub_light, sub_heavy`를 왼쪽 열·오른쪽 열로, 8 `기본값으로`, 9 `돌아가기`), `Game.binding: str | None`(새 키를 기다리는 동작), `Game.key_refused_until: int`(틱).
  - `Game.capture_key(vk: int) -> bool` — `binding`이 있을 때만 참(키를 먹음): ESC면 그만두기, ALLOWED면 `assign` 뒤 저장·`binding=None`, 그 밖이면 `key_refused_until = clock + 90`.
  - `Game(..., keyboard: bool = True)`: 거짓(휴대폰 체험판)이면 설정 줄에 `조작키`가 없다. 기다리는 중 `key_down("menu")`는 그만두기.
  - 흐름: 설정에서 `조작키` → `keys_open=True, key_cursor=0`. `keys_open`이면 `key_down`이 `_key_keys`로: 방향(두 열 격자, 아래 두 칸은 좌우), 확인(동작 칸 → `binding`, 8 → 기본값 저장, 9 → 닫기), 뒤로(`_BACK`: 장비 강·Esc, 기다리지 않을 때 닫고 설정의 `조작키` 줄). 화면을 옮기거나(`_go`) 초점을 잃으면(`lose_focus`) `keys_open`·`binding`을 푼다.
- [ ] **Step 1: 실패하는 시험** — 설정 줄 넷(`음악 켬, 효과음 켬, 조작키, 돌아가기`, 제목·멈춤 둘 다), 조작키 열기·커서 이동·닫으면 `조작키` 줄, 확인 → `binding`, `capture_key(0x4A)` → main_light가 J이고 저장됨, 겹침 서로 바꿈, Esc 그만두기, Enter·M 거절(`key_refused_until`), 기본값으로, `test_losing_focus_cancels_waiting_for_a_key`, 바꾼 main_light(J)로 제목 확인이 되고 Z는 아무 일 없음, 바꾼 이동 키로 메뉴 이동, `key_text`가 기본에서 옛 문구와 같음(옛 문구 열네 개를 시험에 글자 그대로 적는다).
- [ ] **Step 2~4:** 실패 확인 → 구현 → `tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_keymap.py` PASS
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 설정의 조작키 화면 상태와 새 키 받기`

### Task 3: 화면(조작키 화면·안내 채우기·기술표 키)

**Files:**
- Modify: `ministry_fighter/screens.py`
- Test: `tests/test_ministry_fighter_screens.py`

**Interfaces:**
- Consumes: Task 2의 `Game` 상태·문구.
- Produces: `screens._keys(layer, game)` — `keys_open`이면 제목·멈춤 화면 위에 가라앉힘 + 판 + 제목 `조작키 바꾸기` + 두 열 네 줄(이름·키 칸, 커서 칸 금색 틀, 기다리는 칸은 `?`가 30틱마다 깜빡임) + `기본값으로 · 돌아가기` + 안내(기다리면 `KEYS_WAITING`, 거절 직후 `KEYS_REFUSED`, 아니면 `KEYS_HINT_SCREEN`). 모든 안내·알림 글은 `game.key_text(…)`로 채운다. 기술표 키 모양은 `game.key_name(button)`, 방향키를 바꿨으면 기술표의 `↑ ↓` 고르기 키도 바꾼 이름.
- [ ] **Step 1: 실패하는 시험** — `states`에 `keys_title`·`keys_paused`·`keys_waiting`·`keys_rebound`(J·K·U·I·WASD) 상태를 더해 `test_every_screen_paints_and_its_text_fits`·배율 시험이 그 화면도 보게 한다. 기본 배치에서 모든 화면의 글이 고치기 전과 같다(`test_default_keys_keep_every_text`: 바꾸기 전 커밋에서 뽑은 화면별 글 목록과 비교 — 구현 전에 목록을 만들어 둔다). 바꾼 배치에서 제목 안내 `W S 고르기 · J 확인 · M 음악`, 팀 짜기 `W A S D 고르기 · J 넣기 · K 빼기`, 기술표 키 모양 `J K U I`. 기다리는 칸 `?`.
- [ ] **Step 2~4:** 실패 확인 → 구현 → screens·render 시험 PASS
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 조작키 화면과 바꾼 키 이름을 따르는 안내`

### Task 4: 창(키 → 가상 키 → 동작)

**Files:**
- Modify: `ministry_fighter/window.py`(`key_action`, `_KEYS`·`_NATIVE` 대신 keymap, `keyPressEvent`·`keyReleaseEvent`, 아래 안내 줄)
- Test: `tests/test_ministry_fighter_window.py`

**Interfaces:**
- Consumes: Task 1·2.
- Produces: `window.event_key(event) -> int`(nativeVirtualKey가 있으면 그것, 없으면 Qt 키 → 가상 키: 글자·숫자·스페이스는 같은 수, 방향키·Return·Enter·Escape는 표), `window.key_action(event, game) -> str | None`(고정 키 → 조작키 화면이면 방향키 → `keymap.action_for`). `keyPressEvent`는 `game.binding`이 있으면 `capture_key(event_key(event))`만 하고 끝낸다. 아래 안내 줄은 `game.key_text(labels.KEYS_HINT)`이고 키가 바뀌면 다시 쓴다.
- [ ] **Step 1: 실패하는 시험** — 기본 배치 그대로 들어감(지금 창 시험이 그대로 통과), 바꾼 J가 main_light, 한글 입력 상태처럼 key()가 다른 값이고 nativeVirtualKey만 0x4A인 이벤트도 main_light, 조작키 화면에서 ↑가 up(이동을 W로 바꿨어도), 기다리는 중 누른 키는 게임에 동작으로 가지 않고 바꿈, `test_release_after_capture_is_harmless`, Esc·Enter·M은 바꿀 수 없음, 아래 안내 줄이 바꾼 키 이름.
- [ ] **Step 2~4:** 실패 확인 → 구현 → window 시험 PASS
- [ ] **Step 5: 커밋** — `feat(ministry-fighter): 창이 바꾼 조작키를 따른다`

### Task 5: 체험판(로컬)·문서·quick·검토

- [ ] **Step 1:** 체험판 `template.html`·`glue.py`(저장소 밖): `KeyboardEvent.code` → 가상 키 표, glue에 `press_key(vk) -> 동작 또는 None`(기다리는 중이면 capture)·`release_key(vk)`를 두고 같은 규칙(고정 키·조작키 화면 방향키·바꾼 키). 로컬 빌드·미리보기에서 설정 → 조작키 → 장비 약을 J로 → J로 확인이 되는지, 콘솔 새 오류 0. **게시하지 않는다.**
- [ ] **Step 2:** 문서 — 계약(조작 절·설정 절·저장 `keys`), 설계 상태 줄, 작업 기록 절.
- [ ] **Step 3:** quick(`keymap·flow·screens·render·window·savefile·labels·tools·verify` 등 관련 시험 파일) 통과, 실행 ID 기록.
- [ ] **Step 4:** 최종 검토 하나(Claude opus) → 중요 지적 고치기 → 커밋.
