# 「정부대전 2026」 오프닝 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 게임 창을 열면 약 30초 오프닝(여섯 장면)이 나오고, 아무 키나 클릭으로 제목 화면에 들어가게 한다.

**Architecture:** 오프닝 자료(`data/2026/opening/opening.json`과 그림)를 Qt 없는 `ministry_fighter/opening.py`가 읽는다. `ministry_fighter/opening_scenes.py`가 틱마다 칠할 장면(무대·층·흔들림)을 낸다. `flow.Game`의 새 화면 `opening`이 창을 보이고 숨기는 일과 건너뛰기를 맡고, `render.GamePainter`가 새 층 `hud.Picture`(오프닝 그림·일러스트를 크기·투명도·각도로)를 칠한다. Codex 그림 열넷은 엔진 작업과 따로 그리며, 그동안은 정리 도구가 만든 임시 그림으로 엔진을 만든다.

**Tech Stack:** Python 3.13, PySide6(이미 있음), Pillow·numpy(개발 도구만), Codex CLI 이미지 생성(gpt-6.1-sol·medium), ffmpeg(녹화 도구, `output/design/showreel-20261013/tools/node_modules/ffmpeg-static/ffmpeg.exe`).

**Spec:** [오프닝 설계](../specs/2026-11-15-ministry-fighter-opening-design.md) (원 설계 [정부대전 2026 설계](../specs/2026-11-12-ministry-fighter-design.md) 3·7·10·16·17절, [대표 일러스트 규칙](../../../tools/ministry_fighter_art/reference/README.md))

**상태:** 사용자 승인(Native, 2026-11-15), 과제 1~8 끝. 과제 7·8 관문(그림·MP4)은 한 번에 보내 사용자 확인 대기. 과제 9(기록·검토·quick) 진행.

## Global Constraints

- 작업 폴더 `D:\04_Project\GC\MyDesktopCalendar\.claude\worktrees\ministry-fighter`(브랜치 `ministry-fighter`, 미병합·미push). Python은 메인 작업 폴더의 `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`를 쓰고, 명령은 작업 폴더 루트에서 실행한다. `cd`로 다른 폴더에 들어가지 않는다.
- 화면 224×126도트, 초당 60틱, 오프닝 1800틱(30초). 장면 시작 틱은 0·180·300·960·1260·1500이고, 출전 선수 한 명은 33틱이다.
- 건너뛰기는 오프닝이 시작된 뒤 10틱부터 받는다. 제목 화면에서 60초(3600틱) 동안 아무 키도 누르지 않으면 오프닝을 다시 튼다.
- 화면 대부분이 밝아졌다 어두워지는 번쩍임은 어느 1초에도 3번 이하(WCAG 2.3.1)다.
- 새 라이브러리 없음, 소리 없음. 기후노트 앱 코드(`src/`·`screen_text/`·`main.py`·`build.spec`)는 고치지 않는다.
- 오프닝 자료나 그림을 못 읽으면 `app_error`에 한 줄(`정부대전 오프닝 자료 오류: N건`)을 남기고 오프닝 없이 제목으로 간다. 게임은 그대로 열린다.
- 게임 모듈(`ministry_fighter/`)은 `random`을 import하지 않고, 이름이 `ip`로 끝나는 문자열 변수를 두지 않는다. `bare except`와 이유 없는 `except/pass`는 쓰지 않는다(AGENTS.md 보안 코딩).
- 그림 규칙은 대표 일러스트 README 그대로다. 등장 캐릭터마다 기준 그림을 `-i`로 붙이고, 단정하게 그리며, 정부 상징·실제 제복·피를 넣지 않는다. 글자는 로고(`logo_title`·`logo_year`)와 `versus`에만 들어간다. 보스 그림자(`bosses`)에는 기준 그림을 붙이지 않는다.
- `data/2026/opening/`의 PNG 합은 5MB 이하다. 캐릭터 일러스트는 `art/<id>.png` 한 곳에만 둔다.
- 서열이 생기지 않게 한다. 스무 명은 출전·단체 그림에서 같은 시간·같은 배율이고, 특별한 자리가 없다. 예외는 맞대결 짝(`climate`·`defense`)과 보스 그림자뿐이다.
- 개발 중 검증은 '가볍게' 한다. 과제마다 바꾼 파일의 시험만 돌리고, 묶음 끝에 아래 quick 한 번을 돌린다. 승률 시험은 끈 그대로 둔다.
  `.\.venv\Scripts\python.exe tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py`
  (메인 `.venv` 경로로 실행)
- 움직임을 보여 줄 때는 MP4로 보낸다(SendUserFile). 커밋 메시지 끝에는 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`를 붙인다.

## Review Focus

1. **보이는 창에서 타일을 다시 누르는 경우**(`show_near`가 두 번): 숨김이 없었으므로 오프닝을 처음부터 다시 틀지 않고 이어 간다. → 과제 6 `test_showing_a_visible_window_again_keeps_the_opening_going`
2. **오프닝 도중 창 배율이 바뀌는 경우**(다른 화면으로 옮김): 줄인 그림이 배율마다 쌓이지 않는다. → 과제 6 `test_picture_cache_does_not_grow_with_scale_changes`
3. **오프닝 그림 하나가 없거나 깨진 경우**: 오프닝 전체를 건너뛰고, 제목 로고는 글자 제목으로 돌아간다. → 과제 2 `test_a_missing_picture_rejects_the_whole_opening`, 과제 6 `test_a_broken_opening_opens_at_the_text_title`
4. **'더 새로운 판' 안내가 있는 창**: 오프닝 다음에 그 안내가 나오고, 건너뛰어도 제목이 아니라 안내로 간다. → 과제 5 `test_skipping_lands_on_a_pending_notice`
5. **두 번째로 열 때 '애니메이션 효과'를 끈 경우**: 다시 열면 오프닝 없이 제목이다(창이 보일 때마다 다시 읽은 값). → 과제 5 `test_motion_off_at_a_later_show_goes_to_the_title`

---

### Task 1: 대표 일러스트 스무 장을 게임 자료에

**Files:**
- Modify: `tools/dev_ministry_fighter_art_card.py`(`--dots` 선택지, 표에 `dots` 적기)
- Modify: `tools/ministry_fighter_art/select_art.json`(열 명 더함)
- Create: `ministry_fighter/data/2026/art/{unification,land,industry,interior,family,sme,ocean,justice,agriculture,welfare}.png`
- Test: `tests/test_ministry_fighter_tools.py`

**Interfaces:**
- Consumes: 없음(정리 도구와 기준 원본만)
- Produces: `art/<id>.png` 스무 장, 같은 배율(`ART_PX_PER_DOT` 19화소 = 대전 도트 한 칸). `_dots(ident)`는 표에 `dots`가 있으면 그 값을, 없으면 `sheet.CHARACTERS[ident].dots`를 쓴다.

가안 키(그리는 칸 수):
- 통일부 35, 국토부 39, 산업부 36, 행안부 37(승인된 3묶음 계획 값)
- 성평등부·중기부·해수부·법무부·농식품부·복지부: 대표 일러스트의 키 차이를 보고 33~40 안에서 정한다. 작업 기록에 적는다.

원본은 메인 작업 폴더 `output/design/ministry-fighter-canon/manifest.json`의 `source`(`output/design/ministry-fighter-chars/` 아래 1254화소)다. 잰 값(`top`·`bottom`)은 원본을 보고 사람이 정하는 기존 규칙(정리 도구 머리글)대로 한다. 모자·머리카락은 넣고, 머리 위 장식과 들어 올린 장비는 뺀다.

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
def test_art_card_takes_dots_for_a_character_without_a_sheet(tmp_path):
    source = _card_source(tmp_path)
    assert card.main([str(source), "--id", "land", "--top", "100", "--bottom", "299", "--dots", "20",
                      "--out", str(tmp_path / "art"), "--table", str(tmp_path / "t.json")]) == 0
    table = json.loads((tmp_path / "t.json").read_text(encoding="utf-8"))
    assert table["land"]["dots"] == 20
    with Image.open(tmp_path / "art" / "land.png") as made:
        assert made.height == 20 * ART_PX_PER_DOT

def test_twenty_canon_illustrations_are_in_the_game_data():
    made = sorted(path.stem for path in (DATA / "2026" / "art").glob("*.png"))
    assert made == sorted(CANON_IDS)                                  # 대표 일러스트 README 표의 스무 식별자
    assert all(content._png_size(DATA / "2026" / "art" / f"{ident}.png") for ident in made)
```

