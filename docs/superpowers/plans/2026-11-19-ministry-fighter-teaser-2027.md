# 정부대전 2027 예고(크레딧 중간 끼어들기) 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 엔딩 크레딧이 올라가는 도중 화면이 깨지며 '??? 우리를 잊은 거야?'와 2027 예고 그림이 12초 끼어들고, 크레딧이 멈춘 자리부터 다시 올라가 끝나게 한다.

**Architecture:** 예고는 새 장면이 아니라 크레딧 장면(⑥) 안의 12초 구간이다. 자료(`ending.json`의 `teaser`, `teaser.webp`)는 `ending.py`가 읽는다. 그 구간 동안 크레딧 시계를 멈추고 깨짐·암전·글·그림을 칠하는 일은 `ending_scenes.py`가 지금 있는 층(Box·Text·Picture의 `source`)만으로 한다. 그래서 앱 창(`render`)과 브라우저 체험판(`glue.py`)이 고칠 것 없이 같은 장면을 그린다. 음악은 `cues.ducked`가 그 구간을 일시정지로 알린다.

**Tech Stack:** Python 3.13, PySide6(render만), pytest, Pillow(WebP 정리)

**Spec:** 이 문서의 '사용자 요청'·'정한 것' 절 + [엔딩 설계](../specs/2026-11-16-ministry-fighter-ending-design.md) 5·6·9절(장면 ⑥ 크레딧, 그림 크기, 색)

## 사용자 요청(2026-11-19)

- 일러스트가 다 나온 뒤 진짜 엔딩 크레딧이 올라갈 때, 중간쯤 갑자기 화면이 깨지면서 '???: 우리를 잊은거야?'가 보이고, 페이드 인으로 예고 그림이 나온다.
- 그림: `D:\04_Project\GC\MyDesktopCalendar\output\design\ministry-fighter-ending\teaser-2027\teaser-2027-shadow-hanbok.webp`(1344×756). 2026에서 빠진 지방정부 캐릭터들이고, 정부대전 2027을 예고한다.
- 그 분위기 뒤 진짜 엔딩 크레딧이 올라가며 정말 게임이 끝난다. 더하는 부분은 10~15초.

## 정한 것

| 항목 | 정한 값 |
|---|---|
| 끼어드는 자리 | 크레딧 장면 시작 뒤 **195틱**. 크레딧 굴림(330틱)의 절반이라 크레딧 줄 넷이 화면 가운데(y 61~97)에 있고 마지막 인사는 아직 안 보인다 |
| 길이 | **720틱(12초)**, 엔딩은 초당 60틱. 엔딩 65초 → 77초(`length` 3900 → 4620). 장면 시작 틱(`scenes`)은 그대로 |
| 크레딧 시계 | 예고 동안 멈추고, 끝나면 **멈춘 자리부터 이어** 굴린다(처음부터 다시 아님). 마지막 인사 두 줄·3초 머묾(`HOLD`)은 그대로 |
| 글 | 기존 글 띠 자리(y 100, 띠 알파 140)에 한 줄. 앞 `???`는 차가운 회청색 `SHADOW` `#AEB8D0`(상대 밝기 0.48, 읽힘 기준 0.45 이상), 글은 흰색 **'우리를 잊은 거야?'**(요청 글 '잊은거야'를 맞춤법대로 띄움) |
| 그림 | `teaser.webp` 1344×756, 정리 도구(`dev_ministry_fighter_ending_art.py`, 품질 75)로 넣는다. 그림 위에 다른 글(연도·'근일 공개')은 넣지 않는다 |
| 깨짐 | 지금 층만 쓴다: 가로 조각(그림을 1.06배로 덮고 `source`를 옆으로 밀어 같은 자리에), 조각 뒤 검은 띠, 청록 `#3FE0FF`·자홍 `#FF3FA8` 1도트 줄(알파 150), 크레딧 글 좌우 떨림 ±2도트. 무늬는 틱·번호로만 정한다(눈송이와 같은 방식, 난수 없음). 흰 번쩍·밝아지는 면 없음 |
| 음악 | 예고 첫 틱에 엔딩 곡을 **일시정지**하고, 크레딧이 다시 굴러가는 틱에 **이어** 간다(멈춤 메뉴와 같은 길). 효과음은 넣지 않는다(게임에 효과음 체계가 없다) |
| 움직임 끄기 | 같은 시간표, 깨짐·떠오름·다가옴·떨림 없이 끊어서: 멈춘 크레딧 → 암전 → 글 → 그림 → 암전 → 크레딧 |
| 연도판 | `teaser` 키는 없어도 된다(없으면 지금 크레딧 그대로). 있는데 틀리면 `ContentError`(엔딩 없이 우승 화면, 지금 규칙) |
| 엔딩 모음 | 다시 볼 때도 예고가 나온다. Esc 건너뛰기 그대로 |

