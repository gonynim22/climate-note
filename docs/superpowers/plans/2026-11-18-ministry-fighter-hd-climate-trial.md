# 정부대전 기후부 128픽셀 도트 시험 교체 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Codex로 다시 그린 기후부 128픽셀 동작 시트를 `--hd`로 켰을 때 대전 화면에 그리고, 그 모습을 영상·사진으로 만들어 사용자에게 보낸다.

**Architecture:** 새 시트는 `data/2026/sprites_hd/`에 두고(`dot_scale: 3` = 새 그림 3화소가 도트 1칸), 대전 장면만 '키운 화면에서 캐릭터 그리기' 경로(`ScenePainter.paint_scaled`)로 그린다. 바닥(무대·그림자)과 위층(탄·효과·상태 표시)은 지금처럼 224×126 도트 판에 그려 키우고, 그 사이에 캐릭터를 키운 화면 크기로 끼워 넣는다. `--hd`를 주지 않거나 판에 새 시트가 있는 캐릭터가 없으면 지금 그림과 화소 하나까지 같다.

**Tech Stack:** Python 3.13, PySide6(QImage·QPainter), pytest·numpy, ffmpeg(영상)

**Spec:** 작업 기록 `docs/work/2026-11-13-ministry-fighter.md`의 '다음 과제: 대전 도트를 128픽셀 새 그림으로 바꾸기' 절(f1875b9)과 아래 '정한 것'. 새 시트 원본은 메인 작업 폴더 `output/design/ministry-fighter-sprite-redraw/climate-motion-128-v1/`(README.md·manifest.json, 검사 742개 통과 `climate-motion-128-20261118-003522`).

## 정한 것 (사용자 승인 대상)

1. **배율**: 새 그림 3화소 = 게임 도트 1칸. 기후부 대기 키가 41칸에서 약 43칸(128 ÷ 3)이 된다. 판정 상자·몸 크기 상수·균형 숫자는 바꾸지 않는다.
2. **켜고 끄기**: 미리보기·영상 도구의 `--hd`로만 켠다. 기후노트 앱 안의 게임과 기본값은 옛 도트 그대로다. 기본값을 바꾸는 일은 이 시험을 사용자가 승인한 뒤의 과제다.
3. **범위**: 대전 장면(물 무대 잠기기 포함)만. 팀 짜기 얼굴 칸·결과 화면 몸 그림 같은 메뉴의 도트, 탄·타격 효과 그림, 브라우저 확인판은 옛 그림 그대로다.
4. **배율 4·5**(화면 125~175%): 새 그림이 1.33배·1.67배라 정수 배가 아니다. 보간 없이(또렷하게, 도트 폭은 고르지 않게) 그리고 사진으로 사용자가 본다. 배율 3(100%)은 1배, 배율 6(200%)은 2배로 정확하다.
5. **보낼 것**: 배율 6(1344×756) 대본 판 영상, 컴퓨터끼리 기후부 대 국방부 영상, 옛·새 위아래 비교 영상(배율 3), 배율 3·4·5·6 같은 장면 사진, 물 무대 사진.

## Global Constraints

- 기본값(`hd=False`)이거나 판에 `sheet_hd`가 있는 캐릭터가 없으면 `paint_scaled` 결과는 `upscale(paint(...), k)`와 화소 하나까지 같다.
- 시험 원본 폴더 `climate-motion-128-v1/`(다른 세션의 작업)은 읽기만 한다. `climate.png`는 바이트 그대로 복사한다(sha256 `fab1bd351928cf946b4f5fe4d2e0087b26a981ce8f6f212af2354abf8bfbbaf6`).
- 옛 시트 `sprites/climate.*`와 굽기 도구·`--check`는 바꾸지 않는다.
- 새 시트 그림은 쓸 때 읽는다(`HdAtlas`가 첫 그리기 때 한 번). 키운 장을 쌓아 두지 않는다(펼친 시트 한 장 약 41MB 밖의 메모리를 늘리지 않는다).
- 앱 모듈은 `import`만 `ministry_fighter.…`(지금 방식). `bare except`·`random`·이름 끝 `ip` 금지(AGENTS.md).
- 파이썬은 `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`(작업 폴더에 `.venv` 없음). git add는 경로를 적는다(작업 폴더에 다른 세션의 `AGENTS.md`·미추적 기록이 있다).
- 과제마다 그 과제가 바꾼 파일의 시험만 돌리고, 끝에 `quick` 한 번(사용자 결정 2026-11-14 '가볍게').