- [ ] **Step 2: 시험이 실패하는지 본다**

Run: `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe -m pytest tests/test_ministry_fighter_tools.py -k "art_card or canon" -q`
Expected: FAIL (`--dots`를 모름 / 일러스트 열 장 모자람)

- [ ] **Step 3: `--dots`를 더하고 열 장을 만든다**

`--dots`는 `--top`·`--bottom`과 함께 주고 표에 적는다. 표에서 읽을 때는 `dots`도 읽는다.

- [ ] **Step 4: 시험이 통과하는지 본다**

Run: Step 2와 같은 명령
Expected: PASS. `ministry_fighter/data/2026/art/`의 합이 1.5MB 이하인지 `du -sh`로 보고 작업 기록에 적는다.

- [ ] **Step 5: 커밋**

```bash
git add tools/dev_ministry_fighter_art_card.py tools/ministry_fighter_art/select_art.json ministry_fighter/data/2026/art tests/test_ministry_fighter_tools.py
git commit -m "feat(정부대전): 대표 일러스트 스무 장을 게임 자료에(오프닝 출전 선수)"
```

### Task 2: 오프닝 자료와 임시 그림

**Files:**
- Create: `ministry_fighter/opening.py`
- Create: `ministry_fighter/data/2026/opening/opening.json`, 임시 그림 `ministry_fighter/data/2026/opening/<이름>.png` 열넷
- Create: `tools/dev_ministry_fighter_opening_art.py`(이번 과제는 `placeholder`와 `SIZES`만)
- Test: `tests/test_ministry_fighter_opening.py`(새로), `tests/test_ministry_fighter_tools.py`

**Interfaces:**
- Consumes: 과제 1의 `art/<id>.png` 스무 장
- Produces:
  - `opening.PICTURES`: 열넷의 이름 튜플 `("logo_title", "logo_year", "hall", "eyes_climate", "eyes_defense", "clash", "bosses", "burst", "speed", "wind", "spirit", "versus", "ink", "sparkle")`. 설계 6.2의 T1·T2·S1·N1~N4·E1~E7 순서다.
  - `@dataclass(frozen=True) class RollEntry: id: str; name: str; short_name: str; accent: str; art: Path; art_size: tuple`
  - `@dataclass(frozen=True) class Opening: length: int; scenes: tuple; texts: dict; roll_call: tuple; faces: dict; pair: tuple; arenas: dict; pictures: dict; sizes: dict`
    - `scenes`: 여섯 시작 틱
    - `texts`: 키 → 글
    - `roll_call`: `RollEntry` 스무 개
    - `faces`: 식별자 → `(x, y, w, h)`, `art/<id>.png` 안의 화소 정사각형
    - `pair`: `("climate", "defense")`
    - `arenas`: 키 `clash`·`boss`·`menu` → 무대 식별자
    - `pictures`: 이름 → Path
    - `sizes`: 이름 → `(폭, 높이)`
  - `opening.load_opening(folder: Path, edition: Edition, year: int = 2026) -> Opening`. 문제가 하나라도 있으면 `content.ContentError(problems)`를 낸다.
  - `tools/dev_ministry_fighter_opening_art.SIZES: dict[str, tuple]`: 이름 → 게임 자료 최대 크기(화소). `placeholder(out: Path, name: str) -> Path`는 그 크기의 단순 도형 PNG를 만든다(글자 없음, 오려 낸 그림은 투명 바탕).

자료 값(`opening.json`, 설계 5·6절 그대로):
- `"length": 1800`, `"scenes": [0, 180, 300, 960, 1260, 1500]`
- `"texts"`:
  - `dawn_1` "해마다 한 번,"
  - `dawn_2` "스무 부처가 한자리에"
  - `festival` "범정부 친선 무술 대회"
  - `boss` "???"
  - `press` "아무 키나 누르세요"
- `"roll_call"`(정부조직법 순서): `budget, finance, science, education, foreign, unification, justice, defense, interior, veterans, culture, agriculture, industry, welfare, climate, labor, family, land, ocean, sme`
- `"extra"`: 명단에 없는 열 명의 `name`·`short_name`·`accent`
  - 통일부/통일부, 법무부/법무부, 행정안전부/행안부, 농림축산식품부/농식품부, 산업통상부/산업부, 보건복지부/복지부, 성평등가족부/성평등부, 국토교통부/국토부, 해양수산부/해수부, 중소벤처기업부/중기부
  - `accent`는 대표 일러스트 README 표의 주된 옷 색에서 가안으로 고른다. 이미 있는 열 명의 색과 겹쳐 보이지 않게 한다.
- `"pair": ["climate", "defense"]`, `"arenas": {"clash": "parade", "boss": "cyber", "menu": "sejong"}`
- `"pictures"`: 이름마다 `"<이름>.png"`
- `"faces"`: 스무 명 모두. 각 `art/<id>.png`에서 머리 꼭대기부터 턱까지 드는 정사각형(화소)을 재서 적는다.

`SIZES`(가로×세로 화소 최대):
- 1344×756: `clash`·`bosses`·`speed`
- 1512×756: `hall`
- 1344×240: `eyes_*`
- 1100×320: `logo_title`
- 420×160: `logo_year`
- 768×768: `burst`·`wind`·`spirit`
- 640×400: `versus`
- 1344×320: `ink`
- 256×256: `sparkle`

