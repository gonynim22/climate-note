# 「정부대전 2026」 캐릭터 선택 화면 다시 짜기 구현 계획

> **상태(2026-11-15):** 사용자 승인(Native 실행), 과제 1~7 완료. 판단·검증은 [작업 기록](../../work/2026-11-13-ministry-fighter.md) '캐릭터 선택 화면 다시 짜기'.
>
> **작업자에게:** 필수 하위 기술: superpowers:subagent-driven-development(권장) 또는 superpowers:executing-plans로 과제 순서대로 실행한다. 단계는 체크박스(`- [ ]`)로 추적한다. **과제 3(Codex 그리기)은 백그라운드로 돌려 두고 과제 4·5를 진행한다. 과제 6의 모아 보기 승인 전에는 일러스트를 커밋하지 않는다.**

**목표:** 팀 짜기·순서 바꾸기·연습 화면을 '왼쪽 얼굴 칸 5×4와 세 자리, 오른쪽 절반에 커서 캐릭터 일러스트'로 다시 짜고, 열 명 모두에게 같은 배율의 일러스트와 대표색 빛을 준다.

**구조:** 화면은 지금처럼 Qt 없는 `screens.py`가 상자·일러스트·얼굴·글자 목록을 내고 앱 창(`render.py`)과 브라우저 확인판이 칠한다. 바탕 빛은 상자만으로 칠하고, 일러스트는 정리 도구가 '대전 도트 한 칸 = 그림 19화소'로 맞춰 두어 게임은 한 배율로 놓고 오른쪽 판 경계에서 자르기만 한다.

**기술:** Python 3.13, PySide6 6.11.2, pytest, Pillow(개발 도구만), Codex CLI(`codex exec`, 그림 생성). 새 의존성 없음.

**설계:** [캐릭터 선택 화면 다시 짜기 설계](../specs/2026-11-15-ministry-fighter-select-screen-design.md)(기준 그림 [reference.png](../specs/2026-11-15-ministry-fighter-select-screen/reference.png)), 원 설계 [7·16절](../specs/2026-11-12-ministry-fighter-design.md).

## 전역 제약

- 실행은 작업 폴더 `D:\04_Project\GC\MyDesktopCalendar\.claude\worktrees\ministry-fighter`에서, 인터프리터는 `PY` = `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`. `cd`를 쓰지 않고 절대 경로를 쓴다(작업 디렉터리가 바뀐다).
- 게임 코드(`ministry_fighter/`)는 Pillow를 import하지 않는다(Qt만). Pillow는 `tools/`의 개발 도구에서만.
- 얼굴 칸은 18×18도트 그대로(줄이면 얼굴이 잘린다).
- 일러스트에는 글자·로고·정부 상징·깃발·실존 인물 닮은 모습을 넣지 않고, 기존 게임 캐릭터를 따라 그리지 않는다.
- 일러스트 원본은 추적하지 않는 `output/design/ministry-fighter-chars/<id>/`에만 둔다. 저장소에는 `ministry_fighter/data/2026/art/<id>.png`와 잰 값 표만 들어간다. 원본 출처·SHA-256 앞 16자는 작업 기록에 적는다.
- 일러스트 한 장 **400KB 이하**.
- 대표색 초안(과제 1, 과제 6 모아 보기로 승인): 기후부 `#25a797`·국방부 `#6f8a3c`·기획예산처 `#e0453a`·재정경제부 `#b5733c`·외교부 `#5aa8e0`·문화체육관광부 `#7a4fc4`·과학기술정보통신부 `#f08a2c`·교육부 `#3f8a64`·국가보훈부 `#a08a5c`·고용노동부 `#9ed43a`(겉모습 `PAL`의 옷 주색에서).
- Codex는 캐릭터 한 명에 1장(아홉 장). 마음에 안 드는 캐릭터는 그 캐릭터만 한 번 더(그 이상은 사용자에게 장수를 묻는다). 한도에 걸리면 멈추고 알린다.
- 검증은 '가볍게': 과제마다 바꾼 파일의 시험만, 마지막에 `PY tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py` 한 번, 다른 AI 코드 검토 한 번. 승률 시험은 건드리지 않는다.
- 커밋 메시지 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. main 병합·push는 하지 않는다.