**예고 시간표**(t = 예고 안의 틱, 0~719):

| t | 화면 | 음악 |
|---|---|---|
| 0–89 | **깨짐**: 멈춘 크레딧 위에 조각 밀림·줄. 0–11 약하게(조각 2), 12–29 줄만 하나, 30–49 중간(조각 4), 50–59 잠잠, 60–89 세게(조각 8) + 66–68·76–79 짧은 암전 | 0에서 일시정지 |
| 90–119 | 암전 | 조용 |
| 120–479 | 글 띠 '??? 우리를 잊은 거야?'(24틱 떠오름·옅어짐). 200·380에서 2틱 동안 1도트 떨림 | |
| 300–599 | 예고 그림: 300–419 검은 데서 떠오름. 300–629 동안 1.0 → 1.05배로 아주 천천히 다가옴 | |
| 600–629 | 그림이 다시 깨짐(조각 6) | |
| 630–659 | 암전 | |
| 660–719 | 멈춘 크레딧(봄 그림·로고·줄)이 검은 데서 떠오름 | |
| 720~ | 크레딧이 이어 올라감 → 마지막 인사 둘 → 3초 → 끝(우승 화면·엔딩 모음) | 이어 감 |

**구현 전에 사용자에게 확인할 것:** 예고 그림 가슴 표식 가운데 실제 지자체 상징(로고) 모양을 닮은 것이 있으면 원 설계의 '정부 로고·공식 마스코트는 쓰지 않는다'와 부딪힐 수 있다. 글자(강원·전남·전북특별자치도 등)만이면 괜찮다. 화면에서는 아주 어둡게(평균 상대 밝기 0.024) 보인다.

## Global Constraints

- `ending.py`·`ending_scenes.py`·`cues.py`는 Qt·시계를 쓰지 않는다. 체험판 `glue.py`가 같은 `ending_scenes.scene()`을 부른다.
- 엔딩은 초당 60틱이다(겨루는 화면만 48틱).
- 무작위를 쓰지 않는다(`random` import 금지, 깨짐 무늬는 틱·번호 셈). 문자열 변수·상수 이름 끝에 `ip`를 쓰지 않는다. bare except와 이유 없는 `except/pass` 금지.
- 번쩍임: `test_ending_has_no_white_flash`(60틱 창마다 밝기 0.1 넘는 오르내림 6번 이하)를 예고까지 통과한다. 큰 밝은 면을 만들지 않는다.
- 화면 안: 상자·글은 화면 안, 그림은 화면 안이거나 화면을 덮는다(`test_every_ending_tick_stays_on_screen`). 그래서 조각 밀림은 상자를 옮기지 않고 `source`를 옮긴다.
- 한 화면의 글 색은 셋 이하(`test_one_line_at_a_time_in_the_right_colours`).
- 엔딩 그림 합계 8MB 이하(`ending.LIMIT_BYTES`).
- 배율 6에서 한 틱 그리기 16ms 안(예고 구간 최악을 잰다).
- 저장(`savefile`·`progress`)은 바꾸지 않는다.
- 작업 폴더 `D:\04_Project\GC\MyDesktopCalendar\.claude\worktrees\ministry-fighter`, 파이썬은 `D:\04_Project\GC\MyDesktopCalendar\.venv\Scripts\python.exe`(아래 `PY`). 브랜치 `ministry-fighter`, main 병합·push 하지 않는다.
- `git add`는 경로를 지정한다(다른 세션 파일이 섞인 일이 있다).