## Review Focus

1. **배율 4·5에서 발이 땅에서 뜨거나 묻힘** — 정수 배가 아니어도 대기 첫 장의 가장 아래 불투명 줄이 `GROUND_Y·k − 1`에서 ±1화소 안. 과제 2의 시험에 배율 3·4·5·6을 모두 넣는다.
2. **물 무대에서 점프한 새 그림** — 몸이 모두 수면 위면 물 색·물결선이 없다. 과제 3의 물 시험에 점프 경우를 넣는다.
3. **옛 도트 캐릭터가 새 그림 캐릭터 옆에서 달라짐** — 기후부 대 국방부에서 국방부 쪽 화면이 `hd=False` 그림과 같다. 과제 3 시험.
4. **점프한 새 그림이 상태 표시를 가림** — 체력 줄은 몸보다 위 층이다. 과제 3 시험.
5. **새 시트가 없는 판에서 시트를 읽음** — `hd=True`라도 국방부 대 문체부 판은 기후부 시트를 펼치지 않는다. 과제 3 시험.

---

### Task 1: 새 시트 자료와 읽기

**Files:**
- Create: `ministry_fighter/data/2026/sprites_hd/climate.png`, `ministry_fighter/data/2026/sprites_hd/climate.json`
- Modify: `ministry_fighter/content.py` (`Sheet`, `_sheet`, `Character`, `_character`)
- Test: `tests/test_ministry_fighter_content.py`

**Interfaces:**
- Produces: `Sheet.dot_scale: int = 1`(새 그림 몇 화소가 도트 1칸인지), `Character.sheet_hd: Sheet | None = None`.

- [ ] **Step 1: 시험을 쓴다**

```python
def test_climate_has_a_fine_sheet_three_art_pixels_per_dot(edition):
    climate = edition.characters["climate"]
    hd = climate.sheet_hd
    assert hd is not None and hd.dot_scale == 3
    assert (hd.cell, hd.origin, hd.columns) == ((256, 208), (128, 184), 16)
    assert hd.animations == climate.sheet.animations          # 같은 이름·같은 칸 번호
    assert climate.sheet.dot_scale == 1


def test_characters_without_a_fine_sheet_have_none(edition):
    assert [ident for ident, c in edition.fighters.items() if c.sheet_hd is not None] == ["climate"]


def test_fine_sheet_must_match_the_dot_sheet(copy):
    _edit(copy, "sprites_hd/climate.json", lambda data: data["animations"]["idle"].pop())
    assert "도트 시트와 다릅니다" in _problems(copy)


@pytest.mark.parametrize("value", [None, 0, 1, "3"])
def test_fine_sheet_needs_a_dot_scale_of_two_or_more(copy, value):
    def change(data):
        if value is None:
            del data["dot_scale"]
        else:
            data["dot_scale"] = value
    _edit(copy, "sprites_hd/climate.json", change)
    assert "dot_scale" in _problems(copy)
```

- [ ] **Step 2: 실패를 본다**

Run: `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe -m pytest tests/test_ministry_fighter_content.py -q -k "fine_sheet"`
Expected: FAIL(`sheet_hd` 없음)

- [ ] **Step 3: 자료를 놓는다**

`climate.png`는 원본 폴더의 것을 바이트 그대로 복사하고 sha256을 대조한다. `climate.json`은 원본 목록에서 `note`를 빼고 `"dot_scale": 3`을 더한다(`cell`·`origin`·`columns`·`animations`는 그대로, `face`는 넣지 않는다).

- [ ] **Step 4: 읽기를 고친다**

`Sheet`에 `dot_scale: int = 1`. `_sheet`는 목록에 `dot_scale`이 있으면 읽고 없으면 1. `_character`는 `sprites_hd/<id>.json`이 있을 때만 `_sheet(folder / "sprites_hd", identity, REQUIRED_COMMON + ("intro",), problems)`로 읽고 둘을 더 본다: `dot_scale`이 2 이상의 정수가 아니면 `"{id}: sprites_hd/{id}.json: dot_scale은 2 이상의 정수여야 합니다"`, 동작 이름 집합이나 동작마다 장 수가 `sheet`와 다르면 `"{id}: sprites_hd/{id}.json: 동작·장 수가 도트 시트와 다릅니다({이름들})"`. 문제가 있으면 다른 자료 문제와 같이 `ContentError`.

