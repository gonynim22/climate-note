# 정부대전 손질 1묶음(시작 글·결과 글·무대 도트) 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 판 시작에 READY → FIGHT!, 판 끝에 C안 결과 그림(큰 금속 글자 + 결재 도장 + 재치 글)을 띄우고, 강가 무대의 떠 있는 물 조각을 지운다.

**Architecture:** 개발 도구가 큰 글자·도장을 도트 크기 PNG로 구워 `ministry_fighter/data/banners/`에 둔다. Qt 없는 `hud.Hud.layout`이 언제 어떤 그림을 어디에 둘지(`Picture`, 'banner:<이름>')를 내고, `render.ScenePainter.overlay`가 그 그림을 배율 k로 보간 없이 그린 뒤 글자를 얹는다. 앱 창(GamePainter)·녹화 도구·브라우저 확인판이 같은 목록을 그린다.

**Tech Stack:** Python 3.13, PySide6(QPainter), Pillow·numpy(개발 도구·시험만), pytest.

**Spec:** [docs/superpowers/specs/2026-11-17-ministry-fighter-polish-easy-design.md](../specs/2026-11-17-ministry-fighter-polish-easy-design.md)

## Global Constraints

- 작업 폴더 `.claude/worktrees/ministry-fighter`(브랜치 `ministry-fighter`), Python은 `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`(작업 폴더에 `.venv` 없음). 아래 `PY`는 이 경로다.
- 대전 규칙·시간은 바꾸지 않는다: 등장 90틱, 판 45초(`ROUND_TICKS` 2700), 판 사이 `ROUND_GAP`, 입력을 받는 시점 그대로. 균형 시험·`cpu.py`를 건드리지 않는다.
- 문구(그대로): 이김 `승인되었습니다`, 짐 `반려당하셨습니다`, 무승부 `재검토 바랍니다`, 시간 끝 `기한 만료`. 큰 글자 `READY`·`FIGHT!`·`K.O.`·`VICTORY`·`DEFEAT`·`DRAW`, 도장 `승인`(파랑)·`반려`(빨강)·`보류`(회색).
- 도장은 사무실 고무도장(둥근 네모 테두리 두 겹 + 두 글자)만. 기관 이름·문양·관인 모양 금지(게임 설계 2절).
- 결과 그림은 상태 표시(체력 줄·얼굴 칸·이름판 y<25, 기력 줄 y>112)를 가리지 않는다.
- Windows '애니메이션 효과' 끔(`motion=False`)에서 도장은 움직이지 않는다.
- 앱 코드(`ministry_fighter/`)는 `random`·`ssl`·`hashlib.pbkdf2_hmac`을 쓰지 않는다(AGENTS 보안 코딩). 개발 도구는 `build.spec`·`build_app.py`에 넣지 않는다.
- 검증은 '가볍게'(사용자 결정 2026-11-14): 과제마다 바꾼 파일의 시험만, 끝에 `PY tools/verify.py quick --tests <관련 파일>` 한 번. full은 main에 합치기 전에.
- 커밋 꼬리: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. push·main 병합 없음.

## Review Focus

1. **3대3 겨루기 중간 판**(한 명만 쓰러짐, 또는 둘 다 쓰러졌지만 양 팀에 사람이 남음): '반려당하셨습니다'·도장이 뜨면 안 된다. KO면 `K.O.`만, 시간 끝이면 `기한 만료` 글만 → 과제 3 시험 `test_mid_bout_round_shows_only_ko_or_time`.
2. **3대1 보스전의 마지막 판**: 보스가 지거나 내 셋이 다 진 판은 겨루기 끝이므로 결과 그림이 뜬다 → 과제 3 시험 `test_scene_options_final_follows_bout_decided`(보스 상태 포함).
3. **도장이 내려앉기 전에 자유 대전을 'Z: 다시 겨루기'로 새로 시작**: 새 판에 앞 판의 도장·FIGHT!가 남지 않는다 → 과제 3 시험 `test_new_match_starts_clean`.
4. **멈춤·기술표 화면이 결과·READY 위에 열릴 때**: 멈춤 판이 그림 위에 오고 글이 읽힌다(층 순서) → 과제 4 시험 `test_pause_menu_is_painted_over_banners`.
5. **작은 화면(배율 2)·큰 화면(배율 5·6)**: 그림이 화면 밖으로 나가지 않고 보간 없이 정수배로 그려진다 → 과제 4 시험 `test_overlay_banner_is_crisp_at_every_scale`.