## Review Focus

1. 예고 도중 Esc로 건너뛰면 음악이 멈춘 채 남지 않는다(우승 화면·엔딩 모음 곡이 나온다) → 과제 3 시험.
2. 예고 도중 창을 숨겼다가(잠금·트레이) 다시 열어도 일시정지가 남지 않는다 → 과제 3 시험.
3. 움직임 끄기면 깨짐 조각·색 줄·떨림이 하나도 없다(번쩍임에 민감한 사람) → 과제 2 시험.
4. 배율 3~8에서 '??? 우리를 잊은 거야?' 줄이 화면 안·가운데에 있다 → 과제 2 시험(render 시험 넓힘).
5. 예고가 없는 연도판은 지금 크레딧과 같다(65초, 마지막 인사 자리 그대로) → 과제 1·2 시험.

---

### Task 1: 예고 자료(ending.json·teaser.webp·그림 수)

**Files:**
- Modify: `ministry_fighter/ending.py`
- Modify: `ministry_fighter/data/2026/ending/ending.json`
- Create: `ministry_fighter/data/2026/ending/teaser.webp`(정리 도구가 만든다)
- Modify: `tools/dev_ministry_fighter_ending_art.py:41`(`NAMES`), `tools/ministry_fighter_art/ending_art.json`(도구가 쓴다)
- Modify: `tools/verify.py:557`(`MINISTRY_FIGHTER_ENDING_PICTURES` 23 → 24)
- Modify: `tools/dev_ministry_fighter_reel.py`·`tools/dev_ministry_fighter_preview.py`의 '65초' 설명 → '77초'
- Test: `tests/test_ministry_fighter_ending.py`, `tests/test_ministry_fighter_tools.py:1245·1266-1275·1364`, `tests/test_verify.py:888·896`

**Interfaces:**
- Produces:
  - `ending.TEASER_TICKS = 720`, `ending.TEASER = "teaser"`(그림 이름)
  - `@dataclass(frozen=True) class Teaser: at: int; who: str; text: str`
  - `Ending.teaser: Teaser | None = None`(마지막 필드)
  - `Ending.teaser_span(self) -> tuple[int, int] | None`: 엔딩 시계로 (예고 첫 틱, 크레딧이 다시 굴러가는 틱) = `(scenes[5] + at, scenes[5] + at + TEASER_TICKS)`, 예고가 없으면 None
  - `Ending.credit_ticks(self) -> int`: 예고를 뺀 크레딧 장면 길이 = `length − scenes[5] − (TEASER_TICKS if teaser else 0)`

- [ ] **Step 1: 실패하는 시험을 쓴다** (`tests/test_ministry_fighter_ending.py`)

```python
def test_shipped_ending_has_the_2027_teaser(shipped):
    assert shipped.length == 4620 and shipped.scenes == (0, 540, 1440, 2100, 2700, 3360)
    assert shipped.teaser == ending.Teaser(195, "???", "우리를 잊은 거야?")
    assert shipped.teaser_span() == (3555, 4275) and shipped.credit_ticks() == 540
    assert ending.image_size(shipped.pictures["teaser"]) == ending.PICTURE_SIZE


def _without_teaser(folder):
    def change(raw):
        del raw["teaser"]
        raw["length"] = 3900
    _edit(folder, change)
    (folder / "2026" / "ending" / "teaser.webp").unlink()


def test_ending_without_teaser_keeps_the_old_credits(tmp_path, edition, shipped_opening):
    folder = _copy_data(tmp_path)
    _without_teaser(folder)
    story = ending.load_ending(folder, edition, shipped_opening.roll_call)
    assert story.teaser is None and story.teaser_span() is None and story.credit_ticks() == 540
    assert "teaser" not in story.pictures
```

`test_bad_ending_data_are_problems`의 매개변수에 여섯을 더한다: `_teaser_at_zero`(`at` 0), `_teaser_past_credits`(`at` 540, 예고를 뺀 크레딧 길이와 같음), `_teaser_no_text`(`text` ""), `_teaser_no_who`(`who` 지움), `_teaser_short_ending`(`length` 4000: 예고를 빼면 크레딧이 −80틱)은 `in_files=False`, `_no_teaser_picture`(`teaser.webp` 지움)는 `in_files=True`.