- [ ] **Step 5: 통과를 본다**

Run: `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe -m pytest tests/test_ministry_fighter_content.py -q`
Expected: 모두 PASS

- [ ] **Step 6: 커밋**

```bash
git add ministry_fighter/data/2026/sprites_hd/climate.png ministry_fighter/data/2026/sprites_hd/climate.json ministry_fighter/content.py tests/test_ministry_fighter_content.py
git commit -m "feat: 정부대전 기후부 128픽셀 시트(sprites_hd, 3화소=도트 1칸) 읽기"
```

### Task 2: `HdAtlas` — 새 시트 장을 키운 화면 크기로

**Files:**
- Modify: `ministry_fighter/render.py` (Atlas 아래에 새 클래스)
- Test: `tests/test_ministry_fighter_render.py`

**Interfaces:**
- Consumes: `Character.sheet_hd`, `Sheet.dot_scale`
- Produces:
  - `HdAtlas(sheet: Sheet)` — 그림은 첫 `frame` 때 읽는다. `loaded: bool`.
  - `HdAtlas.origin(facing: int = 1) -> tuple` — 새 그림 화소 기준(`Atlas.origin`과 같은 뒤집기 식).
  - `HdAtlas.frame(anim: str, index: int, facing: int, k: int) -> QImage` — 칸 하나를 `(round(cell_w·k/s), round(cell_h·k/s))`로 보간 없이 키운 장(왼쪽을 보면 뒤집은 장). 쌓아 두지 않는다.
  - `HdAtlas.place(x: int, y: int, facing: int, k: int) -> tuple[int, int]` — 기준점(발)이 도트 `(x, y)`에 오도록 한 장의 왼쪽 위(화면 화소): `(round(x·k − ox·k/s), round(y·k − oy·k/s))`.

- [ ] **Step 1: 시험을 쓴다**

```python
@pytest.mark.parametrize("k", [3, 4, 5, 6])
def test_hd_feet_land_on_the_ground_line(edition, k):
    atlas = render.HdAtlas(edition.characters["climate"].sheet_hd)
    image = rgba_alpha(atlas.frame("idle", 0, 1, k))           # 알파 배열(이 파일의 _alpha 방식)
    _left, top = atlas.place(100, GROUND_Y, 1, k)
    lowest = int(np.flatnonzero(image.any(axis=1))[-1])
    assert abs(top + lowest - (GROUND_Y * k - 1)) <= 1


def test_hd_frame_is_one_to_one_at_three_and_two_by_two_at_six(edition):
    atlas = render.HdAtlas(edition.characters["climate"].sheet_hd)
    small, big = rgb(atlas.frame("idle", 0, 1, 3)), rgb(atlas.frame("idle", 0, 1, 6))
    assert small.shape[:2] == (208, 256) and big.shape[:2] == (416, 512)
    assert np.array_equal(big[::2, ::2], small) and np.array_equal(big[1::2, 1::2], small)


def test_hd_left_facing_is_the_mirror(edition):
    atlas = render.HdAtlas(edition.characters["climate"].sheet_hd)
    assert np.array_equal(rgb(atlas.frame("idle", 0, -1, 3)), rgb(atlas.frame("idle", 0, 1, 3))[:, ::-1])
    assert atlas.place(100, GROUND_Y, -1, 3) == (100 * 3 - (255 - 128), GROUND_Y * 3 - 184)


def test_hd_sheet_is_read_on_first_use(edition):
    atlas = render.HdAtlas(edition.characters["climate"].sheet_hd)
    assert not atlas.loaded
    atlas.frame("idle", 0, 1, 3)
    assert atlas.loaded
```

(`rgba_alpha`는 `rgb`처럼 RGBA8888로 바꿔 알파 채널만 돌려주는 시험 도우미로 이 파일에 둔다.)

