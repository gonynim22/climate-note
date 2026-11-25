# 정부대전 2026 — 한 판 해 본 뒤 손질 다섯 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 엔딩 Esc 확인 창, 더 센 2027 예고 깨짐, 예고 그림 로고 색, 부처 맞수 여섯 쌍의 겨루기 앞 말풍선 연출, 보스 진화(무대 변신 + 서서히 변하는 일러스트 장면)를 v5.0 범위에 넣는다.

**Architecture:** 규칙은 Qt 없는 모듈에 두고 화면은 층 목록(`hud.Layout`)으로 내어 앱 창(`render`)과 체험판(`output/design/ministry-fighter-20261113/web/`)이 같은 목록을 칠한다(지금 방식 그대로). 겨루기 앞 연출은 새 모듈 `ministry_fighter/prelude.py`의 시간표를 `Match`가 `prelude` 차례로 돌리고, 몸은 `Fighter.shown`(그릴 캐릭터)·`Fighter.pose`(그릴 장)를 그리기가 따른다. 꾸밈(말풍선·불꽃·기운·빛)은 `hud`가 상자·글자로 낸다.

**Tech Stack:** Python 3.13, PySide6(앱 그리기만), pytest, 저장소 `.venv`(본 저장소 `D:\04_Project\GC\MyDesktopCalendar\.venv`), 게임 합성기 `sfx`·`synth`, 곡 도구 `tools/ministry_fighter_music`, Pillow(그림 도구), Codex CLI(그림 한 장).

**Spec:** `docs/superpowers/specs/2026-11-25-ministry-fighter-playtest-polish-design.md` (승인 2026-11-25)

## Global Constraints

