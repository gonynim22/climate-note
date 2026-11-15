# 「정부대전 2026」 무대(배경) 구현 계획

> **상태(2026-11-15):** 사용자 설계 승인과 함께 "무대는 한번에 구현해서 나한테 보여줘. 무대별로 승인 받지 말고". Native(executing-plans)로 과제 1~7과 최종 검토 고침까지 끝냈다(`aecc5a2`~`4ab8bdd`). 결과·판단은 [작업 기록](../../work/2026-11-13-ministry-fighter.md) '무대(배경)'.
>
> **작업자에게:** 필수 하위 기술: superpowers:subagent-driven-development(권장) 또는 superpowers:executing-plans로 과제 순서대로 실행한다. 단계는 체크박스(`- [ ]`)로 추적한다. **과제 1의 Codex 만들기는 백그라운드로 띄우고, 기다리는 동안 과제 2~6을 한다.**

**목표:** 무대 여섯(국회의사당 앞·세종청사 앞·군대 연병장·얕은 강물·체육관 안쪽·결승 사이버 공간)을 층으로 움직이는 배경으로 넣고, 대회 회전마다 다른 무대에서 싸우게 한다.

**구조:**
- 그림: Codex 원본 → 정리 도구(`tools/dev_ministry_fighter_arena.py`) → `data/2026/arenas/<id>/`의 320×126 PNG와 `arena.json`.
- 게임: `content`가 무대 자료를 읽고, `render.Backdrop`이 층을 카메라·틱으로 그린다. 발목 잠기기와 그림자는 무대 자료를 따른다. `tournament`가 회전마다 무대를 정해 저장하고, `flow.Game.arena`가 지금 무대를 알려 준다.
- 판정·판 길이·벽·땅 높이는 바뀌지 않는다.

**기술:** Python 3.13, PySide6 6.11.2, pytest. 개발 도구만 Pillow·numpy(이미 가상환경에 있다, 배포물 아님). 새 의존성 없음. 그림은 Codex CLI 0.169.0의 `image_generation`.

**설계:** [무대 설계](../specs/2026-11-15-ministry-fighter-arenas-design.md)(정본)와 [게임 설계](../specs/2026-11-12-ministry-fighter-design.md) 2·7·9·11·12절. 강물 시험작은 `output/design/ministry-fighter-stages-20261114/river/`(Codex 원본 6장·요청서), 그 정리 스크립트는 세션 임시 `stage_spike.py`(6×6 평균·분홍 빼기·한 팔레트·잠기기)다.

## 전체 제약