---

### Task 1: 큰 글자·도장 그림 굽기 도구

**Files:**
- Create: `tools/dev_ministry_fighter_banners.py`
- Create: `ministry_fighter/data/banners/*.png`(아래 열두 장)
- Test: `tests/test_ministry_fighter_tools.py`

**Interfaces:**
- Produces: `SPECS: dict[str, tuple]`(이름 → 굽는 법), `bake(font: Path) -> dict[str, PIL.Image.Image]`, `main(argv=None) -> int`(`--check`면 저장된 그림과 화소가 다르거나 빠지거나 남는 파일이 있을 때 이름을 찍고 1, `--out DIR` 기본 `ministry_fighter/data/banners`). 그림 이름: `ready`·`fight`·`ko`·`victory`·`defeat`·`draw`(큰 글자, 글꼴 32), `victory_small`·`defeat_small`·`draw_small`(결과 판용, 글꼴 16), `stamp_approve`·`stamp_reject`·`stamp_hold`(도장, 글자 글꼴 16, −16도로 돌려 굽는다).

- [ ] **Step 1: 시험 쓰기**

```python
from tools import dev_ministry_fighter_banners as banners

def test_committed_banners_are_what_the_tool_bakes(capsys):
    assert banners.main(["--check"]) == 0, capsys.readouterr().out

def test_banner_check_reports_a_changed_picture(tmp_path, capsys):
    shutil.copytree(ROOT / "ministry_fighter" / "data" / "banners", tmp_path / "b")
    (tmp_path / "b" / "ko.png").unlink()
    assert banners.main(["--check", "--out", str(tmp_path / "b")]) == 1
    assert "ko" in capsys.readouterr().out

def test_banner_sizes_fit_the_screen_and_the_result_panel():
    from PIL import Image
    folder = ROOT / "ministry_fighter" / "data" / "banners"
    assert {p.stem for p in folder.glob("*.png")} == set(banners.SPECS)
    for name in banners.SPECS:
        w, h = Image.open(folder / f"{name}.png").size
        if name.endswith("_small"):
            assert w <= 108 and h <= 22, name          # 결과 판(짐 112칸) 안
        elif name.startswith("stamp_"):
            assert w <= 64 and h <= 40, name
        else:
            assert w <= 200 and h <= 40, name          # 224칸 화면, 띠 높이 40
        assert Image.open(folder / f"{name}.png").mode == "RGBA"
```

- [ ] **Step 2: 실패 확인** — `PY -m pytest tests/test_ministry_fighter_tools.py -k banner -q` → 모듈 없음으로 FAIL.

- [ ] **Step 3: 도구 구현** — 출발점은 시안 `output/design/ministry-fighter-polish-20261117/mock.py`의 `text_mask`·`dilate`·`gradient`(4단 계단)·`banner`(먹 테두리 `#1b1d2e` 두께 2(작은 것 1) + 아래 오른쪽 2도트 반투명 그림자 + 획 맨 윗줄 흰 빛)·`stamp`(둥근 네모 테두리 3·1 두 겹, 덜 묻은 자리 `(x*7+y*13)%37==0`, 최근접으로 돌림). 글꼴은 `ministry_fighter/fonts/neodgm.ttf`, `fontmode "1"`(번짐 없음). 그러데이션 색(위→아래): 빨강 `(255,150,130)→(170,20,30)`(DEFEAT·K.O.), 금 `(255,246,170)→(214,140,20)`(VICTORY), 파랑 `(200,235,255)→(40,110,210)`(READY), 주황 `(255,230,140)→(230,70,20)`(FIGHT!), 은 `(235,240,248)→(120,130,150)`(DRAW). 도장 색 승인 `(40,110,220)`·반려 `(215,40,40)`·보류 `(110,116,130)`, 불투명도 235. 그림은 글자에 딱 맞게 자른다(바깥 투명 여백 없음). `--check`는 바이트가 아니라 RGBA 화소 배열로 비교한다. 모듈 머리에 쓰임·다시 굽는 명령·'개발 도구라 build.spec에 넣지 않는다'를 적는다.