- 작업 폴더 `D:\04_Project\GC\MyDesktopCalendar\.claude\worktrees\ministry-fighter`, 브랜치 `ministry-fighter`에만 커밋. main 합치기·push·빌드는 사용자가 말할 때.
- Python은 본 저장소 `.venv`: Bash에서 `PY=/d/04_Project/GC/MyDesktopCalendar/.venv/Scripts/python.exe`, 명령마다 작업 폴더로 `cd`. 긴 스크립트는 scratchpad 파일로.
- 일정 DB·Export·salt·설정 키·게임 저장 형식(`progress`·`savefile`)은 바꾸지 않는다. 게임 폴더는 앱 모듈을 import하지 않는다.
- 규칙 모듈(`prelude`·`match`·`fighter`·`team`·`evolution`·`ending_scenes`·`hud`·`screens`·`flow`·`cues`)은 Qt·시계·난수를 쓰지 않는다. 점검 대상 코드에 `random` import 금지, 문자열 변수·상수 이름 끝 `ip` 금지, `bare except`·이유 없는 `except/pass` 금지.
- 상성은 연출뿐: 피해·판정·컴퓨터 판단·승률 불변. `rivals`·`evolve`를 넘기지 않은 `TeamBout`·`Match`는 지금과 틱 단위로 같다(균형 도구 숫자 불변).
- 번쩍임: 어느 1초에도 큰 밝기 변화 3번 이하(지금 시험 잣대 그대로), 화면 전체 흰 면 금지. Windows '애니메이션 효과' 끔이면 움직임·깨짐 없이 끊어서, **길이는 같다**.
- 새 그림 파일은 `ministry_fighter/data/2026/ending/teaser.webp` 교체 하나뿐(1344×756, 정리 도구 품질 75). 엔딩 그림 24장·`build.spec` 불변.
- 문구는 `labels.py`와 자료 JSON에. 맞수 대사는 한 줄 `len() <= 14`.
- 개발 중 검증 '가볍게'(2026-11-14): 과제마다 바꾼 파일의 시험만(먼저 실패를 본다), 묶음 끝에 quick 한 번, 코드 검토는 묶음 끝에 한 번.
- `full`이 도는 동안 추적 파일을 고치지 않는다.
- 커밋 메시지 끝: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`

## Review Focus

1. 맞수 연출이나 무대 변신 도중 Esc(멈춤 메뉴)를 눌렀다 돌아오면 같은 틱에서 이어 가고, 그동안 누구도 맞거나 움직이지 않는다 → 과제 5 `test_pause_during_prelude_resumes_at_the_same_tick`.
2. 진화 장면을 Esc로 건너뛰어도 무대 변신은 나오고, 보스에게 진 뒤 다시 겨루기·저장에서 이어 하기·제목으로 갔다 오기에는 나오지 않는다 → 과제 6 `test_stage_evolve_follows_the_evolve_scene_even_when_skipped`, `test_stage_evolve_not_on_retry_continue_or_title`.
3. 3대3에서 판을 이겨 남은 사람이 새로 나온 맞수와 마주쳐도 한 번 나오고, 같은 겨루기에서 두 번은 없으며, 거울판(같은 캐릭터끼리)·연습 방·자유 대전에는 없다 → 과제 5 `test_rival_prelude_once_per_bout_even_for_a_staying_fighter`, `test_no_rival_prelude_in_practice_or_free_match`.
4. 엔딩 확인 창을 2027 예고 도중에 열고 닫아도 예고 시간표·크레딧 줄·예고 곡이 어긋나지 않고, 60틱 전 Esc는 아무 일 없다 → 과제 1 `test_asking_during_the_teaser_keeps_the_teaser_clock`, `test_escape_before_the_guard_does_not_ask`.
5. 움직임 끄기에서 앞 연출 길이가 같고 꾸밈 상자가 없으며, 무대 변신은 105틱에 끊어서 바뀐다 → 과제 4 `test_prelude_length_is_the_same_without_motion`, 과제 6 `test_stage_evolve_without_motion_cuts_at_the_swap`.

---

## File Structure

| 파일 | 할 일 |
|---|---|
| `ministry_fighter/prelude.py` (새) | 앞 연출 자료(`Prelude`)와 시간표: 그릴 캐릭터·장, 말풍선 글, 효과음 틱, 빛 모양 상수 |
| `ministry_fighter/fighter.py` | `Fighter.look`·`Fighter.pose`·`Fighter.shown` |
| `ministry_fighter/match.py` | `prelude` 차례, `prelude_end` |
| `ministry_fighter/team.py` | `rivals`·`evolve`로 판마다 앞 연출 고르기 |
| `ministry_fighter/content.py`, `data/2026/edition.json` | `Rival` 자료와 검사, `Edition.rivals` |
| `ministry_fighter/hud.py` | 앞 연출 층(말풍선·불꽃·기운·빛), 얼굴 칸·이름은 `shown`, READY 틱 |
| `ministry_fighter/render.py` | 몸·시트는 `shown`, 시트 미리 읽기·놓기, `Picture.shade` 칠하기 |
| `ministry_fighter/sfx.py` | 효과음 `taunt`·`transform` |
| `ministry_fighter/flow.py` | 엔딩 확인, 맞수 넘기기, 무대 변신 표시 |
| `ministry_fighter/screens.py`, `labels.py` | 엔딩 확인 창, 서서히 진화 장면 |
| `ministry_fighter/cues.py`, `window.py` | 확인 중 소리 멈춤 |
| `ministry_fighter/evolution.py` | 새 시간표(510틱) |
| `ministry_fighter/ending.py`, `ending_scenes.py`, `data/2026/ending/ending.json` | 예고 1290틱, 센 깨짐 |
| `tools/ministry_fighter_music/teaser.py`, `evolve.py`, `ministry_fighter/data/music/*.mid` | 곡 길이·지직 |
| `tools/ministry_fighter_art/teaser_logos.py` (새) | 로고 자리만 덧붙이기 |
| `tools/dev_ministry_fighter_reel.py` | `--prelude` 녹화 |
| `output/design/ministry-fighter-20261113/web/glue.py`, `template.html` (추적 안 함) | 체험판이 같은 값을 칠함 |

---

### Task 1: 엔딩 Esc 확인 창

**Files:**
- Modify: `ministry_fighter/flow.py` (`_key_ending` 414행, `tick` 587행, `_go` 655행), `ministry_fighter/screens.py` (`_ending` 795행), `ministry_fighter/labels.py`, `ministry_fighter/cues.py`, `ministry_fighter/window.py` (`_follow_music` 566행)
- Modify (추적 안 함): `output/design/ministry-fighter-20261113/web/glue.py` (`_music`), `template.html` (음악 따르기)
- Test: `tests/test_ministry_fighter_flow.py`, `tests/test_ministry_fighter_screens.py`, `tests/test_ministry_fighter_cues.py`, `tests/test_ministry_fighter_window.py`

**Interfaces:**
- Produces: `Game.ending_asking: bool`(엔딩 확인 창이 떠 있다, `menu_index` 0 = 계속 보기·1 = 건너뛰기), `cues.on_hold(game) -> bool`, `labels.ENDING_ASK = "엔딩을 건너뛸까요?"`, `labels.ENDING_KEEP = "계속 보기"`, `labels.ENDING_LEAVE = "건너뛰기"`.

- [ ] **Step 1: 실패하는 시험 쓰기** (`tests/test_ministry_fighter_flow.py`, 기존 엔딩 시험의 게임 만들기 도우미를 쓴다)
  - `test_escape_in_the_ending_asks_first`: `ENDING_SKIP_GUARD` 뒤 `key("menu")` → `mode == "ending"`, `ending_asking`, `menu_index == 0`.
  - `test_escape_before_the_guard_does_not_ask`: 30틱에 `key("menu")` → `ending_asking`이 거짓, mode `ending`.
  - `test_asking_stops_the_ending_clock`: 묻는 동안 `tick()` 100번 → `clock` 그대로.
  - `test_keep_watching_resumes_where_it_stopped`: 확정 키(`main_light`)로 `menu_index 0` 고름 → `ending_asking` 거짓, 다음 `tick()`에 `clock`이 1 늘어남. `key("menu")`를 한 번 더 눌러도 같다(나가지 않음).
  - `test_choosing_skip_leaves_like_before`: `right` → `menu_index 1` → 확정 → 처음 본 엔딩은 `mode == "champion"`, `_replay` 엔딩은 `mode == "endings"`.
  - `test_asking_during_the_teaser_keeps_the_teaser_clock`: 예고 시작 + 200틱에서 묻고 300틱 동안 `tick()`, 계속 보기 → `clock == 시작 + 200`, 그 뒤 `ending_scenes.scene`가 묻기 전 같은 틱과 같은 층을 낸다.
  - `test_hiding_while_asking_drops_the_ending`: 묻는 중 `hidden()` → `show(True)` → `mode == "opening"`, `ending_asking` 거짓(지금 숨김 규칙).
- [ ] **Step 2: 시험이 실패하는지 본다**
  Run: `cd /d/04_Project/GC/MyDesktopCalendar/.claude/worktrees/ministry-fighter && $PY -m pytest tests/test_ministry_fighter_flow.py -q -k "ask or skip or hiding_while"`
  Expected: 새 시험 FAIL(`ending_asking` 없음), 기존 시험은 통과.
- [ ] **Step 3: `flow.py`에 확인 상태를 넣는다**
  `_key_ending`: 묻는 중이면 방향 = `menu_index` 뒤집기, 확정 = 1이면 `_after_ending()` 아니면 묻기 끝, `_BACK`(Esc 포함) = 묻기 끝. 묻지 않을 때 Esc는 가드 뒤에만 `ending_asking = True, menu_index = 0`. `tick`은 `mode == "ending" and ending_asking`이면 `clock`을 늘리지 않고 돌아간다. `_go`가 `ending_asking`을 거짓으로 되돌린다.
- [ ] **Step 4: 화면·소리 시험 쓰기**
  - `tests/test_ministry_fighter_screens.py::test_ending_ask_panel_is_centred_and_marks_the_choice`: 묻는 중 `screens.layers(game)` 마지막 층에 `labels.ENDING_ASK` 글, `"▶ 계속 보기"`(금색), 판이 화면 안·가운데(±1도트). `menu_index 1`이면 `"▶ 건너뛰기"`.
  - `tests/test_ministry_fighter_cues.py::test_on_hold_only_while_asking_in_the_ending`: 엔딩 묻는 중만 참, 엔딩 보통·멈춤 메뉴·제목은 거짓.
  - `tests/test_ministry_fighter_window.py::test_asking_pauses_ending_and_teaser_tracks`: 소리 없는 재생기로 예고 구간에서 묻기 → 본 곡·덮는 곡 모두 일시정지, 계속 보기 → 이어 감(기존 `test_the_teaser_covers_the_paused_ending_track`의 도우미를 쓴다).
- [ ] **Step 5: `screens._ending`·`cues.on_hold`·`window._follow_music`을 고친다**
  창은 `_confirm_new`(270행)와 같은 모양(가라앉힘 `CONFIRM_ALPHA`, `centered_panel`, 두 선택지), 'Esc: 건너뛰기' 안내는 묻는 동안 감춘다. `window._follow_music`은 `audible=self._active and self.isVisible() and not cues.on_hold(game)`.
- [ ] **Step 6: 체험판** — `glue._music()`이 `"hold": cues.on_hold(GAME)`을 내고 `template.html` 음악 따르기가 `hold`면 두 슬롯을 멈춘다(들리지 않음과 같은 갈래). 로컬 묶음은 과제 8에서.
- [ ] **Step 7: 통과 확인**
  Run: `$PY -m pytest tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_cues.py tests/test_ministry_fighter_window.py -q`
  Expected: 모두 PASS.
- [ ] **Step 8: 커밋** — `feat(ministry-fighter): 엔딩 Esc는 먼저 묻는다(계속 보기 기본, 묻는 동안 엔딩·곡 멈춤)`

### Task 2: 2027 예고 깨짐을 더 길고 세게

**Files:**
- Modify: `ministry_fighter/ending.py:26` (`TEASER_TICKS`), `ministry_fighter/data/2026/ending/ending.json` (`length`), `ministry_fighter/ending_scenes.py:51-63, 296-373`, `tools/ministry_fighter_music/teaser.py`, `ministry_fighter/data/music/teaser.mid`
- Test: `tests/test_ministry_fighter_ending.py`, `tests/test_ministry_fighter_render.py`, `tests/test_ministry_fighter_music_data.py`, `tests/test_ministry_fighter_cues.py`

**Interfaces:**
- Produces: `ending.TEASER_TICKS = 1290`, `ending.json` `length = 5190`, 아래 시간표 상수. `teaser.at`(195)는 그대로.

정한 값(예고 안의 틱):

| 상수 | 지금 | 새 값 |
|---|---|---|
| `BREAK_TO`, `DARK_TO` | 90, 120 | 150, 180 |
| `LINE_FROM`, `LINE_TO` | 120, 480 | 180, 540 |
| `SHOW_FROM`, `SHOW_IN`, `SHUT_FROM`, `SHUT_TO` | 300, 120, 900, 930 | 360, 120, 960, 990 |
| `CARD_FROM`, `CARD_TO`, `RETURN_FROM` | 960, 1140, 1170 | 1020, 1200, 1230 |
| `TWITCHES` | (200, 380) | (260, 440) |
| `BLACKOUTS` | ((66,69),(76,80)) | ((30,33),(88,91),(146,150)) |
| `SLICES` | … | ((0,20,3),(40,70,6),(70,100,10),(100,150,14),(960,990,10)) — 조각 수 0 항목은 없앤다 |
| `LONE_LINE` | (12, 30) | (20, 40) |
| `GLITCHES` (새) | — | ((470,488),(610,628),(700,718),(860,878)): 그림이 떠 있는 동안 조각 6개·색 줄·잡음 점, 암전 없음 |
| `SLICE_ZOOM`, 밀림 | 1.15, ±14 | 1.25, ±24 (`(SLICE_ZOOM−1)/2 ≥ 24/224`라 그림 밖이 보이지 않는다) |

- [ ] **Step 1: 실패하는 시험 쓰기**
  - 기존 예고 시험의 틱을 새 시간표로 옮긴다(`test_teaser_phases`, `test_teaser_ends_on_the_return_card`의 +1050 → +1110, `test_teaser_frames_are_dark_then_show_the_picture`의 +100·+450·+1050 → +160·+510·+1110, 가운데 시험 +250 → +310·+1050 → +1110, `test_shipped_ending_has_the_2027_teaser`의 길이 5190).
  - `tests/test_ministry_fighter_ending.py::test_teaser_glitches_four_times_while_the_picture_shows`: `GLITCHES` 네 구간마다 깨짐 층(조각 상자)이 있고, 그 밖의 그림 구간(예: +520)에는 없다.
  - `test_break_is_longer_and_has_scanlines_and_noise`: +120에 조각 14개, 주사선 상자(2도트 간격, 화면 폭) ≥ 40개, 잡음 점 ≥ 20개, 색 번짐 겹침 층이 있다.
  - `test_teaser_noise_is_deterministic`: 같은 틱을 두 번 그리면 층이 같다.
  - `test_motion_off_teaser_cuts_without_glitch`(기존): 새 시간표에서도 깨짐 층 0.
  - `tests/test_ministry_fighter_render.py::test_ending_has_no_white_flash`(기존)와 번쩍임 시험이 새 예고에서 통과(3번/초 이하, 큰 흰 상자 0).
  - `tests/test_ministry_fighter_music_data.py`: `ONCE["teaser"] = (19.5, 21.5)`.
- [ ] **Step 2: 실패 확인**
  Run: `$PY -m pytest tests/test_ministry_fighter_ending.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_music_data.py -q -k "teaser or ending or flash"`
  Expected: 옮긴 시험·새 시험 FAIL.
- [ ] **Step 3: `ending.py`·`ending.json`·`ending_scenes.py`를 표대로 고친다**
  `_breakage(name, alpha, t)`에 주사선·잡음 점·색 번짐 겹침(같은 줄을 반대로 절반 민 옅은 조각, 알파 90)을 더하고, `_teaser`는 그림 구간에서 `GLITCHES` 안이면 `_breakage("ending:teaser", 255, t)`를 얹는다. 검은 화면 구간(180~360)에는 잡음 점·색 줄을 30틱마다 3틱 옅게. 모든 자리는 `t`·번호 식으로만 정한다.
- [ ] **Step 4: 예고 곡** — `teaser.py`: `END = 21`, 맨 앞 지직을 2.5박으로, 그 뒤 모든 사건을 +1박, `GLITCHES`의 박(7.8·10.2·11.7·14.3)에 짧은 `"hh"`, 다시 깨짐 16 → 16박(960/60)으로. 크기 규칙 그대로. `$PY tools/dev_ministry_fighter_music.py`로 `teaser.mid`를 다시 쓴다.
- [ ] **Step 5: 통과 확인**
  Run: `$PY -m pytest tests/test_ministry_fighter_ending.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_music_data.py tests/test_ministry_fighter_cues.py tests/test_ministry_fighter_flow.py -q -k "teaser or ending or flash"` 와 `$PY tools/dev_ministry_fighter_music.py --check`
  Expected: PASS, `--check` 종료 0.
- [ ] **Step 6: 장면 확인** — scratchpad 스크립트로 배율 4 장면 여섯 장(+60·+120·+480·+700·+975·+1110)을 그려 본다. 그리는 시간(배율 6) 예고 구간 최악이 16ms 안인지 `tools/dev_ministry_fighter_reel.py`의 `ending_paint_times("climate")`로 잰다.
- [ ] **Step 7: 커밋** — `feat(ministry-fighter): 2027 예고 깨짐을 2.5초로 세게·그림 동안 네 번 지직(예고 21.5초)`

### Task 3: 예고 그림 로고만 색 살리기

**Files:**
- Create: `tools/ministry_fighter_art/teaser_logos.py`, `tools/ministry_fighter_art/teaser_logos.json`(로고 상자 열일곱)
- Modify: `ministry_fighter/data/2026/ending/teaser.webp`
- Test: `tests/test_ministry_fighter_tools.py`

**Interfaces:**
- Produces: `composite(original: Image, colored: Image, boxes: list[tuple[int,int,int,int]], feather: int = 3) -> Image` — 상자 안에서 `colored`가 원본보다 채도가 오른 화소만 가장자리를 흐려 덧붙인다. `outside_changed(a: Image, b: Image, boxes) -> int` — 상자 밖 다른 화소 수. `tint(original: Image, boxes, colors: list[str]) -> Image` — 갈래 3: 원본 상자 안 밝기를 가면 삼아 색을 입힌다. 명령줄 `python -m tools.ministry_fighter_art.teaser_logos --original … --colored … --out …`(`--tint`면 Codex 없이).

- [ ] **Step 1: 실패하는 시험 쓰기** (`tests/test_ministry_fighter_tools.py`, 합성 그림 64×32)
  - `test_teaser_logos_composite_changes_only_inside_boxes`: 원본 회색, 색 그림은 상자 안 빨간 점 + 상자 밖 초록 점 → 결과의 `outside_changed == 0`, 상자 안 빨간 점 화소의 채도가 원본보다 높다.
  - `test_teaser_logos_tint_keeps_outside_pixels`: `tint` 결과 `outside_changed == 0`.
  - `test_teaser_logo_boxes_are_seventeen_and_inside_the_picture`: json 상자 17개, 모두 1344×756 안.
- [ ] **Step 2: 실패 확인** — `$PY -m pytest tests/test_ministry_fighter_tools.py -q -k teaser_logo` → FAIL(모듈 없음).
- [ ] **Step 3: 도구 구현** — Pillow만 쓴다. 상자는 지금 `teaser.webp`를 배율 2로 보고 가슴 상징 열일곱 자리를 적는다(본 저장소 `output/design/ministry-fighter-ending/teaser-2027/teaser-2027-shadow-hanbok.webp`가 원본).
- [ ] **Step 4: 통과 확인** — 같은 명령 → PASS.
- [ ] **Step 5: Codex 한 장** — 상세 지침대로 `codex exec`(GPT-6.2-sol / medium, 프롬프트 stdin, `-i`로 지금 `teaser.webp`). 요청: 같은 구도·같은 그림자, 가슴 상징만 각 시도의 본래 색으로 또렷하게, 다른 곳은 그대로. 결과는 `output/design/ministry-fighter-ending/teaser-2027/logos-color/`(본 저장소). 결과 크기가 다르면 1344×756으로 맞춘다.
- [ ] **Step 6: 덧붙이기** — `composite`로 만들고 상자 열일곱을 배율 3으로 잘라 본다. 상징이 상자에서 어긋나거나 모양이 바뀌었으면 `--tint`로(색은 결과 그림에서 읽은 대표색). 정리 도구(품질 75)로 WebP. 예고 구간 평균 상대 밝기(지금 최대 0.028)를 다시 재 0.05 아래인지 본다.
- [ ] **Step 7: 사용자 승인** — 전후 비교 그림(전체 + 상징 확대)을 SendUserFile로 보내고 답을 기다린다. 공개 저장소에 올릴 때 상징 사용을 다시 묻는다는 보류 과제를 함께 알린다.
- [ ] **Step 8: 통과 확인·커밋** — `$PY -m pytest tests/test_ministry_fighter_tools.py tests/test_ministry_fighter_ending.py tests/test_ministry_fighter_pack.py -q` → PASS. 커밋 `feat(ministry-fighter): 2027 예고 그림의 시도 상징만 색을 살림(캐릭터 화소 그대로)`

### Task 4: 겨루기 앞 연출 장치(규칙·그리기 경로)

**Files:**
- Create: `ministry_fighter/prelude.py`
- Modify: `ministry_fighter/fighter.py` (`_frame` 669행, 속성), `ministry_fighter/match.py` (`__init__` 134행, `step` 171행), `ministry_fighter/hud.py` (READY 346행, 얼굴·이름 261·286행), `ministry_fighter/render.py` (`paint_scaled` 719행, `_new_match` 768행, `_fighter` 825행, `_fighter_scaled` 844행)
- Modify (추적 안 함): `web/glue.py` 158행(`"id"`), `web/template.html` `stageReady`(372행)
- Test: `tests/test_ministry_fighter_prelude.py`(새), `tests/test_ministry_fighter_match.py`, `tests/test_ministry_fighter_hud.py`, `tests/test_ministry_fighter_render.py`

**Interfaces:**
- Produces (`prelude.py`):
  - `RIVAL_TICKS = 150`, `FIRST_FROM, SECOND_FROM, BUBBLE_TO = 15, 80, 145`, `CHAR_TICKS = 2`
  - `EVOLVE_TICKS = 150`, `EVOLVE_SWAP = 105`, `AURA_TO, GLOW_FROM, GLOW_TO = 90, 90, 150`
  - `GLOW_SHAPE`, `GLOW_PEAK` — `ending_scenes.py:37-38`에서 옮겨 온다(엔딩은 여기서 import, 값 그대로)
  - `@dataclass(frozen=True) class Prelude: kind: str; speakers: tuple = (); side: int = 1; base: Character | None = None` + `length -> int`
  - `rival(speakers: tuple[tuple[int, str], tuple[int, str]]) -> Prelude` — (자리, 대사) 말하는 순서대로
  - `evolve(side: int, base: Character) -> Prelude`
  - `look(prelude, side: int, tick: int) -> Character | None` — 그 틱에 대신 그릴 캐릭터(없으면 None)
  - `pose(prelude, side: int, tick: int) -> tuple[str, int]` — (anim, 장): 말하는 쪽 `("win", tick//5 % STATE_FRAMES["win"])`, 나머지 `("idle", …)`
  - `speech(prelude, tick: int, motion: bool) -> tuple[int, str] | None` — (자리, 보일 글: 2틱에 한 글자, 움직임 끄기면 다)
  - `sounds(prelude, tick: int) -> tuple[str, ...]` — rival: `FIRST_FROM`·`SECOND_FROM`에 `"taunt"`, evolve: `EVOLVE_SWAP`에 `"transform"`
- Produces (`fighter.py`): `Fighter.look: Character | None = None`, `Fighter.pose: tuple | None = None`, 속성 `shown -> Character`(look이 있으면 look). `_frame()`은 `pose`가 있으면 그것을 낸다.
- Produces (`match.py`): `Match(..., prelude: Prelude | None = None)`, `phase == "prelude"`(있을 때 첫 차례), `prelude_tick: int`, `prelude_end: int`(앞 연출이 끝난 `tick`, 없으면 0).

- [ ] **Step 1: 실패하는 시험 쓰기**
  - `tests/test_ministry_fighter_prelude.py`: `test_rival_timeline`(15틱 전 말풍선 없음, 15~79 첫 자리, 80~144 둘째, 145부터 없음, 2틱에 한 글자), `test_rival_poses_speaker_in_win`, `test_evolve_look_swaps_at_105`, `test_prelude_sounds`, `test_prelude_length`.
  - `tests/test_ministry_fighter_match.py`:
    - `test_prelude_keeps_clock_and_untouchable`: 기후부끼리 `Match(prelude=prelude.rival(((0,"가"),(1,"나"))))`에 양쪽 강공격 입력 150틱 → `clock == 0`, 체력 가득, x 그대로, `phase`가 150틱 뒤 `"intro"`.
    - `test_prelude_then_intro_then_fight`: 앞 연출 뒤 지금 등장 길이만큼 `intro`, 그 뒤 `fight`.
    - `test_prelude_is_mirror_symmetric`: 짝을 좌우 바꾼 판이 거울 결과(지금 거울 시험 도우미).
    - `test_no_prelude_matches_today_tick_for_tick`: `prelude=None` 판과 지금 판(같은 입력 600틱)의 체력·x·state 열이 같다.
    - `test_prelude_length_is_the_same_without_motion`: 규칙에는 motion 인자가 없다는 것을 hud 쪽에서 확인 — `hud.layout(motion=False)`의 앞 연출 꾸밈 상자 0, `phase` 전환 틱은 같다.
  - `tests/test_ministry_fighter_hud.py::test_ready_counts_from_the_end_of_the_prelude`: 앞 연출 뒤 `intro` 첫 19틱에는 READY 없음, 20틱째부터 있음.
  - `tests/test_ministry_fighter_hud.py::test_face_and_name_follow_shown`: `fighter.look = 다른 캐릭터`면 얼굴 칸 `character_id`·이름 글이 그 캐릭터.
  - `tests/test_ministry_fighter_render.py::test_battle_paints_the_shown_character_and_pose`: `look`·`pose`를 준 판과, 그 캐릭터·그 장으로 선 판을 배율 2로 그려 화소가 같다(옛 도트·새 시트 두 경로).
  - `test_new_looks_preload_and_release_sheets`: 판 중간에 `look`이 생기면 그 시트를 읽고, 사라지면 놓는다(`_hd_atlases`의 풀린 수).
- [ ] **Step 2: 실패 확인** — `$PY -m pytest tests/test_ministry_fighter_prelude.py tests/test_ministry_fighter_match.py tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_render.py -q -k "prelude or shown or ready_counts or looks"` → FAIL.
- [ ] **Step 3: `prelude.py`·`fighter.py`·`match.py` 구현** — `Match.step`: `phase == "prelude"`면 `prelude_tick += 1`, 두 사람의 `look`·`pose`를 `prelude.look/pose`로 매기고 `sounds`를 `self.sounds`에 더한 뒤 돌아간다(누구도 `step`하지 않는다). 길이에 닿으면 `look`·`pose`를 지우고 `phase = "intro" if has_intro else "fight"`, `prelude_end = tick`. `freeze`보다 먼저 볼 필요는 없다(앞 연출에는 멈춤이 없다).
- [ ] **Step 4: `hud`·`render`·체험판을 `shown`으로** — hud READY는 `match.tick - match.prelude_end >= READY_FROM`. render는 `fighter.character.id` 자리(719·744·773·825·844행)를 `fighter.shown.id`로, `_new_match`는 판이 바뀌거나 `{f.character.id} ∪ {f.shown.id}` 모음이 바뀔 때 돌아 모음 밖 시트를 놓고 모음 안 새 시트를 `usable_hd`로 미리 읽는다. 체험판: `glue`의 `"id"`는 `f.shown.id`, 판 자료에 `"sheets": sorted({f.character.id, f.shown.id …})`를 더하고 `stageReady`는 `s.sheets || ids`를 지킨다.
- [ ] **Step 5: 통과 확인** — Step 2 명령과 `$PY -m pytest tests/test_ministry_fighter_fighter.py tests/test_ministry_fighter_team.py tests/test_ministry_fighter_ending.py -q` → PASS.
- [ ] **Step 6: 커밋** — `feat(ministry-fighter): 겨루기 앞 연출 장치(prelude 차례·그릴 캐릭터와 장)`

### Task 5: 맞수 여섯 쌍 — 자료·겨루기 연결·말풍선·효과음

**Files:**
- Modify: `ministry_fighter/data/2026/edition.json`, `ministry_fighter/content.py` (`Edition` 218행, `load_edition` 774행), `ministry_fighter/team.py` (`__init__`·`_new_match`), `ministry_fighter/flow.py` (`_fight` 761행), `ministry_fighter/hud.py`, `ministry_fighter/sfx.py`
- Test: `tests/test_ministry_fighter_content.py`, `tests/test_ministry_fighter_team.py`, `tests/test_ministry_fighter_flow.py`, `tests/test_ministry_fighter_hud.py`, `tests/test_ministry_fighter_sfx.py`, `tests/test_ministry_fighter_render.py`

**Interfaces:**
- Consumes: 과제 4의 `prelude.rival`, `Match(prelude=)`, `prelude.speech`.
- Produces: `content.Rival(first: str, second: str, lines: dict[str, str])`(첫째가 먼저 말한다), `content.RIVAL_LINE_MAX = 14`, `Edition.rivals: tuple = ()`, `TeamBout(..., rivals: tuple = ())`, `sfx.NAMES`에 `"taunt"`(PRIORITY 2)·`"transform"`(PRIORITY 4).

자료(`edition.json` `rivals`, 순서 = 말하는 순서, 설계 6.1절 표 그대로):

```json
"rivals": [
  {"pair": ["climate", "industry"], "lines": {"climate": "굴뚝 연기부터 줄이시죠!", "industry": "공장은 돌아가야죠!"}},
  {"pair": ["labor", "sme"], "lines": {"labor": "퇴근 시간은 지켜야죠!", "sme": "납기도 지켜야죠!"}},
  {"pair": ["foreign", "defense"], "lines": {"foreign": "말로 풀 수 있습니다.", "defense": "대비는 제가 합니다."}},
  {"pair": ["agriculture", "ocean"], "lines": {"agriculture": "밥상엔 역시 한우죠!", "ocean": "제철 생선이 먼저죠!"}},
  {"pair": ["education", "culture"], "lines": {"education": "숙제는 다 하셨나요?", "culture": "놀 땐 놀아야죠!"}},
  {"pair": ["welfare", "budget"], "lines": {"welfare": "예산이 더 필요합니다!", "budget": "재원은 마련하셨나요?"}}
]
```

- [ ] **Step 1: 실패하는 시험 쓰기**
  - `test_content.py::test_shipped_rivals_are_the_six_pairs`: `edition.rivals` 6개, 위 순서·대사.
  - `test_content.py::test_bad_rivals_are_reported`(parametrize): 명단 밖 id, 같은 id 둘, 보스 id, 같은 짝 두 번(순서 바꿔도), 대사 없음·빈 글·15자 → `ContentError`. `rivals` 없는 자료는 `()`.
  - `test_team.py::test_rival_prelude_on_first_meeting`: 기후부 팀 대 산업부 팀 → 첫 판 `match.prelude.kind == "rival"`, 첫 말하는 자리 = 기후부 자리(왼쪽이든 오른쪽이든).
  - `test_team.py::test_rival_prelude_once_per_bout_even_for_a_staying_fighter`: 왼쪽 (기후부, A, B) 대 오른쪽 (C, 산업부, D)에서 기후부가 C를 이겨 남고 산업부가 나오면 그 판에 앞 연출, 산업부를 다시 만날 수는 없으니 그 겨루기의 다른 판에는 없음. 거울판(산업부 대 산업부)에는 없음.
  - `test_team.py::test_no_rivals_means_no_prelude`: `rivals` 없이 만든 겨루기는 모든 판 `prelude is None`.
  - `test_flow.py::test_tournament_bouts_get_the_rivals`, `test_no_rival_prelude_in_practice_or_free_match`, `test_pause_during_prelude_resumes_at_the_same_tick`(앞 연출 40틱에서 Esc → 멈춤, 60틱 `tick()`, 돌아옴 → `prelude_tick` 그대로, 다음 틱 41).
  - `test_hud.py::test_rival_bubble_stays_on_screen_below_the_bars`(배율 무관, 도트 상자): 여섯 쌍 모두, 두 자리 모두, 말풍선 상자가 `0 ≤ x`, `x + w ≤ VIEW_W`, `y ≥ 28`(체력 줄·이름 아래), 글이 상자 안. 움직임 끄기면 불꽃 상자 0, 글은 다 나옴.
  - `test_sfx.py`: 새 두 소리가 구워지고 길이 0.05~0.6초.
  - `test_render.py::test_rival_prelude_draws_within_a_tick_at_zoom_six`: 150틱 최악 16ms 안.
- [ ] **Step 2: 실패 확인** — `$PY -m pytest tests/test_ministry_fighter_content.py tests/test_ministry_fighter_team.py tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_sfx.py -q -k "rival or prelude or taunt or transform"` → FAIL.
- [ ] **Step 3: 자료·검사** — `content._rivals(raw, roster: set, bosses: set, problems) -> tuple[Rival, ...]`, 문구는 다른 자료 검사처럼 `edition.json: 맞수(rivals) …`.
- [ ] **Step 4: 겨루기 연결** — `TeamBout`이 만난 짝을 `frozenset`으로 기억하고, `_new_match`에서 지금 두 사람이 아직 안 만난 맞수면 `prelude.rival`을 넘긴다. `flow._fight`만 `rivals=self.edition.rivals`를 넘긴다(연습·자유 대전·균형 도구는 넘기지 않는다).
- [ ] **Step 5: 말풍선·불꽃·소리** — `hud`가 `prelude.speech`로 말풍선(흰 바탕 `WHITE`, 먹 테두리 `INK` 1도트, 아랫줄 말하는 부처 `accent`, 꼬리 3도트, 글 6도트, 말하는 사람 머리 위 `y = 30` 줄, 화면 안으로 조임)을, 두 사람 가운데에 불꽃(작은 금·흰 상자 6~8개, 틱 식으로 튐, 움직임 끄기면 없음)을 상자·글로 낸다. 대전 화면은 그림(`Picture`)을 칠하지 않으므로 꾸밈은 상자만 쓴다(설계 6.3절의 `sparkle`을 상자로 바꾼 내 판단). `sfx`에 두 소리(`taunt`: 짧은 두 음 '톡톡', `transform`: 아래에서 위로 쓸어 올리는 소리).
- [ ] **Step 6: 통과 확인** — Step 2 명령 + `$PY -m pytest tests/test_ministry_fighter_render.py tests/test_ministry_fighter_cpu.py -q -k "rival or prelude or draws or balance"` → PASS.
- [ ] **Step 7: 커밋** — `feat(ministry-fighter): 맞수 여섯 쌍이 처음 만나면 말풍선으로 한마디씩(연출만)`

### Task 6: 무대 변신(겨루기 앞 연출 evolve)

**Files:**
- Modify: `ministry_fighter/team.py`, `ministry_fighter/flow.py` (`_next_round` 700행, `_fight` 761행, `_go` 655행), `ministry_fighter/hud.py`, `ministry_fighter/ending_scenes.py`(`GLOW_SHAPE`·`GLOW_PEAK`를 `prelude`에서 import)
- Test: `tests/test_ministry_fighter_team.py`, `tests/test_ministry_fighter_flow.py`, `tests/test_ministry_fighter_hud.py`, `tests/test_ministry_fighter_render.py`

**Interfaces:**
- Consumes: 과제 4의 `prelude.evolve`, `Fighter.shown`.
- Produces: `TeamBout(..., evolve: Character | None = None)` — 보스의 바탕 캐릭터. 있으면 첫 판에만 오른쪽(보스 자리, 1)에 `prelude.evolve(1, evolve)`. 바탕은 `flow`가 `Edition.boss_bases[보스]`로 찾아 `edition.characters[...]`를 넘긴다. `Game._evolve_next: str | None`(무대 변신을 받을 보스 식별자).

- [ ] **Step 1: 실패하는 시험 쓰기**
  - `test_team.py::test_evolve_prelude_only_on_the_first_round`: 첫 판 `prelude.kind == "evolve"`, 보스 자리 `shown.id == "budget"`(0~104틱), 105틱부터 `"boss_budget"`, 다음 판(내 둘째 사람)은 앞 연출 없음. 맞수 짝이 같은 판에 겹치면 evolve가 이긴다(보스는 맞수 자료에 없지만 순서를 고정해 둔다).
  - `test_flow.py::test_stage_evolve_follows_the_evolve_scene_even_when_skipped`: 보스 회전에 막 들어선 대회 → 진화 장면(끝까지 / Esc 건너뛰기 두 경우) → 대진 소개 → 판의 `prelude.kind == "evolve"`.
  - `test_flow.py::test_stage_evolve_not_on_retry_continue_or_title`: 보스에게 지고 다시 겨루기, 제목 '이어 하기', 진화 장면 뒤 대진 소개에서 제목으로 갔다 이어 하기 → 앞 연출 없음.
  - `test_hud.py::test_stage_evolve_faces_and_name_swap_with_the_body`: 104틱 얼굴 칸 `budget`·이름 흰색, 105틱 `boss_budget`·금색.
  - `test_hud.py::test_stage_evolve_glow_hugs_the_body`: 90~149틱 빛 상자가 보스 발 기준 `GLOW_SHAPE` 안, 화면 전체 상자 없음.
  - `test_hud.py::test_stage_evolve_without_motion_cuts_at_the_swap`: 움직임 끄기면 꾸밈 상자 0, 몸은 105틱에 바뀜.
  - `test_render.py::test_stage_evolve_keeps_three_sheets_then_two`: 앞 연출 첫 장에 시트 셋(내 캐릭터·바탕·보스) 풀림, 105틱 뒤 그린 장에서 바탕을 놓아 둘.
  - `test_render.py::test_stage_evolve_flashes_at_most_three_times_a_second`, `test_stage_evolve_draws_within_a_tick_at_zoom_six`.
  - `test_ending.py`(기존 장면 ① 시험)가 옮긴 상수로 그대로 통과.
- [ ] **Step 2: 실패 확인** — `$PY -m pytest tests/test_ministry_fighter_team.py tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_render.py -q -k "evolve"` → 새 시험 FAIL.
- [ ] **Step 3: 구현** — `flow._next_round` 보스 갈래에서 `_evolve_next = saved.opponent[0]`, `_fight`가 그 값이 지금 상대 보스면 바탕 `Character`를 `TeamBout(evolve=)`로 넘기고 지운다. `_go`는 mode가 `evolve`·`versus`·`fight`가 아니면 지운다. `hud`: 0~90틱 보스 대표색 기운(발밑에서 차오르는 겹친 상자 셋, 알파 20→70), 몸으로 모이는 작은 흰 상자 넷, 90~150틱 `GLOW_SHAPE` 흰 빛(`GLOW_PEAK` 110, 105틱이 가장 밝음).
- [ ] **Step 4: 메모리 재기** — scratchpad 스크립트로 앞 연출 첫 장·105틱 뒤 장의 프로세스 메모리(`psutil` 없으면 `ctypes` `GetProcessMemoryInfo`)를 재 작업 기록에 적는다. 체험판 `memory_check.js`는 자유 대전만 보므로 그대로 통과해야 한다(과제 8에서 돌림).
- [ ] **Step 5: 통과 확인** — Step 2 명령 + `$PY -m pytest tests/test_ministry_fighter_ending.py tests/test_ministry_fighter_tournament.py -q` → PASS.
- [ ] **Step 6: 커밋** — `feat(ministry-fighter): 보스전 첫 판에 원래 모습이 무대에서 보스로 변신(2.5초)`

### Task 7: 일러스트 진화 장면을 서서히 + 진화 곡

**Files:**
- Modify: `ministry_fighter/evolution.py`, `ministry_fighter/screens.py` (`_evolve` 699행, 상수 93-101행), `ministry_fighter/hud.py` (`Picture`에 `shade`), `ministry_fighter/render.py` (`paint_layers` 320행, `GamePainter.picture` 1034행), `tools/ministry_fighter_music/evolve.py`, `ministry_fighter/data/music/evolve.mid`
- Modify (추적 안 함): `web/glue.py` 127행(`pictures`에 shade), `web/template.html`(그림 칠하기에 그림자)
- Test: `tests/test_ministry_fighter_evolution.py`, `tests/test_ministry_fighter_screens.py`, `tests/test_ministry_fighter_render.py`, `tests/test_ministry_fighter_music_data.py`, `tests/test_ministry_fighter_flow.py`

**Interfaces:**
- Produces: `evolution.LENGTH = 510`, `PARTS = (("normal",0),("aura",90),("shadow",180),("morph",240),("flash",300),("boss",315),("band",330),("line",390))`, `FLASH_START, FLASH_TOP, FLASH_FALL, FLASH_END = 300, 312, 318, 330`, `STILL = 180` 그대로. `hud.Picture.shade: str | None = None`. `GamePainter.picture(name: str, shade: str | None = None) -> QImage | None`(그림자 그림은 (이름, 색)마다 한 번 만들어 둔다).

- [ ] **Step 1: 실패하는 시험 쓰기**
  - `test_evolution.py`: 기존 번쩍 시험을 새 시간표로(`test_one_white_flash_between_five_and_five_and_a_half_seconds`), `test_parts_follow_the_new_timeline`(각 차례 첫 틱), 1초 3번 이하 그대로.
  - `test_screens.py::test_evolution_goes_aura_shadow_morph_then_boss`: 150틱 = 원래 일러스트 + 떨림(x가 120틱과 1도트 다름), 빛기둥 색이 두 대표색 사이; 210틱 = 원래 일러스트 알파 < 255와 `shade`가 있는 같은 그림; 270틱 = 원래·보스 `shade` 그림 둘, 보스 쪽 상자가 1.0~1.12배; 320틱 = 보스 일러스트, `shade` 없음. 기존 `test_evolution_screen_keeps_the_boss_hidden_until_the_flash`를 새 틱(299까지 보스 컬러 일러스트 없음)으로.
  - `test_render.py::test_shaded_picture_is_one_colour_and_cached`: `picture("art:budget", "#14121C")`의 칠한 화소가 모두 그 색, 두 번 부르면 같은 객체.
  - `test_render.py`의 기존 `test_evolution_frames_flash_at_most_three_times_a_second`·`test_evolution_draws_within_a_tick_at_zoom_six`가 510틱에서 통과.
  - `test_flow.py`의 진화 시험(1573~1631행)이 새 `LENGTH`로 통과(값을 상수로 읽는지 확인).
  - `test_music_data.py`: `ONCE["evolve"] = (6.0, 8.5)`, `test_evolve_song_hits_on_the_flash`: 곡의 가장 큰 1/10초 창이 5.0~5.5초 안.
- [ ] **Step 2: 실패 확인** — `$PY -m pytest tests/test_ministry_fighter_evolution.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_music_data.py -q -k "evolution or evolve or shaded"` → FAIL.
- [ ] **Step 3: 구현** — `screens._evolve`를 표대로(설계 7.2절): aura는 `accent`를 `base.accent`→`boss.accent`로 섞고 `EVOLVE_DIM`을 150→190, 모이는 반짝이를 90~180으로 늘림, 떨림은 `clock`이 오를수록 잦게(틱 식). shadow는 원래 일러스트 알파를 내리며 같은 상자에 `shade=EVOLVE_SHADE`(`"#14121C"`)를 올림. morph는 원래 그림자 알파를 내리고 보스 그림자를 올리며 보스 상자를 `pop` 1.0→1.12. 번쩍·`burst`·이름 띠·한마디는 시작 틱만 옮김. `paint_layers`는 `item.shade`면 `picture(item.name, item.shade)`.
- [ ] **Step 4: 진화 곡** — `evolve.py`: 120BPM, `END = 17`(8.5초), 0~3박 심장박동, 3~10박 반음씩 오르는 긴장(기운·그림자·변함), `HIT = 10`(5.0초)에 터짐, `BAND = 11`(5.5초)에 금관 세 음, 한마디 동안 버팀, 마지막 반 박 조용. `$PY tools/dev_ministry_fighter_music.py`.
- [ ] **Step 5: 체험판** — `glue`의 그림 목록 끝에 `p.shade`, `template.html` 그림 칠하기는 `shade`면 오프스크린 캔버스에 `source-in`으로 한 번 만들어 둔 그림을 쓴다(`piece`의 그림자 방식과 같다).
- [ ] **Step 6: 통과 확인** — Step 2 명령 + `$PY -m pytest tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_window.py -q -k "evol"` + `$PY tools/dev_ministry_fighter_music.py --check` → PASS·종료 0.
- [ ] **Step 7: 커밋** — `feat(ministry-fighter): 진화 장면을 기운→그림자→변함→번쩍으로 서서히(8.5초)·곡 다시`

### Task 8: 영상·체험판·문서·검토·quick

**Files:**
- Modify: `tools/dev_ministry_fighter_reel.py`(`--prelude`), `docs/MINISTRY_FIGHTER.md`, `docs/superpowers/specs/2026-11-15-ministry-fighter-evolved-bosses-design.md`(8절 '고침'), `docs/superpowers/specs/2026-11-16-ministry-fighter-ending-design.md`(15절 '고침'), `docs/work/2026-11-13-ministry-fighter.md`
- Test: `tests/test_ministry_fighter_tools.py`

**Interfaces:**
- Produces: `reel --prelude LEFT:RIGHT [--boss]` — 실제 `TeamBout`(맞수 자료, `--boss`면 보스 회전과 같은 `evolve`)의 첫 판 앞 8초를 배율 4로 `<out>/prelude_frames/`·`prelude.mp4`.

- [ ] **Step 1: 실패하는 시험** — `test_tools.py::test_reel_prelude_writes_frames`(작은 틱 수 인자로 장 수 확인, `--boss`면 보스 시트 이름이 판에 있음) → FAIL 확인 → 구현 → PASS.
- [ ] **Step 2: 영상** — 본 저장소 `output/design/ministry-fighter-polish-20261125/`: `rival-climate-industry.mp4`, `rival-welfare-budget.mp4`, `evolve-stage-budget.mp4`(진화 장면 `--tour --stage 7` + 첫 판 앞 연출), `teaser.mp4`(엔딩 54초부터, `ending-sound`처럼 예고 곡을 깐 판), 움직임 끔 판 하나. ffmpeg는 `output/design/showreel-20261013/tools/node_modules/ffmpeg-static/ffmpeg.exe`. SendUserFile로 보내고 사용자 의견을 받는다(고칠 것이 있으면 해당 과제로 돌아간다).
- [ ] **Step 3: 체험판 로컬 묶기** — `build_artifact.py`로 다시 묶고 로컬 `artifact/local.html`에서 확인: 맞수 말풍선, 진화 장면 그림자, 엔딩 Esc 창, 예고 깨짐. `memory_check.js` 통과(빈 목록). 게시는 요청 때.
- [ ] **Step 4: 문서** — 게임 계약에 겨루기 앞 연출·맞수 자료(`rivals`)·엔딩 Esc 확인·예고 21.5초·엔딩 86.5초. 두 설계에 '고침' 줄. 작업 기록에 결정·잰 값(그리는 시간·메모리·밝기)·남은 것.
- [ ] **Step 5: 코드 검토** — 새 문맥 검토자 하나(가장 좋은 모델)에게 이 계획·설계·`git diff 7eacf97..HEAD`를 넘긴다. 치명·중요는 고치고 다시 시험, 사소는 작업 기록에.
- [ ] **Step 6: quick** — Bash에서
  `$PY tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py`
  Expected: 통과, 실행 ID와 `output/harness/<run-id>/summary.md`를 작업 기록에.
- [ ] **Step 7: 커밋** — `docs(ministry-fighter): 손질 다섯 기록·계약·검토 반영`. 사용자에게 남은 것: 영상 감상, main 합치기(full), v5.0 release·교대 실행(글자 따기 303c5da도 지금 EXE에 없음).