- 무대 PNG는 **320×126**, 알파는 0·255뿐, 첫 층은 빈칸 없음, 무대 하나의 모든 층이 **64색 이하** 한 팔레트(2026-11-15 다시 그리며 128색으로 올림).
- 층 왼쪽 끝 = `MIDDLE + (camera − MIDDLE) × speed // 1000`, `MIDDLE = (STAGE_W − VIEW_W) // 2 = 48`. `speed`는 0~1000 정수.
- 잠기기: 수면 = `GROUND_Y − depth`. 강물 값은 `depth 4, water #6dc3c9, alpha 175, ripple #f6f5eb`. 물결선 폭은 몸 폭 ± 2, 10틱마다 양쪽 1씩 넓어져 2까지 갔다 처음 폭으로(시험작 그대로). `wade`가 있는 무대는 그림자를 그리지 않는다.
- 그림자(물 없는 무대): 반투명 진한 색 `QColor(40, 32, 40, 110)`.
- Windows '애니메이션 효과'를 끄면 장 바꾸기·흐르기·물결 넓어짐을 멈춘다. 층 속도 차이(카메라 따라감)는 그대로다.
- 무대 그림에 글자·깃발·문양·로고·사람·동물·무기·부대 표시 없음. 국회의사당·세종청사는 **닮게만**. 사이버 공간은 숫자와 `₩ % + −`만.
- 규칙 모듈(`content`·`tournament`·`flow`·`labels`·`screens` 등)은 PySide6·시계를 쓰지 않는다. `content`는 Pillow도 쓰지 않는다(PNG 머리 IHDR만 읽는다).
- 게임 폴더는 `src/` 앱 모듈을 import하지 않는다(Windows 설정 읽기는 게임 창 모듈에 따로 둔다).
- 일정 DB·salt·설정 키·백업·Export에 손대지 않는다. `src/`·`build.spec`·`build_app.py`·`requirements*.txt`·`licenses/`·`tests/conftest.py`·`tools/verify.py`를 고치지 않는다.
- 금지: `random`·`ssl`·`hashlib.pbkdf2_hmac`·`scrypt`·`new`, 문자열 변수 이름을 `ip`로 끝내기, `bare except`, `ministry_fighter/`에 손으로 만든 난수 생성기. 파일은 `with open`.
- 승인된 캐릭터 그림·상태 표시 A안·대진 소개 배치를 바꾸지 않는다(`bake --check`, 시안 대조 시험 통과).
- 같은 씨앗이면 새 대회의 상대 팀이 지금과 같다(무대는 상대 팀을 다 뽑은 뒤에 뽑는다).
- 모든 실행·시험은 합성 데이터 폴더에서 한다. 앱 모듈을 import하는 개발 스크립트는 `LOCALAPPDATA`를 먼저 합성 폴더로 돌린다.
- 인터프리터 `PY` = `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`, ffmpeg = `D:\04_Project\GC\MyDesktopCalendar\output\design\showreel-20261013\tools\node_modules\ffmpeg-static\ffmpeg.exe`.
- 작업 폴더는 `.claude/worktrees/ministry-fighter`다. `cd` 대신 절대 경로와 `git -C`를 쓴다. pytest는 작업 폴더를 현재 폴더로 삼아 돌린다(`__main__` 가드가 있는 래퍼).
- 검증은 '가볍게'다. 과제마다 바꾼 시험 파일만 돌리고, 끝에 아래 한 번을 돌린다.
  `PY tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py`
- 브랜치 `ministry-fighter`에만 커밋한다. `main` 병합·push는 사용자가 말할 때만 한다.

## 검토 초점 (설계가 암시하지만 놓치기 쉬운 입력)

1. **무대가 없던 때의 저장을 이어 한다**: `arenas`가 없거나, 모르는 무대가 든 저장도 막지 않고 회전 번호로 무대를 정한다(과제 4).
2. **무대 PNG 하나가 깨졌다**: 자료 검사(머리·크기)는 지났지만 Qt가 못 읽으면 그 무대만 임시 배경이고 대전은 이어진다(과제 3).
3. **애니메이션 효과를 끈 PC**: 물결·흐르는 구름·숫자·물결선 넓어짐이 멈춘다. 카메라 따라 층이 움직이는 것은 그대로다(과제 3·5).
4. **물속에서 넘어지고 뛴다**: 누운 몸은 아래쪽만 덮이고, 뛰어올라 발이 수면 위면 덮개도 물결선도 없다. 탄·타격 효과는 덮이지 않는다(과제 3).
5. **연습 방에서 무대를 바꾼다**: 판을 다시 만들지 않는다(체력·위치·기력 그대로)(과제 4).

## 파일 구조