- [ ] **Step 4: 굽고 통과 확인** — `PY tools/dev_ministry_fighter_banners.py` → `PY -m pytest tests/test_ministry_fighter_tools.py -k banner -q` PASS, `PY -m pytest tests/test_source_layout.py tests/test_packaging.py -q` PASS(새 개발 도구가 묶음에 들지 않음). 열두 장을 한 장으로 모은 확인 그림을 `output/design/ministry-fighter-polish-20261117/banners.png`에 남긴다.

- [ ] **Step 5: 커밋** — `feat: 정부대전 결과·시작 글 그림 굽기 도구와 그림 열두 장`

### Task 2: 판의 등장 여부와 끝난 틱

**Files:**
- Modify: `ministry_fighter/match.py`(`Match.__init__`, phase를 "over"로 바꾸는 곳 376줄 근처)
- Test: `tests/test_ministry_fighter_match.py`

**Interfaces:**
- Produces: `Match.has_intro: bool`(만들 때 등장이 하나라도 있었는가), `Match.over_tick: int | None`(phase가 "over"가 된 틱의 `match.tick`, 그 전에는 None). 대전 결과·상태 비교(402줄 묶음)는 바꾸지 않는다.

- [ ] **Step 1: 시험 쓰기**

```python
def test_match_remembers_intro_and_the_tick_it_ended(edition):
    climate = edition.characters["climate"]
    assert Match(climate, climate).has_intro and not Match(climate, climate, intro=False).has_intro
    match = Match(climate, climate, intro=False)
    assert match.over_tick is None
    match.step(InputFrame(), InputFrame())
    match.fighters[1].health = 0
    match.step(InputFrame(), InputFrame())
    assert match.phase == "over" and match.over_tick == match.tick
    ended = match.over_tick
    match.step(InputFrame(), InputFrame())
    assert match.over_tick == ended
```

- [ ] **Step 2: 실패 확인** — `PY -m pytest tests/test_ministry_fighter_match.py -k remembers_intro -q` → AttributeError FAIL.
- [ ] **Step 3: 구현** — `has_intro = any(intros)`, over로 바꾸는 한 곳에서 `over_tick = self.tick`.
- [ ] **Step 4: 통과 확인** — 같은 명령 PASS, 그리고 `PY -m pytest tests/test_ministry_fighter_match.py tests/test_ministry_fighter_team.py -q` PASS.
- [ ] **Step 5: 커밋** — `feat: 정부대전 판이 등장 여부와 끝난 틱을 기억한다`

### Task 3: 상태 표시가 시작 글·결과 그림을 낸다

**Files:**
- Modify: `ministry_fighter/hud.py`(상수, `Picture`, `Hud.layout`, `_result_texts` 자리), `ministry_fighter/screens.py:64-66`(`scene_options`)
- Test: `tests/test_ministry_fighter_hud.py`, `tests/test_ministry_fighter_screens.py`(scene_options 단언 갱신)