검사 규칙:
- 명단에 있는 캐릭터는 이름·약칭·대표색·일러스트를 `edition.characters`에서 읽는다. `extra`에 같은 식별자가 있으면 값이 같아야 한다.
- 명단에 없으면 `extra`와 `art/<id>.png`가 있어야 한다.
- `roll_call`은 스무 개이고 겹치지 않는다. `pair`는 `roll_call` 안에 있다. `arenas`의 무대는 `edition.arenas`에 있다.
- 그림은 열넷이 모두 있고 PNG 머리가 맞아야 한다. 크기는 `_png_size`로 읽는다(`content`의 것을 쓴다).
- `faces`는 `roll_call` 스무 명 모두에게 있고, 상자는 정사각형이며 그 일러스트 안에 든다.

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
# tests/test_ministry_fighter_opening.py
def test_shipped_opening_loads_with_twenty_in_law_order(edition):
    found = opening.load_opening(DATA, edition)
    assert [entry.id for entry in found.roll_call] == ROLL_CALL          # 위 스무 개, 이 순서
    assert found.length == 1800 and found.scenes == (0, 180, 300, 960, 1260, 1500)
    assert found.pair == ("climate", "defense") and set(found.pictures) == set(opening.PICTURES)
    assert found.texts["press"] == "아무 키나 누르세요"

def test_roster_names_and_colors_come_from_the_characters(edition):
    found = {entry.id: entry for entry in opening.load_opening(DATA, edition).roll_call}
    for ident, character in edition.characters.items():
        assert (found[ident].name, found[ident].short_name, found[ident].accent) == \
            (character.name, character.short_name, character.accent)

def test_every_roll_call_member_has_art_and_a_face_box(edition):
    found = opening.load_opening(DATA, edition)
    assert all(entry.art.is_file() for entry in found.roll_call) and set(found.faces) == {e.id for e in found.roll_call}

def test_a_missing_picture_rejects_the_whole_opening(edition, tmp_path):   # Review Focus 3
    copy = _copy_data(tmp_path)
    (copy / "2026" / "opening" / "clash.png").unlink()
    with pytest.raises(content.ContentError) as error:
        opening.load_opening(copy, edition)
    assert any("clash.png" in problem for problem in error.value.problems)

@pytest.mark.parametrize("change, word", [
    (lambda raw: raw["roll_call"].pop(), "roll_call"),
    (lambda raw: raw["roll_call"].append("climate"), "roll_call"),
    (lambda raw: raw.update(pair=["climate", "nobody"]), "pair"),
    (lambda raw: raw["arenas"].update(boss="moon"), "arenas"),
    (lambda raw: raw["extra"]["land"].update(accent="blue"), "land"),
])
def test_bad_opening_data_is_named(edition, tmp_path, change, word): ...   # 고친 json을 읽으면 problems에 word가 든다
```

```python
# tests/test_ministry_fighter_tools.py
def test_placeholder_pictures_have_the_game_sizes(tmp_path):
    for name in opening_art.SIZES:
        with Image.open(opening_art.placeholder(tmp_path, name)) as made:
            assert made.size == opening_art.SIZES[name]
```

- [ ] **Step 2: 시험이 실패하는지 본다**

Run: `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe -m pytest tests/test_ministry_fighter_opening.py tests/test_ministry_fighter_tools.py -k "opening or placeholder" -q`
Expected: FAIL (`ministry_fighter.opening` 없음)

- [ ] **Step 3: `opening.py`와 `placeholder`를 만들고, `opening.json`과 임시 그림 열넷을 쓴다**

`load_opening`은 `content.load_edition`처럼 문제를 모아 한 번에 낸다(`content._read`·`_png_size`·`_is_color`를 가져다 쓴다). 임시 그림은 `placeholder`로 만들어 자료 폴더에 넣는다. 과제 7이 같은 이름으로 바꾼다.

- [ ] **Step 4: 시험이 통과하는지 본다**

Run: Step 2와 같은 명령
Expected: PASS

- [ ] **Step 5: 커밋**

```bash
git add ministry_fighter/opening.py ministry_fighter/data/2026/opening tools/dev_ministry_fighter_opening_art.py tests/test_ministry_fighter_opening.py tests/test_ministry_fighter_tools.py
git commit -m "feat(정부대전): 오프닝 자료 읽기와 임시 그림"
```

### Task 3: 그림 층 `hud.Picture`와 칠하기

**Files:**
- Modify: `ministry_fighter/hud.py`(`Picture`, `Layout.pictures`)
- Modify: `ministry_fighter/render.py`(`paint_layers`의 `picture` 인자, `GamePainter(edition, opening=None)`, `GamePainter.picture`, `picture_cache_size`)
- Test: `tests/test_ministry_fighter_render.py`

**Interfaces:**
- Consumes: 과제 2의 `Opening.pictures`·`sizes`, `Character.art`
- Produces:
  - `@dataclass(frozen=True) class Picture`의 필드:
    - `x: float`, `y: float`, `w: float`, `h: float`: 도트 단위이고 소수도 된다. 그림을 이 상자에 늘려 그린다.
    - `name: str`: 오프닝 그림 이름이거나 `"art:<id>"`
    - `alpha: int = 255`
    - `angle: float = 0.0`: 상자 가운데를 축으로 시계 방향 도
    - `source: tuple | None = None`: 원본 안 화소 상자 `(x, y, w, h)`
    - `flip: bool = False`: 좌우 뒤집기
    - `clip: tuple | None = None`: 화면 도트 상자 밖은 칠하지 않는다
  - `Layout(..., arts=(), pictures=())`: 마지막 필드로 더한다. 한 층 안의 순서는 상자 → 일러스트 → 그림 → 몸 그림 → 얼굴 칸 → 글자다.
  - `render.paint_layers(painter, layers, k, atlases, art=None, picture=None)`: `picture(name) -> QImage | None`은 원본 그림을 준다. 없으면 그 그림은 건너뛴다.
  - `GamePainter.picture(name: str) -> QImage | None`: `art:` 앞붙이면 `edition.characters`의 일러스트이거나, 명단에 없으면 `opening.roll_call`의 `art`다. 그 밖에는 `opening.pictures`다.
  - `GamePainter.forget_opening() -> None`: 로고 둘만 남기고 오프닝 그림을 버린다.
  - `GamePainter.picture_cache_size() -> int`

칠하기: `QPainter`의 `SmoothPixmapTransform`, `translate`·`rotate`·`setOpacity`로 화면 화소 상자(`x*k` …)에 그린다. 매 틱 크기가 같은 그림은 줄인 그림을 다시 쓰고, 줄인 그림은 지금 배율 것만 둔다(Review Focus 2).

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
def test_a_picture_is_stretched_into_its_box_with_alpha(qapp, tmp_path):
    painter_image = _paint([Layout((), (), (), pictures=(Picture(10, 20, 30, 15, "red"),))], k=2,
                           picture={"red": _solid(60, 30, "#ff0000")}.get)
    assert painter_image.pixelColor(10 * 2 + 1, 20 * 2 + 1).name() == "#ff0000"
    assert painter_image.pixelColor(40 * 2 + 1, 20 * 2 + 1).name() != "#ff0000"      # 상자 밖

def test_half_alpha_and_flip_and_source(qapp): ...   # alpha 128 → 바탕과 섞임, flip → 왼쪽 반이 원본 오른쪽 반 색, source → 그 상자만
```