| 파일 | 바뀌는 것 |
|---|---|
| `tools/ministry_fighter_art/arena_prompt.md`(새 파일) | Codex 요청서 틀(과제 1) |
| `tools/dev_ministry_fighter_arena.py`(새 파일) | 정리 도구(과제 2) |
| `ministry_fighter/content.py` | `ArenaLayer`·`Wade`·`Arena`, `Edition.arenas`·`regular_arenas`·`final_arena`·`menu_arena`, 검사(과제 2) |
| `ministry_fighter/data/2026/edition.json`, `arenas/<id>/` | 무대 자료(과제 2·6) |
| `ministry_fighter/render.py` | `Backdrop`, 잠기기, 그림자, `ScenePainter.paint(..., arena, motion)`, `GamePainter.frame(..., motion)`(과제 3) |
| `ministry_fighter/tournament.py`·`flow.py`·`labels.py` | 회전별 무대, 저장, `Game.arena`, 연습 방 `무대` 줄(과제 4) |
| `ministry_fighter/window.py` | `motion_allowed()`, 그리기에 넘김(과제 5) |
| `tools/dev_ministry_fighter_preview.py`·`dev_ministry_fighter_reel.py` | `--arena`, `--arenas`(과제 5) |
| `output/design/ministry-fighter-20261113/web/`(추적 안 함) | 확인판(과제 7) |
| `tests/test_ministry_fighter_{content,render,tournament,flow,savefile,window,tools}.py`, `tests/test_source_layout.py` | 과제마다 |

---

### 과제 1: 요청서 틀과 다섯 무대 Codex 만들기(백그라운드)

**파일:** 만들기 `tools/ministry_fighter_art/arena_prompt.md`. 추적하지 않는 `output/design/ministry-fighter-arenas/<id>/`(요청서·`arena_source.json`·참고 화면·Codex 결과).

**내놓는 것:**
- 요청서 틀: 강물 요청서의 공통 칸(설계 6절 1)과 무대별 칸 `{SCENE}`·`{LAYERS}`·`{EXTRA_BANS}`. 층마다 파일 이름과 '그 층만 남기고 나머지는 #FF00FF', 흐르는 층은 '좌우 끝 10% 비움'.
- 무대마다 `arena_source.json`: `{"name": 이름, "layers": [{"files": [...], "speed": 정수, "every"?: 정수, "drift"?: 정수}, ...], "wade"?: {...}}`. 첫 층은 분홍 없는 불투명 그림이다. 층(파일 이름 `layerN_<뜻>.png`)과 속도:
  - `assembly` 국회의사당 앞: sky 100 · clouds 150(drift 1, every 90) · far(돔 건물·먼 나무) 300 · mid(앞마당 둘레 나무·낮은 담) 600 · floor(돌판) 1000
  - `sejong` 세종청사 앞: sky 100 · clouds 150(drift 1, every 90) · far(먼 산, 길게 이어진 낮은 청사풍 건물과 옥상 정원) 300 · mid(산책로 나무·난간) 600 · floor(보도) 1000
  - `parade` 군대 연병장: sky 100 · clouds 150(drift 1, every 90) · far(먼 산) 250 · mid(막사·사열대·나무) 550 · floor(다진 흙) 1000
  - `gym` 체육관 안쪽: wall(벽·높은 창, 불투명) 300 · stands(관중석) 600 · near(벽 매트·골대·기둥) 800 · floor(마루) 1000
  - `cyber` 사이버 공간: back(깊은 청록·남색 띠, 불투명) 100 · graphs(막대·원 그래프) 300 · numbers(떠다니는 숫자·기호) 500(drift 1, every 30) · floor(빛나는 격자) 1000
  - `river`: 시험작 원본을 복사하고 `{"name": "얕은 강물", layers: sky 150 · far 350 · mid 650 · [floor, floor_b] 1000 (every 24), wade: 전체 제약의 강물 값}`
- 무대별 금지 더하기: assembly·sejong '실제 건물 그대로 그리지 말 것, 깃발·현판·조각상·글자 없음', parade '깃발·게양대·무기·전차·군복·부대 표시 없음', gym '전광판·현수막 글자·숫자 없음', cyber '글자 없음, 몸이 있는 띠(30~82.5%)는 중간 밝기'.