## 화면 값(과제 2·4·5가 같이 쓴다)

| 이름(`screens.py`) | 값 | 뜻 |
|---|---|---|
| `GRID_X, GRID_Y, CELL, GAP, GRID_CELLS` | `4, 15, 18, 2, 20` | 얼굴 칸 5×4(x 4~101, y 15~92) |
| `TITLE_Y` | `1` | 제목 판 위 끝(판 높이 12, x 3부터, 폭은 글자 폭 + 12, 최소 40) |
| `TEAM_BAR` | `(3, 95, 100, 23)` | 세 자리 판 |
| `TEAM_SLOT_X, TEAM_SLOT_Y` | `(15, 48, 81), 97` | 자리 칸(18). 번호는 `x - 6` 가운데·`y + 5`·6도트 금색 |
| `CAPTAIN_TAG` | `(TEAM_SLOT_X[0], 112, 18, 5)` | 금색 딱지, 글자 `주장` 4도트 `INK` |
| `HINT_Y` | `119` | 조작 안내(5도트) |
| `PANEL_X, PANEL_W, PANEL_MIDDLE` | `106, 118, 165` | 오른쪽 판(x 106~223). 경계선 x 104 `INK`·105 `PLATE_LIGHT` |
| `ART_PX_PER_DOT` | `19` | 일러스트 파일에서 대전 도트 한 칸의 화소 수(배율 6에서도 키우지 않는다) |
| `ART_ZOOM` | `3.1` | 오른쪽 판 도트 ÷ 대전 도트(노동부 40칸 → 몸 124도트) |
| `ART_FEET_Y` | `130` | 발바닥 줄(화면 아래 끝보다 4도트 밑) |
| `NAME_BAND` | `(106, 97, 118, 23)` | 이름 띠(`DIM`, 알파 170). 이름 `(165, 99)` 11도트 흰색, 형 줄 `(165, 112)` 6도트 금색 |

## 검토 초점

1. **일러스트가 없는 캐릭터**(3묶음 새 캐릭터가 그림보다 먼저 들어온 때): 오른쪽 판에 대표색 빛과 서 있는 도트가 서고 오류가 없다 → 과제 5 `test_a_character_without_art_stands_as_a_dot`.
2. **커서로 스무 명을 훑을 때 메모리**: 오른쪽 일러스트가 커져 원본·줄인 그림을 캐릭터마다 남기면 수십 MB가 쌓인다. 최근 세 캐릭터만 남긴다 → 과제 4 `test_the_art_cache_keeps_only_recent_characters`.
3. **같은 캐릭터를 두 번 고른 팀**: 세 자리에 같은 얼굴 둘, 얼굴 칸에는 번호 딱지 둘이 옆으로 → 과제 5 `test_repeated_picks_show_twice`.
4. **가장 긴 이름·형 줄**: '과학기술정보통신부'와 '장비형 · 빨간 펜·계산기 방패'가 이름 띠 안에 든다(스무 명 정식 이름 전부) → 과제 5 `test_every_official_name_fits_the_name_band`.
5. **다 찬 뒤 커서를 옮길 때**: 오른쪽 판은 고른 사람이 아니라 커서 캐릭터를 따라간다 → 과제 5 `test_the_panel_follows_the_cursor_even_when_full`.

---

### 과제 1: 대표색과 일러스트 크기 자료

**파일:**
- 고치기: `ministry_fighter/content.py`(`Character`, `_character`)
- 고치기: `ministry_fighter/data/2026/characters/*.json` 열 개(`"accent"`)
- 시험: `tests/test_ministry_fighter_content.py`

**내놓는 것:**
- `Character.accent: str = ""`(`#rrggbb`), `Character.art_size: tuple | None = None`(일러스트 PNG의 `(폭, 높이)`, `_png_size`로 읽는다). 둘 다 `art` 뒤에 둔다.
- 캐릭터 자료 `"accent"`가 없거나 `_is_color`가 아니면 `local`에 `대표색(accent)이 없거나 색이 아닙니다`를 더한다.