고칠 기존 시험: `test_shipped_ending_loads_with_twenty_captains`(`length == 4620`, 그림 집합에 `"teaser"`), `test_ending_pictures_fit_the_size_limit`(24장), `tests/test_ministry_fighter_tools.py:1245`(`len(made) == 24`)·`:1364`(엔딩 그림 24)·`:1266-1275`(녹화 `4620 // reel.OPENING_STEP == 2310`, 그리기 시간 4620개, 설명 '77초(4620틱)'), `tests/test_verify.py:888`(`range(24)`)·`:896`(`"endings": 24`).

- [ ] **Step 2: 실패를 확인한다**

Run: `PY -m pytest tests/test_ministry_fighter_ending.py -q`
Expected: FAIL(`Teaser` 없음, `length` 3900)

- [ ] **Step 3: 자료 읽기를 구현한다** (`ministry_fighter/ending.py`)

`_teaser(raw, length, scenes, problems) -> Teaser | None`: 키가 없으면 None. 있으면 `at`은 정수, `who`·`text`는 빈 글이 아님, `length − scenes[5] − TEASER_TICKS > 0`, `0 < at < 그 값`. 틀리면 `problems`에 한국어 한 줄(다른 검사와 같은 'ending.json: …' 꼴). `_pictures`는 예고가 있을 때 `teaser`도 찾는다(같은 크기 검사). `Ending` 생성 끝에 `teaser`를 넘긴다.

- [ ] **Step 4: 자료와 그림을 넣는다**

`ending.json`: `"length": 4620`, `farewell` 뒤에 `"teaser": {"at": 195, "who": "???", "text": "우리를 잊은 거야?"}`(지금 파일처럼 한 칸 들여쓰기).
`NAMES = COMMON + (…주장 스물…) + ("teaser",)`로 바꾸고 그림을 넣는다:

Run: `PY tools/dev_ministry_fighter_ending_art.py "D:\04_Project\GC\MyDesktopCalendar\output\design\ministry-fighter-ending\teaser-2027\teaser-2027-shadow-hanbok.webp" --name teaser`
Expected: `ministry_fighter/data/2026/ending/teaser.webp`(1344×756), `ending_art.json`에 `teaser` 원본 해시. 원본과 나란히 어두운 곳을 크게 보고 계단 무늬가 생겼으면 원본 바이트를 그대로 복사한다(해시 기록은 둔다).

`tools/verify.py:557`을 24로, 두 도구의 '65초' 설명을 '77초'로.

- [ ] **Step 5: 통과를 확인한다**

Run: `PY -m pytest tests/test_ministry_fighter_ending.py tests/test_verify.py tests/test_ministry_fighter_tools.py -q -k "ending or ministry_fighter_check or review"`
Expected: PASS(장면 시험도 지금 그대로 통과: 크레딧이 길어졌을 뿐 장면 코드는 아직 예고를 모른다)

- [ ] **Step 6: 커밋**

```bash
git add ministry_fighter/ending.py ministry_fighter/data/2026/ending/ending.json ministry_fighter/data/2026/ending/teaser.webp tools/dev_ministry_fighter_ending_art.py tools/ministry_fighter_art/ending_art.json tools/verify.py tools/dev_ministry_fighter_reel.py tools/dev_ministry_fighter_preview.py tests/test_ministry_fighter_ending.py tests/test_ministry_fighter_tools.py tests/test_verify.py
git commit -m "feat(ministry-fighter): 엔딩 크레딧 2027 예고 자료(teaser)"
```

### Task 2: 예고 장면(깨짐·암전·글·그림·되돌아옴)

**Files:**
- Modify: `ministry_fighter/ending_scenes.py`
- Test: `tests/test_ministry_fighter_ending.py`, `tests/test_ministry_fighter_render.py`