- [ ] 틀과 다섯 무대의 요청서·`arena_source.json`을 쓰고, 참고 화면(`stage_ref.py`로 그린 지금 게임 대전 장면 3배)을 각 폴더에 둔다.
- [ ] 다섯 무대를 `codex exec -s workspace-write -C <폴더> --skip-git-repo-check -i <폴더>/reference_game.png -o <폴더>/codex_last.txt - < <폴더>/codex_prompt.md`로 백그라운드에서 돌린다(두세 개씩).
- [ ] 강물 원본을 `output/design/ministry-fighter-arenas/river/`로 복사한다.
- [ ] 틀만 커밋한다: `docs: 정부대전 무대 Codex 요청서 틀`.

### 과제 2: 정리 도구와 무대 자료 읽기

**파일:** 만들기 `tools/dev_ministry_fighter_arena.py`, `data/2026/arenas/river/`. 고치기 `ministry_fighter/content.py`, `edition.json`, `tests/test_source_layout.py`. 시험 `tests/test_ministry_fighter_tools.py`·`test_ministry_fighter_content.py`.

**내놓는 것:**
- 도구: `build_arena(source: Path, out: Path, colors: int = 64) -> Path`(`source`의 `arena_source.json`과 원본으로 `out/<폴더 이름>/`에 `arena.json`과 `layer<번호>_<장>.png`를 쓰고 그 폴더를 돌려준다). 겹친 확인 그림 `stacked_x4.png`는 `source`에 쓴다. 알고리즘은 시험작 `stage_spike.py`의 `shrink`·한 팔레트를 옮긴다(비율 맞춰 자르기 → 1920×756 최근접 → 6×6 칸, 분홍 판정 '세 채널 차이 합 < 120', 분홍 아닌 화소 평균, 분홍이 반 넘으면 투명, 모든 층 화소로 64색 MEDIANCUT, 번짐 없이). 첫 층은 분홍을 보지 않는다. CLI `SOURCE [--out DIR]`, 원본·`arena_source.json`이 없으면 찍고 2.
- `content`:
  - `ArenaLayer(frames: tuple[Path, ...], speed: int, every: int = 0, drift: int = 0)`
  - `Wade(depth: int, water: str, alpha: int, ripple: str)`
  - `Arena(id: str, name: str, layers: tuple[ArenaLayer, ...], wade: Wade | None = None)`
  - `Edition`에 `arenas: dict`(id → Arena, 기본 빈 사전)·`regular_arenas: tuple = ()`·`final_arena: str | None = None`·`menu_arena: str | None = None`
  - edition.json `arenas`가 없으면 모두 비어 있다(지금 자료와 같은 동작). 있으면 설계 7절 검사(모르는 무대, 겹침, 빈 `regular`, `menu`에 `wade`, 층 1~6, 장 1~4, 장 둘 이상·drift면 `every ≥ 1`, `speed` 0~1000, PNG 머리·크기 320×126, `wade` 칸 형식: depth 1~12 정수, 색 `#rrggbb`, alpha 0~255).
- `edition.json`: `"arenas": {"regular": ["river"]}`.

- [ ] 실패하는 시험을 쓴다.
  - 도구: `test_arena_tool_keys_out_magenta_and_keeps_a_shared_palette`(합성 원본 둘: 분홍 바탕 위 사각형 → 그 칸만 불투명, 두 층 색 합 64 이하), `test_arena_tool_crops_to_the_stage_ratio_keeping_the_bottom`, `test_arena_tool_is_repeatable`(두 번 만든 PNG 바이트가 같다), `test_arena_tool_reports_missing_sources`(2와 파일 이름).
  - 자료: `test_river_arena_is_listed_with_its_layers_and_wade`(층 넷, 바닥 장 둘·every 24, wade 값), `test_an_edition_without_arenas_keeps_the_plain_backdrop`, 문제를 내는 경우 각각(없는 폴더, 크기 300×126, PNG 아님, 겹친 식별자, 빈 regular, menu에 wade, speed 1001, 장 둘인데 every 없음), `test_real_arena_pngs_are_binary_alpha_and_the_first_layer_is_full`(Pillow로 실제 자료를 연다, 시험만).