**Interfaces:**
- Consumes: 과제 1의 그림 이름, 과제 2의 `Match.has_intro`·`Match.over_tick`.
- Produces:
  - `TEXT_WIN, TEXT_LOSE, TEXT_DRAW, TEXT_TIME = "승인되었습니다", "반려당하셨습니다", "재검토 바랍니다", "기한 만료"`(이름은 그대로 둔다: 훑어보기 도구·시험이 이 이름을 읽는다).
  - `BANNER_SIZES: dict[str, tuple[int, int]]` — 과제 1 그림의 (폭, 높이)를 그대로 적는다. hud는 그림을 읽지 않고 이 값으로 자리를 정한다.
  - `READY_FROM = 20`(등장 틱이 이 값 이상이면 READY), `FIGHT_TICKS = 60`(`match.clock`이 이 값 미만이면 FIGHT!), `STAMP_DELAY = 30`, `STAMP_LAND = 8`, `STAMP_GROW = 1.8`(도장 첫 크기 배율, `STAMP_LAND`틱 동안 1.0까지 줄어든다), `RESULT_DIM = 70`·`RESULT_BAND = 140`(가라앉힘·띠 상자의 불투명도, 색 `INK`).
  - `Picture`에 `crisp: bool = False` 추가(참이면 보간 없이 키운다). 그림 이름은 `"banner:" + 이름`.
  - `Hud.layout(match, *, marks=None, again=True, final=True, motion=True) -> Layout`. `final`은 '이 판이 끝나면 겨루기가 끝나는가'(1대1은 늘 참), `motion`은 도장 움직임.
  - `screens.scene_options(game)` → `{"marks": ..., "again": ..., "final": game.bout is None or game.bout.decided is not None}`.

**그리는 규칙**(모든 그림은 `crisp=True`, 도트 상자 크기 = `BANNER_SIZES` 그대로, 가운데 정렬):
| 때 | 그림 | 상자·글 |
|---|---|---|
| `phase == "intro"`이고 `match.tick >= READY_FROM` | `banner:ready` | — |
| `phase == "fight"`, `has_intro`, `clock < FIGHT_TICKS` | `banner:fight` | — |
| over, `final` 아님, `reason == "ko"` | `banner:ko` | — |
| over, `final` 아님, `reason == "time"` | 없음 | `TEXT_TIME` 글만 |
| over, `final` | `banner:victory`·`defeat`·`draw`(왼쪽 이김·오른쪽 이김·무승부) + `STAMP_DELAY`틱 뒤 `banner:stamp_approve`·`stamp_reject`·`stamp_hold` | 맨 앞에 화면 전체 `RESULT_DIM` 상자(상태 표시 상자보다 먼저 → 상태 표시는 가라앉지 않는다), 상태 표시 상자 뒤에 큰 글자 뒤 띠 `RESULT_BAND`, 아래 한 줄 `TEXT_WIN/LOSE/DRAW`(px 14, 흰색, 먹 테두리), 시간 끝이면 `TEXT_TIME`(px 7) 위에, `again`이면 `TEXT_AGAIN` 아래 |

- 도장 중심은 큰 글자 오른쪽 끝에서 +24도트, 큰 글자 중심보다 4도트 아래(시안 C). `motion`이면 도장 상자를 `STAMP_GROW`배에서 1.0배로(같은 중심) `STAMP_LAND`틱 동안 줄이고, `motion=False`면 over 틱부터 1.0배로 둔다.
- 그 밖의 정확한 y(띠 24~68 안팎, 큰 글자 중심 44~46)는 만드는 사람이 정하되, 결과 그림·글은 모두 y 24~92 안에 든다.

- [ ] **Step 1: 시험 쓰기**(`tests/test_ministry_fighter_hud.py`, `Match`를 직접 돌리는 도우미 `ended(match, loser, reason)`로 over를 만든다. 기존 `test_texts_show_the_result_when_the_round_is_over`는 새 글로 바꾼다)

