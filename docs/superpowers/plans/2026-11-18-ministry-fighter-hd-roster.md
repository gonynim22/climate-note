# 정부대전 나머지 21명 128픽셀 동작 그림 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 기후부를 뺀 21명(일반 19명 + 진화 보스 둘)의 대전 동작을 Codex로 128픽셀 새 그림으로 그려 `sprites_hd/`에 굽고, 다 끝난 뒤 한 번에 볼 모아 보기 영상을 만든다.

**Architecture:** 그림 그리기만 Codex가 하고, 준비물·조립·검사·굽기는 저장소 도구가 한다. 내가 캐릭터마다 준비물 폴더(목표 크기의 대기 자세, 옛 도트 동작 띠, 판정 목표, 요청서)를 만들면, Codex(`codex exec`, 캐릭터마다 따로, 일곱씩 동시에)가 자세 목록을 짜고 그림을 그린 뒤 저장소 도구로 조립·검사하며 목표에 맞을 때까지 다시 그린다. 그다음 기존 `hd_align` 굽기로 옛 도트 몸통 자리에 맞추고 판정 대조표로 확인한다. 몸통 재기는 기후부 겉옷 색에 묶인 규칙을 '그 시트의 대기 자세에서 몸통 색을 뽑는' 규칙으로 일반화한다.

**Tech Stack:** Python 3.13, numpy·scipy·Pillow(개발 도구, 게임 런타임 아님), PySide6 QImage(기존 굽기), pytest, Codex CLI 0.169(`gpt-6.2-sol`, 추론 medium, built-in image_gen), ffmpeg(영상)

**상태(2026-11-18):** 과제 1~8 구현·최종 검토 고침 끝(시트 `c483b0f`), 사용자 확인 대기. 계획과 달라진 판단(몸통 색 뽑기 방식, 다시 그리기 기준, 얼굴 규칙, 해수부 스웨터)은 작업 기록 '나머지 21명 128' 절.