- [ ] 실패를 확인한 뒤 구현한다. 강물 원본으로 `PY tools/dev_ministry_fighter_arena.py output/design/ministry-fighter-arenas/river`를 돌려 `data/2026/arenas/river/`를 만든다.
- [ ] 통과시킨다: `PY -m pytest tests/test_ministry_fighter_tools.py tests/test_ministry_fighter_content.py tests/test_source_layout.py -q`.
- [ ] 커밋한다: `feat: 정부대전 무대 자료(정리 도구·자료 읽기, 강물)`.

### 과제 3: 무대 그리기

**파일:** 고치기 `ministry_fighter/render.py`. 시험 `tests/test_ministry_fighter_render.py`.

**내놓는 것:**
- `class Backdrop`: `Backdrop(arena: Arena)`. 모든 장을 `QImage`로 읽고 하나라도 읽지 못하면 `usable = False`.
  - `paint(painter, camera: int, tick: int, motion: bool) -> None`: 층마다 왼쪽 끝 식, 장 = `tick // every % 장 수`(motion이 거짓이면 0), 흐름 = `tick // every × drift % 320`(motion이 거짓이면 0, 두 번 이어 그린다).
- `paint_backdrop(painter, camera)`는 그대로(임시 배경).
- `ScenePainter.paint(match, *, marks=None, again=True, arena: str | None = None, motion: bool = True)`:
  - 그 무대의 `Backdrop`(무대마다 한 번 만들어 둔다)이 쓸 수 있으면 그것, 아니면 임시 배경.
  - 틱은 `match.tick`.
  - `wade`가 있으면 그림자 대신 잠기기(설계 8절, 물결선 넓어짐은 motion일 때만), 없으면 반투명 그림자.
- 무대 그림은 도트 크기(224×126 장면)에 그린 뒤 장면 전체를 키우므로 무대마다 키운 그림을 따로 두지 않는다(설계 8절 '메모리'는 이것으로 지켜진다).
- `GamePainter.frame(game, k, *, motion: bool = True)`: 판 화면은 `arena=game.arena`, 메뉴 화면은 `edition.menu_arena` 무대(없으면 임시 배경)를 `MENU_CAMERA`·`game.clock`으로 그린다.

- [ ] 실패하는 시험을 쓴다. 무대는 시험용 합성 `Arena`(임시 폴더의 단색·줄무늬 PNG)로 만든다.
  - `test_layers_follow_the_camera_at_their_speed`: 속도 0·500·1000 층의 왼쪽 끝이 카메라 0·48·96에서 식대로다.
  - `test_frames_change_every_n_ticks_and_stop_without_motion`
  - `test_a_drifting_layer_wraps_around`
  - `test_an_unreadable_arena_falls_back_to_the_plain_backdrop`(검토 초점 2)
  - `test_wading_tints_only_what_is_below_the_surface`(서 있는 몸: 수면 위 칸은 그대로, 아래 칸은 바뀜. 물결선 줄에 ripple 색. 그림자 칸 없음)
  - `test_a_jumping_fighter_is_not_tinted_and_has_no_ripple`, `test_a_knocked_down_fighter_is_tinted_only_below_the_surface`, `test_projectiles_and_hit_effects_are_not_tinted`(검토 초점 4)
  - `test_shadows_are_translucent_on_dry_arenas`(그림자 칸이 무대 바닥보다 밝기 24 이상 어둡다)
  - `test_menu_screens_paint_the_menu_arena_or_the_plain_backdrop`
  - 기존 그리기 시험이 무대 없이(`arena=None`) 그대로 통과한다. 땅 줄 시험은 임시 배경 그대로다.
- [ ] 실패를 확인한 뒤 구현하고 통과시킨다: `PY -m pytest tests/test_ministry_fighter_render.py tests/test_ministry_fighter_screens.py -q`.
- [ ] 커밋한다: `feat: 정부대전 무대 층 그리기·발목 잠기기·반투명 그림자`.

### 과제 4: 회전별 무대, 저장, 연습 방