- [ ] 실패하는 시험을 쓴다.
  - `test_every_character_has_an_accent_color(edition)`: 열 명 모두 `_is_color` 꼴이고 `edition.characters["climate"].accent == "#25a797"`, 열 값이 모두 다르다.
  - `test_a_missing_or_bad_accent_is_reported(copy, value)`: `value`를 `None`(키 지움)·`"teal"`·`"#12345"`로 매개변수화해 `characters/climate.json`을 고치면 `_problems(copy)`에 `climate:`와 `accent`가 든다.
  - `test_art_size_comes_from_the_png_header(edition)`: 기후부 `art_size`가 Qt `QImage(str(art)).size()`의 (폭, 높이)와 같고, 일러스트가 없는 캐릭터는 `None`.
- [ ] `PY -m pytest tests/test_ministry_fighter_content.py -q`로 셋이 실패하는 것을 본다.
- [ ] 구현하고 전역 제약의 대표색 초안 열 개를 각 json에 넣는다.
- [ ] `PY -m pytest tests/test_ministry_fighter_content.py -q` 통과.
- [ ] 커밋: `feat(정부대전): 캐릭터 대표색과 일러스트 크기 자료`.

### 과제 2: 일러스트 정리 도구를 같은 배율로

**파일:**
- 고치기: `tools/dev_ministry_fighter_art_card.py`
- 만들기: `tools/ministry_fighter_art/select_art.json`(잰 값 표, 이 과제에서 기후부 한 항목)
- 고치기: `ministry_fighter/data/2026/art/climate.png`(새 배율로 다시 자름)
- 고치기: `ministry_fighter/screens.py`(상수 `ART_PX_PER_DOT = 19`만 먼저. 도구는 `from ministry_fighter.screens import ART_PX_PER_DOT`)
- 시험: `tests/test_ministry_fighter_tools.py`(옛 `test_art_card_removes_the_flat_background_and_crops`를 바꾼다)

**내놓는 것:**
- `make_card(source: Path, out: Path, ident: str, *, top: int, bottom: int, center: int, dots: int, px_per_dot: int = ART_PX_PER_DOT, colors: int = 256) -> Path`
  - 바탕 지우기는 지금 그대로. `top`·`bottom`은 원본 속 몸의 머리 꼭대기 줄과 발바닥 줄(그 줄 포함, 몸 높이 = `bottom + 1 - top`), `center`는 몸 가운데 열.
  - 불투명 칸 상자의 위 끝부터 `bottom`까지 남기고(발바닥 아래는 버린다), 가로는 `center`에서 양쪽으로 먼 쪽만큼 잘라 모자라는 쪽은 투명으로 채운다(몸 가운데 = 그림 가로 가운데).
  - 몸 높이가 `dots × px_per_dot` 화소가 되도록 알파를 미리 곱해 LANCZOS로 줄이고, `colors`색 이하로 줄여(Pillow `quantize`, 알파 유지) 저장한다. 옛 `height`·`HEIGHT`는 없앤다.
- `TABLE = Path(__file__).parent / "ministry_fighter_art" / "select_art.json"`, 항목 꼴 `{"<id>": {"source": "<SHA-256 앞 16자>", "top": int, "bottom": int, "center": int}}`.
- `main(argv) -> int`: `source --id ID [--top N --bottom N --center N] [--out DIR] [--table PATH]`. 잰 값을 주면 표 항목을 쓰고(원본 해시와 함께), 주지 않으면 표 항목을 읽는다. 둘 다 없으면 `잰 값이 없습니다(--top --bottom --center)`를 찍고 2. `dots`는 `tools.ministry_fighter_art.sheet.CHARACTERS[ID].dots`.