- [ ] **Step 2: 시험이 실패하는지 본다**

Run: `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe -m pytest tests/test_ministry_fighter_render.py -q`
Expected: FAIL (`Picture` 없음)

- [ ] **Step 3: `Picture`·`paint_layers`·`GamePainter.picture`를 만든다**

- [ ] **Step 4: 시험이 통과하는지 본다**

Run: `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe -m pytest tests/test_ministry_fighter_render.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_hud.py -q`
Expected: PASS(지금 화면들은 그대로)

- [ ] **Step 5: 커밋**

```bash
git add ministry_fighter/hud.py ministry_fighter/render.py tests/test_ministry_fighter_render.py
git commit -m "feat(정부대전): 그림 층(크기·투명도·각도·자르기)"
```

### Task 4: 여섯 장면의 층

**Files:**
- Create: `ministry_fighter/opening_scenes.py`
- Modify: `ministry_fighter/screens.py`(`LOGO_BOX`·`YEAR_BOX` 상수만)
- Test: `tests/test_ministry_fighter_opening.py`

**Interfaces:**
- Consumes: 과제 2 `Opening`, 과제 3 `Picture`·`Layout`, `hud.Figure`·`Text`·`Box`·`frame_boxes`
- Produces:
  - `@dataclass(frozen=True) class Stage: arena: str; camera: int; dim: int`: 무대를 그 카메라 자리로 그리고 `screens.DIM`을 알파 `dim`으로 덮는다.
  - `@dataclass(frozen=True) class Scene: stage: Stage | None; layers: tuple; shake: tuple`: `shake`는 도트 `(dx, dy)`이고 층 전체와 무대를 옮긴다.
  - `opening_scenes.scene(opening: Opening, edition: Edition, tick: int) -> Scene`: `tick`은 0~`opening.length`−1이고, 밖이면 마지막 틱 장면이다.
  - `opening_scenes.MENU_CAMERA = (STAGE_W - VIEW_W) // 2`: `render.MENU_CAMERA`와 같은 값(Qt 없이 쓴다).
  - `screens.LOGO_BOX`, `screens.YEAR_BOX`: 제목 화면 로고 상자(도트 `(x, y, w, h)`). 과제 6의 제목 화면과 이 과제의 마지막 틱이 같은 값을 쓴다. 지금 제목 판 `(40, 6, 144, 38)` 안에 든다.

장면 값(설계 5절):
- **장면 1**: `hall` 그림이 왼쪽 끝에서 오른쪽 끝까지 180틱 동안 흐른다. 0.7초(42틱) 동안 검은 상자의 알파가 255에서 0으로 줄어든다. `dawn_1`은 36틱부터, `dawn_2`는 96틱부터 나온다.
- **장면 2**: 얼굴 조각 스무 개(`art:<id>`, `source`=`faces[id]`, 5×4 격자, 칸 순서는 출전 순서)가 60틱 동안 날아든다. 240틱에 흰 번쩍(4틱, 아래 '번쩍' 참고)이 나고, 금속 틀 판·`festival`·`burst`가 나온다.
- **장면 3**: `i`번째(0부터)는 `300 + 33*i`부터 33틱이다.
  - 대표색 상자와 사선 빛줄기를 깔고, 그 위로 `speed`를 흘린다.
  - `art:<id>`가 짝수 `i`는 왼쪽에서, 홀수는 오른쪽에서 앞 6틱 동안 들어온다.
  - 8틱째부터 `short_name`(큰 글자)과 `name`(작은 글자)이 나온다. 마지막 4틱은 사선 닦기다.
  - 일러스트 배율(그림 화소당 도트)은 스무 명 모두 같다.
- **장면 4**:
  - 960~1008틱: `eyes_climate`(위, 왼쪽에서)·`eyes_defense`(아래, 오른쪽에서)
  - 1008~1080틱: 사선 분할, `art:climate`·`art:defense`(오른쪽은 `flip`), `wind`·`spirit`이 돌고, `versus`가 크게 나타났다 준다.
  - 1080~1200틱: `Stage("parade", …)` 위에서 `Figure` 둘이 달려든다(동작과 장은 만드는 사람이 정하고, `edition.characters[...].sheet.animations`에 있는 것만 쓴다).
  - 1200틱: 흰 번쩍. 1204~1260틱: `clash`와 `burst`, `shake`가 ±2도트로 12틱 동안 흔들린다.
- **장면 5**: `Stage("cyber", …, dim≈170)`, `bosses`의 알파가 1260~1320틱에 0에서 255로 오른다. 1380틱에 눈빛과 `boss` 글자, 1452틱에 `ink`가 가로지른다. 이 구간에는 `art:` 그림도 명단의 이름 글자도 없다.
- **장면 6**:
  - 1500틱: 흰 번쩍
  - 1506~1590틱: 단체 그림. `art:` 스무 개, 같은 배율, 두 줄 엇갈림(줄은 출전 순서 번갈아), 어둡게 하지 않음
  - 1560틱: `logo_title`이 크게 나타났다 6틱 만에 제 크기로 준다. 흔들림 12틱, 흰 번쩍, `burst`
  - 1596틱: `logo_year`와 `sparkle`
  - 1650틱부터: `press`가 30틱마다 켜고 끈다.
  - 1740~1800틱: 단체 그림이 아래로 빠지고 `Stage("sejong", MENU_CAMERA, 0)`이 드러난다. 로고가 `LOGO_BOX`·`YEAR_BOX`로 옮겨 간다.
- **번쩍**: 흰 상자 `(0, 0, 224, 126, "#ffffff")`이고 알파는 4틱 동안 200 → 0으로 준다. 오프닝 전체에서 240·1200·1500·1560틱의 네 번뿐이다.

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
def names(scene): return [p.name for layout in scene.layers for p in layout.pictures]
def words(scene): return [t.text for layout in scene.layers for t in layout.texts]

def test_dawn_fades_in_over_the_hall(edition, shipped):
    first, later = scene(shipped, edition, 0), scene(shipped, edition, 120)
    assert "hall" in names(first) and _black_alpha(first) == 255 and _black_alpha(later) == 0
    assert "해마다 한 번," in words(later) and "스무 부처가 한자리에" in words(later)