**파일:** 고치기 `ministry_fighter/tournament.py`·`flow.py`·`labels.py`. 시험 `tests/test_ministry_fighter_{tournament,flow,savefile}.py`.

**내놓는 것:**
- `Tournament.arenas: tuple = ()`.
- `new_tournament(roster, final_captains, team, dice, *, arenas: tuple = (), final_arena: str | None = None)`: 상대 팀을 다 뽑은 뒤 `arenas`를 `_shuffled`로 섞어 1~4회전에 차례로(적으면 되풀이) 두고 결승에 `final_arena`(없으면 섞은 차례의 다음)를 둔다. `arenas`가 비면 `()`.
- `to_dict`에 `"arenas"`. `from_dict`는 `arenas`가 다섯 개의 비지 않은 문자열 목록이 아니면 `()`로 읽는다(오류 아님).
- `arena_of(t: Tournament, regular: tuple, final: str | None) -> str | None`: `t.arenas[t.stage]`가 `regular`나 `final`에 있으면 그것. 아니면 결승은 `final`(없으면 아래), 그 밖은 `regular[t.stage % len(regular)]`. `regular`가 비면 None.
- `Game.arena -> str | None`:
  - 대회: `arena_of(...)`
  - 연습 방: `self._practice_arena`(처음은 `menu_arena`, 없으면 `regular_arenas[0]`)
  - 자유 대전: `free_match(..., arena=None)`이 정한 것(없으면 연습과 같은 처음 값)
  - 그 밖: None
- `labels.MENU_ARENA = "무대"`. 연습 방 멈춤 메뉴 줄 `f"{MENU_ARENA} {이름}"`을 상대 줄 바로 아래에 둔다. 확인 키로 `regular_arenas + (final_arena,)` 차례로 바꾼다(없는 값은 빼고 겹치지 않게). 무대가 없으면 줄이 없다.
- `flow`의 새 대회는 `edition.regular_arenas`·`edition.final_arena`를 넘긴다.

- [ ] 실패하는 시험을 쓴다.
  - `test_new_tournament_puts_different_arenas_in_rounds_and_the_final_arena_last`(regular 다섯이면 1~4회전 서로 다름)
  - `test_few_arenas_repeat_across_rounds`
  - `test_arenas_do_not_change_who_the_rivals_are`: 같은 씨앗·같은 명단이면 `arenas`를 줄 때와 안 줄 때 `opponents`가 같다.
  - `test_saved_arenas_round_trip`
  - `test_a_save_without_arenas_reads_and_falls_back_to_round_numbers`(검토 초점 1, 모르는 식별자도)
  - `test_practice_menu_cycles_arenas_without_restarting_the_match`(검토 초점 5: 같은 `Match` 객체, 체력·x 그대로)
  - `test_game_arena_follows_the_tournament_round`
- [ ] 실패를 확인한 뒤 구현하고 통과시킨다: `PY -m pytest tests/test_ministry_fighter_tournament.py tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_savefile.py -q`.
- [ ] 커밋한다: `feat: 정부대전 회전마다 무대·저장·연습 방 무대 바꾸기`.

### 과제 5: 창의 애니메이션 설정과 개발 도구

**파일:** 고치기 `ministry_fighter/window.py`, `tools/dev_ministry_fighter_preview.py`·`dev_ministry_fighter_reel.py`. 시험 `tests/test_ministry_fighter_{window,tools}.py`.

**내놓는 것:**
- `window.motion_allowed() -> bool`: `SystemParametersInfoW(0x1042)`. 읽지 못하거나 Windows가 아니면 True. 창을 만들 때와 `showEvent`에서 읽어 `self._motion`에 두고 `frame(..., motion=self._motion)`으로 넘긴다.
- 미리보기 `--arena ID`(`free_match(..., arena=ID)`). 명단에 없는 무대는 2로 끝낸다.
- 녹화 `--match --arena ID`, `--arenas ID,ID,...`: 무대마다 끝에서 끝까지 걷기 4초 + 보통 컴퓨터끼리 대전 6초를 이어 하나의 장 폴더와 MP4로 쓴다.