```python
def names(layout): return [p.name for p in layout.pictures]

def test_ready_shows_during_intro_and_fight_for_one_second(edition):
    m = Match(edition.characters["climate"], edition.characters["defense"])
    assert names(hud.Hud().layout(m)) == []                      # 등장 첫 틱
    while m.phase == "intro":
        m.step(InputFrame(), InputFrame())
        if m.phase == "intro" and m.tick >= hud.READY_FROM:
            assert names(hud.Hud().layout(m)) == ["banner:ready"]
    assert names(hud.Hud().layout(m)) == ["banner:fight"]
    for _ in range(hud.FIGHT_TICKS):
        m.step(InputFrame(), InputFrame())
    assert names(hud.Hud().layout(m)) == []
    assert all(p.crisp for p in hud.Hud().layout(m).pictures)

def test_no_ready_or_fight_without_intro(edition): ...      # Match(intro=False): 첫 60틱 동안 그림 없음

def test_final_round_shows_banner_line_and_stamp_after_delay(edition):
    # 왼쪽 이김 → victory·TEXT_WIN, 오른쪽 → defeat·TEXT_LOSE, draw → draw·TEXT_DRAW
    # over 틱: 도장 없음. over_tick + STAMP_DELAY: 도장 있음, 상자 폭 > BANNER_SIZES 폭.
    # over_tick + STAMP_DELAY + STAMP_LAND: 상자 폭·높이 == BANNER_SIZES.
    # reason "time"이면 TEXT_TIME도. 모든 그림·글의 y가 24~92 안.
    # boxes 첫째는 (0, 0, VIEW_W, VIEW_H) 알파 RESULT_DIM.

def test_stamp_does_not_move_when_motion_is_off(edition):
    # motion=False: over 틱부터 도장이 BANNER_SIZES 크기 그대로

def test_mid_bout_round_shows_only_ko_or_time(edition):
    # final=False, reason "ko": 그림 == ["banner:ko"], 글에 TEXT_WIN·LOSE·DRAW 없음
    # final=False, reason "time"(무승부 포함): 그림 없음, 글에 TEXT_TIME

def test_new_match_starts_clean(edition):
    # 도장이 내려앉는 중인 끝난 판 다음, 같은 Hud로 새 Match(등장 있음) 첫 틱: 그림 == []
```

`tests/test_ministry_fighter_screens.py`: `test_free_match_alone_says_press_z_again`의 사전 단언에 `"final"` 추가(자유·연습 True, 대회 처음 False), 새 시험 `test_scene_options_final_follows_bout_decided` — 대회에서 `finish_round(game, 0)`(내 첫 사람만 짐) 뒤 `final` 거짓, `end_bout(game)` 뒤(겨루기 끝) 참, 보스 회전(3대1, 기존 보스 시험 도우미로 보스 회전 상태를 만든다)에서 보스가 지는 판은 참.

- [ ] **Step 2: 실패 확인** — `PY -m pytest tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_screens.py -q` → 새 시험 FAIL.
- [ ] **Step 3: 구현** — 모듈 도우미 넷: `_start_pictures(match) -> list`(READY·FIGHT!), `_result_boxes(match, final=True) -> tuple[list, list]`(상태 표시 앞에 칠할 가라앉힘, 뒤에 칠할 띠), `_result_pictures(match, final=True, motion=True) -> list`, `_result_texts(match, again=True, final=True) -> list`(이름·앞 두 인자는 그대로라 screens 시험 `_all_layers`가 `SimpleNamespace(phase, result, reason)`로 계속 부른다. 글만 내므로 `over_tick`을 읽지 않는다). `layout`이 `Layout(boxes, portraits, texts, pictures=...)`로 돌려준다.
- [ ] **Step 4: 통과 확인** — `PY -m pytest tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_flow.py -q` PASS. 이 과제에서는 `test_ministry_fighter_render.py`의 결과 글 단언(190~195줄)도 새 문구로 고친다(그리기는 과제 4).
- [ ] **Step 5: 커밋** — `feat: 정부대전 상태 표시가 READY·FIGHT!와 결과 그림·도장을 낸다`

### Task 4: 그림을 화면에 그린다(앱·녹화)

**Files:**
- Modify: `ministry_fighter/render.py`(`paint_picture`, `ScenePainter.paint`·`_hud`·`texts`, 새 `ScenePainter.banner`·`overlay`, `GamePainter.frame`의 판 화면 글자 그리기), `tools/dev_ministry_fighter_reel.py`(`--match` 두 곳 408·470줄 근처의 글자 그리기)
- Test: `tests/test_ministry_fighter_render.py`, `tests/test_ministry_fighter_tools.py`(녹화 시험이 있으면 그대로 통과)