def test_twenty_face_pieces_gather_in_roll_call_order(edition, shipped):
    faces = [p for layout in scene(shipped, edition, 239).layers for p in layout.pictures if p.name.startswith("art:")]
    assert [p.name[4:] for p in faces] == [entry.id for entry in shipped.roll_call]
    assert all(p.source == shipped.faces[p.name[4:]] for p in faces)

@pytest.mark.parametrize("index", range(20))
def test_each_fighter_gets_the_same_time_and_scale(edition, shipped, index):
    entry = shipped.roll_call[index]
    shot = scene(shipped, edition, 300 + 33 * index + 10)
    art = next(p for layout in shot.layers for p in layout.pictures if p.name == f"art:{entry.id}")
    assert entry.short_name in words(shot) and entry.name in words(shot)
    assert art.h / entry.art_size[1] == pytest.approx(_roll_scale(shipped, edition))      # 스무 명 같은 배율
    assert f"art:{entry.id}" not in names(scene(shipped, edition, 300 + 33 * (index + 1) + 10))

def test_face_off_then_clash_with_a_shake(edition, shipped):
    assert {"eyes_climate", "eyes_defense"} <= set(names(scene(shipped, edition, 990)))
    assert {"art:climate", "art:defense", "versus"} <= set(names(scene(shipped, edition, 1060)))
    dots = scene(shipped, edition, 1150)
    assert dots.stage.arena == "parade" and {f.character_id for l in dots.layers for f in l.figures} == {"climate", "defense"}
    hit = scene(shipped, edition, 1206)
    assert "clash" in names(hit) and hit.shake != (0, 0)

def test_the_boss_scene_hides_who_they_are(edition, shipped):
    for tick in range(1260, 1500, 10):
        shot = scene(shipped, edition, tick)
        assert shot.stage.arena == "cyber" and not any(n.startswith("art:") for n in names(shot))
        assert not {entry.short_name for entry in shipped.roll_call} & set(words(shot))
    assert "bosses" in names(scene(shipped, edition, 1400)) and "???" in words(scene(shipped, edition, 1400))

def test_group_shot_is_twenty_at_one_scale_and_the_logo_lands_on_the_title_boxes(edition, shipped):
    group = [p for l in scene(shipped, edition, 1620).layers for p in l.pictures if p.name.startswith("art:")]
    assert len(group) == 20 and len({round(p.h / _art_h(shipped, p), 6) for p in group}) == 1
    last = scene(shipped, edition, 1799)
    logo = {p.name: (p.x, p.y, p.w, p.h) for l in last.layers for p in l.pictures}
    assert logo["logo_title"] == screens.LOGO_BOX and logo["logo_year"] == screens.YEAR_BOX
    assert last.stage == Stage("sejong", MENU_CAMERA, 0)

def test_only_four_white_flashes(edition, shipped):
    starts = [t for t in range(1800) if _white_alpha(scene(shipped, edition, t)) and not _white_alpha(scene(shipped, edition, t - 1))]
    assert starts == [240, 1200, 1500, 1560]

def test_every_layer_stays_on_screen(edition, shipped): ...   # 10틱마다, 글자·상자가 224×126 안(그림은 장면 1 흐르기·날아들기·빠지기 구간을 뺀다)
```

- [ ] **Step 2: 시험이 실패하는지 본다**

Run: `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe -m pytest tests/test_ministry_fighter_opening.py -q`
Expected: FAIL (`opening_scenes` 없음)

- [ ] **Step 3: `opening_scenes.scene`과 `LOGO_BOX`·`YEAR_BOX`를 만든다**

장면마다 함수 하나(`_dawn`·`_festival`·`_roll`·`_face_off`·`_bosses`·`_title`)를 두고, 시작 틱은 `opening.scenes`에서 읽는다. 들어오고 나가는 곡선은 만드는 사람이 고른다(설계 12절).

- [ ] **Step 4: 시험이 통과하는지 본다**

Run: Step 2와 같은 명령
Expected: PASS

- [ ] **Step 5: 커밋**

```bash
git add ministry_fighter/opening_scenes.py ministry_fighter/screens.py tests/test_ministry_fighter_opening.py
git commit -m "feat(정부대전): 오프닝 여섯 장면의 층"
```

### Task 5: 흐름 — 오프닝 화면, 건너뛰기, 다시 틀기, 숨김

**Files:**
- Modify: `ministry_fighter/flow.py`
- Test: `tests/test_ministry_fighter_flow.py`

**Interfaces:**
- Consumes: 과제 2 `Opening`
- Produces:
  - `flow.SKIP_GUARD = 10`, `flow.IDLE_REPLAY = 3600`
  - `Game(edition, progress=None, *, …, opening: Opening | None = None, play_opening: bool = False)`, 속성 `Game.opening`(제목 화면 로고가 읽는다). `play_opening`이 거짓이면 지금과 똑같이 움직인다(시험·`--start title`·`match`).
  - `Game.show(motion: bool) -> None`: 창이 보였다.
    - 숨김 뒤 처음 보이는 것(맨 처음 포함)이면서 `play_opening`이면, `opening`이 있고 `motion`이 참일 때 오프닝을 시작한다.
    - 아니면 안내가 없을 때 `_title()`이다. 보이는 창에 다시 부르면 아무것도 하지 않는다.
  - `Game.hidden() -> None`: 창이 숨겨졌다. 그때 화면이 `fight`·`paused`·`movelist`가 아니면 다음 `show`에 7.1 규칙을 쓴다.
  - `Game.click() -> None`: 오프닝에서 `clock >= SKIP_GUARD`면 건너뛴다. 다른 화면에서는 아무것도 하지 않는다.
  - `mode == "opening"`이고 `animating`은 참이다.
  - 오프닝이 끝나면(`clock >= opening.length` 또는 건너뛰기) 안내가 남았으면 `notice`, 아니면 `_title()`이다.
  - 제목에서 `IDLE_REPLAY`틱 동안 키가 없으면(`key_down`이 셈을 0으로) `play_opening`·`opening`·마지막 `motion`이 모두 참일 때 다시 튼다.

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
def opened(edition, shipped, **options):
    game, saves = make(edition, opening=shipped, play_opening=True, **options)
    game.show(True)
    return game, saves

def test_first_show_plays_the_opening_then_the_title(edition, shipped):
    game, _ = opened(edition, shipped)
    assert game.mode == "opening" and game.animating
    run(game, 1799); assert game.mode == "opening"
    run(game, 1); assert game.mode == "title" and game.menu_index == 0

@pytest.mark.parametrize("action", ["up", "down", "left", "right", "main_light", "main_heavy", "sub_light", "sub_heavy", "menu", "confirm"])
def test_any_key_skips_after_the_guard_without_reaching_the_menu(edition, shipped, action):
    game, _ = opened(edition, shipped)
    run(game, flow.SKIP_GUARD - 1); press(game, action); assert game.mode == "opening"
    run(game, 1); press(game, action)
    assert game.mode == "title" and game.pick is None and game.menu_index == 0       # 누른 키가 '대회 시작'을 고르지 않는다

def test_click_skips_after_the_guard(edition, shipped): ...      # 9틱 click → 그대로, 10틱 click → title

def test_title_replays_after_a_quiet_minute(edition, shipped):
    game, _ = opened(edition, shipped); press_after_guard(game, "confirm")
    run(game, flow.IDLE_REPLAY - 1); press(game, "down"); run(game, flow.IDLE_REPLAY - 1)
    assert game.mode == "title"
    run(game, 1); assert game.mode == "opening"

@pytest.mark.parametrize("where", ["title", "pick", "versus", "result", "opening"])
def test_hiding_outside_a_bout_replays_the_opening_on_the_next_show(edition, shipped, where): ...  # 그 화면까지 간 뒤 hidden() → show(True) → opening, 끝나면 title(팀 짜기 중이던 pick은 None)

@pytest.mark.parametrize("where", ["fight", "paused", "movelist"])
def test_hiding_in_a_bout_comes_back_to_the_pause_menu(edition, shipped, where): ...   # lose_focus() → hidden() → show(True) → paused, 판 그대로

def test_motion_off_at_a_later_show_goes_to_the_title(edition, shipped):            # Review Focus 5
    game, _ = opened(edition, shipped); press_after_guard(game, "confirm"); press(game, "main_light")   # 팀 짜기
    game.hidden(); game.show(False)
    assert game.mode == "title"
    run(game, flow.IDLE_REPLAY + 1); assert game.mode == "title"                    # 끔이면 다시 틀지 않는다

def test_skipping_lands_on_a_pending_notice(edition, shipped):                      # Review Focus 4
    game, _ = opened(edition, shipped, notice=labels.NOTICE_NEWER)
    assert game.mode == "opening"
    press_after_guard(game, "confirm")
    assert game.mode == "notice" and game.notice == labels.NOTICE_NEWER

def test_without_play_opening_nothing_changes(edition, shipped):
    game, _ = make(edition, opening=shipped)
    game.show(True); game.hidden(); game.show(True)
    assert game.mode == "title"
```