- [ ] 실패하는 시험을 쓴다.
  - `test_art_card_scales_the_body_to_the_battle_height(tmp_path)`: 400×400 회색(230,233,238) 바탕에 몸 `rectangle((150, 100, 250, 299))`(윤곽 (20,20,30)·안 (40,140,130)), 오른쪽으로 뻗은 봉 `rectangle((250, 150, 380, 156))`, 흰 운동화 `rectangle((170, 280, 230, 296), (236,238,242))`. `make_card(..., top=100, bottom=299, center=200, dots=20, px_per_dot=5)` → 결과 높이 100±1, 폭 180±1(가운데에서 먼 쪽 180화소 × 2 × 0.5), 맨 왼쪽 열은 모두 투명, 봉 줄의 맨 오른쪽 열은 불투명, 운동화 칸은 불투명이고 밝다.
  - `test_art_card_keeps_few_colors(tmp_path)`: 위 그림에 무작위 잡음(씨앗 0)을 섞어도 결과의 색 수(알파 포함)가 256 이하.
  - `test_art_card_reads_the_measurements_from_the_table(tmp_path, capsys)`: 잰 값을 준 `main`이 표에 항목을 쓰고, 다음 `main`(잰 값 없음)이 같은 결과를 낸다. 없는 식별자는 2와 `잰 값`.
  - `test_art_card_tool_reports_a_missing_source`는 새 인자로 고친다.
- [ ] `PY -m pytest tests/test_ministry_fighter_tools.py -q -k art_card`로 실패를 본다.
- [ ] 구현한다.
- [ ] 같은 명령 통과, `PY -m pytest tests/test_source_layout.py -q` 통과(개발 도구 배치).
- [ ] 기후부를 새 배율로 다시 자른다(과제 5 화면 확인이 맞는 크기로 보이게): `output/design/ministry-fighter-chars/climate/climate_redesign.png`에서 머리 꼭대기(머리카락, 새싹은 뺀다)·발바닥 줄·몸 가운데 열을 재고(선을 그려 확인, scratchpad), `PY tools/dev_ministry_fighter_art_card.py <원본> --id climate --top … --bottom … --center …`. 400KB 이하인지 본다. `PY -m pytest tests/test_ministry_fighter_content.py -q` 통과.
- [ ] 커밋: `feat(정부대전): 일러스트 정리 도구를 대전 키와 같은 배율로`.

### 과제 3: 일러스트 요청서 틀과 아홉 장 그리기 (Codex, 백그라운드)

**파일:**
- 만들기: `tools/ministry_fighter_art/select_art_prompt.md`
- 추적 안 함: `output/design/ministry-fighter-chars/<id>/`(`codex_prompt.md`·`current_<id>.png`·`style_reference.png`·`background_style.png`·`select_<id>.png`·`codex_last.txt`)

**내놓는 것:** 아홉 명(`defense budget finance foreign culture science education veterans labor`)의 원본 그림 `select_<id>.png`.

- [ ] 요청서 틀을 쓴다. 기후부 요청서(`output/design/ministry-fighter-chars/climate/codex_prompt.md`)를 바탕으로 `{NAME}`(영문 부처 이름)·`{DESCRIPTION}`(겉모습 파일 첫머리 설명을 영어로)·`{GEAR}`(장비형은 그 장비를 들고, 맨몸형은 주먹)을 채우는 꼴. 붙이는 그림: `current_<id>.png`(옷·색·머리·소품을 그대로 따르라), `style_reference.png`(= `climate/climate_redesign.png`, 화풍·비례 약 2.5등신·자세 종류의 기준, 열 명이 한 벌로 보이게), `background_style.png`(품질 기준). 오른쪽을 보는 전신 옆모습, 싸울 준비 자세, **머리부터 발바닥까지 다 들어오고 발바닥이 보이게**, 밝은 회색 한 색 바탕 `#e6e9ee`, 발밑 작은 그림자만, 약 1024화소, '금지' 절(글자·로고·상징·깃발·실존 인물·기존 게임 캐릭터), 끝나면 `select_<id>.png`로 복사. 교육부 안경 등 몸 다양화에서 정한 얼굴 특징을 설명에 넣는다.
- [ ] 캐릭터마다 `current_<id>.png`를 만든다: `PY tools/dev_ministry_fighter_reel.py --sheet --character <id> --out <폴더>/sheet`의 장에서 서 있기·기본기·특수기 세 장을 4배(보간 없이)로 가로로 붙인다(스크립트는 scratchpad).
- [ ] 세 명씩 백그라운드로 돌린다: `codex exec -s workspace-write -C <폴더> --skip-git-repo-check -i <폴더>/current_<id>.png -i <폴더>/style_reference.png -i <폴더>/background_style.png -o <폴더>/codex_last.txt - < <폴더>/codex_prompt.md`.
- [ ] 나온 그림마다 본다: 대전 도트와 같은 사람(옷 색·머리·소품), 몸 전체·발바닥이 보임, 글자 없음, 바탕 한 색. 어긋난 캐릭터는 요청서에 고칠 점을 더해 한 번만 다시 그린다.
- [ ] 커밋(요청서 틀만): `docs(정부대전): 선택 화면 일러스트 요청서 틀`.