**Interfaces:**
- Consumes: 과제 3의 `Hud.layout(..., final, motion)`, `Picture.crisp`, 'banner:' 이름.
- Produces:
  - `paint_picture(painter, item, k, image)`: `item.crisp`면 `SmoothPixmapTransform`을 끄고 그린다.
  - `ScenePainter.paint(match, *, marks=None, again=True, final=True, arena=None, motion=True) -> QImage`, `ScenePainter.texts(match, *, marks=None, again=True, final=True) -> list`.
  - `ScenePainter.banner(name: str) -> QImage | None`: 'banner:<이름>'을 `content.data_folder() / "banners" / f"{이름}.png"`에서 한 번 읽어 둔다(열두 장, 버리지 않음). 없으면 None(그 그림은 비어 보인다).
  - `ScenePainter.overlay(painter: QPainter, match, k: int, *, marks=None, again=True, final=True, motion=True) -> None`: 이번 틱 layout의 그림을 `paint_picture`로 그린 뒤 글자를 `draw_text`로 그린다(그림 아래, 글자 위).
  - `_hud`는 `Box.alpha`를 지킨다(지금은 무시한다).
  - `GamePainter.frame`은 판 화면에서 `texts` 대신 `self.scene.overlay(painter, match, k, **options, motion=motion)`를 부른 뒤 `screens.layers`를 칠한다(멈춤 판이 위).

- [ ] **Step 1: 시험 쓰기**(`tests/test_ministry_fighter_render.py`)

```python
def test_overlay_banner_is_crisp_at_every_scale(qapp, edition):
    # 끝난 1대1 판(왼쪽 이김, 도장 내려앉은 뒤)을 k = 2, 3, 5, 6에서 paint→upscale→overlay
    # victory 상자 가운데 화소가 장면만 그린 그림과 다르다(그림이 그려졌다)
    # 그 상자 안 화소 색은 모두 victory.png의 색 집합(또는 그 아래 장면 색)에 든다: 보간한 중간색 없음
    # 모든 그림 상자 * k가 화면(VIEW_W*k, VIEW_H*k) 안

def test_hud_boxes_keep_their_alpha(qapp, edition):
    # 결과 판에서 가라앉힘 상자: 무대 화소가 검게 칠해지지 않고 섞인다(전후 화소가 다르되 (0,0,0)이 아님)

def test_pause_menu_is_painted_over_banners(qapp, edition):
    # flow.Game을 자유 대전 READY 중(등장 틱 >= READY_FROM)으로 두고 멈춤(mode "paused"):
    # GamePainter.frame에서 멈춤 판 가운데 화소 == 판 색(hud.PLATE). 게임 만들기는 screens 시험의 도우미
    # (game_at·to_fight 등)를 본떠 이 파일 안에 둔다

def test_missing_banner_file_leaves_the_picture_empty(qapp, edition, monkeypatch, tmp_path):
    # data_folder를 빈 폴더로 바꾸면 overlay가 예외 없이 글자만 그린다
```

기존 `test_..._result` 단언(190~195줄)의 글은 과제 3에서 바꿨다. `tools/dev_ministry_fighter_reel.py`는 `--match`에서 `painter.overlay(brush, match, MATCH_ZOOM)`를 쓴다.

- [ ] **Step 2: 실패 확인** — `PY -m pytest tests/test_ministry_fighter_render.py -q` → 새 시험 FAIL.
- [ ] **Step 3: 구현**
- [ ] **Step 4: 통과 확인** — `PY -m pytest tests/test_ministry_fighter_render.py tests/test_ministry_fighter_window.py tests/test_ministry_fighter_tools.py -q` PASS. 실제 모습: `PY tools/dev_ministry_fighter_reel.py --match --cpu normal --left climate --right defense --seconds 3 --out <임시>`의 앞 장들에 READY·FIGHT!가 보이는지 사진 한 장으로 확인.
- [ ] **Step 5: 커밋** — `feat: 정부대전 시작·결과 그림을 보간 없이 그린다(앱 창·녹화)`

### Task 5: 대회 결과 판의 제목을 그림으로

**Files:**
- Modify: `ministry_fighter/screens.py:371-402`(`_result`)
- Test: `tests/test_ministry_fighter_screens.py`(302~312줄 단언, 판에 맞는지 보는 `_misfits` 시험)