**Interfaces:**
- Consumes: 과제 1의 `Ending.teaser`·`teaser_span()`·`credit_ticks()`, `ending.TEASER_TICKS`, 그림 이름 `ending:teaser`
- Produces:
  - 상수: `BREAK_TO, DARK_TO = 90, 120`, `LINE_FROM, LINE_TO = 120, 480`, `SHOW_FROM, SHOW_IN, SHUT_FROM, SHUT_TO, RETURN_FROM = 300, 120, 600, 630, 660`, `BLACKOUTS = ((66, 69), (76, 80))`(끝 틱 제외), `TWITCHES = (200, 380)`, `TEASER_ZOOM = (1.0, 1.05)`, `SLICE_ZOOM = 1.06`, `SHADOW, CYAN, PINK, BLACK = "#AEB8D0", "#3FE0FF", "#FF3FA8", "#000000"`, 조각 수 `SLICES = ((0, 12, 2), (12, 30, 0), (30, 50, 4), (50, 60, 0), (60, 90, 8), (600, 630, 6))`(시작, 끝, 수)
  - `pictures(captain) -> tuple`: 다섯 이름(…, `"ending:spring"`, `"ending:teaser"`). 예고 없는 자료면 `render.load_ahead`가 경로 없는 이름을 건너뛴다(지금 동작)
  - `scene()`: 크레딧 장면에서 예고 구간이면 예고를 칠하고, 지나면 `_credits(…, local − TEASER_TICKS, ending.credit_ticks(), …)`. 예고 전에도 `_credits`의 길이 인자는 `credit_ticks()`다(굴림 330틱 그대로)

- [ ] **Step 1: 실패하는 시험을 쓴다** (`tests/test_ministry_fighter_ending.py`)

```python
def _credit_rows(shot):
    """크레딧 역할 줄(역할 · 이름)의 y."""
    return sorted(text.y for text in _all(shot, "texts") if text.lead)


def _black(shot):
    return any(box.color == ending_scenes.BLACK and box.alpha == 255 and (box.x, box.y, box.w, box.h) == (0, 0, VIEW_W, VIEW_H)
               for box in _all(shot, "boxes"))


def test_teaser_breaks_in_and_the_credits_resume_where_they_stopped(edition, shipped):
    start, back = shipped.teaser_span()
    assert _credit_rows(_shot(shipped, edition, "climate", start - 1))          # 굴러가던 중에 끼어든다
    line = _shot(shipped, edition, "climate", start + 200)
    assert [(t.lead, t.text, t.lead_color) for t in _band(line)] == [("???", "우리를 잊은 거야?", ending_scenes.SHADOW)]
    assert not _credit_rows(line)
    show = _shot(shipped, edition, "climate", start + 450)
    assert any(p.name == "ending:teaser" and p.alpha == 255 for p in _all(show, "pictures"))
    before, after = _credit_rows(_shot(shipped, edition, "climate", start - 1)), _credit_rows(_shot(shipped, edition, "climate", back))
    assert len(before) == len(after) and all(abs(a - b) <= 1 for a, b in zip(before, after))   # 멈춘 자리부터


def test_credits_still_end_on_the_farewell(edition, shipped):
    last = _shot(shipped, edition, "climate", shipped.length - 1)
    rows = [t.y for t in _all(last, "texts") if t.text in shipped.farewell]
    assert rows == [ending_scenes.FAREWELL_Y, ending_scenes.FAREWELL_Y + ending_scenes.ROW]


def test_teaser_phases(edition, shipped):
    start, _ = shipped.teaser_span()
    for t in (67, 77, 100, 640):                                                # 짧은 암전·암전
        assert _black(_shot(shipped, edition, "climate", start + t)), t
    glitch = _shot(shipped, edition, "climate", start + 70)
    assert any(p.name == "ending:spring" and p.source is not None for p in _all(glitch, "pictures"))
    assert {b.color for b in _all(glitch, "boxes")} & {ending_scenes.CYAN, ending_scenes.PINK}
    shut = _shot(shipped, edition, "climate", start + 610)
    assert any(p.name == "ending:teaser" and p.source is not None for p in _all(shut, "pictures"))


def test_glitch_slices_stay_inside_the_picture(edition, shipped):
    start, _ = shipped.teaser_span()
    for t in [*range(0, 90), *range(600, 630)]:
        for p in _all(_shot(shipped, edition, "climate", start + t), "pictures"):
            if p.source is not None:
                x, y, w, h = p.source
                assert 0 <= x and 0 <= y and x + w <= 1344 and y + h <= 756, (t, p)


def test_motion_off_teaser_cuts_without_glitch(edition, shipped):
    start, _ = shipped.teaser_span()
    for t in range(0, 720, 3):
        shot = _shot(shipped, edition, "climate", start + t, motion=False)
        assert not [p for p in _all(shot, "pictures") if p.source is not None], t
        assert not {b.color for b in _all(shot, "boxes")} & {ending_scenes.CYAN, ending_scenes.PINK}, t
    for a, b in ((0, 89), (90, 119), (120, 299), (300, 479), (480, 599), (600, 659), (660, 719)):
        assert _shot(shipped, edition, "climate", start + a, motion=False) == \
            _shot(shipped, edition, "climate", start + b, motion=False), (a, b)


def test_no_teaser_means_no_break(tmp_path, edition, shipped_opening):
    folder = _copy_data(tmp_path)
    _without_teaser(folder)
    story = ending.load_ending(folder, edition, shipped_opening.roll_call)
    for tick in range(story.scenes[5], story.length, 15):
        texts = _all(_shot(story, edition, "climate", tick), "texts")
        assert not [t for t in texts if t.lead == "???"], tick
    last = _shot(story, edition, "climate", story.length - 1)
    assert [t.y for t in _all(last, "texts") if t.text in story.farewell] == \
        [ending_scenes.FAREWELL_Y, ending_scenes.FAREWELL_Y + ending_scenes.ROW]
```