### 과제 4: 일러스트를 판 경계에서 자르고 캐시를 줄이기

**파일:**
- 고치기: `ministry_fighter/hud.py`(`Art`), `ministry_fighter/render.py`(`paint_layers`, `GamePainter.art`)
- 고치기(추적 안 함): `output/design/ministry-fighter-20261113/web/glue.py`(`arts` 줄에 `clip`), `template.html`(`paintLayer`의 일러스트를 `ctx.save(); ctx.beginPath(); ctx.rect(...); ctx.clip(); … ctx.restore()`)
- 시험: `tests/test_ministry_fighter_render.py`

**내놓는 것:**
- `Art(x, y, w, h, character_id, clip: tuple | None = None)`: `clip`은 도트 `(x, y, w, h)`. 있으면 그 상자 밖에는 칠하지 않는다. 나머지 규칙(비율 지켜 상자에 맞추고 아래 가운데, 부드럽게)은 그대로.
- `GamePainter.art`는 원본(`_arts`)과 줄인 그림(`_fitted`)을 **최근 세 캐릭터**만 남긴다(가장 오래 쓰지 않은 것부터 버린다).

- [ ] 실패하는 시험을 쓴다.
  - `test_an_art_is_cut_at_its_clip(qapp, edition)`: 검은 448×252(k=2) 그림에 `Layout((), (), (), (), (Art(0, 0, 224, 126, "climate", clip=(112, 0, 112, 126)),))`를 `render.paint_layers(..., painter.art)`로 칠하면 왼쪽 절반은 모두 검고 오른쪽 절반에는 검지 않은 화소가 있다.
  - `test_the_art_cache_keeps_only_recent_characters(qapp, edition, tmp_path)`: 기후부 일러스트를 네 식별자 이름으로 복사한 가짜 연도판(`dataclasses.replace`로 `art`만 바꾼 캐릭터 넷)에서 넷을 차례로 `painter.art(id, 200, 200)` 하면 `len(painter._arts) <= 3`·`len(painter._fitted) <= 3`이고, 마지막 셋은 다시 읽지 않는다(같은 객체).
- [ ] `PY -m pytest tests/test_ministry_fighter_render.py -q`로 실패를 본다.
- [ ] 구현한다. 확인판 두 파일도 같이 고친다.
- [ ] 같은 명령 통과.
- [ ] 커밋: `feat(정부대전): 일러스트를 판 경계에서 자르고 최근 셋만 기억`.

### 과제 5: 새 짜임 (`screens.py`)

**파일:**
- 고치기: `ministry_fighter/screens.py`(`_pick`, `_profile`→`_panel`, `_slots`, 상수는 위 '화면 값' 표)
- 시험: `tests/test_ministry_fighter_screens.py`