**Interfaces:**
- Consumes: 과제 1의 `*_small`·`stamp_*`, 과제 3의 `hud.BANNER_SIZES`·`Picture.crisp`, 과제 4의 `paint_picture`(crisp).
- Produces: 결과 판 층의 그림: 이김 `banner:victory_small` + `banner:stamp_approve`, 짐 `banner:defeat_small` + `banner:stamp_reject`, 무승부 `banner:draw_small` + `banner:stamp_hold`(모두 crisp, 큰 글자는 판 가운데 위, 도장은 판 오른쪽 위 모서리에 걸침). 제목 글(`TEXT_WIN`·`TEXT_LOSE`·`TEXT_DRAW` 14px)은 판에서 뺀다. 판의 다른 줄('1회전 통과'·다음 상대·메뉴·안내)은 글 그대로이고, 큰 글자가 제목 글보다 높으면 그만큼 아래로 내리고 판을 늘린다. 도장은 결과 판에서 움직이지 않는다.

- [ ] **Step 1: 시험 고치기** — 302~312줄: `hud.TEXT_WIN`·`TEXT_LOSE`·`TEXT_DRAW` 대신 그림 이름 단언(`{"banner:victory_small", "banner:stamp_approve"} <= {p.name for layer in screens.layers(win) for p in layer.pictures}` 등), 나머지 글 단언은 그대로. 새 시험 `test_result_banner_sits_inside_the_panel` — 큰 글자 상자가 판 상자 안, 도장 상자 가운데가 판 오른쪽 위 모서리에서 12도트 안, 도장이 상태 문구 글과 겹치지 않음.
- [ ] **Step 2: 실패 확인** — `PY -m pytest tests/test_ministry_fighter_screens.py -q` FAIL.
- [ ] **Step 3: 구현**
- [ ] **Step 4: 통과 확인** — `PY -m pytest tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_render.py -q` PASS(`_misfits`가 배율 3~6에서 글이 판 안인지 본다). `PY tools/dev_ministry_fighter_reel.py --screens --out <임시>`의 `result_win.png`·`result_loss.png`를 눈으로 본다.
- [ ] **Step 5: 커밋** — `feat: 정부대전 대회 결과 판 제목을 결과 그림과 도장으로`

### Task 6: 무대 도트

**Files:**
- Modify: `ministry_fighter/data/2026/arenas/river/layer3_0.png`, `layer3_1.png`
- Test: `tests/test_ministry_fighter_content.py`

- [ ] **Step 1: 시험 쓰기**

```python
def test_floor_layers_have_nothing_floating_above_them(edition):
    """바닥 층(첫 층이 아니고 speed 1000)의 불투명 화소는 꽉 찬 첫 줄보다 2줄 넘게 위에 없다(무대 도구가 위 끝을
    2도트까지 늘린다). 강가 바닥 층에 징검다리 물 조각(y 72~87)이 들어가 다른 속도로 떠다녔다(사용자 2026-11-17)."""
    # 여섯 무대 모두. 강가는 지금 72 < 90-2라 FAIL
```

- [ ] **Step 2: 실패 확인** — `PY -m pytest tests/test_ministry_fighter_content.py -k floating -q` → 강가만 FAIL.
- [ ] **Step 3: 고치기** — 두 장에서 y < 88의 불투명 화소를 투명으로(그 밖 화소·팔레트는 그대로). 원본(`output/design/ministry-fighter-arenas/river/layer3_floor.png`)은 지금 그림과 다른 판이라 무대 도구로 다시 자르지 않는다. 고치기 전후를 카메라 0·48·96에서 합친 사진을 `output/design/ministry-fighter-polish-20261117/river_before_after.png`로 남긴다.
- [ ] **Step 4: 통과 확인** — `PY -m pytest tests/test_ministry_fighter_content.py tests/test_ministry_fighter_render.py -q` PASS.
- [ ] **Step 5: 세종청사 다시 찾기** — 녹화 도구로 세종청사 대전을 배율 3·5·6, 카메라 양 끝(한쪽으로 몰아붙인 대전), 긴 시간(구름 `layer1` drift가 한 바퀴 도는 `90 × 320`틱 근처)으로 찍고, 메뉴 화면(세종청사가 메뉴 무대)·팀 짜기 화면도 본다. 갈라짐을 찾으면 원인을 작업 기록에 적고 고친 뒤 시험을 더한다. 못 찾으면 고치지 않고, 마지막 보고에서 사용자에게 캡처(어느 화면인지)를 부탁한다.
- [ ] **Step 6: 커밋** — `fix: 정부대전 강가 바닥 층의 떠 있는 물 조각 지움`(세종청사를 고쳤으면 그 내용도)