고칠 기존 시험: `_checkpoints`에 `yield from range(*shipped.teaser_span(), 15)`를 더한다(화면 안 검사가 예고를 덮는다). `test_ending_pictures_are_the_four_scene_pictures` → `..._five_...`, 끝에 `"ending:teaser"`.
`tests/test_ministry_fighter_render.py`: `_ending_lines`에 예고가 있으면 `"??? " + teaser.text`를 더한다(배율 3~6 폭 검사). `test_ending_lines_sit_in_the_middle_at_every_scale`에 `teaser_span()[0] + 200`의 글 띠 줄을 더한다. 새 시험 `test_teaser_frames_are_dark_then_show_the_picture`: 배율 1 앱 그리기로 `start + 100` 장은 평균 RGB 3 미만(암전), `start + 450` 장은 평균 RGB 10 넘음(예고 그림이 실제로 칠해짐, 그림 평균 상대 밝기 0.024).

- [ ] **Step 2: 실패를 확인한다**

Run: `PY -m pytest tests/test_ministry_fighter_ending.py -q`
Expected: FAIL(`SHADOW`·`BLACK` 없음, 예고 구간에 크레딧이 굴러감)

- [ ] **Step 3: 예고를 칠한다** (`ministry_fighter/ending_scenes.py`)

층 순서(앞이 아래): 바닥(멈춘 크레딧의 봄 그림·꽃잎 또는 검은 상자) → 조각 뒤 검은 띠 → 조각 그림 → 색 줄 → 글(크레딧 줄 또는 글 띠) → 예고 그림 → 맨 위 검은 상자(암전·떠오름). 한 Layout 안에서는 상자가 그림보다 먼저 칠해지므로 층을 나눈다.

조각은 다음 셈으로 정한다(3틱마다 바뀜, 틱·번호로만):

```python
def _slices(t: int, count: int) -> list:
    """(y, 높이, 밀림 도트) count개."""
    beat = t // 3
    return [((index * 29 + beat * 17) % (VIEW_H - 8), 2 + (index * 7 + beat * 5) % 7,
             (index * 13 + beat * 11) % 13 - 6) for index in range(count)]
```