**Spec:** 작업 기록 `docs/work/2026-11-13-ministry-fighter.md`의 '기후부 128 Codex v2' 절 끝 '다음 세션' 항목, 기후부 시험판 `output/design/ministry-fighter-sprite-redraw/climate-motion-128-v1/`(README·build_pilot.py·generated/*.prompt.txt)와 v2 요청서 `climate-motion-128-v2-request/REQUEST.md`(메인 작업 폴더), 그리고 아래 '정한 것'.

## 정한 것

1. **대상 21명**: 일반 19명과 진화 보스 둘(`boss_finance`·`boss_budget`)(사용자 2026-11-18 "넣어야지"). 기후부는 v2 확정본 그대로 두고 다시 굽지 않는다.
2. **Codex**: `gpt-6.2-sol`, 추론 medium(사용자 2026-11-18). 캐릭터마다 `codex exec`를 따로 띄워 **일곱씩 동시에** 돌린다(사용자 2026-11-18, GPT Pro라 사용량 한도 걱정 없음 → 20명이 7·7·6 세 차례). 한 세션 안에서 그림을 동시에 그리는지는 Codex에 맡긴다.
3. **확인**: 21명이 다 끝난 뒤 모아 보기로 한 번에(사용자 2026-11-18). 중간에는 묻지 않는다. 첫 한 명(국방부)은 도구 점검용으로 먼저 돌리지만 사용자에게 보내지 않는다.
4. **크기**: 모든 캐릭터가 새 그림 3화소 = 도트 1칸(`dot_scale` 3)이다. 그래서 화면에서 화소 크기가 모두 같다. 128 대기 자세 모음은 캐릭터마다 장비까지 128화소로 맞춘 것이라 게임 크기가 아니다. 캐릭터마다 **옛 도트 대기 자세와 실루엣이 가장 잘 겹치는 키**를 골라(옛 키 ×3 근처, 국방부 약 99·재경부 보스 약 153) 대기 자세 원본에서 같은 방법(비율 유지 최근접 축소, 48색)으로 다시 줄인다. 캐릭터 사이 키 차이는 지금 도트처럼 남는다(선택 화면 일러스트 결정 '나'와 같은 원칙).
5. **판정은 그대로**: 기술·판정·장 수·균형 숫자는 바꾸지 않는다. 그림을 판정에 맞춘다(기후부 때 사용자 "네 추천대로"). 판정 목표는 처음 요청부터 넣어 다시 그리는 일을 줄인다.
6. **기본값**: 게임 기본은 여전히 옛 도트다(`--hd`일 때만 새 그림). 기본값을 바꿀지, 미룬 사소(`HdAtlas` isNull 물러나기, 왼쪽 볼 때 0.67칸)는 모아 보기 승인 뒤 사용자에게 묻는다.
7. **시트 파일**: `sprites_hd/*.png`는 색 목록(인덱스) PNG로 쓴다(화소는 같다). 21명이 더해져 EXE가 커지는 것을 줄이려는 것이다(기후부 RGBA 0.77MB).

## Global Constraints

- 파이썬은 `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe -X utf8`(작업 폴더 `.claude/worktrees/ministry-fighter`에는 `.venv`가 없다). Bash에서 맨 `python`을 부르지 않는다.
- Codex 명령: `codex exec -m gpt-6.2-sol -c model_reasoning_effort="medium" -s workspace-write --skip-git-repo-check -C <캐릭터 폴더> "<요청>"`. Codex는 자기 캐릭터 폴더에만 쓴다. 저장소·다른 캐릭터 폴더·v1/v2 폴더는 고치지 않는다.
- Codex 작업 폴더는 메인 작업 폴더 `output/design/ministry-fighter-sprite-redraw/motion-128/<id>/`(추적 안 함).
- 새 그림은 이진 투명도(불투명 기준 200), 캐릭터 대기 자세의 48색 안, 오른쪽 보기다. 옛 시트의 동작 이름·동작별 장 수와 똑같다(`content._fine_sheet`가 검사).
- `sprites/`(옛 도트)·`characters/`(기술)·`sprites_hd/climate.*`의 화소는 바꾸지 않는다. 기후부 시트는 인덱스 PNG로 다시 써도 화소가 같아야 한다.
- 앱 모듈을 import하는 스크립트는 실제 AppData를 건드리지 않는다(`content`만 읽는다, `security` import 금지).
- `bare except`·`random`·이름 끝 `ip` 금지(AGENTS.md). git add는 경로를 적는다(작업 폴더에 다른 세션의 미추적 기록이 있다).
- 과제마다 그 과제가 바꾼 파일의 시험만, 끝에 `quick` 한 번(사용자 결정 2026-11-14). main 병합·push는 하지 않는다.

## Review Focus

1. **머리 위나 옆으로 큰 소품이 있는 캐릭터**(과기부 드론, 기획처 보스의 큰 펜, 해수부 노와 그물) — 키를 소품까지 잰 높이로 맞추면 몸이 작아진다. 키 고르기가 몸 실루엣을 따른다. 과제 2 시험.
2. **피부색 얼굴이 없거나 가려진 캐릭터**(성평등부 정령, 국토부 선글라스, 노동부 안전모) — 몸통 재기가 얼굴 없이도 가운데 몸 줄을 쓴다. 과제 1 시험.
3. **Codex 그림에서 두 자세가 붙어 있음** — 자르다 팔·소품이 잘린 채 조립되지 않고, 어느 묶음 몇째 칸인지 말하며 멈춘다. 과제 3 시험.
4. **보스의 큰 칸**(옛 칸 101×66) — 새 칸이 대기 키 약 153화소와 큰 소품을 담고, 굽기에서 칸 밖으로 밀리지 않는다. 과제 2 시험.
5. **한 시트 색이 255개를 넘음**(보스 오라 등) — 인덱스 PNG 대신 RGBA로 써서 화소를 잃지 않는다. 과제 4 시험.

---

### Task 1: 몸통 재기 일반화

**Files:**
- Create: `tools/ministry_fighter_art/torso.py`
- Modify: `tools/ministry_fighter_art/hd_align.py:27-93,101-131`(`TORSO`·`face_box`·`torso_x`·`shifts`)
- Test: `tests/test_ministry_fighter_hd_align.py`(기존 시험 고침), `tests/test_ministry_fighter_torso.py`(새)

**Interfaces:**
- Produces(`torso.py`, Qt 없음, numpy·scipy만):
  - `OPAQUE = 200`, `MIN_PIXELS = 4`, `COVERAGE = 0.7`, `MAX_COLORS = 6`
  - `face_box(px: np.ndarray) -> tuple[int, int, int, int] | None` — `hd_align.face_box`를 옮김(같은 피부색 규칙)
  - `body_rows(px: np.ndarray) -> slice` — 얼굴이 있으면 `얼굴 가운데 줄 ~ 얼굴 아래 + 얼굴 키×2`, 없으면 불투명 범위 높이의 35%~65%
  - `sample_colors(idle: np.ndarray) -> np.ndarray` — (k, 3) uint8. `body_rows` 안, 피부 아닌 불투명 화소 중 가운데 열(얼굴 가로 범위, 얼굴이 없으면 불투명 범위 가운데 30%)에서 많은 색부터 `COVERAGE`를 채울 때까지, 최대 `MAX_COLORS`개
  - `torso_x(px: np.ndarray, colors: np.ndarray) -> float | None` — `body_rows` 안 그 색 화소 열의 중앙값, `MIN_PIXELS` 미만이면 None
- Produces(`hd_align.py`):
  - `TORSO`는 '덮어쓰기 규칙'으로 남는다(`{"climate": _climate_jacket}`). 없으면 그 시트의 `idle` 첫 장에서 `torso.sample_colors`로 뽑은 색을 쓴다.
  - `torso_rule(character: str, idle: np.ndarray) -> Callable[[np.ndarray], float | None]`
  - `shifts(...)`는 옛 시트·새 시트 각각의 `idle` 첫 장으로 규칙을 만든다. 시그니처는 그대로.
  - `face_box`는 `torso.face_box`를 다시 내보낸다(기존 호출 유지).

- [ ] **Step 1: 실패하는 시험을 쓴다** — `tests/test_ministry_fighter_torso.py`

```python
def test_sampled_colors_are_the_jacket_not_a_prop_held_to_the_side():
    # 합성 그림: 피부 얼굴 8×8(위), 그 아래 겉옷 A색 12×16, 얼굴 가로 범위 밖에 소품 B색 3×24
    colors = torso.sample_colors(figure)
    assert JACKET in colors.tolist() and PROP not in colors.tolist()

def test_torso_without_a_face_uses_the_middle_rows():
    # 피부색 없는 합성 그림(정령): 가운데 몸 C색 10×20, 위쪽 넓은 불꽃 D색
    assert torso.face_box(spirit) is None
    assert abs(torso.torso_x(spirit, torso.sample_colors(spirit)) - BODY_MID_X) <= 1

def test_too_few_body_pixels_is_unknown():
    assert torso.torso_x(tiny, np.array([JACKET], np.uint8)) is None
```

`tests/test_ministry_fighter_hd_align.py`에서 `test_a_character_without_a_torso_rule_is_refused`를 지우고 아래로 바꾼다.

```python
def test_sampled_colors_agree_with_the_climate_jacket_rule():
    """뽑은 색 규칙이 기후부 겉옷 규칙과 거의 같은 몸통을 잰다(옛 도트·새 그림 모두)."""
    for folder in (DATA / "sprites", DATA / "sprites_hd"):
        image, manifest = _sheet_image(folder, "climate")
        px = hd_align.rgba(image)
        idle = hd_align.cell_pixels(px, manifest, manifest["animations"]["idle"][0])
        colors = torso.sample_colors(idle)
        pairs = [(hd_align.torso_x(cell, "climate"), torso.torso_x(cell, colors)) for cell in _all_cells(px, manifest)]
        known = [(a, b) for a, b in pairs if a is not None and b is not None]
        assert sum(abs(a - b) <= 1 for a, b in known) >= 0.9 * len(known)

def test_a_character_without_an_override_uses_colors_from_its_own_idle():
    rule = hd_align.torso_rule("defense", idle_px)
    assert rule(idle_px) is not None
```

- [ ] **Step 2: 실패를 본다** — Run: `...python.exe -m pytest tests/test_ministry_fighter_torso.py tests/test_ministry_fighter_hd_align.py -q` / Expected: FAIL(`torso` 모듈 없음)
- [ ] **Step 3: `torso.py`를 만들고 `hd_align`이 쓰게 한다** — 기후부는 `TORSO` 덮어쓰기라 결과가 그대로다.
- [ ] **Step 4: 통과를 본다** — 같은 명령 / Expected: 모두 PASS(기존 `test_baking_the_shipped_fine_sheet_again_changes_nothing` 포함). 90%를 못 넘으면 `COVERAGE`·`MAX_COLORS`를 바꾸지 말고 어느 장이 다른지 먼저 본다.
- [ ] **Step 5: 커밋** — `git add tools/ministry_fighter_art/torso.py tools/ministry_fighter_art/hd_align.py tests/test_ministry_fighter_torso.py tests/test_ministry_fighter_hd_align.py` / `feat(ministry-fighter): 몸통 재기를 대기 자세 색 뽑기로 일반화`

### Task 2: 캐릭터 준비물 만들기(`hd_pilot.brief`)

**Files:**
- Create: `tools/ministry_fighter_art/hd_pilot.py`, `tools/ministry_fighter_art/hd_request.md`(요청서 틀)
- Test: `tests/test_ministry_fighter_hd_pilot.py`

**Interfaces:**
- Consumes: `torso.sample_colors`·`torso.torso_x`·`torso.face_box`(Task 1), `content.load_edition`·`Move.frame_at`·`Hit.box`(기존)
- Produces(`hd_pilot.py`, Qt 없음):
  - 상수 `DOT_SCALE = 3`, `PAD_X = 32`, `PAD_TOP = 48`, `COLORS = 48`, `SLACK_PX = 6`, `MAIN = ROOT.parents[2]`(메인 작업 폴더), `ROSTER = MAIN / "output/design/ministry-fighter-sprite-redraw/roster-idle-128px/manifest.json"`, `CANON = ROOT / "tools/ministry_fighter_art/reference"`
  - `geometry(old_cell: tuple[int, int], old_origin: tuple[int, int]) -> tuple[tuple[int, int], tuple[int, int]]` — `(cell, origin)`, `cell = (w*3 + 2*PAD_X, h*3 + PAD_TOP)`, `origin = (ox*3 + PAD_X, oy*3 + PAD_TOP)`
  - `derive_idle(source: Path, bbox: list[int], threshold: int, height: int) -> PIL.Image.Image` — 원본을 bbox로 자르고 알파 ≥ threshold만 남겨 비율 유지 최근접 축소, 불투명 화소만 `Image.Quantize.MAXCOVERAGE` 48색, 이진 투명도. 위아래·좌우 여백 없음(그림 상자 그대로)
  - `fit_height(old_idle: np.ndarray, source: Path, bbox: list[int], threshold: int, heights: range = range(80, 181)) -> tuple[int, float]` — 높이마다 축소한 알파 실루엣과 옛 대기 실루엣(×3 최근접)을 발 줄(맨 아래)과 몸통 x(`torso`)로 맞춰 겹친 비율(IoU)을 재고 가장 높은 `(height, iou)`
  - `brief(character: str, out: Path, *, roster: Path = ROSTER, edition=None) -> dict` — 아래 파일을 쓰고 brief 내용을 돌려준다
    - `out/brief.json`: `character, short_name, stance, dot_scale, cell, origin, target_height, fit{height, iou, plain_height}, palette_size, anims{이름: {slots, frames[{ticks, phase, hit, old_torso_dx, front_limit_px, back_limit_px}]}}, hits[{move, name, anim, hit, frame, band_px[lo, hi], front_px}]`
      - `phase`: 기술 동작이면 첫 타격 틱 전 장 `startup`, 타격 틱이 든 장 `active`, 뒤 `recovery`. 기술이 아닌 동작은 `loop`
      - `old_torso_dx`: 그 장 옛 도트 몸통 x − 기준점 x(도트, 모르면 null)
      - `front_px`: `(hit.box 앞끝 − old_torso_dx) × 3`(새 그림 몸통에서 앞으로 잰 화소), `band_px`: `(hit.box 아래, 위) × 3`
      - `front_limit_px`·`back_limit_px`: 그 장 옛 도트 그림의 앞·뒤 끝(몸통 기준) ×3 + `SLACK_PX`
    - `out/idle.png`: `derive_idle(..., fit 높이)`. 기준 대기 자세이자 팔레트
    - `out/old/<동작>.png`: 옛 도트 장을 ×4로 키워 나란히, 기준점 십자·몸통 초록선·타격 상자 빨강, 장 번호
    - `out/refs/`: 승인 대기 자세 `idle-128.png`·`idle-4x.png`(roster), 대표 일러스트 `reference/<id>.png`
    - `out/REQUEST.md`: `hd_request.md` 틀에 이름·형·목표 키·기술 이름·모델을 채운 요청서(아래 Step 3)

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
def test_geometry_scales_the_old_cell_and_pads_it():
    assert hd_pilot.geometry((75, 50), (28, 48)) == ((289, 198), (116, 192))
    assert hd_pilot.geometry((101, 66), (38, 64)) == ((367, 246), (146, 240))   # 기획처 보스

def test_derive_idle_has_the_asked_height_48_colors_and_binary_alpha(tmp_path): ...
    # 합성 원본 400×800 → height 120: 결과 키 120, 불투명 색 ≤ 48, 알파 ∈ {0, 255}

def test_fit_height_follows_the_body_not_a_tall_prop(tmp_path):
    # 옛 도트: 몸 10×30 + 머리 위 소품 2×4(전체 34칸 → ×3 = 102화소).
    # 새 원본: 몸 100×300 + 머리 위 소품 20×200(전체 500). 몸이 90화소가 되는 전체 키는 150이다.
    height, iou = hd_pilot.fit_height(old, source, bbox, 128)
    assert abs(height - 150) <= 6            # 소품까지 잰 키를 102에 맞춘 값(몸 61화소)이 아니다
    assert iou > 0.6

def test_fit_height_of_climate_is_close_to_its_approved_128():
    height, _ = hd_pilot.fit_height(climate_old_idle, *climate_roster_source)
    assert 118 <= height <= 132

def test_brief_matches_the_old_sheet_and_every_hit(tmp_path, edition):
    data = hd_pilot.brief("defense", tmp_path, edition=edition)
    old = edition.fighters["defense"].sheet
    assert {a: v["slots"] for a, v in data["anims"].items()} == {a: len(c) for a, c in old.animations.items()}
    assert len(data["hits"]) == sum(len(m.hits) for m in edition.fighters["defense"].moves.values())
    assert Image.open(tmp_path / "idle.png").getbbox()[3] - Image.open(tmp_path / "idle.png").getbbox()[1] == data["target_height"]
    text = (tmp_path / "REQUEST.md").read_text(encoding="utf-8")
    assert "gpt-6.2-sol" in text and "국방부" in text and "{{" not in text

def test_brief_for_a_boss_fits_its_idle_in_the_cell(tmp_path, edition):
    data = hd_pilot.brief("boss_budget", tmp_path, edition=edition)
    assert data["target_height"] + 2 <= data["origin"][1]
```

- [ ] **Step 2: 실패를 본다** — Run: `...python.exe -m pytest tests/test_ministry_fighter_hd_pilot.py -q` / Expected: FAIL(`hd_pilot` 없음)
- [ ] **Step 3: `hd_pilot.brief`와 요청서 틀을 만든다.** 요청서 틀(`hd_request.md`, 한국어, Codex용)에 들어갈 것:
  - 모델·폴더·파이썬·쓰기 범위(Global Constraints), 보고는 `REPORT.md` 한국어
  - 정체성: `refs/idle-128.png`·`idle-4x.png`가 승인된 모습·도트 양식, `refs/<id>.png`는 옷·소품 참고. 3.5등신, 오른쪽 보기, 두 팔·두 다리, 손가락·엄지 방향, 단정한 자세(넓게 벌린 다리·몸매 강조 없음), 글자·칸선·바닥·그림자·효과·상대 없음, 배경 완전 투명. 기후부 v1 `generated/*.prompt.txt` 머리말을 본보기로 경로를 적는다
  - 자세 짜기: `old/<동작>.png`를 보고 같은 동작을 새 그림으로. 동작마다 장 수(`brief.json`)에 맞춰 `poses.json`(`{"poses": {id: 설명}, "sequences": {동작: [장마다 자세 id]}}`)을 쓴다. 같은 자세를 여러 장에 다시 써도 된다(고유 자세 55~75개, 기후부 65개). `idle`은 `idle.png` 그대로라 그리지 않는다
  - 그림 묶음: 1536×1024 투명, **4열×2줄, 첫 칸은 `idle.png`와 같은 대기 자세(크기 기준), 나머지 7칸이 새 자세**. 칸 사이 넓은 투명 틈. `generated/NN-이름.png`·`.prompt.txt`, `generated/manifest.json`(`{"sheets": [{"file", "columns": 4, "rows": 2, "reference_cell": 0, "poses": [{"id", "description"} ×7]}]}`), 다시 그린 묶음은 뒤에 더하면 같은 id를 덮는다
  - 판정 목표: `brief.json`의 `hits`(타격 장 자세의 앞끝이 몸통에서 `front_px` ±6화소, `band_px` 높이 띠 안)와 장마다 `front_limit_px`·`back_limit_px`
  - 순서: 자세 짜기 → 묶음 그리기 → `python tools/dev_ministry_fighter_pilot.py build --out .` → `check --out .` → 어긋난 자세만 다시 그리기(자세마다 3번까지) → 다시 build·check → `REPORT.md`(그린 묶음 수, 고유 자세 수, 남은 어긋남과 이유)
- [ ] **Step 4: 통과를 본다** — 같은 명령 / Expected: 모두 PASS
- [ ] **Step 5: 21명 키 표를 본다** — `brief`를 21명 모두 임시 폴더에 돌려 `fit.height`·`plain_height`·`iou` 표를 작업 기록에 적는다. `iou` 0.6 미만이거나 `height`가 옛 키 ×3과 15% 넘게 다르면 그 캐릭터의 옛 대기·새 대기를 나란히 그려 보고 판단을 적는다(Codex 돌리기 전).
- [ ] **Step 6: 커밋** — `git add tools/ministry_fighter_art/hd_pilot.py tools/ministry_fighter_art/hd_request.md tests/test_ministry_fighter_hd_pilot.py` / `feat(ministry-fighter): 128 동작 시험판 준비물 도구`

### Task 3: 시험판 조립·검사(`hd_pilot.build`·`check`)와 명령

**Files:**
- Modify: `tools/ministry_fighter_art/hd_pilot.py`
- Create: `tools/dev_ministry_fighter_pilot.py`
- Test: `tests/test_ministry_fighter_hd_pilot.py`

**Interfaces:**
- Consumes: `brief.json`·`idle.png`(Task 2), Codex가 쓰는 `poses.json`·`generated/manifest.json`(Task 2 요청서 형식), `torso`(Task 1)
- Produces:
  - `build(folder: Path) -> Built` — `Built(poses: int, sheets: int, slots: int)`. 쓰는 것: `poses/<id>.png`(칸 크기, 몸통이 기준점 x, 그림 맨 아래가 기준점 y), `<id>.png`(16열 아틀라스, 장 번호는 옛 시트의 칸 번호 그대로), `<id>.json`(`cell, origin, columns, animations` — `hd_align.bake`가 읽는 형식), `animations.json`(`{"animations": [{"id", "poses"}]}` — `hd_align.pilot_poses` 형식), `pose-index.json`, `review.png`(자세 모음)
    - 묶음마다 배율 = `brief.target_height ÷ 기준 칸(첫 칸) 그림 키`, 최근접 축소 → 알파 ≥ 200 이진 → `idle.png` 색으로 디더 없이 줄이기
    - 자르기는 기후부 `build_pilot.gap_cuts`(투명 틈 찾기)
  - 예외 `PilotError(ValueError)` — 메시지에 묶음 파일·칸 번호·자세 id. 경우: 잘린 칸의 그림이 칸 가장자리에 닿음(붙은 두 자세), 동작이 빠지거나 장 수가 다름, `sequences`의 자세가 어느 묶음에도 없음, 놓은 그림이 칸 밖(사방 2화소)
  - `check(folder: Path) -> list[Miss]` — `Miss(kind: str, pose: str, anim: str, frame: int, measured: float, target: str)`, `kind ∈ {"reach", "front", "back"}`. `reach`: 타격 장 자세의 `band_px` 띠 앞끝(몸통 기준)이 `front_px` ±6 밖. `front`/`back`: 어느 장이든 자세 앞·뒤 끝이 그 장 한계 밖. `check.md`에 표로 쓴다
  - 명령: `dev_ministry_fighter_pilot.py brief --character ID --out DIR`, `build --out DIR`, `check --out DIR`(어긋남이 있으면 종료 코드 1)

- [ ] **Step 1: 실패하는 시험을 쓴다** — 합성 폴더 고정물: `brief.json`(동작 `idle` 2장·`stand_main_light` 3장, 타격 1), `idle.png`(키 20), `generated/01-a.png`(4×2, 첫 칸 기준 키 40, 나머지 사각형 인형: 피부 얼굴 + 겉옷 + 앞으로 뻗은 팔), `poses.json`, `generated/manifest.json`

```python
def test_build_scales_each_sheet_by_its_reference_idle(pilot): # 기준 키 40 → 20, 자세 키도 절반
def test_build_puts_the_torso_on_the_origin_and_the_feet_on_the_floor(pilot):
def test_build_keeps_the_old_cell_numbers(pilot):              # <id>.json animations == brief 옛 칸 번호
def test_build_uses_the_later_sheet_for_a_redrawn_pose(pilot): # 02-fix 묶음의 같은 id가 이긴다
def test_build_refuses_two_figures_touching(pilot):            # PilotError, "01-a.png" 와 칸 번호
def test_build_refuses_a_wrong_slot_count(pilot):              # PilotError, 동작 이름
def test_check_reports_a_short_reach(pilot):                   # 팔을 짧게 그린 묶음 → Miss("reach", ...)
def test_check_reports_art_past_the_back_limit(pilot):         # Miss("back", ...)
def test_check_is_clean_when_the_reach_is_on_target(pilot):
def test_the_pilot_command_builds_and_checks(pilot, tmp_path): # 명령 종료 코드 0, check.md 생김
```

- [ ] **Step 2: 실패를 본다** — Run: `...python.exe -m pytest tests/test_ministry_fighter_hd_pilot.py -q -k "build or check or command"` / Expected: FAIL
- [ ] **Step 3: `build`·`check`·명령을 만든다**
- [ ] **Step 4: 통과를 본다** — `...python.exe -m pytest tests/test_ministry_fighter_hd_pilot.py tests/test_source_layout.py -q` / Expected: 모두 PASS(새 개발 도구가 배포에 섞이지 않음)
- [ ] **Step 5: 커밋** — `git add tools/ministry_fighter_art/hd_pilot.py tools/dev_ministry_fighter_pilot.py tests/test_ministry_fighter_hd_pilot.py` / `feat(ministry-fighter): 128 시험판 조립·검사 명령`

### Task 4: 한꺼번에 굽기와 인덱스 PNG

**Files:**
- Modify: `tools/ministry_fighter_art/hd_align.py`(`bake`의 저장), `tools/dev_ministry_fighter_hd.py`
- Modify: `ministry_fighter/data/2026/sprites_hd/climate.png`(인덱스로 다시 씀, 화소 같음)
- Test: `tests/test_ministry_fighter_hd_align.py`, `tests/test_ministry_fighter_tools.py`

**Interfaces:**
- Produces:
  - `hd_align.save_sheet(pixels: np.ndarray, path: Path) -> str` — 색이 255개 이하면 Pillow `P` 모드(정확한 색 목록 + 투명 한 칸)로, 넘으면 RGBA로 쓰고 `"indexed"`/`"rgba"`를 돌려준다. `bake`가 쓴다
  - `dev_ministry_fighter_hd.py --character all --source-root DIR [--report-dir DIR]` — `DIR/<id>/<id>.png`가 있는 캐릭터마다 굽고 대조표 `<report-dir>/<id>.md`, 요약 `<report-dir>/summary.md`(캐릭터·옮긴 장·가장 크게·판정 3칸 넘게 다른 타격 수·벽 장 수)
  - `hd_align.summary_row(character, baked: Baked, poses) -> dict`

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
def test_save_sheet_writes_an_indexed_png_with_the_same_pixels(tmp_path):
    assert hd_align.save_sheet(px, tmp_path / "a.png") == "indexed"
    assert Image.open(tmp_path / "a.png").mode == "P"
    assert np.array_equal(_rgba(QImage(str(tmp_path / "a.png"))), px)

def test_save_sheet_keeps_rgba_past_255_colors(tmp_path):
    assert hd_align.save_sheet(many_colors, tmp_path / "b.png") == "rgba"

def test_the_shipped_climate_sheet_is_indexed():
    assert Image.open(DATA / "sprites_hd" / "climate.png").mode == "P"

def test_the_tool_bakes_every_character_under_a_source_root(tmp_path):
    # tmp/src/climate/ ← sprites_hd/climate.* 복사, --character all → out/climate.png, report/summary.md에 기후부 줄
```

- [ ] **Step 2: 실패를 본다** — Run: `...python.exe -m pytest tests/test_ministry_fighter_hd_align.py tests/test_ministry_fighter_tools.py -q -k "save_sheet or indexed or every_character"` / Expected: FAIL
- [ ] **Step 3: 구현하고 기후부 시트를 다시 쓴다** — `bake(DATA/"sprites_hd", "climate", DATA/"sprites_hd", 3)` 뒤 화소가 같은지(`test_baking_the_shipped_fine_sheet_again_changes_nothing`), 파일 크기를 적는다.
- [ ] **Step 4: 통과를 본다** — `...python.exe -m pytest tests/test_ministry_fighter_hd_align.py tests/test_ministry_fighter_tools.py tests/test_ministry_fighter_content.py tests/test_ministry_fighter_render.py -q -k "hd or fine or save_sheet or every_character"` / Expected: 모두 PASS
- [ ] **Step 5: 커밋** — `git add tools/ministry_fighter_art/hd_align.py tools/dev_ministry_fighter_hd.py ministry_fighter/data/2026/sprites_hd/climate.png tests/test_ministry_fighter_hd_align.py tests/test_ministry_fighter_tools.py` / `feat(ministry-fighter): 128 시트 한꺼번에 굽기·인덱스 PNG`

### Task 5: 국방부로 도구 점검(첫 Codex 운행)

**Files:**
- Create(추적 안 함): `output/design/ministry-fighter-sprite-redraw/motion-128/defense/`(메인 작업 폴더)
- Modify: 점검에서 나온 도구 결함이 있으면 Task 1~4 파일(시험 먼저)
- Create: `ministry_fighter/data/2026/sprites_hd/defense.png`·`.json`

- [ ] **Step 1: 준비물** — `...python.exe tools/dev_ministry_fighter_pilot.py brief --character defense --out <메인>/output/design/ministry-fighter-sprite-redraw/motion-128/defense`
- [ ] **Step 2: Codex 운행(배경)** — Bash `run_in_background`로
  `codex exec -m gpt-6.2-sol -c model_reasoning_effort="medium" -s workspace-write --skip-git-repo-check -C <폴더> "REQUEST.md를 읽고 그대로 해 줘. 다 끝나면 REPORT.md를 쓰고 한국어로 짧게 요약해 줘." > <폴더>/codex.log 2>&1`
  끝나면 걸린 시간·묶음 수·`REPORT.md`를 적는다.
- [ ] **Step 3: 굽고 재기** — `...python.exe tools/dev_ministry_fighter_hd.py --character defense --source <폴더> --out <scratchpad>/hd-defense --report <폴더>/reach.md`. 기준: 판정 3칸 넘게 다른 타격 0, 벽에서 옛 도트보다 더 나가는 장 0(대기·상단 피격처럼 이유를 적은 것은 예외). `review.png`·동작 띠를 눈으로 본다(얼굴·옷·소품이 대기와 같은지, 팔다리 수, 잘린 소품).
- [ ] **Step 4: 기준 밖이면 다시 그리기** — 같은 폴더에서 `codex exec ... "check.md와 reach.md의 어긋난 자세만 다시 그리고 build·check를 다시 돌려 줘. REPORT.md에 덧붙여 줘."` 최대 2번.
- [ ] **Step 5: 도구 결함 고치기** — 운행 중 도구·요청서 탓으로 막힌 곳은 시험을 먼저 쓰고 고친다(틀 고침은 `hd_request.md`). 고친 것은 작업 기록에 적는다.
- [ ] **Step 6: 저장소에 굽고 커밋** — `--out` 없이 굽고 `...python.exe -m pytest tests/test_ministry_fighter_content.py -q -k fine` 통과 뒤 `git add ministry_fighter/data/2026/sprites_hd/defense.png ministry_fighter/data/2026/sprites_hd/defense.json` / `feat(ministry-fighter): 국방부 128 시트`
  (`test_characters_without_a_fine_sheet_have_none`는 이 과제에서 '시트가 있는 캐릭터 = sprites_hd에 파일이 있는 캐릭터'로 바꾼다.)

### Task 6: 나머지 20명 병렬 운행·굽기

**Files:**
- Create(추적 안 함): `motion-128/<id>/` 20개
- Create: `ministry_fighter/data/2026/sprites_hd/<id>.png`·`.json` 20쌍

차례(소품이 큰 캐릭터와 보스를 앞에 두어 늦게 끝나는 것을 먼저 시작): `boss_budget, boss_finance, ocean, science, education, land, industry, agriculture, justice, budget, finance, interior, sme, culture, labor, foreign, unification, veterans, welfare, family`.

- [ ] **Step 1: 준비물 20개** — `brief`를 차례대로 돌린다(Task 2 Step 5 표와 같은 키인지 확인).
- [ ] **Step 2: 일곱씩 동시에 운행** — Task 5 Step 2 명령을 일곱 띄우고, 하나가 끝날 때마다 다음 캐릭터를 띄운다(완료 알림으로, 폴링 안 함). 분당 속도 제한 오류가 나면 동시 수를 넷으로 줄이고 멈춘 캐릭터를 같은 폴더에서 다시 띄운다(폴더에 남은 묶음부터 이어 한다).
- [ ] **Step 3: 끝난 캐릭터마다 굽고 재기** — Task 5 Step 3과 같은 기준. 기준 밖은 Task 5 Step 4로 최대 2번 다시 그린다. 그래도 남는 것은 작업 기록 표에 이유와 함께 남기고 넘어간다(모아 보기 때 사용자에게 알린다).
- [ ] **Step 4: 저장소에 굽기** — 다 끝나면 `--character all --source-root <motion-128> --report-dir <motion-128>/reports`로 한꺼번에 굽고 `summary.md`를 작업 기록에 옮긴다.
- [ ] **Step 5: 시험을 '모두 있음'으로** — `test_characters_without_a_fine_sheet_have_none`을 `test_every_fighter_and_boss_has_a_fine_sheet`(22명, `dot_scale` 3)로 바꾸고 `...python.exe -m pytest tests/test_ministry_fighter_content.py tests/test_ministry_fighter_hd_align.py -q` 통과.
- [ ] **Step 6: 커밋** — 시트 40개 + 시험, `git add ministry_fighter/data/2026/sprites_hd/ tests/test_ministry_fighter_content.py` / `feat(ministry-fighter): 나머지 20명 128 시트`

### Task 7: 모아 보기 영상

**Files:**
- Create: `tools/dev_ministry_fighter_hd_roster.py`
- Test: `tests/test_ministry_fighter_tools.py`

**Interfaces:**
- Consumes: `content.load_edition`의 `fighters[*].sheet_hd`, 각 기술의 `ticks`
- Produces: `dev_ministry_fighter_hd_roster.py --out DIR [--ffmpeg EXE] [--scale 2]` — 22명을 6열×4줄 칸에 같은 순서로 같은 때 재생하는 장(`frames/0000.png…`), `roster.mp4`(60fps), 칸마다 부처 짧은 이름과 지금 동작 이름. 동작 차례 `PLAYLIST = ("idle", "walk_f", "run", "jump", "stand_main_light", "stand_main_heavy", "stand_sub_light", "stand_sub_heavy", "crouch_main_heavy", "jump_main_heavy", "throw", "special_1", "special_2", "special_3", "super", "hit_high", "fall", "getup", "win", "intro")` — `special_1~3`은 그 캐릭터의 qcf·qcb·charge_up 기술 동작, 장마다 틱은 그 동작을 쓰는 기술의 `ticks`(없으면 5)
  - `playlist(character) -> list[tuple[str, list[int]]]`(동작, 장마다 틱), `frame_count(fighters) -> int`(가장 긴 캐릭터 기준, 짧은 캐릭터는 그 동작 마지막 장을 유지)

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
def test_roster_playlist_maps_the_three_specials_and_uses_move_ticks(edition):
    names = [anim for anim, _ in roster.playlist(edition.fighters["defense"])]
    assert names[11:14] == ["special_rush", "special_axe", "special_knee"]

def test_roster_writes_frames_with_every_fighter_in_its_cell(tmp_path):
    # 기후부 시트만 있는 판으로 첫 장: 칸 22개, 시트 없는 캐릭터 칸은 '시트 없음' 글자
```

- [ ] **Step 2: 실패를 본다** — Run: `...python.exe -m pytest tests/test_ministry_fighter_tools.py -q -k roster` / Expected: FAIL
- [ ] **Step 3: 구현한다**(Pillow로 칸 그리기, 회색 바탕 `#a9b0ba`, 키운 배율은 최근접)
- [ ] **Step 4: 통과를 본다** — 같은 명령 / Expected: PASS
- [ ] **Step 5: 커밋** — `git add tools/dev_ministry_fighter_hd_roster.py tests/test_ministry_fighter_tools.py` / `feat(ministry-fighter): 128 모아 보기 영상 도구`

이 과제는 Task 6의 Codex 운행을 기다리는 동안 한다.

### Task 8: 마무리와 보내기

**Files:**
- Modify: `docs/work/2026-11-13-ministry-fighter.md`('나머지 21명 128' 절), 이 계획의 상태 줄

- [ ] **Step 1: 영상** — `dev_ministry_fighter_hd_roster.py --out <메인>/output/design/ministry-fighter-hd-roster-20261118/ --ffmpeg <ffmpeg>`, 그리고 `dev_ministry_fighter_reel.py --match --hd --cpu normal`으로 세 판(보스 포함, 서로 다른 여섯 명)을 녹화한다. ffmpeg는 `output/design/showreel-20261013/tools/node_modules/ffmpeg-static/ffmpeg.exe`.
- [ ] **Step 2: 크기** — `sprites_hd` 합계(바이트, 인덱스 전·후)와 이전 EXE 106MB에 더해질 어림을 적는다. 100MB 전후 지침에서 많이 벗어나면 사용자에게 묻는 항목에 넣는다(실제 EXE 빌드는 버전 관문에서).
- [ ] **Step 3: 검사** — `...python.exe tools/verify.py quick --tests tests/test_ministry_fighter_torso.py tests/test_ministry_fighter_hd_pilot.py tests/test_ministry_fighter_hd_align.py tests/test_ministry_fighter_tools.py tests/test_ministry_fighter_content.py tests/test_ministry_fighter_render.py` / 실행 ID와 `output/harness/<run-id>/summary.md`를 기록한다.
- [ ] **Step 4: 최종 검토** — 새 검토자(가장 좋은 모델)에게 이 브랜치의 이번 커밋 범위를 맡기고, 중요 이상은 고친 뒤 바꾼 파일 시험을 다시 돌린다.
- [ ] **Step 5: 기록·커밋** — 작업 기록에 캐릭터별 키 표·Codex 시간·다시 그린 횟수·남은 어긋남·summary·검사 ID를 적고 `git add docs/work/2026-11-13-ministry-fighter.md docs/superpowers/plans/2026-11-18-ministry-fighter-hd-roster.md` / `docs: 나머지 21명 128 기록`
- [ ] **Step 6: 보내기** — `roster.mp4`, 대전 세 판 MP4, 21명 `review.png` 모음 한 장을 SendUserFile로 보내고 묻는다: 그림 승인, 기본값을 새 그림으로 바꿀지, 남은 어긋남.