- [ ] **Step 2: 실패를 본다** — Run: `...python.exe -m pytest tests/test_ministry_fighter_render.py -q -k hd` / Expected: FAIL(`HdAtlas` 없음)
- [ ] **Step 3: `HdAtlas`를 쓴다** — 칸은 `QImage.copy` → `scaled(w, h, IgnoreAspectRatio, FastTransformation)` → 왼쪽이면 `flipped(Qt.Horizontal)`. 시트는 `ARGB32_Premultiplied`로 한 번 바꿔 둔다.
- [ ] **Step 4: 통과를 본다** — 같은 명령, Expected: PASS
- [ ] **Step 5: 커밋** — `git add ministry_fighter/render.py tests/test_ministry_fighter_render.py` / `feat: 정부대전 새 시트 장을 키운 화면 크기로 꺼내는 HdAtlas`

### Task 3: 대전 장면을 키운 화면에서 그리기 (`paint_scaled`)

**Files:**
- Modify: `ministry_fighter/render.py` (`wade_fighter`, `ScenePainter.__init__`·`paint`·새 `paint_scaled`, `GamePainter.__init__`·`frame`)
- Test: `tests/test_ministry_fighter_render.py`

**Interfaces:**
- Consumes: `HdAtlas`(과제 2)
- Produces:
  - `ScenePainter(edition, *, hd: bool = False)`; `ScenePainter.hd_atlas(ident: str) -> HdAtlas | None`(hd가 아니거나 `sheet_hd`가 없으면 None, 처음 부를 때 만든다).
  - `ScenePainter.paint_scaled(match, k: int, *, marks=None, again=True, final=True, outcome=None, arena=None, motion=True) -> QImage` — k배 장면(상태 표시 글자·일러스트 얼굴은 여전히 `overlay`가 얹는다).
  - `wade_fighter(..., unit: int = 1)` — `frame`·`left`·`top`이 화면 화소이고 도트 하나가 `unit`화소. 물결선 폭은 잠긴 부분을 `unit`분의 1로(보간 없이) 줄여 잰다. `unit=1`이면 지금과 같다.
  - `GamePainter(edition, opening=None, ending=None, *, hd: bool = False)`; `frame()`의 판 화면은 `self.scene.paint_scaled(...)`.

- [ ] **Step 1: 시험을 쓴다**

```python
@pytest.mark.parametrize("k", [3, 6])
def test_paint_scaled_is_the_upscaled_scene_without_hd(painter, game, k):
    assert np.array_equal(rgb(painter.paint_scaled(game, k)), rgb(render.upscale(painter.paint(game), k)))


def test_hd_painter_leaves_matches_without_fine_sheets_alone(edition):
    game = Match(edition.characters["defense"], edition.characters["culture"], intro=False)
    hd = render.ScenePainter(edition, hd=True)
    assert np.array_equal(rgb(hd.paint_scaled(game, 4)), rgb(render.ScenePainter(edition).paint_scaled(game, 4)))
    assert hd.hd_atlas("climate") is None or not hd.hd_atlas("climate").loaded


def test_hd_climate_is_drawn_from_the_fine_sheet_and_defense_is_unchanged(edition):
    game = Match(edition.characters["climate"], edition.characters["defense"], intro=False)
    hd, old = render.ScenePainter(edition, hd=True), render.ScenePainter(edition)
    new, before = rgb(hd.paint_scaled(game, 3)), rgb(old.paint_scaled(game, 3))
    fighter = game.fighters[0]
    atlas = hd.hd_atlas("climate")
    frame = atlas.frame(fighter.anim, fighter.anim_frame, fighter.facing, 3)
    left, top = atlas.place(render.screen_x(game, fighter.x), GROUND_Y - fighter.y // SUB, fighter.facing, 3)
    solid = rgba_alpha(frame) == 255
    drawn = new[top:top + frame.height(), left:left + frame.width()]
    assert np.array_equal(drawn[solid], rgb(frame)[solid])
    mid = (render.screen_x(game, game.fighters[0].x) + render.screen_x(game, game.fighters[1].x)) * 3 // 2
    assert np.array_equal(new[HUD_ROWS * 3:, mid:], before[HUD_ROWS * 3:, mid:])   # 국방부 쪽 절반(상태 표시 아래)


def test_health_bar_stays_above_a_jumping_hd_fighter(edition):
    game = Match(edition.characters["climate"], edition.characters["defense"], intro=False)
    game.fighters[0].y = 70 * SUB                                   # 머리가 체력 줄 위로 올라간다
    image = render.ScenePainter(edition, hd=True).paint_scaled(game, 3)
    row = rgb(image)[hud.BAR_Y * 3 + 1]
    bar = np.all(row == color(hud.BAR_LIGHT), axis=1)
    assert bar[30 * 3:103 * 3].all()
```