조각 하나는 화면 상자 `(0, y, VIEW_W, 높이)` 그대로에, 그림을 `SLICE_ZOOM`배로 덮었을 때의 같은 줄을 밀림 도트만큼 옆으로 민 `source`(그림 화소, 그림 안)다. 색 줄은 조각마다 y에 1도트(짝수 번 `CYAN`, 홀수 번 `PINK`, 알파 150). 조각 수 0인 구간(12–29)은 색 줄만 하나(`_slices(t, 1)`의 y). 깨지는 동안 크레딧 글 x는 `beat * 7 % 5 − 2`만큼 떨린다(조각 수 0이면 떨지 않음). 글 띠는 `_band`와 같은 띠·`_pair`(앞 `???`는 `SHADOW`, 글은 `WHITE`), `TWITCHES` 틱부터 2틱 동안 x+1. 예고 그림은 `_cover("ending:teaser", zoom, alpha)`, zoom은 `SHOW_FROM`~`SHUT_TO`에서 `TEASER_ZOOM`을 잇고 알파는 `SHOW_IN` 동안 0 → 255. 되돌아옴(660–719)은 멈춘 크레딧 위 검은 상자 알파 255 → 0. 움직임 끄기면 조각·색 줄·떨림·떠오름·다가옴 없이 시간표대로 끊는다(멈춘 크레딧은 지금처럼 `STILL_TOP`).

- [ ] **Step 4: 통과를 확인한다**

Run: `PY -m pytest tests/test_ministry_fighter_ending.py tests/test_ministry_fighter_render.py -q -k "ending or teaser"`
Expected: PASS(번쩍임 시험 `test_ending_has_no_white_flash` 포함)

- [ ] **Step 5: 커밋**

```bash
git add ministry_fighter/ending_scenes.py tests/test_ministry_fighter_ending.py tests/test_ministry_fighter_render.py
git commit -m "feat(ministry-fighter): 크레딧 중간에 화면이 깨지며 2027 예고가 끼어든다"
```

### Task 3: 예고 동안 음악 일시정지

**Files:**
- Modify: `ministry_fighter/cues.py`
- Test: `tests/test_ministry_fighter_cues.py`, `tests/test_ministry_fighter_flow.py`

**Interfaces:**
- Consumes: 과제 1의 `Ending.teaser_span()`
- Produces: `cues.ducked(game) -> bool`가 `game.mode == "ending"`이고 `game.ending`의 `teaser_span()` 안(`첫 틱 <= game.clock < 다시 굴러가는 틱`)일 때도 참. 곡(`track_for`)은 그대로 `"ending"`이라 소리 쪽(`sound.follow`)은 멈춤 메뉴처럼 일시정지했다가 이어 간다

- [ ] **Step 1: 실패하는 시험을 쓴다**

`tests/test_ministry_fighter_cues.py`: 도우미 `game()`에 `ending=None, clock=0`을 더하고, 실제 자료를 읽는 모듈 고정물 `shipped_ending`(엔딩 시험의 고정물과 같은 셋: `content.load_edition` → `opening.load_opening` → `ending.load_ending`)을 둔다.

```python
def test_teaser_pauses_the_ending_track(shipped_ending):
    start, back = shipped_ending.teaser_span()
    def at(clock, mode="ending"):
        return SimpleNamespace(mode=mode, arena=None, result=None, ending=shipped_ending, clock=clock)
    assert not ducked(at(start - 1)) and ducked(at(start)) and ducked(at(back - 1)) and not ducked(at(back))
    assert track_for(at(start)) == "ending"
    assert not ducked(at(start, mode="champion")) and not ducked(at(start, mode="endings"))
```

`tests/test_ministry_fighter_flow.py`(엔딩 시험의 `ending_game`·`win_final`·`run`·`press` 도우미를 그대로 쓴다): `test_skipping_during_the_teaser_lets_music_go_on` — `win_final` 뒤 `run(game, teaser_span()[0] + 100)`, `cues.ducked(game)`이 참인 것을 보고 `press(game, "menu")` → `game.mode == "champion"`이고 `cues.ducked(game)`이 거짓. `test_hiding_during_the_teaser_lets_music_go_on` — 같은 자리에서 `game.hidden()` 뒤 `game.show(True)` → `cues.ducked(game)`이 거짓.

- [ ] **Step 2: 실패를 확인한다**

Run: `PY -m pytest tests/test_ministry_fighter_cues.py tests/test_ministry_fighter_flow.py -q -k "teaser or duck"`
Expected: FAIL(`test_teaser_pauses_the_ending_track`: 예고 첫 틱에 ducked가 거짓)

- [ ] **Step 3: `ducked`를 넓힌다** (`ministry_fighter/cues.py`)

