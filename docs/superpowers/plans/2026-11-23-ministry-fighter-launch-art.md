# 올려치기 전용 그림 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 22명(명단 20 + 진화 보스 둘)의 올려치기가 빌린 장 대신 제 장비로 땅에 선 채 위로 퍼 올리는 전용 다섯 장을 쓴다.

**Architecture:** 게임에 올라간 새 그림 시트(`sprites_hd/<id>.png`)에 Codex가 그린 다섯 장을 **새 칸으로 덧붙인다**(기존 칸은 화소 그대로). 덧붙인 장만 옛 도트 몸통 자리로 맞춘다(`hd_align.shifts`·`aligned`를 `idle`·`launch` 두 동작만 준 목록으로 부른다). 도트 시트는 `sheet.build`가 지금 빌려 쓰는 장을 끝 칸에 베껴 `launch` 동작을 만든다(자료 검사가 두 시트의 동작·장 수가 같기를 요구한다). 동작 자료는 `anim`만 `launch`로 바꾸고 `frames`를 지운다. 기후부도 다른 21명과 같은 길이다(조립 폴더 `motion-128`·`climate-motion-128-v2`를 거치지 않는다).

**설계와 다른 점(제 판단):** 설계는 도트 시트의 `launch`가 빌린 칸 번호를 그대로 가리키게(새 화소 없음) 했다. 이 계획은 빌린 장을 도트 시트 **끝 칸에 베낀다**. 도트 시트 시험(칸 번호가 겹치지 않음)과 '새 그림 칸 번호 = 도트 칸 번호' 관례를 지키고, 새 그림 쪽 다섯 칸이 빌린 동작의 칸을 덮어쓰지 않게 하려는 것이다. 보이는 그림은 같고, 도트 시트가 캐릭터마다 다섯 칸 커진다.

**Tech Stack:** Python 3.13, numpy, Pillow, PySide6(QImage), 기존 `tools/ministry_fighter_art`(`hd_pilot`·`hd_align`·`torso`·`sheet`), Codex CLI `gpt-6.2-sol`, ffmpeg-static.

**Spec:** `docs/superpowers/specs/2026-11-23-ministry-fighter-launch-art-design.md`

## Global Constraints