물 무대 시험은 이 파일의 `wet_and_dry`를 쓴다.

```python
def test_hd_climate_wades_like_the_dot_climate(qapp, wet_and_dry):
    game = Match(wet_and_dry.characters["climate"], wet_and_dry.characters["defense"], intro=False)
    scene = render.ScenePainter(wet_and_dry, hd=True)
    wet, dry = rgb(scene.paint_scaled(game, 6, arena="wet")), rgb(scene.paint_scaled(game, 6, arena="dry"))
    surface = (GROUND_Y - 4) * 6
    x = render.screen_x(game, game.fighters[0].x) * 6
    assert np.array_equal(wet[HUD_ROWS * 6:surface - 6, x - 90:x + 90], dry[HUD_ROWS * 6:surface - 6, x - 90:x + 90])
    assert np.any(np.all(wet[surface + 6:GROUND_Y * 6, x - 90:x + 90] == color(WATER), axis=2))
    assert np.any(np.all(wet[surface:surface + 6, x - 120:x + 120] == color(RIPPLE), axis=2))


def test_a_jumping_hd_climate_is_not_tinted(qapp, wet_and_dry):
    game = Match(wet_and_dry.characters["climate"], wet_and_dry.characters["defense"], intro=False)
    game.fighters[0].y = 30 * SUB
    scene = render.ScenePainter(wet_and_dry, hd=True)
    x = render.screen_x(game, game.fighters[0].x) * 6
    wet = rgb(scene.paint_scaled(game, 6, arena="wet"))[:, x - 90:x + 90]
    assert not np.any(np.all(wet == color(WATER), axis=2)) and not np.any(np.all(wet == color(RIPPLE), axis=2))


@pytest.mark.parametrize("k", [3, 6])
def test_wade_in_screen_pixels_matches_the_upscaled_dot_wade(qapp, wet_and_dry, k):
    """unit=k로 키운 화면에 그린 옛 도트 잠기기 = 도트 판에 그린 잠기기를 k배 한 것."""
    wade = wet_and_dry.arenas["wet"].wade
    atlas = render.Atlas(wet_and_dry.characters["defense"].sheet)
    left, top = 100, GROUND_Y - atlas.sheet.origin[1]
    small = _ground(VIEW_W, VIEW_H)
    big = _ground(VIEW_W * k, VIEW_H * k)
    _with_painter(small, lambda p: render.wade_fighter(p, atlas.frame("idle", 0), left, top, wade, tick=10, motion=True))
    _with_painter(big, lambda p: render.wade_fighter(p, atlas.scaled("idle", 0, 1, k), left * k, top * k, wade,
                                                     tick=10, motion=True, unit=k))
    assert np.array_equal(rgb(big), rgb(render.upscale(small, k)))
```

(`_ground(w, h)`은 `GROUND` 색으로 채운 `RGB32` 판, `_with_painter(image, draw)`는 `QPainter`를 열어 `draw`를 부르고 닫는 시험 도우미로 이 파일에 둔다.)