`getattr(game, "ending", None)`이 없거나 예고가 없으면 지금 그대로(멈춤 메뉴·기술표만). 모듈 설명 첫 목록에 '엔딩 크레딧의 2027 예고 동안에도 일시정지했다가 이어 간다'를 더한다.

- [ ] **Step 4: 통과를 확인한다**

Run: `PY -m pytest tests/test_ministry_fighter_cues.py tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_sound.py -q`
Expected: PASS

- [ ] **Step 5: 커밋**

```bash
git add ministry_fighter/cues.py tests/test_ministry_fighter_cues.py tests/test_ministry_fighter_flow.py
git commit -m "feat(ministry-fighter): 2027 예고 동안 엔딩 곡 일시정지"
```

### Task 4: 그리기 시간·영상·체험판·문서·검사·최종 검토

**Files:**
- Modify: `docs/superpowers/specs/2026-11-16-ministry-fighter-ending-design.md`(새 절 '크레딧 중간 2027 예고(2026-11-19)': 이 문서의 '정한 것'·시간표, 이 계획 링크)
- Modify: `docs/work/2026-11-13-ministry-fighter.md`(새 절: 한 것·숫자·검사 ID·보낸 것)
- 추적 안 함: `output/design/ministry-fighter-teaser-20261119/`(영상), `output/design/ministry-fighter-20261113/web/`(체험판)

- [ ] **Step 1: 그리기 시간을 잰다**

Run: `PY tools/dev_ministry_fighter_reel.py --ending climate --time --out output/design/ministry-fighter-teaser-20261119 --ffmpeg D:\04_Project\GC\MyDesktopCalendar\output\design\showreel-20261013\tools\node_modules\ffmpeg-static\ffmpeg.exe`
Expected: '가장 느림' 16ms 안, `ending.mp4`(77초). 넘으면 `SLICES`의 세게 구간 조각을 8 → 6으로 줄이고 다시 잰다.

- [ ] **Step 2: 휴대폰용 영상을 자른다**

Run: `<ffmpeg> -y -ss 55 -i output/design/ministry-fighter-teaser-20261119/ending.mp4 -c:v libx264 -pix_fmt yuv420p output/design/ministry-fighter-teaser-20261119/credits-teaser.mp4`
Expected: 약 22초(봄 장면 끝 → 크레딧 → 예고 → 크레딧 끝). `--still`로 한 번 더 녹화해 움직임 끄기 순서(끊어 바뀜)를 눈으로 본다(보내지는 않는다).

- [ ] **Step 3: 체험판을 다시 묶고 로컬에서 본다**

`build_artifact.py`로 다시 묶고, 미리보기 `ministry-fighter-web`(8765)에서 `#ending=climate`로 예고 구간까지 넘겨 앱 영상과 같은 장면인지 본다. 아티팩트 올리기(9판)는 사용자가 원할 때만.

- [ ] **Step 4: 문서를 쓴다** — 위 두 문서.

- [ ] **Step 5: 묶음 검사**

Run: `PY tools/verify.py quick --tests tests/test_ministry_fighter_ending.py tests/test_ministry_fighter_render.py tests/test_ministry_fighter_cues.py tests/test_ministry_fighter_flow.py tests/test_ministry_fighter_sound.py tests/test_ministry_fighter_tools.py tests/test_verify.py`
Expected: 통과, 실행 ID와 `output/harness/<run-id>/summary.md`를 작업 기록에 적는다.

- [ ] **Step 6: 최종 검토** — 새 문맥의 검토자(가장 좋은 모델)가 이 계획 커밋 뒤 브랜치 차이를 본다. 중요 이상은 재현 시험을 먼저 쓰고 고친 뒤 Step 5를 다시 돈다. 사소는 작업 기록에 미룬다.

- [ ] **Step 7: 커밋하고 보낸다**

```bash
git add docs/superpowers/specs/2026-11-16-ministry-fighter-ending-design.md docs/work/2026-11-13-ministry-fighter.md
git commit -m "docs: 정부대전 크레딧 2027 예고 설계·작업 기록"
```

`credits-teaser.mp4`를 SendUserFile로 보낸다.