- 동작 자료 수치(판정 틱 7~10·상자·피해·띄우는 힘 56·전진·전체 30틱)를 바꾸지 않는다. 바뀌는 것은 `launch`의 `anim`·`frames`, 그리고 6명(기획처·국방부·성평등부·노동부·해수부·보훈부)의 `ticks` `[4, 3, 7, 8, 8]` → `[5, 8, 5, 6, 6]`뿐이다.
- 다른 동작 그림·대표 일러스트·효과음·메뉴 시트를 바꾸지 않는다. `sprites_hd`는 새 칸만 더하고, `sprites`는 끝에 베낀 다섯 칸만 더한다.
- 이미지 작업 전 `tools/ministry_fighter_art/reference/README.md`를 읽고 그 캐릭터의 기준 그림(`reference/<id>.png`)과 지금 새 그림(대기·걷기·빌린 장)을 직접 본다. 장비·옷·안경류·성별·나이·아우라 유지, 약 3.5등신, 여성 캐릭터의 높은 발차기·다리 크게 벌림·허리 숙임 금지, 손은 엄지 하나·손가락 넷과 엄지 방향(규칙 8), 효과는 윤곽선 있는 또렷한 도트(규칙 6). 잘못된 그림은 화소를 고치지 않고 다시 그린다.
- 그리기: Codex `gpt-6.2-sol` / `model_reasoning_effort="medium"`, 요청서는 stdin, 그림은 `-i`, 동시 7개.
- 작업 폴더(추적 안 함): `D:\04_Project\GC\MyDesktopCalendar\output\design\ministry-fighter-sprite-redraw\launch-art-20261123\` (아래 `WORK`). Git Bash 표기 `/d/04_Project/GC/MyDesktopCalendar/output/design/ministry-fighter-sprite-redraw/launch-art-20261123`.
- Python: `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`(Git Bash에서는 `/d/04_Project/GC/MyDesktopCalendar/.venv/Scripts/python.exe -X utf8`, 맨 `python`을 부르지 않는다). 명령은 이 작업 폴더(`.claude/worktrees/ministry-fighter`)에서 돈다.
- ffmpeg: `D:\04_Project\GC\MyDesktopCalendar\output\design\showreel-20261013\tools\node_modules\ffmpeg-static\ffmpeg.exe`.
- 검증은 가볍게: 과제마다 바꾼 파일의 시험, 묶음 끝에 `tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py`. quick이 도는 동안 추적 파일을 고치지 않는다. full은 main에 합치기 전에만.
- **사용자 확인 지점(여기서 멈추고 답을 기다린다):** 기후부 비교 영상(과제 2), 묶음 1·2·3 후보 고르기(과제 3·4·5), 22명 모음 영상(과제 6), 체험판 26판 게시(과제 6). 답을 기다리는 동안 다음 묶음의 준비물·Codex 그리기를 미리 돌려도 된다(추적 파일을 건드리지 않는다).
- 커밋만 한다. push·main 합치기·체험판 게시는 사용자가 말할 때만.
- 묶음(명단 차례): 1묶음 `defense budget finance foreign culture science education`, 2묶음 `veterans labor unification land industry interior family`, 3묶음 `sme ocean justice agriculture welfare boss_finance boss_budget`.

## Review Focus

1. 판정 장(1번 장)의 장비·주먹이 판정 상자에서 떨어져 헛쳐 보임 → `hd_align.worse_hits`로 올려치기 줄이 0이어야 한다(과제 1 `measure`, 과제 2~5 `test_launch_art_reaches_like_the_dots`).
2. 크게 휘두른 장이 칸 위·옆으로 넘음 → 넣기가 `hd_pilot.PilotError`로 멈추고(과제 1 `test_add_launch_refuses_art_that_leaves_the_cell`), 넣은 뒤 기존 `test_every_fine_sheet_keeps_its_art_inside_its_cells`가 새 칸도 본다.
3. 넣은 뒤 그 캐릭터의 다른 칸이나 다른 캐릭터 시트가 바뀜 → `test_add_launch_appends_five_cells_and_keeps_every_old_cell`, 과제마다 `git status`로 바뀐 파일이 그 묶음 캐릭터 것뿐인지 본다.
4. 새 그림을 못 읽어 도트로 그릴 때 올려치기가 지금과 똑같이 보임 → `test_dot_sheet_copies_the_borrowed_frames_for_drawn_characters`.
5. 벽에 붙어 올려치기 할 때 새 장이 옛 도트보다 화면 밖으로 더 나감 → `test_launch_art_reaches_like_the_dots`가 `hd_align.walls`의 `launch` 줄 0도 본다.

---

### Task 1: 도구 — 도트 베끼기·다섯 장 넣기·잰 값·준비물·자료 바꾸기

**Files:**
- Modify: `tools/ministry_fighter_art/sheet.py`(표 둘과 `build` 끝)
- Create: `tools/ministry_fighter_art/launch_art.py`, `tools/ministry_fighter_art/launch_request.md`
- Create: `tools/dev_ministry_fighter_launch_art.py`
- Modify: `tests/test_ministry_fighter_art.py:543-555`, `tests/test_source_layout.py:68-74`
- Test: `tests/test_ministry_fighter_launch_art.py`(새 파일)

**Interfaces:**
- Produces (`sheet.py`):
  - `LAUNCH_ANIM = "launch"`
  - `LAUNCH_FROM: dict[str, tuple[str, tuple[int, ...]]]` — 22명 모두, 지금 자료의 빌린 동작과 장 고르기 그대로(예: `"climate": ("special_rise", (0, 1, 4, 5, 6))`, `"budget": ("crouch_sub_heavy", (0, 1, 2, 3, 4))`). 값은 지금 `characters/<id>.json`의 `launch`에서 옮긴다.
  - `LAUNCH_DRAWN: tuple[str, ...] = ()` — 전용 그림을 넣은 캐릭터. `build(id)`는 여기 든 캐릭터만 `frames[LAUNCH_ANIM] = [frames[anim][i] for i in picks]`를 **마지막에** 더한다(기존 칸 번호 그대로, 끝에 다섯 칸).
- Produces (`launch_art.py`):
  - `TICKS = (5, 8, 5, 6, 6)`, `POSES = ("launch_0", "launch_1", "launch_2", "launch_3", "launch_4")`, `FINE`·`SPRITES`·`CHARACTERS`(자료 폴더 경로)
  - `@dataclass(frozen=True) class Action: ready: str; strike: str; high: str; hands: str; effect: str = ""; woman: bool = False; feet: str = FEET` 와 `ACTIONS: dict[str, Action]`(이 과제에서는 `climate`만, 나머지는 묶음 과제에서 더한다)
  - `prepare(character: str, folder: Path) -> Path` — 후보 폴더 하나를 만든다: `canon.png`(기준 그림 복사), `idle.png`·`walk.png`·`guide.png`(새 그림 대기 첫 장·`walk_f` 첫 장·판정 상자를 빨간 테두리로 그린 대기, 1536×1024 투명 판에 K배 최근접, 같은 발 줄 984, K = min(6, 940 // 대기 키)), `codex_prompt.md`(`launch_request.md`에 `Action` 값과 K를 채움), 빈 `generated/`. 폴더를 돌려준다.
  - `add_launch(character: str, strip: Path, *, source: Path = FINE, out: Path = FINE, sprites: Path = SPRITES) -> Added` — `@dataclass(frozen=True) class Added: cells: tuple[int, ...]; scale: float; moves: tuple[int, ...]`
  - `measure(character: str, fine: Path, *, edition=None) -> Measured` — `@dataclass(frozen=True) class Measured: faces: tuple[float | None, ...]; reach: dict; worse: bool; walls: int`
  - `board(rows: list[tuple[str, list[tuple[str, Path | None, Measured | None, str]]]], path: Path) -> None` — 캐릭터마다 한 줄, 칸마다 (제목, 시트 폴더, 잰 값, 메모)
  - `retarget_data(path: Path) -> None` — 그 캐릭터 JSON의 `"launch": {"anim": ..., "frames": [...], "ticks": [...],` 한 줄만 `"launch": {"anim": "launch", "ticks": [5, 8, 5, 6, 6],`로 바꾼다. 맞는 줄이 정확히 하나가 아니면 `ValueError`.
- Produces (CLI `tools/dev_ministry_fighter_launch_art.py`, 머리말에 사용법):
  - `--prepare IDS --out WORK` → `WORK/<id>/a`, `WORK/<id>/b`
  - `--board NAME IDS --out WORK` → 후보마다 `WORK/<id>/<a|b>/sheet/`에 `add_launch(..., out=그 폴더)`, `WORK/<NAME>_board.png`·`WORK/<NAME>_numbers.md`. 넣기가 `PilotError`면 그 칸 메모에 이유를 적고 계속한다.
  - `--adopt id:cand ... --out WORK` → `add_launch(id, WORK/<id>/<cand>/generated/launch.png)`(저장소 `sprites_hd`) + `retarget_data`(자료가 이미 `anim: "launch"`면 건너뛴다: 다시 그린 캐릭터를 바꿔 넣을 때)
- Consumes: `hd_pilot._cut`·`_box`·`_palette`·`_sheet_poses`·`PilotError`, `hd_align.shifts`·`aligned`·`cell_pixels`·`rgba`·`save_sheet`·`fine_sheet`·`fine_torso_rule`·`reach`·`walls`·`worse_hits`, `torso.FACE_RULES`·`face_box`·`OPAQUE`.

`add_launch`의 차례(이 차례가 결정이다):
1. `source/<id>.png`·`.json`을 읽는다. 팔레트는 그 시트에 쓰인 불투명 색 전부(`hd_pilot._palette(시트 배열)`, 48색). 256색을 넘으면 `ValueError`.
2. `strip`은 `<후보 폴더>/generated/<이름>.png`여야 한다(아니면 `ValueError`). `hd_pilot._sheet_poses(strip.parent.parent, {"file": "<generated 아래 상대 이름>", "columns": 3, "rows": 2, "reference_cell": 0, "poses": [{"id": p} for p in POSES]}, data, palette, measure)`로 자른다. `data = {"target_height": 대기 첫 장의 불투명 상자 키, "cell": 목록 cell, "origin": 목록 origin}`, `measure = hd_align.fine_torso_rule(id, 대기 첫 장)`. 칸 밖·칸 경계는 `PilotError` 그대로 올린다.
3. 새 칸 = 목록에 `launch`가 있으면 그 칸, 없으면 `max(칸)+1`부터 다섯. 행이 모자라면 시트 아래로 늘린다.
4. 도트 쪽 `launch` 칸 = 도트 목록에 `launch`가 있으면 그것, 없으면 `LAUNCH_FROM`의 빌린 동작 칸을 고른 것.
5. `hd_align.shifts(도트 그림, {cell, origin, columns, animations: {idle, launch}}, 넣은 시트, {같은 꼴}, id, dot_scale)`의 `launch` 줄만 `hd_align.aligned(넣은 시트, 전체 목록, {"launch": 그 줄})`에 준다(기존 칸은 옮기지 않는다).
6. `hd_align.save_sheet`로 `out/<id>.png`, 목록은 `{"cell", "origin", "columns", "dot_scale", "animations"}`를 `indent=1`·`ensure_ascii=False`·끝 줄바꿈으로 `out/<id>.json`(기존 sprites_hd 목록과 같은 꼴).

`measure`: 자료의 그 캐릭터에서 `launch` 기술을 `replace(move, anim="launch", frames=None, ticks=TICKS)`로, 도트 시트는 `launch`가 없으면 빌린 칸 별칭을 더하고, `sheet_hd = hd_align.fine_sheet(fine, id)`로 바꾼 `Character`를 만든다. `reach` = `hd_align.reach`의 `move == "launch"` 줄, `worse` = 그 줄이 `worse_hits`에 드는가, `walls` = `hd_align.walls`의 `anim == "launch"` 줄 수, `faces` = 다섯 장마다 얼굴 폭(`torso.FACE_RULES.get(id, torso.face_box)`) ÷ `walk_f` 얼굴 폭 중앙값(얼굴을 못 찾으면 None).

`launch_request.md`(자리 표시 `{K}`·`{READY}`·`{STRIKE}`·`{EFFECT}`·`{HIGH}`·`{FEET}`·`{HANDS}`·`{DECORUM}`; `{DECORUM}`은 `woman`이면 `She is a woman: modest compact stance, feet at most shoulder width apart, no kicks, never bending forward at the waist.`, 아니면 `Keep a dignified, compact stance.`):

```text
Use your image generation tool (built-in image_gen) to create exactly ONE image (do not draw it with code, do not make variations).

Image 1 `canon.png` is the approved reference illustration of this fighter. Keep each fighter exactly as in the attached reference illustration: same outfit, colors, hair, gear, eyewear, gender and age.
Image 2 `idle.png` is the APPROVED in-game idle sprite and image 3 `walk.png` an approved walking frame of the same fighter: same pixel style, same body proportions (about 3.5 heads tall), same colors. One logical pixel = {K} x {K} image pixels in images 2 to 4.
Image 4 `guide.png` is the idle sprite with a red rectangle in front of it: the area the strike must hit.

## Sheet
A 1536 x 1024 landscape true-alpha PNG in exactly THREE COLUMNS by TWO ROWS, six evenly spaced invisible cells. Each sprite stays entirely inside its own cell with broad transparent margins on every side, raised arms and gear included. Same body scale in every cell as cell 1. Facing screen RIGHT in three-quarter view, like image 2.

POSES IN EXACT CELL ORDER, top left to top right, then bottom left to bottom right:
1. idle_reference: exactly the idle of image 2.
2. launch_ready: {READY}
3. launch_strike: {STRIKE} The gear head or fist is at or just above head height, inside the upper part of the red rectangle of image 4, moving upward. {EFFECT}
4. launch_high: {HIGH}
5. launch_recover: bringing the arms and gear back down, knees bending a little.
6. launch_settle: almost back to the idle of image 2, one moment before standing still.

{FEET} This is an upward strike from the ground that knocks the opponent into the air; it must not look like a jump.

## Identity and hands
- {HANDS}
- Each hand attached to its own arm, one thumb and four fingers (grips simplified). Palm seen: thumb toward the body. Back of hand seen: thumb outward.
- {DECORUM}

## Style
Same pixel-art style as image 2: chunky uniform pixel blocks, flat 2-3 tones per material, at most 48 colors, dark one-pixel outline. The only effect allowed is the one named in pose 3: a few short crisp outlined pixel streaks or pieces touching or very close to the gear, using colors already in image 2. No glow, blur, translucency, antialiasing, gradients, dithering, cast shadow, ground, scenery, writing, digits, logos, government symbols, opponent or extra objects. Blank badge if present.

## When finished
Save the image as `generated/launch.png` (RGBA PNG, 1536 x 1024, fully transparent background), then reply with its file name and pixel size. Do not create or change any other files.
```

`FEET` 기본값: `Both feet stay flat on the ground in every pose (no jump, no foot lifted).`

`ACTIONS["climate"]`(손 줄은 기준 그림·대기를 보고 맞춘다):
- ready: `knees bent low, pinwheel staff swung down and back beside the rear knee, both hands on the staff`
- strike: `rising from the knees, she swings the pinwheel staff in a big arc from low behind to high in front`
- high: `pinwheel staff held high above her head in front, arms stretched up, body upright`
- effect: `Two or three short upward wind streaks in the jacket's teal, outlined, just above the pinwheel.`
- hands: 기준 그림의 봉 잡은 손(어느 손이 그림의 어느 쪽·엄지 방향)을 한 문장으로
- woman: True

- [ ] **Step 1: 실패하는 시험을 쓴다** — `tests/test_ministry_fighter_launch_art.py`(qapp 고정물은 기존 시험처럼 `PySide6.QtGui.QGuiApplication`)

```python
def test_launch_from_matches_the_borrowed_frames_in_the_data():
    edition = content.load_edition(content.data_folder())
    assert set(sheet.LAUNCH_FROM) == set(edition.fighters)
    for ident, (anim, picks) in sheet.LAUNCH_FROM.items():
        if ident not in sheet.LAUNCH_DRAWN:
            move = edition.fighters[ident].moves[content.LAUNCH]
            assert (move.anim, move.frames) == (anim, picks), ident

def test_dot_sheet_copies_the_borrowed_frames_for_drawn_characters(qapp, monkeypatch):
    plain = sheet.build("climate")
    monkeypatch.setattr(sheet, "LAUNCH_DRAWN", ("climate",))
    drawn = sheet.build("climate")
    before = plain.manifest["animations"]
    cells = drawn.manifest["animations"][sheet.LAUNCH_ANIM]
    total = sum(len(c) for c in before.values())
    assert sheet.LAUNCH_ANIM not in before and cells == list(range(total, total + 5))
    assert {k: v for k, v in drawn.manifest["animations"].items() if k != sheet.LAUNCH_ANIM} == before
    anim, picks = sheet.LAUNCH_FROM["climate"]
    # 베낀 칸의 화소 = 빌린 칸의 화소(도트 칸 크기로 잘라 np.array_equal)

def test_add_launch_appends_five_cells_and_keeps_every_old_cell(qapp, tmp_path):
    # 기후부 새 그림 대기 첫 장을 잘라 ×4로 키워 3×2 칸(512×512) 가운데 여섯 번 놓은 strip
    added = launch_art.add_launch("climate", strip, out=tmp_path)
    # 목록: launch == [N..N+4](N = 기존 칸 수 192), 다른 동작 그대로, dot_scale 3
    # 기존 칸 192개 화소가 저장소 sprites_hd/climate.png와 같다
    # 새 칸: 비지 않음, 알파 {0, 255}, 색 ⊆ 저장소 시트의 색, 불투명 상자 키가 대기 키 ±2
    assert len(added.moves) == 5 and added.cells == tuple(range(192, 197))

def test_add_launch_refuses_art_that_leaves_the_cell(qapp, tmp_path):
    # 위 strip에서 2번 칸 그림만 세로 2배 → hd_pilot.PilotError("칸(...) 밖으로")
    with pytest.raises(hd_pilot.PilotError, match="밖으로"):
        launch_art.add_launch("climate", strip, out=tmp_path)

def test_add_launch_replaces_an_existing_launch_in_place(qapp, tmp_path):
    # 한 번 넣은 tmp를 source로 다시 넣으면 칸 번호·시트 크기가 같다

def test_measure_reads_the_launch_strike_frame(qapp, tmp_path):
    # 위 strip을 넣은 tmp를 잰다: faces 5개, reach["box"] == 24, reach["frame"] == 1, walls는 정수

def test_retarget_data_rewrites_only_the_launch_line(tmp_path):
    # characters/budget.json을 tmp에 복사 → retarget_data → launch: anim "launch", frames 없음, ticks [5, 8, 5, 6, 6]
    # 다른 줄의 글자는 그대로, launch의 hits·그 밖 값은 그대로. 두 번 부르면 ValueError

def test_prepare_writes_the_codex_inputs(qapp, tmp_path):
    folder = launch_art.prepare("climate", tmp_path / "a")
    # canon·idle·walk·guide 1536×1024 RGBA, guide에 빨간 화소, generated/ 있음
    # 요청서: '{' 없음, "Keep each fighter exactly as in the attached reference illustration", ACTIONS["climate"].strike 포함

def test_board_draws_one_row_per_character(qapp, tmp_path):
    # 줄 하나와 둘로 그린 그림의 높이가 늘고 폭은 같다
```

- [ ] **Step 2: 실패를 본다**

Run: `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe -m pytest tests/test_ministry_fighter_launch_art.py -q`
Expected: FAIL(`launch_art`·`sheet.LAUNCH_FROM` 없음)

- [ ] **Step 3: `sheet.py` 표 둘·`build` 끝, `launch_art.py`·`launch_request.md`·CLI를 만든다.** `tests/test_source_layout.py`의 도구 목록에 `"dev_ministry_fighter_launch_art"`, `tests/test_ministry_fighter_art.py::test_sheet_lists_every_move_with_one_cell_per_frame`의 동작 이름 비교를 `set(moves) | ({sheet.LAUNCH_ANIM} if character in sheet.LAUNCH_DRAWN else set())`로 바꾼다(`launch`는 5장).

- [ ] **Step 4: 통과를 본다**

Run: `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe -m pytest tests/test_ministry_fighter_launch_art.py tests/test_ministry_fighter_art.py tests/test_source_layout.py tests/test_ministry_fighter_tools.py::test_committed_sheet_is_what_the_art_sources_bake -q`
Expected: PASS(`LAUNCH_DRAWN`이 비어 있어 저장소 시트는 그대로)

- [ ] **Step 5: 커밋**

```bash
git add tools/ministry_fighter_art/sheet.py tools/ministry_fighter_art/launch_art.py tools/ministry_fighter_art/launch_request.md tools/dev_ministry_fighter_launch_art.py tests/test_ministry_fighter_launch_art.py tests/test_ministry_fighter_art.py tests/test_source_layout.py
git commit -m "feat(ministry-fighter): 올려치기 전용 그림 도구(도트 베끼기·다섯 장 넣기·잰 값·준비물)"
```

### Task 2: 기후부 — 그리기, 넣기, 비교 영상 (사용자 확인에서 멈춤)

**Files:**
- Modify: `ministry_fighter/data/2026/sprites_hd/climate.png`·`.json`, `ministry_fighter/data/2026/sprites/climate.png`·`.json`, `ministry_fighter/data/2026/characters/climate.json`
- Modify: `tools/ministry_fighter_art/sheet.py`(`LAUNCH_DRAWN = ("climate",)`), `tests/test_ministry_fighter_content.py:1416-1421`, `tests/test_ministry_fighter_launch_art.py`
- Modify: `docs/work/2026-11-13-ministry-fighter.md`(새 절 '올려치기 전용 그림')

**Interfaces:**
- Consumes: 과제 1의 CLI·`launch_art`·`sheet.LAUNCH_DRAWN`
- Produces: 시험 파일의 `DRAWN = ("climate",)`(묶음마다 늘린다)와 그 위에 매개변수로 도는 받아들이기 시험 셋

- [ ] **Step 1: 기준을 본다** — README 규칙, `reference/climate.png`, 저장소 새 그림의 대기·`walk_f`·지금 빌린 다섯 장(`special_rise` 0·1·4·5·6)을 Read로 본다. `ACTIONS["climate"].hands`를 본 대로 적는다.

- [ ] **Step 2: 준비물과 Codex 둘(후보 A·B)**

Run: `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe tools/dev_ministry_fighter_launch_art.py --prepare climate --out <WORK>`
그다음 Git Bash, 배경 실행:
```bash
W=/d/04_Project/GC/MyDesktopCalendar/output/design/ministry-fighter-sprite-redraw/launch-art-20261123
printf '%s\n' $W/climate/a $W/climate/b | xargs -P 7 -I{} bash -c 'cd "{}" && date > started.txt && codex exec -m gpt-6.2-sol -c model_reasoning_effort="medium" -s workspace-write --skip-git-repo-check -C . -i canon.png -i idle.png -i walk.png -i guide.png < codex_prompt.md > codex_log.txt 2>&1; echo "exit=$?" >> codex_log.txt; date > finished.txt'
```
Expected: 두 폴더에 `generated/launch.png`(1536×1024 RGBA), `codex_log.txt` 끝 `exit=0`

- [ ] **Step 3: 비교판**

Run: `... tools/dev_ministry_fighter_launch_art.py --board climate climate --out <WORK>`
Expected: `climate_board.png`·`climate_numbers.md`. 후보마다 넣기 성공, `worse` 아님, 벽 0, 얼굴 비 0.85~1.13. 어긋난 후보는 요청서 끝에 `Correction: <잰 값으로 본 이유>` 줄을 더해 그 후보만 다시 그린다(후보당 두 번까지). 비교판을 Read로 보고 손·장비·단정함을 확인해 하나를 고른다(고른 이유를 작업 기록에).

- [ ] **Step 4: 바꾸기 전 영상**

Run: `... tools/dev_ministry_fighter_reel.py --launch climate --out <WORK>/climate-video/before --ffmpeg <ffmpeg>`
Expected: `before/launch.mp4`

- [ ] **Step 5: 받아들이기 시험을 쓴다(RED)** — `tests/test_ministry_fighter_launch_art.py`

```python
DRAWN = ("climate",)                  # 전용 그림을 넣은 캐릭터(묶음마다 더한다)

def test_drawn_list_is_the_sheet_list():
    assert set(sheet.LAUNCH_DRAWN) == set(DRAWN) and len(sheet.LAUNCH_DRAWN) == len(DRAWN)

@pytest.mark.parametrize("character", DRAWN)
def test_drawn_launch_uses_its_own_five_frames(edition, character):
    move = edition.fighters[character].moves[content.LAUNCH]
    assert (move.anim, move.frames, move.ticks) == ("launch", None, launch_art.TICKS)
    assert move.total == 30 and move.hits[0].active == (7, 10) and move.frame_at(7) == move.frame_at(10) == 1
    fighter = edition.fighters[character]
    assert len(fighter.sheet.animations["launch"]) == len(fighter.sheet_hd.animations["launch"]) == 5

@pytest.mark.parametrize("character", DRAWN)
def test_launch_art_has_the_build_of_the_walk(character):
    faces = launch_art.measure(character, DATA / "sprites_hd").faces
    found = [f for f in faces if f is not None]
    if character != "family":                 # 얼굴(피부색) 없는 정령
        assert len(found) >= 3 and all(0.85 <= f <= 1.13 for f in found), faces

@pytest.mark.parametrize("character", DRAWN)
def test_launch_art_reaches_like_the_dots(character):
    measured = launch_art.measure(character, DATA / "sprites_hd")
    assert not measured.worse and measured.walls == 0, (measured.reach, measured.walls)
```

Run: `... -m pytest tests/test_ministry_fighter_launch_art.py -q`
Expected: FAIL(`LAUNCH_DRAWN`이 비었고 `launch` 그림이 없다)

- [ ] **Step 6: 넣는다**

1. `... tools/dev_ministry_fighter_launch_art.py --adopt climate:<고른 후보> --out <WORK>`
2. `sheet.py`: `LAUNCH_DRAWN = ("climate",)`
3. `... tools/dev_ministry_fighter_bake.py`(도트 시트 다시 굽기), `... tools/dev_ministry_fighter_hd.py --menu --check`
4. `tests/test_ministry_fighter_content.py::test_frames_pick_cells_of_the_animation`을 `copy`에서 `climate.json`의 `launch`에 `anim="special_rise", frames=[0, 1, 4, 5, 6]`을 넣어 불러 보는 시험으로 바꾼다(장 고르기 기능은 남는다, 쓰는 캐릭터가 없어질 뿐). 같은 파일의 `frames` 오류 시험 둘은 그대로 둔다.

Expected: `git status --short ministry_fighter/data`가 `sprites/climate.*`·`sprites_hd/climate.*`·`characters/climate.json`만 보인다. 메뉴 검사 0.

- [ ] **Step 7: 통과를 본다**

Run: `... -m pytest tests/test_ministry_fighter_launch_art.py tests/test_ministry_fighter_art.py tests/test_ministry_fighter_hd_align.py tests/test_ministry_fighter_hd_menu.py tests/test_ministry_fighter_content.py tests/test_ministry_fighter_tools.py tests/test_ministry_fighter_movelist.py -q`
Expected: PASS(특히 `test_the_shipped_fine_sheet_puts_every_torso_on_the_dot_torso`·`test_every_fine_sheet_keeps_its_art_inside_its_cells`·`test_committed_sheet_is_what_the_art_sources_bake`)

- [ ] **Step 8: 비교 영상**

Run: `... tools/dev_ministry_fighter_reel.py --launch climate --out <WORK>/climate-video/after --ffmpeg <ffmpeg>`, 그다음 `<ffmpeg> -i before/launch.mp4 -i after/launch.mp4 -filter_complex hstack -c:v libx264 -pix_fmt yuv420p compare.mp4`
Expected: `climate-video/compare.mp4`(왼쪽 지금, 오른쪽 새 그림)

- [ ] **Step 9: 기록·커밋**

작업 기록에 고른 후보·이유·잰 값·영상 경로를 적고:
```bash
git add ministry_fighter/data/2026/sprites/climate.png ministry_fighter/data/2026/sprites/climate.json ministry_fighter/data/2026/sprites_hd/climate.png ministry_fighter/data/2026/sprites_hd/climate.json ministry_fighter/data/2026/characters/climate.json tools/ministry_fighter_art/sheet.py tools/ministry_fighter_art/launch_art.py tests/test_ministry_fighter_launch_art.py tests/test_ministry_fighter_content.py docs/work/2026-11-13-ministry-fighter.md
git commit -m "feat(ministry-fighter): 기후부 올려치기 전용 그림(바람개비 봉 휘둘러 올림)"
```

- [ ] **Step 10: 사용자 확인 — 멈춤.** `compare.mp4`와 비교판을 SendUserFile로 보내고 승인을 기다린다. 고칠 점이 나오면 요청서 틀(`launch_request.md`)부터 고쳐 기후부를 다시 그리고 이 과제를 되풀이한다.

### Task 3: 1묶음 일곱 명 (`defense budget finance foreign culture science education`)

**Files:**
- Modify: 그 일곱의 `sprites/<id>.*`·`sprites_hd/<id>.*`·`characters/<id>.json`
- Modify: `tools/ministry_fighter_art/launch_art.py`(`ACTIONS` 일곱), `tools/ministry_fighter_art/sheet.py`(`LAUNCH_DRAWN`), `tests/test_ministry_fighter_launch_art.py`(`DRAWN`), 작업 기록

**Interfaces:**
- Consumes: 과제 1·2와 같다. `retarget_data`가 기획처·국방부의 `ticks`를 `[5, 8, 5, 6, 6]`으로 바꾼다.

- [ ] **Step 1: 기준을 본다** — 일곱의 기준 그림과 새 그림 대기·걷기·빌린 장을 보고, 설계 표의 모습대로 `ACTIONS`를 적는다(여성 `woman=True`: 국방부·기획처·외교부·과기정통부·교육부. 국방부는 앉았다 일어서며 주먹 올려 지르기, 발차기 아님. 문체부만 `feet`를 `The standing foot stays flat on the ground in every pose (no jump); only poses 3 and 4 lift the kicking leg.`로).
- [ ] **Step 2: 준비물·Codex 14개(일곱 × A·B, 동시 7)** — 과제 2 Step 2와 같은 명령, 폴더 목록만 일곱 × a·b. Expected: 14개 모두 `exit=0`·`generated/launch.png`.
- [ ] **Step 3: 비교판** `--board batch1 <일곱> --out <WORK>` → 어긋난 후보 다시 그리기(후보당 두 번까지) → 캐릭터마다 제 추천과 이유를 `batch1_numbers.md`에.
- [ ] **Step 4: 사용자 확인 — 멈춤.** `batch1_board.png`와 추천을 보내고 고른 것을 기다린다.
- [ ] **Step 5: 받아들이기 시험 RED** — `DRAWN`에 일곱을 더하고 `... -m pytest tests/test_ministry_fighter_launch_art.py -q` → 일곱에서 FAIL.
- [ ] **Step 6: 넣는다** — `--adopt id:cand ×7`, `LAUNCH_DRAWN`에 일곱, 도트 다시 굽기, `--menu --check`. Expected: `git status --short ministry_fighter/data`가 그 일곱의 파일만.
- [ ] **Step 7: 통과** — 과제 2 Step 7 명령. Expected: PASS.
- [ ] **Step 8: 묶음 끝 quick** — `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe tools/verify.py quick --tests tests/test_ministry_fighter_*.py tests/test_source_layout.py tests/test_security_scan_rules.py tests/test_packaging.py`(배경, 약 17분, 도는 동안 추적 파일 고치지 않음). Expected: `output/harness/<run-id>/summary.md` passed. 실행 ID를 작업 기록에.
- [ ] **Step 9: 커밋** — `feat(ministry-fighter): 올려치기 전용 그림 1묶음(국방·기획·재경·외교·문체·과기·교육)`

### Task 4: 2묶음 일곱 명 (`veterans labor unification land industry interior family`)

과제 3과 같은 걸음(Step 1~9). 다른 점:
- 여성 `woman=True`: 통일부. 성평등부는 정령이라 `woman=False`, 얼굴 시험은 건너뛴다(시험에 이미 있음).
- `retarget_data`가 보훈부·노동부·성평등부의 `ticks`를 바꾼다.
- 행안부 효과는 위로 퍼지는 소리 고리(윤곽선 도트), 성평등부는 파랑·빨강 불꽃 줄기.
- 커밋: `feat(ministry-fighter): 올려치기 전용 그림 2묶음(보훈·노동·통일·국토·산업·행안·성평등)`

### Task 5: 3묶음 일곱 명 (`sme ocean justice agriculture welfare boss_finance boss_budget`)

과제 3과 같은 걸음(Step 1~9). 다른 점:
- 여성 `woman=True`: 중기부·농식품부·복지부. 중기부는 노트북을 퍼 올림, 발차기 아님.
- `retarget_data`가 해수부의 `ticks`를 바꾼다.
- 진화 보스 둘: `canon.png`는 `reference/boss_finance.png`·`boss_budget.png`. 기획처 보스의 아우라는 지금 새 그림 대기·걷기의 도트 처리 그대로(요청서 `hands` 뒤에 `Keep the aura exactly as the crisp pixel dots of images 2 and 3, no glow.`).
- 묶음 끝 시험 뒤 `sheet.LAUNCH_DRAWN`이 22명 모두인지 `set(sheet.LAUNCH_DRAWN) == set(sheet.LAUNCH_FROM)`을 `test_drawn_list_is_the_sheet_list` 옆에 더한다(RED는 묶음 넣기 전에 본다).
- 커밋: `feat(ministry-fighter): 올려치기 전용 그림 3묶음(중기·해수·법무·농식품·복지·보스 둘)`

### Task 6: 마무리 — 22명 모음 영상, 문서, 체험판 26판 로컬

**Files:**
- Modify: `docs/MINISTRY_FIGHTER.md`(콤보·→↓→ 묶음 줄 뒤에 '올려치기 그림' 한 줄), `docs/superpowers/specs/2026-11-20-ministry-fighter-combo-design.md:335`(전용 그림을 넣었다는 한 줄과 새 설계 링크), `docs/superpowers/specs/2026-11-23-ministry-fighter-launch-art-design.md`('확인' 절에 결과), 작업 기록
- 체험판: `output/design/ministry-fighter-20261113/web/rebuild_local.sh`(추적 안 함)

- [ ] **Step 1: 22명 모음 영상** — `... tools/dev_ministry_fighter_reel.py --launch --out <WORK>/all-video --ffmpeg <ffmpeg>` → `launch.mp4`. Expected: 22명 모두 이름 띠와 보기 콤보.
- [ ] **Step 2: 사용자 확인 — 멈춤.** 영상을 보내고 답을 기다린다. 고칠 캐릭터가 나오면 그 캐릭터만 과제 3 Step 2~7을 되풀이한다.
- [ ] **Step 3: 문서** — 계약 문서 한 줄(22명 전용 다섯 장, 도트 시트는 빌린 장을 끝 칸에 베낌, `frames` 기능은 남았지만 쓰는 캐릭터 없음, 6명 틱 나눔), 콤보 설계 335줄 뒤 한 줄, 설계 '확인' 절에 실행 ID·결과. AGENTS 크기 한도와 무관(AGENTS는 고치지 않는다).
- [ ] **Step 4: 체험판 26판 로컬 묶기** — `bash output/design/ministry-fighter-20261113/web/rebuild_local.sh`(메인 작업 폴더 기준 경로는 25판 기록과 같다). Expected: 터치 판정 시험 통과, 바뀐 그림 파일 = 대전 시트 22·도트 시트 22(메뉴 시트는 그대로). 로컬 `#free=climate,justice`에서 올려치기를 눌러 새 장이 보이는지 본다. **게시는 사용자 확인 뒤**(아티팩트 `HHk9hpZL8wfRM6jdG3y2CP`, 바뀐 그림과 페이지만).
- [ ] **Step 5: 마지막 quick** — 과제 5의 quick 뒤에 코드가 바뀌었으면 다시 돌린다(문서만 바뀌었으면 링크·사실만 확인). Expected: passed, 실행 ID 기록.
- [ ] **Step 6: 커밋·메모** — `docs(ministry-fighter): 올려치기 전용 그림 22명 마무리 기록`, 메모 파일 `project_ministry_fighting_game.md`의 최신 재개 지점 갱신.