**내놓는 것:**
- `_pick(game) -> tuple`이 층 셋을 낸다: `board`(전체 가라앉힘 `PICK_ALPHA` + 왼쪽 열 + 오른쪽 판 바탕 빛 + 일러스트 또는 대체 도트 + 얼굴 칸), `front`(이름 띠·이름·형 줄), `marks`(커서·빛 테두리·고른 번호 딱지).
- `_backdrop(layer, accent: str) -> None`: 오른쪽 판에 ① `DIM` 알파 120 한 장 ② 대표색 세로 띠 7단(높이 18, 알파 30·55·80·95·80·55·30) ③ 사선 빛줄기 셋(대표색과 흰색을 반씩 섞은 색, 알파 70, 줄마다 1도트 높이 상자, 두 줄 내려갈 때 왼쪽으로 1도트, 폭 6·3·10, 판 밖은 잘라 넣지 않음) ④ 경계선. 모든 상자가 판(`PANEL_X`~223) 안이다(경계선 둘만 104·105).
- `_mix(color: str, other: str, share: float) -> str`(`#rrggbb` 섞기).
- 일러스트: `w = round(art_w * ART_ZOOM / ART_PX_PER_DOT)`, `h`도 같게, `Art(PANEL_MIDDLE - w // 2, ART_FEET_Y - h, w, h, id, clip=(PANEL_X, 0, PANEL_W, VIEW_H))`. 일러스트가 없으면 `figure(PANEL_MIDDLE, NAME_BAND[1] - 1, id, "idle", …, 1)`.
- 얼굴 칸: 명단에 없는 자리는 `LOCKED` 칸에 `EMPTY_SEAT` 글자(8도트 `LOCKED_SHAPE`, 그림자 얼굴 없음). 커서는 지금의 금색 1도트 테두리(-2)에 바깥 금색 알파 110 테두리(-3)를 더한다.
- 제목 판 글자는 `labels.PICK_HEADINGS[purpose]`만. `PICK_TEAM`·`PICK_ORDER`·`PICK_PRACTICE`는 화면에 쓰지 않는다(상수는 남긴다). 기술 넷은 쓰지 않는다.
- 쓰임: 순서 바꾸기는 얼굴 칸을 `len(entries)`만 그린다(지금처럼). 연습은 `TEAM_SLOT_X[1]` 한 자리, 번호·주장 없음.
- 옛 `PROFILE_ART`·`PROFILE_MOVES_X`·`_COMMANDS`(소개 판 전용)는 없앤다. `LOCKED_FACE`는 다른 곳이 쓰지 않으면 없앤다.

- [ ] 실패하는 시험을 쓴다(옛 시험을 바꾸는 것 포함).
  - `test_pick_numbers_follow_the_slots`: 세 자리 번호가 `{str(n + 1): TEAM_SLOT_X[n] - 6}`, `주장` 글자 x가 `TEAM_SLOT_X[0] + CELL // 2`, 셋째 자리 `?`, 얼굴 칸 번호 딱지는 `y < GRID_Y + CELL`인 칸에 따로, 제목 `팀 짜기`가 있고 `labels.PICK_TEAM`은 없다, 안내 `PICK_HINT` → 다 차면 `PICK_HINT_FULL`.
  - `test_the_pick_board_has_twenty_seats_and_the_cursor_shows_its_character`: 얼굴 칸 초상이 명단 수(열)이고 순서가 명단, `?`가 `20 - 10`(칸) + 3(빈 자리) = 13개, `기후에너지환경부`·`장비형 · 바람개비 봉`은 있고 기술 이름 넷은 없다, 연습은 `연습`·자리 하나·`주장` 없음, 순서 바꾸기는 얼굴 칸 셋.
  - `test_the_pick_layout_keeps_left_and_right_apart(qapp, states)`: `pick_empty`·`pick_order`·`pick_practice`와 한 명·셋 고른 상태에서, 오른쪽 판에 속하지 않는 상자·초상의 오른쪽 끝과 글자(`_width`로 잰 폭)의 오른쪽 끝이 103 이하, 판 상자는 x ≥ 104, 모든 상자·글자가 화면(224×126) 안, 일러스트의 `clip`이 `(106, 0, 118, 126)`.
  - `test_the_backdrop_takes_the_cursor_characters_accent(edition)`: 기후부 커서면 `color == "#25a797"`인 상자가 있고, 오른쪽으로 한 칸 옮기면 국방부 색 상자가 있고 기후부 색 상자는 없다.
  - `test_every_official_name_fits_the_name_band(qapp, edition)`: 스무 정식 이름(아래 목록)을 11도트, 열 명의 형 줄을 6도트로 잰 폭이 `PANEL_W - 6` 이하. 목록: 재정경제부·과학기술정보통신부·교육부·외교부·통일부·법무부·국방부·행정안전부·국가보훈부·문화체육관광부·농림축산식품부·산업통상부·보건복지부·기후에너지환경부·고용노동부·성평등가족부·국토교통부·해양수산부·중소벤처기업부·기획예산처. (옛 `test_every_profile_fits_the_pick_panel`을 대신한다.)
  - `test_the_art_stands_on_the_feet_line_at_one_scale(edition)`: 일러스트가 있는 캐릭터마다 `Art.y + Art.h == ART_FEET_Y`, `abs(Art.x + Art.w / 2 - PANEL_MIDDLE) <= 1`, `abs(Art.h - art_size[1] * ART_ZOOM / ART_PX_PER_DOT) <= 1`. (옛 `test_the_profile_shows_the_art_instead_of_the_dot_figure`를 대신한다.)
  - `test_a_character_without_art_stands_as_a_dot(edition)`: `dataclasses.replace`로 기후부의 `art`·`art_size`를 `None`으로 한 연도판에서 오른쪽 판에 기후부 `Figure`가 하나(x `PANEL_MIDDLE`)이고 일러스트는 없고 대표색 상자는 있다.
  - `test_repeated_picks_show_twice(edition)`: 기후부를 두 번 고르면 세 자리 첫·둘째가 모두 기후부 얼굴이고 첫 칸에 번호 딱지 `1`·`2`가 x가 다르게 붙는다.
  - `test_the_panel_follows_the_cursor_even_when_full(edition)`: 셋을 고른 뒤 커서를 옮기면 일러스트·이름이 커서 캐릭터를 따른다.
  - `test_the_art_is_painted_smoothly_inside_its_box`는 상자를 `clip`과 겹친 부분으로 잰다.