### Task 7: 확인판·영상·기록·검토

**Files:**
- Modify(추적 안 함): `output/design/ministry-fighter-20261113/web/glue.py`(`_layout` 그림 목록 끝에 `p.crisp`), `template.html`(그림 읽기에 `banner:` → `/game/ministry_fighter/data/banners/<이름>.png`, crisp면 `imageSmoothingEnabled = false`, 판 화면의 `hud.pictures` 그리기)
- Modify: `docs/work/2026-11-13-ministry-fighter.md`(새 절 '손질 1묶음'), 설계 `docs/superpowers/specs/2026-11-17-ministry-fighter-polish-easy-design.md` 상태 줄, 게임 설계 `docs/superpowers/specs/2026-11-12-ministry-fighter-design.md` 227줄의 결과 화면 문장(`이겼다!`·`졌다…` → 결과 그림·도장)

- [ ] **Step 1: 확인판** — glue·template을 고치고 `PY output/design/ministry-fighter-20261113/web/build_web.py`로 다시 묶은 뒤 헤드리스 Chrome(임시 프로필 `scratchpad/chrome-ministry-web`, 9222, 끝나면 그 이름이 든 chrome.exe만 멈춤)으로 자유 대전 READY·FIGHT!·결과를 확인한다.
- [ ] **Step 2: 영상** — 짧은 MP4 하나(약 20초): 판 시작 READY→FIGHT!, 3대3 중간 K.O., 마지막 판 VICTORY·도장, DEFEAT·도장, 시간 끝 '기한 만료', 그리고 '애니메이션 효과' 끔 한 장면. 장면을 만드는 스크립트는 `output/design/ministry-fighter-polish-20261117/clips.py`(체력을 0으로 두어 판을 끝내고 `GamePainter`로 그린다), ffmpeg는 `output/design/showreel-20261013/tools/node_modules/ffmpeg-static/ffmpeg.exe`(main 작업 폴더).
- [ ] **Step 3: 기록** — 작업 기록 새 절(무엇·왜·결정·숫자·남은 것: 세종청사 결과, 의견 8건 중 남은 다섯과 다음 차례 ②+⑧), 설계 상태 줄, 게임 설계 227줄. 커밋 `docs: 정부대전 손질 1묶음 기록`.
- [ ] **Step 4: 묶음 검사** — `PY tools/verify.py quick --tests tests/test_ministry_fighter_hud.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_screens.py tests/test_ministry_fighter_match.py tests/test_ministry_fighter_team.py tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_content.py tests/test_ministry_fighter_tools.py tests/test_ministry_fighter_window.py tests/test_source_layout.py tests/test_packaging.py` → `summary.md` 통과, 실행 ID를 작업 기록에 적는다.
- [ ] **Step 5: 최종 검토** — 가장 좋은 모델의 새 하위 에이전트에게 이 묶음의 diff(`git diff ead642a..HEAD`)와 설계·계획을 주고 검토받는다. 치명·중요는 고치고 관련 시험을 다시 돌린 뒤 커밋, 사소는 작업 기록 '미룬 지적'에.
- [ ] **Step 6: 사용자에게** — MP4·강가 전후 사진·확인판을 SendUserFile로 보내고, 세종청사 결과(못 찾았으면 캡처 부탁)와 다음 차례(②+⑧ 체력·약강 피해)를 묻는다.