- [ ] **Step 2: 시험이 실패하는지 본다**

Run: `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe -m pytest tests/test_ministry_fighter_flow.py -q`
Expected: 새 시험 FAIL, 이전 48개는 PASS

- [ ] **Step 3: `flow.Game`에 오프닝 화면을 더한다**

`_key_opening`·`_start_opening`·`_end_opening`을 두고, `tick`에서 오프닝 끝과 제목의 무입력 셈을 본다. `_go`는 무입력 셈을 0으로 한다.

- [ ] **Step 4: 시험이 통과하는지 본다**

Run: `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe -m pytest tests/test_ministry_fighter_flow.py -q`
Expected: PASS

- [ ] **Step 5: 커밋**

```bash
git add ministry_fighter/flow.py tests/test_ministry_fighter_flow.py
git commit -m "feat(정부대전): 오프닝 화면·건너뛰기·다시 틀기·숨김 규칙"
```

### Task 6: 창·제목 로고·미리보기

**Files:**
- Modify: `ministry_fighter/window.py`
  - `start` 기본값을 `"opening"`으로, 선택지를 `opening`·`title`·`match`로
  - `_load`가 오프닝을 읽는다
  - `showEvent`에서 `game.show(self._motion)`, `hideEvent`에서 `cancel_work()` 뒤 `game.hidden()`
  - `_View.mousePressEvent` → `owner.click()`
- Modify: `ministry_fighter/render.py`(`GamePainter.frame`의 `opening` 화면: `Stage`·흔들림·`forget_opening`)
- Modify: `ministry_fighter/screens.py`(`_title`: `game.opening`이 있으면 로고 그림, 없으면 지금 글자)
- Modify: `tools/dev_ministry_fighter_preview.py`(`STARTS = ("opening", "title", "match")`, 기본 `opening`)
- Test: `tests/test_ministry_fighter_window.py`, `tests/test_ministry_fighter_screens.py`, `tests/test_ministry_fighter_render.py`, `tests/test_ministry_fighter_tools.py`

**Interfaces:**
- Consumes: 과제 2 `load_opening`, 과제 3 `GamePainter(edition, opening)`, 과제 4 `scene`·`LOGO_BOX`·`YEAR_BOX`, 과제 5 `Game.show`·`hidden`·`click`
- Produces:
  - `MinistryFighterWindow(…, start="opening")`
  - `MinistryFighterWindow.click() -> None`: WindowActivate 뒤 `ACTIVATE_GRACE = 0.25`초 안의 누름은 활성화 클릭으로 보고 넘기지 않는다(`time.perf_counter`).

바뀌는 기존 시험(기본 창 = 오프닝부터):
- `test_real_window_follows_the_main_window`: 첫 `mode`는 `"opening"`이다. `SKIP_GUARD`틱 뒤 `confirm`을 누르면 `"title"`이고, 그 뒤 흐름은 지금과 같다. 숨겼다 열면 `paused`는 그대로다.
- `test_the_game_writes_only_its_own_folder`: `shown` 뒤 `past_opening(win)`(`advance(SKIP_GUARD)` + `tap(win, "confirm")`)
- `test_preview_defaults…`(`tests/test_ministry_fighter_tools.py:184`): 기본 `start`는 `"opening"`이다.

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
def test_the_shipped_window_opens_with_the_opening(make, tmp_path):
    win = shown(make(start="opening", save_folder=tmp_path / "save"))
    assert win.mode == "opening" and win.timer.isActive() and not win.frame_image().isNull()
    past_opening(win); assert win.mode == "title"

def test_showing_a_visible_window_again_keeps_the_opening_going(make, tmp_path):      # Review Focus 1
    win = shown(make(start="opening", save_folder=tmp_path / "save"))
    win.advance(100)
    win.show_near(QRect(0, 0, 10, 10), BIG)
    assert win.mode == "opening" and win.game.clock == 100

def test_hiding_and_reopening_replays_the_opening(make, tmp_path): ...       # 제목에서 hide → show → opening, 대전에서 hide → show → paused

def test_activation_click_does_not_skip_but_a_later_click_does(make, tmp_path, monkeypatch): ...
    # WindowActivate 직후 view에 왼쪽 누름 → opening 그대로, perf_counter를 0.3초 뒤로 → 누름 → title

def test_a_broken_opening_opens_at_the_text_title(make, tmp_path, caplog):            # Review Focus 3
    copy = _copy_data(tmp_path); (copy / "2026" / "opening" / "bosses.png").write_bytes(b"not a png")
    with caplog.at_level(logging.ERROR, logger="app_error"):
        win = shown(make(start="opening", content_folder=copy, save_folder=tmp_path / "save"))
    assert win.mode == "title" and "정부대전 오프닝 자료 오류" in caplog.text
    assert labels.GAME_NAME in _texts(screens.layers(win.game))                       # 로고 대신 글자 제목