- [ ] `PY -m pytest tests/test_ministry_fighter_screens.py -q`로 실패를 본다.
- [ ] 구현한다.
- [ ] `PY -m pytest tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_flow.py -q` 통과.
- [ ] 앱 그리기(4배)로 팀 짜기(한 명 고른 상태)·순서 바꾸기·연습 세 장을 `output/design/ministry-fighter-chars/select/`에 찍어 기준 그림과 나란히 본다(스크립트는 scratchpad, LOCALAPPDATA는 합성 폴더로). 눈에 띄게 어긋나면 '화면 값'을 ±2도트 안에서 고치고 표·시험을 같이 고친다.
- [ ] 커밋: `feat(정부대전): 캐릭터 선택 화면을 왼쪽 선택판·오른쪽 일러스트로 다시 짜기`.

### 과제 6: 열 명 일러스트 넣기와 모아 보기 승인

과제 2·3·5가 끝난 뒤.

**파일:**
- 고치기: `tools/ministry_fighter_art/select_art.json`(아홉 항목 더해 열), `ministry_fighter/data/2026/art/*.png`(아홉 장 더해 열 장)
- 고치기: `tools/dev_ministry_fighter_reel.py`(`--select`)
- 시험: `tests/test_ministry_fighter_content.py`(`test_climate_has_its_select_art_and_others_do_not_yet`를 바꾼다), `tests/test_ministry_fighter_tools.py`

**내놓는 것:**
- `write_select(ids: tuple, out: Path, k: int = 4) -> Path`: 커서를 `ids` 차례로 옮기며 게임 화면을 그려 ① `select.png`(캐릭터마다 오른쪽 판 `PANEL_X`~223 부분을 잘라 가로로 붙인 모아 보기, 폭 `len(ids) * PANEL_W * k`) ② `frames/`(캐릭터마다 1초, MP4용)를 쓴다. `--select`는 명단 전체, `--ffmpeg`가 있으면 `select.mp4`.

- [ ] 실패하는 시험을 쓴다.
  - `test_every_character_has_its_select_art(edition)`: 열 명 모두 `art`가 있고 파일이 400KB(409,600바이트) 이하.
  - `test_select_art_table_covers_the_roster()`: `select_art.json`의 열쇠가 명단과 같고 항목마다 `source`·`top < bottom`·`center`.
  - `test_select_reel_writes_a_contact_sheet(tmp_path)`: `write_select(("climate", "defense"), tmp_path, k=1)`이 폭 `2 * 118`의 `select.png`와 `frames/`를 쓴다.