- [ ] 실패하는 시험을 쓴다: `test_window_passes_the_motion_setting_to_the_painter`(`motion_allowed`를 False로 바꿔 끼우면 그리기에 `motion=False`), `test_preview_refuses_an_unknown_arena`, `test_arena_reel_pages_cover_every_arena`.
- [ ] 실패를 확인한 뒤 구현하고 통과시킨다: `PY -m pytest tests/test_ministry_fighter_window.py tests/test_ministry_fighter_tools.py -q`.
- [ ] 커밋한다: `feat: 정부대전 애니메이션 효과 설정·무대 미리보기·녹화`.

### 과제 6: 다섯 무대 자료 넣기

과제 1의 Codex 결과가 다 오면 한다.

**파일:** 만들기 `data/2026/arenas/{assembly,sejong,parade,gym,cyber}/`. 고치기 `edition.json`. 시험 `tests/test_ministry_fighter_content.py`.

**내놓는 것:**
- 무대마다 Codex 결과(`full.png`·층)를 직접 본다. 금지 항목(전체 제약)이 보이거나 몸이 있는 띠(위에서 30~104줄)가 진하거나 복잡하면 요청서를 고쳐 그 무대만 다시 만든다. 다시 만든 횟수와 이유는 작업 기록에 적는다.
- 정리 도구로 다섯 무대를 만든다.
- `edition.json`: `"arenas": {"regular": ["assembly", "sejong", "parade", "river", "gym"], "final": "cyber", "menu": "sejong"}`.

- [ ] 실제 자료 시험을 넓힌다: `test_the_six_arenas_are_listed`(위 목록 그대로, 여섯 모두 `Arena`), 실제 PNG 알파·첫 층 시험이 여섯 무대에 돈다.
- [ ] 통과시킨다: `PY -m pytest tests/test_ministry_fighter_content.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_flow.py -q`.
- [ ] 커밋한다: `feat: 정부대전 무대 다섯(국회의사당 앞·세종청사 앞·연병장·체육관·사이버 공간)`.

### 과제 7: 영상, 확인판, 기록, 검토, 묶음 끝 검증

**파일:** 작업 기록, 무대 설계 상태 줄, 게임 설계 7절(무대 목록은 무대 설계로), 확인판 `template.html`·`glue.py`(추적 안 함).

- [ ] 녹화: `--arenas assembly,sejong,parade,river,gym,cyber`로 여섯 무대 영상을 만든다.
- [ ] 확인판: `glue.py`가 스냅숏에 무대 식별자와 틱을 싣고, `template.html`이 같은 층·장·흐름·잠기기·반투명 그림자를 그린다. 다시 묶어 로컬 서버와 내장 브라우저로 제목 → 대회 첫 판(무대 그림) → 연습 방 `무대` 줄까지 콘솔 오류가 없는지 본다.
- [ ] 작업 기록에 '무대' 절을 쓴다: 무대마다 원본 이름·SHA-256 앞 16자·다시 만든 횟수, 계획과 달라진 판단(장부 `Ruling:` 줄), 사용자 확인 목록.
- [ ] 최종 검토: 가장 좋은 모델의 새 검토자가 이 계획 커밋 다음부터 `HEAD`까지를 본다. 중요 이상은 재현 시험을 먼저 넣고 고친다.
- [ ] 묶음 끝 검증 `quick --tests ...`(전체 제약의 명령)을 통과시키고 실행 ID를 적는다(돌리는 동안 추적 파일을 고치지 않는다).
- [ ] 사용자에게 여섯 무대 영상과 확인판을 보낸다. 확인할 것: 무대마다 그림·색감·움직임, 국회의사당·세종청사가 '닮게만'으로 괜찮은지.
- [ ] 커밋한다: `docs: 정부대전 무대 작업 기록`.