def test_motion_off_window_starts_at_the_title(make, tmp_path, monkeypatch):
    monkeypatch.setattr(w, "motion_allowed", lambda: False)
    assert shown(make(start="opening", save_folder=tmp_path / "save")).mode == "title"
```

```python
# tests/test_ministry_fighter_screens.py
def test_title_uses_the_logo_pictures_when_the_opening_is_there(edition, shipped):
    game = Game(edition, opening=shipped)
    pictures = {p.name: (p.x, p.y, p.w, p.h) for layout in screens.layers(game) for p in layout.pictures}
    assert pictures["logo_title"] == screens.LOGO_BOX and pictures["logo_year"] == screens.YEAR_BOX
    assert labels.GAME_NAME not in _words(screens.layers(game))
```

```python
# tests/test_ministry_fighter_render.py
def test_opening_frames_paint_at_every_scene(qapp, edition, shipped):
    painter, game = render.GamePainter(edition, shipped), _opening_game(edition, shipped)
    for tick in (0, 240, 320, 1000, 1150, 1206, 1400, 1620, 1799):
        game.clock = tick
        assert not painter.frame(game, 3).isNull()

def test_picture_cache_does_not_grow_with_scale_changes(qapp, edition, shipped):   # Review Focus 2
    painter, game = render.GamePainter(edition, shipped), _opening_game(edition, shipped)
    for k in (3, 6, 3):
        for tick in range(0, 1800, 7):
            game.clock = tick
            painter.frame(game, k)
    assert painter.picture_cache_size() <= 2 * len(opening.PICTURES) + 40

# _opening_game: Game(edition, opening=shipped, play_opening=True)에 show(True)를 부른 것
# shipped: opening.load_opening(DATA, edition)(모듈 범위 fixture)
```

- [ ] **Step 2: 시험이 실패하는지 본다**

Run: `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe -m pytest tests/test_ministry_fighter_window.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_tools.py -q`
Expected: 새 시험과 위 기존 시험 셋 FAIL

- [ ] **Step 3: 창·그리기·제목·미리보기를 잇고 기존 시험 셋을 고친다**

- [ ] **Step 4: 시험이 통과하는지 본다**

Run: Step 2와 같은 명령
Expected: PASS

- [ ] **Step 5: 손으로 켜 본다**

Run: `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe tools\dev_ministry_fighter_preview.py`
Expected: 임시 그림으로 30초 오프닝 → 제목(로고 임시 그림). 키를 누르면 제목으로 간다. X로 닫았다 다시 켠 미리보기도 오프닝부터 나온다.

- [ ] **Step 6: 커밋**

```bash
git add ministry_fighter/window.py ministry_fighter/render.py ministry_fighter/screens.py tools/dev_ministry_fighter_preview.py tests/test_ministry_fighter_window.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_tools.py
git commit -m "feat(정부대전): 창을 열면 오프닝, 제목 화면 로고"
```

### Task 7: Codex 그림 열넷 (승인 관문 1)

과제 2 뒤에 시작해 과제 3~6과 함께 진행할 수 있다(Codex는 백그라운드). 사용자에게 장수와 한도(약 20~28%)는 이미 알렸다.

**Files:**
- Create: `tools/ministry_fighter_art/opening_prompt.md`(요청서 틀)
- Modify: `tools/dev_ministry_fighter_opening_art.py`
  - `prepare(source: Path, out: Path, name: str) -> Path`: 오려 낼 그림이면 #FF00FF를 투명으로 바꾸고, `SIZES[name]` 안에 비율을 지켜 줄이고, 256색으로 줄인다.
  - `contact(folder: Path, out: Path) -> Path`: 열넷 모아 보기
  - `main`
- Create: 메인 작업 폴더 `output/design/ministry-fighter-opening/<이름>/`(`codex_prompt.md`, 원본, `manifest.json`), 추적하지 않음
- Modify: `ministry_fighter/data/2026/opening/<이름>.png`(임시 그림을 바꿈)
- Test: `tests/test_ministry_fighter_tools.py`

**Interfaces:**
- Consumes: 과제 2 `SIZES`·`PICTURES`
- Produces:
  - 게임 자료 그림 열넷(이름·형태는 과제 2 그대로)
  - `KEYED = {"logo_title", "logo_year", "bosses", "burst", "speed", "wind", "spirit", "versus", "ink", "sparkle"}`: 오려 낸 그림
  - 나머지 넷(`hall`·`eyes_climate`·`eyes_defense`·`clash`)은 꽉 찬 그림이다.

요청서 틀에 넣을 것:
- README 규칙 1~6. 등장 캐릭터마다 `-i tools/ministry_fighter_art/reference/<id>.png`를 붙이고, 기준 문장 "Keep each fighter exactly as in the attached reference illustration: same outfit, colors, hair, gear, eyewear, gender and age"를 넣는다.
- 품질 기준으로 `arena_prompt.md`가 쓰는 `quality_reference.png`를 붙인다.
- 오려 낸 그림은 바탕 순수 #FF00FF, 또렷한 윤곽, 은은한 빛·번짐 없음.
- 글자는 `logo_title`("정부대전")·`logo_year`("2026")·`versus`("VS")에만 넣는다. 그 밖에는 글자·숫자·상징을 넣지 않는다.
- 특정 게임 로고와 닮지 않게 한다.
- `bosses`는 기준 그림 없이 그린다. 알아볼 수 없는 큰 그림자 둘이고, 눈빛은 왼쪽 금빛·오른쪽 붉은빛이다.

그리기:
- Codex 실행 방식은 작업 기록 '무대 다시 그리기' 절과 같다(설정 gpt-6.1-sol·medium).
- 한 장당 다시 그리기는 한 번까지 묻지 않고 한다.
- `logo_title`·`logo_year`는 글자를 Read로 보고 확인한다. 두 번 다 틀리면 장식만 그리게 하고, 글자는 Pretendard ExtraBold(`fonts/Pretendard-ExtraBold.ttf`)로 얹는 `compose_logo(ornament: Path, words: str, out: Path) -> Path`를 이 도구에 더한다.

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
def test_prepare_keys_out_magenta_and_fits_the_size(tmp_path):
    source = _magenta_source(tmp_path, (2000, 900))               # 가운데 흰 별, 나머지 #FF00FF
    made = opening_art.prepare(source, tmp_path / "out", "burst")
    with Image.open(made) as image:
        rgba = image.convert("RGBA")
        assert rgba.width <= 768 and rgba.height <= 768 and rgba.getpixel((0, 0))[3] == 0
        assert rgba.getpixel((rgba.width // 2, rgba.height // 2))[3] == 255

def test_prepare_keeps_full_frame_pictures_opaque(tmp_path): ...   # clash: 알파가 모두 255, 크기 1344×756 이하

def test_opening_pictures_stay_under_five_megabytes():
    assert sum(path.stat().st_size for path in (DATA / "2026" / "opening").glob("*.png")) <= 5 * 1024 * 1024
```