- [ ] **Step 2: 실패를 본다** — Run: `...python.exe -m pytest tests/test_ministry_fighter_render.py -q -k "paint_scaled or hd or wade"` / Expected: FAIL
- [ ] **Step 3: `wade_fighter`에 `unit`을 더한다** — 수면 `(GROUND_Y − depth)·unit`, 물결선 길이·두께·옆 꼬리·`pulse`는 `unit`배, 잠긴 몸 폭은 `under`를 `unit`분의 1로 줄인 장에서 잰다.
- [ ] **Step 4: `paint`를 셋으로 나눈다** — `_paint_ground(painter, match, camera, backdrop)`(무대·번쩍임 어둡게·그림자), 캐릭터, `_paint_top(painter, match, camera, marks, again, final, outcome, motion)`(탄·효과·상태 표시). `paint()`는 셋을 차례로 부르고 결과는 지금과 같다. 공격하는 쪽을 앞에 두는 순서는 `_order(match)` 하나로 둘 다 쓴다.
- [ ] **Step 5: `paint_scaled`를 쓴다** — 판의 두 캐릭터 모두 `hd_atlas`가 None이면 `upscale(self.paint(...), k)`. 아니면 ① 바닥을 `RGB32` 작은 판에 그려 k배 ② 그 위에 `_order` 순서로 캐릭터: 새 시트면 `HdAtlas.frame`·`place`, 옛 도트면 `Atlas.scaled(..., k)`를 `((x//SUB − camera − ox)·k, (GROUND_Y − y//SUB − oy)·k)`에. 물 무대면 둘 다 `wade_fighter(..., unit=k)` ③ 위층을 투명 `ARGB32_Premultiplied` 작은 판에 그려 k배로 얹는다. 새 판이면 지금처럼 그 판에 없는 캐릭터의 키운 장을 버린다.
- [ ] **Step 6: `GamePainter`에 `hd`를 넘기고 판 화면을 `paint_scaled`로 바꾼다.**
- [ ] **Step 7: 통과를 본다** — Run: `...python.exe -m pytest tests/test_ministry_fighter_render.py -q` / Expected: 모두 PASS
- [ ] **Step 8: 커밋** — `git add ministry_fighter/render.py tests/test_ministry_fighter_render.py` / `feat: 정부대전 대전 장면을 키운 화면에서 그리는 paint_scaled(--hd 기후부)`

### Task 4: 미리보기·영상 도구에 `--hd`

**Files:**
- Modify: `ministry_fighter/window.py` (`MinistryFighterWindow.__init__`의 `hd`), `tools/dev_ministry_fighter_preview.py`, `tools/dev_ministry_fighter_reel.py` (`build_parser`, `write_match`, `write_arenas`, `main`)
- Test: `tests/test_ministry_fighter_tools.py`

**Interfaces:**
- Consumes: `GamePainter(..., hd=)`, `ScenePainter(..., hd=)`, `paint_scaled`(과제 3)
- Produces: 미리보기 `--hd`; 영상 `--hd`, `--zoom N`(`--match`·`--arenas`, 기본 `MATCH_ZOOM` 4), `--match --time`(판을 그리는 데 걸린 시간의 가장 느린 값과 95번째 백분위를 찍는다); `write_match(out, seconds=None, cpu=None, left="climate", right="climate", seed=0, arena=None, *, hd=False, zoom=MATCH_ZOOM) -> Path`.

- [ ] **Step 1: 시험을 쓴다**

```python
def test_reel_records_an_hd_match_at_zoom_six(tmp_path, qapp):
    folder = reel.write_match(tmp_path, seconds=1, hd=True, zoom=6)
    frames = sorted(folder.glob("*.png"))
    assert len(frames) == reel.MATCH_FPS
    image = QImage(str(frames[0]))
    assert (image.width(), image.height()) == (VIEW_W * 6, VIEW_H * 6)


def test_reel_and_preview_accept_hd():
    args = reel.build_parser().parse_args(["--match", "--hd", "--zoom", "6", "--time", "--out", "x"])
    assert args.hd and args.zoom == 6 and args.time
```

미리보기 도구에 이미 `--check-only` 시험이 있으면 같은 방식으로 `--hd`가 창 인자로 넘어가는지 하나 더한다.

- [ ] **Step 2: 실패를 본다** — Run: `...python.exe -m pytest tests/test_ministry_fighter_tools.py -q -k "hd"` / Expected: FAIL
- [ ] **Step 3: 고친다** — `write_match`·`write_arenas`는 `render.ScenePainter(edition, hd=hd)`와 `painter.paint_scaled(match, zoom, arena=arena)` 뒤 `overlay(brush, match, zoom)`. `--time`은 녹화 없이 같은 판을 돌리며 `paint_scaled`+`overlay`에 걸린 시간을 잰다(기존 `opening_paint_times` 방식).
- [ ] **Step 4: 통과를 본다** — `...python.exe -m pytest tests/test_ministry_fighter_tools.py -q` / Expected: PASS
- [ ] **Step 5: 커밋** — `git add ministry_fighter/window.py tools/dev_ministry_fighter_preview.py tools/dev_ministry_fighter_reel.py tests/test_ministry_fighter_tools.py` / `feat: 정부대전 미리보기·영상 도구 --hd·--zoom·--match --time`