- [ ] 실패를 본다: `PY -m pytest tests/test_ministry_fighter_content.py tests/test_ministry_fighter_tools.py -q -k "select"`.
- [ ] 원본 아홉 장을 보고 머리 꼭대기·발바닥 줄·몸 가운데 열을 잰다(모자·머리카락은 넣고 새싹 같은 머리 위 장식과 들어 올린 장비는 뺀다). 잰 값을 그림 위에 선으로 그려 확인한다(scratchpad).
- [ ] `PY tools/dev_ministry_fighter_art_card.py <원본> --id <id> --top … --bottom … --center …`로 아홉 장을 만든다. 400KB를 넘으면 `colors`를 줄이고, 그래도 넘으면 멈추고 알린다.
- [ ] `write_select`를 구현한다.
- [ ] 같은 시험과 `PY -m pytest tests/test_ministry_fighter_screens.py -q` 통과.
- [ ] `PY tools/dev_ministry_fighter_reel.py --select --out output/design/ministry-fighter-chars/select/review --ffmpeg <ffmpeg>`로 모아 보기·MP4를 만들고, 과제 5의 세 장과 함께 SendUserFile로 보낸다. 대표색·일러스트·키 차이에 사람마다 "좋다" 또는 고칠 점을 받는다. 고칠 일러스트는 그 캐릭터만 다시 그리고(과제 3 규칙), 대표색은 json만 고친다.
- [ ] 승인되면 커밋: `feat(정부대전): 열 명 선택 화면 일러스트와 모아 보기`.

### 과제 7: 기록·확인판·검토·묶음 끝 검증

**파일:**
- 고치기: `docs/superpowers/specs/2026-11-12-ministry-fighter-design.md`(7절 '팀 짜기' 설명을 새 설계로 가리키게, 16절에 2026-11-15 결정 넷: 짜임·Codex 기준 그림·뒤 빛 가안·이름과 형만, 일러스트 같은 배율)
- 고치기: `docs/superpowers/specs/2026-11-15-ministry-fighter-select-screen-design.md`(상태 줄)
- 고치기: `docs/superpowers/plans/2026-11-14-ministry-fighter-stage4-batch3.md`(과제 3에 '대표색 넷과 일러스트 넷: 겉모습 승인 뒤 `select_art_prompt.md`로 Codex 4장 → 잰 값 → 정리 도구 → `--select` 모아 보기를 줄 세운 영상과 함께 승인', 시험 `test_every_character_has_its_select_art`·`test_select_art_table_covers_the_roster`가 열네 명으로 돈다)
- 고치기: `docs/work/2026-11-13-ministry-fighter.md`('캐릭터 선택 화면 다시 짜기' 절: 원본 출처·해시, 잰 값, 판단, 검증 실행 ID, '다음 작업 순서' 줄 갱신)

- [ ] 확인판을 다시 묶는다: `PY output/design/ministry-fighter-20261113/web/build_web.py`. 헤드리스 Chrome(임시 프로필 `scratchpad/chrome-ministry-web`, 포트 9222)으로 열어 팀 짜기에서 커서를 열 명 돌리며 일러스트가 판 안에서 잘리고 콘솔 오류가 없는지 본다. 끝나면 그 프로필 이름이 든 chrome.exe만 멈춘다.
- [ ] 다른 AI 코드 검토 한 번(새 문맥, 이 계획 시작 커밋부터 끝까지의 차이). 치명·중요는 재현 시험을 먼저 쓰고 고친다. 사소는 기록에 미룬다.
- [ ] 묶음 끝 검증: `PY tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py` 통과, 실행 ID를 작업 기록에 적는다.
- [ ] 문서들을 고치고 커밋: `docs: 정부대전 캐릭터 선택 화면 다시 짜기 기록`.
- [ ] 다시 묶은 확인판을 SendUserFile로 보낸다.