- [ ] **Step 2: 시험이 실패하는지 본다**

Run: `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe -m pytest tests/test_ministry_fighter_tools.py -k prepare -q`
Expected: FAIL

- [ ] **Step 3: `prepare`·`contact`와 요청서 틀을 쓰고, 열넷을 Codex로 그린다**

원본 SHA-256을 `manifest.json`에 적는다.

- [ ] **Step 4: 게임 자료로 바꾸고 시험을 돌린다**

Run: `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe -m pytest tests/test_ministry_fighter_tools.py tests/test_ministry_fighter_opening.py -q`
Expected: PASS. `data/2026/opening/`의 합이 5MB 이하인지 본다.

- [ ] **Step 5: 승인 관문 1 — 모아 보기를 보낸다**

`contact` 결과를 SendUserFile로 보내고, 그림마다 고칠 것을 묻는다. 고칠 그림만 다시 그린다. **승인 전에는 커밋하지 않는다**(임시 그림 커밋은 과제 2에 있다).

- [ ] **Step 6: 커밋**

```bash
git add tools/ministry_fighter_art/opening_prompt.md tools/dev_ministry_fighter_opening_art.py ministry_fighter/data/2026/opening tests/test_ministry_fighter_tools.py
git commit -m "feat(정부대전): 오프닝 그림 열넷(Codex)"
```

### Task 8: 녹화·확인판·번쩍임 (승인 관문 2)

**Files:**
- Modify: `tools/dev_ministry_fighter_reel.py`
  - `--opening`: 30초 게임 화면을 장으로 쓰고, `--ffmpeg`가 있으면 MP4로 만든다.
  - `--time`: 배율 6 가장 느린 틱 ms를 출력한다.
  - 함수 `write_opening(out: Path, k: int = 4) -> Path`, `opening_paint_times(k: int = 6) -> list[float]`
- Modify(추적 안 함): 작업 폴더 `output/design/ministry-fighter-20261113/web/`의 `glue.py`(`_layout`이 `pictures`를, 스냅숏이 `opening` 화면의 무대·흔들림을 낸다), `template.html`(그림 층: 변환·투명도·자르기, 오프닝 그림 읽기), `build_web.py`(`data/2026/opening` 묶기)
- Test: `tests/test_ministry_fighter_tools.py`, `tests/test_ministry_fighter_render.py`

**Interfaces:**
- Consumes: 과제 1~7 모두
- Produces: `output/design/ministry-fighter-opening/video/opening.mp4`(메인 작업 폴더), 다시 묶은 확인판

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
# tests/test_ministry_fighter_render.py
def test_opening_flashes_at_most_three_times_a_second(qapp, edition, shipped):
    painter, game = render.GamePainter(edition, shipped), _opening_game(edition, shipped)
    light = []
    for tick in range(1800):
        game.clock = tick
        light.append(_relative_luminance(painter.frame(game, 1)))             # 224×126 평균(sRGB → 상대 휘도)
    assert max(_flashes_in(light[start:start + 60]) for start in range(0, 1800 - 60)) <= 3
    # _flashes_in: 이웃 극값의 차가 0.1 이상이고 어두운 쪽이 0.8 미만인 반대 방향 변화 한 쌍을 번쩍 하나로 센다

# tests/test_ministry_fighter_tools.py
def test_reel_writes_the_opening_frames(tmp_path):
    frames = reel.write_opening(tmp_path, k=1)
    assert len(list(frames.glob("*.png"))) == 1800 // reel.OPENING_STEP
```

- [ ] **Step 2: 시험이 실패하는지 본다**

Run: `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe -m pytest tests/test_ministry_fighter_render.py -k flashes tests/test_ministry_fighter_tools.py -k opening -q`
Expected: FAIL

- [ ] **Step 3: 녹화 선택지를 만들고, 번쩍임이 넘치면 장면 값을 고친다**

- [ ] **Step 4: 시험을 돌리고 그리기 시간을 잰다**

Run: 위 명령, 그리고 `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe tools\dev_ministry_fighter_reel.py --opening --time --out <메인>/output/design/ministry-fighter-opening/video`
Expected: PASS. 가장 느린 틱이 16ms 안이어야 한다. 넘치면 과제 3의 줄인 그림 다시 쓰기를 고치고 다시 잰다. 잰 값은 작업 기록에 적는다.

- [ ] **Step 5: 승인 관문 2 — MP4와 확인판을 보낸다**

`--opening --ffmpeg <ffmpeg 경로>`로 만든 MP4와 다시 묶은 확인판(헤드리스 Chrome으로 오프닝 → 제목까지 확인)을 SendUserFile로 보낸다. 시각·연출·열 명의 가안 대표색을 묻고, 의견대로 `opening.json`·장면 값을 고친 뒤 다시 보낸다.

- [ ] **Step 6: 커밋**

```bash
git add tools/dev_ministry_fighter_reel.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_tools.py ministry_fighter
git commit -m "feat(정부대전): 오프닝 녹화·번쩍임 시험"
```

### Task 9: 기록·검토·묶음 끝 검사

**Files:**
- Modify: `docs/work/2026-11-13-ministry-fighter.md`(새 절 '오프닝': 결정, 그림 출처·해시, 잰 값(자료 크기·그리기 시간), 계획과 달라진 판단, 미룬 지적)
- Modify: `docs/superpowers/specs/2026-11-15-ministry-fighter-opening-design.md`(상태 줄)
- Modify: `docs/superpowers/plans/2026-11-14-ministry-fighter-stage4-batch3.md`(과제 3 '대표색 정하기'를 '오프닝 가안을 확인하고 필요하면 고치기, 바꾸면 `opening.json`도'로 바꾸고, 일러스트는 `art/`에 이미 있음)
- Modify: 이 계획의 상태 줄

- [ ] **Step 1: 다른 AI의 코드 검토를 받는다**

새 문맥의 검토자에게 이 계획의 BASE(과제 1 시작 때 HEAD)부터 끝까지의 차이, 설계 문서, Review Focus를 준다. 치명·중요는 재현 시험을 먼저 쓰고 고친다. 사소한 것은 작업 기록에 미룬다.

- [ ] **Step 2: 묶음 끝 quick을 돌린다**

Run: `.\.venv\Scripts\python.exe tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py`(메인 `.venv`, 작업 폴더 루트)
Expected: 실패 0. 실행 ID와 `summary.md`를 작업 기록에 적는다.

- [ ] **Step 3: 커밋**

```bash
git add docs
git commit -m "docs: 정부대전 오프닝 작업 기록"
```