### Task 5: 영상·사진·시간·검증·기록

**Files:**
- Create(추적 안 함): `D:\04_Project\GC\MyDesktopCalendar\output\design\ministry-fighter-hd-20261118\`
- Modify: `docs/work/2026-11-13-ministry-fighter.md`('다음 과제' 절 아래 '기후부 128 시험 교체' 결과)

FFMPEG = `D:\04_Project\GC\MyDesktopCalendar\output\design\showreel-20261013\tools\node_modules\ffmpeg-static\ffmpeg.exe`, OUT = 위 폴더.

- [ ] **Step 1: 시간을 잰다** — `...python.exe tools/dev_ministry_fighter_reel.py --match --hd --zoom 6 --time --out <OUT>/time` / Expected: 가장 느린 값 16.7ms 아래(지금 기록: 배율 6 최악 11.5ms). 넘으면 멈추고 사용자에게 숫자를 보인다.
- [ ] **Step 2: 영상 둘** — `--match --hd --zoom 6 --out <OUT>/script --ffmpeg <FFMPEG>`(대본 판), `--match --hd --zoom 6 --cpu normal --left climate --right defense --seed 0 --out <OUT>/cpu --ffmpeg <FFMPEG>`. Expected: 각 `match.mp4`.
- [ ] **Step 3: 옛·새 비교 영상** — 대본 판을 `--zoom 3`(옛)·`--hd --zoom 3`(새)로 `<OUT>/old`·`<OUT>/new`에 쓰고, ffmpeg `-filter_complex vstack`으로 `<OUT>/compare.mp4`(672×756, 위 옛·아래 새).
- [ ] **Step 4: 사진** — `--hd --seconds 2`를 배율 3·4·5·6으로 쓰고 같은 번호의 장을 `<OUT>/stills/zoom-3.png`…`zoom-6.png`로, 물 무대 `--hd --zoom 6 --cpu normal --left climate --right defense --arena river --seconds 8`의 기후부가 서 있는 장을 `<OUT>/stills/river.png`로.
- [ ] **Step 5: 눈으로 본다** — 사진 다섯 장을 직접 열어 발이 땅에 붙는지, 효과·상태 표시가 몸 위에 있는지, 물 잠기기, 배율 4·5의 도트 폭을 확인하고 이상하면 고친 뒤 해당 과제 시험부터 다시.
- [ ] **Step 5a: 판정 대조표(시험 아님, 고치지 않음)** — 기후부의 타격이 있는 동작마다 첫 타격 장에서 타격 상자 세로 범위 안의 가장 앞 불투명 칸을 옛 시트(도트)와 새 시트(새 그림 화소 ÷ 3)로 재어 상자 앞끝과 함께 `<OUT>/reach.md` 표로 쓴다(`tests/test_ministry_fighter_render.py`의 `_drawn_front` 방식, 스크립트는 scratchpad). 앞끝 차이가 3칸을 넘는 동작과, 벽에 붙었을 때 새 그림이 화면(224칸) 밖으로 나가는 동작을 작업 기록에 적는다. 판정·그림은 이 과제에서 고치지 않는다(사용자 확인 뒤).
- [ ] **Step 6: quick** — `...python.exe tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py` / Expected: 실패 0, 실행 ID 기록.
- [ ] **Step 7: 기록·커밋** — 작업 기록에 정한 것·숫자(시간, quick ID)·남은 것(메뉴 도트·효과 그림·확인판·기본값 바꾸기·나머지 21명)을 적고 `git add docs/work/2026-11-13-ministry-fighter.md` / `docs: 정부대전 기후부 128 시험 교체 기록`.
- [ ] **Step 8: 보낸다** — `script/match.mp4`·`cpu/match.mp4`·`compare.mp4`·`stills/` 다섯 장을 SendUserFile. 사용자에게 물을 것: 새 그림이 게임 안에서 괜찮은지, 배율 4·5의 도트 폭, 기본값으로 바꿀지.
- [ ] **Step 9: 코드 검토** — 묶음 끝 다른 모델 검토 한 번(사용자가 빼자고 하면 뺀다). 중요 지적을 고치면 바뀐 파일 시험과 quick을 다시.
