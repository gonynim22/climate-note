# 개인정보 가림 미니앱 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 사진(JPG·PNG·WEBP·BMP)과 PDF를 넣으면 개인정보·얼굴을 찾아 테두리로 보여 주고, 사람이 고쳐 확정한 뒤 같은 형식으로 내보내는 선택형 미니앱 `redaction/`을 만든다.

**Architecture:** 순수 계산(`detect`·`faces`·`textmap`·`marks`)과 Qt 쪽 그림(`pages`)을 가르고, 파일 풀기·찾기·내보내기는 별도 프로세스(`worker`)가 `QLocalSocket`으로 본체(`runner`·`window`·`canvas`)와 주고받는다. 글자 읽기는 `screen_text.engine.OcrEngine`을 빌려 쓰고, 실험실 코드(`output/screen_text_lab/redact-20261128/`)를 제품 코드로 옮긴다.

**Tech Stack:** Python 3.13, PySide6 6.11.2(QImageReader pdf·QPdfWriter·QLocalSocket·QProcess), onnxruntime 1.30.0, numpy 2.2.6, pywin32(Job), pytest·pytest-qt. 새 의존성 없음.

**Spec:** [docs/superpowers/specs/2026-11-28-redaction-miniapp-design.md](../specs/2026-11-28-redaction-miniapp-design.md) — 실행하는 사람은 설계와 이 계획을 함께 읽는다. 화면 정본은 `output/design/redaction-miniapp-20261128/index.html`(본 폴더에만 있다).

## 이 계획에서 정한 것(설계가 계획으로 넘긴 것)

- **작업 자리**: 브랜치 `feat/redaction`, 작업 폴더 `.claude/worktrees/redaction`(로컬 `main` HEAD에서 가름). 본 폴더의 미커밋 글자 따기 변경과 섞지 않는다. push·main 합치기는 사용자가 말할 때만.
- **버전**: v5.0 개발 범위 안에서 한다. `src/app_info.py`를 바꾸지 않는다.
- **정부대전**: 떼어 내기 전후 어느 쪽이든 돌게 타일 수로 주머니 줄 수를 정한다(일곱이면 4줄).
- **주고받는 길**: `QLocalServer`/`QLocalSocket`(Windows 이름 있는 파이프). 표준 입출력은 창 없는 onefile EXE에서 불확실해 쓰지 않는다.
- **캔버스**: `QScrollArea` 안의 직접 그리는 `QWidget`.
- **실험실 자료 경로**(gitignore라 작업 폴더에는 없다): `D:\04_Project\GC\MyDesktopCalendar\output\screen_text_lab\redact-20261128`. 아래에서 `LAB`이라 부른다.
- **Python**: 본 폴더의 `.venv\Scripts\python.exe`를 쓴다. 아래에서 `PY`라 부른다. Git Bash에서 `python`을 그대로 부르지 않는다.

## Global Constraints

- 런타임 오프라인. 네트워크 호출·텔레메트리 없음. 새 패키지·lock 변경 없음. `tokenizers`·PIL·QtPdf Python 모듈을 앱 코드에서 쓰지 않는다.
- 일정 DB(v18)·Export(v3)·salt·설정 키·바로가기 6슬롯을 바꾸지 않는다. 새 설정 키 없음. 실사용 AppData·DB·salt에 접근하지 않는다.
- 원본 파일은 읽기만 한다. 결과는 `<원래 이름>_가림.<원래 확장자>`, 같은 이름이 있으면 ` (1)`. 덮어쓰지 않는다.
- 가리기 전 쪽 그림·읽은 글자를 디스크·로그·클립보드에 쓰지 않는다. 로그에는 종류와 개수만.
- `screen_text/` 판독 결과는 비트 단위로 그대로다. 엔진에 손대는 것은 과제 4의 "각도·세운 크기 돌려주기" 하나뿐이다.
- 가림은 불투명 화소다(검은 상자 `#000000`, 모자이크는 칸 평균색). 반투명·흐림 금지.
- 코드 규칙: 앱 모듈은 `import database` 꼴(`src.` 접두 금지), 리소스는 `app_paths.resource_root()`, `bare except`·이유 없는 `except/pass` 금지, `random` import 금지, 문자열 변수·상수 이름 끝 `ip` 금지, `ssl`·`hashlib.pbkdf2_hmac`·`scrypt`·`hashlib.new` 금지(`hashlib.sha256`은 됨), 파일은 `with open`.
- 화면 글자는 한국어. 정한 문구: 타일 `개인정보\n가림`, 창 제목 `개인정보 가림`, app_id `redaction`.
- 한도: PDF 100쪽, 쪽 그림 기준 200dpi, 무진척 60초, 이름 모델 확률 0.9, 얼굴 조각 640px·겹침 128px·문턱 0.6·NMS 0.3, 창 내용 960×680px, 목록 폭 250px.
- 커밋은 `feat/redaction`에만 한다. push 금지. 커밋 메시지 끝에 세션이 알려 준 Co-Authored-By 줄을 붙인다.

## Review Focus

설계가 말하지 않았지만 쓰는 사람이 바로 만날 입력. 각 줄의 시험은 괄호의 과제에 넣었다.

1. **옆으로 누운 휴대폰 사진(EXIF 방향)**: 바로 세운 그림에 상자가 맞고, 결과도 바로 선 채 EXIF 없이 저장된다(과제 5).
2. **투명 배경 PNG**: 가린 자리는 불투명 검정이고 나머지 투명도는 그대로다(과제 5).
3. **이미 `_가림` 파일이 있거나 폴더에 쓸 수 없음**: ` (1)`을 붙이고, 쓸 수 없으면 알린 뒤 고친 내용을 잃지 않는다(과제 5·8).
4. **읽는 중에 창이 숨겨졌다 다시 열림(잠금·트레이)**: 고친 내용이 남고 남은 쪽부터 이어 읽는다(과제 6·8).
5. **상자를 쪽 밖으로 끌거나 뒤집어 그림**: 쪽 안으로 잘리고, 너무 작은 상자(4px 미만)는 만들지 않는다(과제 3·7).

---

### Task 0: 작업 자리와 위험 확인

**Files:**
- Create: `docs/work/2026-11-28-redaction-miniapp.md`(양식 `docs/templates/WORK_NOTE.md`)
- Create(임시, 커밋 안 함): 스크래치 스크립트

- [ ] **Step 1: 작업 폴더 만들기** — superpowers:using-git-worktrees로 `feat/redaction`을 `.claude/worktrees/redaction`에 만든다. 작업 기록에 목표·완료 조건·기준 커밋을 적는다.
- [ ] **Step 2: 기준 다시 재기** — 작업 폴더의 엔진으로 `LAB/eval_text.py`·`LAB/eval_image.py`를 돌린다(스크립트의 `ROOT`가 본 폴더를 가리키므로, 환경 변수나 인수로 작업 폴더를 가리키게 임시로 불러 쓴다. LAB 파일은 고치지 않는다). 기대: `ctx_auto` 바른 글자 99.0%·헛가림 0, DDA 그림 99.0%·헛가림 상자 0. 다르면 그 값을 기준으로 작업 기록에 적는다.
- [ ] **Step 3: PDF 주석·입력란이 그려지는지 시험** — 손으로 쓴 최소 PDF 두 개(검은 `/Square` 주석이 글자를 덮은 것, `/AcroForm` 글 입력란에 값이 든 것, 둘 다 `/AP` 모양 흐름 포함)를 스크래치에 만들고 `file_conversion.pdf_reader`로 그려 화소를 본다. 결과(그려짐/안 그려짐)를 작업 기록에 적는다.
- [ ] **Step 4: 안 그려지면 멈추고 사용자에게 묻는다** — "그런 PDF를 받지 않기 / 경고만 하기". 답을 설계 문서 "남은 위험"에 적고 과제 5의 `open_source`에 반영한다. 그려지면 그대로 진행.
- [ ] **Step 5: 커밋** — `docs: 개인정보 가림 미니앱 작업 기록 시작`

---

### Task 1: 번호 꼴 규칙과 합성 자료

**Files:**
- Create: `redaction/__init__.py`(빈 독스트링만. `APP`은 과제 9), `redaction/detect.py`
- Create: `tests/redaction_corpus.py`(`LAB/gen.py`를 옮김: `make(count=64)`, `flat_text(doc)`. seed 20261128 그대로)
- Test: `tests/test_redaction_rules.py`

**Interfaces:**
- Produces:
  - `detect.Span`: `@dataclass(frozen=True)` `start: int, end: int, kind: str, sure: bool`
  - `detect.KIND_LABELS = {"NAME": "이름", "PHONE": "전화", "EMAIL": "전자우편", "ADDRESS": "주소", "RRN": "주민등록번호", "ACCOUNT": "계좌", "CARD": "카드", "CAR": "차량번호", "BIRTH": "생년월일", "FACE": "얼굴"}`
  - `detect.rule_spans(text: str) -> list[Span]`(모두 `sure=True`)
  - `redaction_corpus.make(count=64) -> list[dict]`, `redaction_corpus.flat_text(doc) -> tuple[str, list[tuple[int, int, str]]]`

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
def test_rules_catch_every_number_kind_in_corpus():
    total = caught = 0
    for doc in redaction_corpus.make():
        text, truth = redaction_corpus.flat_text(doc)
        spans = detect.rule_spans(text)
        for a, b, kind in truth:
            if kind in ("NAME", "ADDRESS"):
                continue
            total += 1
            caught += any(s.start <= a and b <= s.end for s in spans)
        assert all(any(a < s.end and s.start < b for a, b, _ in truth) for s in spans)   # 헛가림 0
    assert (total, caught) == (135, 135)   # ACCOUNT 8·BIRTH 8·CAR 23·EMAIL 16·PHONE 72·RRN 8

@pytest.mark.parametrize("text", ["01 0-3262-1145", "1 01 나 2412", "yoonah1 @korea.kr", "274 머 5650"])
def test_rules_ignore_spaces_ocr_inserted(text):
    assert detect.rule_spans(text)

@pytest.mark.parametrize("text", ["301동 1203호", "제 14기 2014년 1월 1일부터", "대표전화 110"])
def test_rules_leave_lookalikes(text):
    assert detect.rule_spans(text) == []
```

- [ ] **Step 2: 실패 확인** — `PY -m pytest tests/test_redaction_rules.py -q` → `ModuleNotFoundError: redaction`(또는 `rule_spans` 없음).
- [ ] **Step 3: `rule_spans` 구현** — `LAB/nlp.py`의 `_RULES`·`_squeeze`·`rule_spans`를 그대로 옮긴다(정규식 문자열을 바꾸지 않는다). 돌려주는 값만 `Span`.
- [ ] **Step 4: 통과 확인** — 같은 명령, 전부 PASS.
- [ ] **Step 5: 커밋** — `feat: 개인정보 가림 번호 꼴 규칙과 합성 자료`

---

### Task 2: 이름·주소 모델과 두 단계

**Files:**
- Create: `redaction/models/`에 `LAB/models`에서 복사: `koelectra/model_int8.onnx` → `ner.onnx`, `koelectra/tokenizer.json` → `tokenizer.json`, `koelectra/config.json` → `ner_config.json`, `yunet_2023mar.onnx` → `face.onnx`. `MANIFEST.json`(형식은 `screen_text/models/MANIFEST.json`과 같게: `format`·`files[{role,name,model,url,size,sha256}]`, role은 `ner`·`tokenizer`·`ner_config`·`face`. 출처 URL은 LAB의 내려받기 기록에서 옮긴다)
- Modify: `.gitattributes`에 `redaction/models/* -text`
- Modify: `redaction/detect.py`
- Test: `tests/test_redaction_detect.py`

**Interfaces:**
- Consumes: `detect.Span`, `detect.rule_spans`, `redaction_corpus`
- Produces:
  - `detect.ModelIntegrityError(RuntimeError)`
  - `detect.model_dir() -> Path`(`resource_root() / "redaction" / "models"`)
  - `detect.verify_models(directory=None) -> dict[str, Path]`(역할 네 개가 크기·SHA-256까지 맞을 때만)
  - `detect.NameModel(files: dict[str, Path])`, `.spans(text: str, min_prob: float = 0.9) -> list[tuple[int, int, str]]`(종류는 `"NAME"`·`"ADDRESS"`만)
  - `detect.find_spans(text: str, model: NameModel | None) -> list[Span]`: 규칙 + 두 단계 + 이름표 뒤 이름을 합친 것. 겹치면 넓게 합치고 `sure`는 하나라도 참이면 참. `model`이 없으면 규칙과 `context_names`만.

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
@pytest.fixture(scope="module")
def model():
    return detect.NameModel(detect.verify_models())

def test_sure_tier_matches_lab_numbers(model):
    total = caught = false = 0
    for doc in redaction_corpus.make():
        text, truth = redaction_corpus.flat_text(doc)
        sure = [s for s in detect.find_spans(text, model) if s.sure]
        total += len(truth)
        for a, b, _ in truth:
            need = sum(not text[i].isspace() for i in range(a, b))
            got = sum(not text[i].isspace() and any(s.start <= i < s.end for s in sure) for i in range(a, b))
            caught += got / need >= 0.8
        false += sum(sum(max(0, min(b, s.end) - max(a, s.start)) for a, b, _ in truth) / (s.end - s.start) < 0.3 for s in sure)
    assert total == 294 and caught >= 291 and false == 0      # 99.0%, 헛가림 0

CASES = [  # (글, 확실로 잡을 것, 확인 필요로 둘 것, 버릴 것)
    ("과  책임자  과 장 최재혁 (042-481-3675)", ["최재혁"], [], []),
    ("필요성이 제기된다(변창욱, 2005; 장철순·이윤석, 2015)", ["변창욱", "장철순", "이윤석"], [], []),
    ("조 성 익 (한국개발연구원)", ["조 성 익"], [], []),
    ("레닌-안지오텐신-알도스테론계", [], [], ["지오텐", "안지오텐"]),
    ("<민원인 제출서류> (1) 사업계획서", [], [], ["제출서류"]),
    ("공동 성명  민주 항쟁  공동 선언", [], [], ["민주"]),
    ("변경  대로2-5  대로2-11", [], [], ["대로2-5"]),
    ("주소 : 경기도 수원시 권선구 권중로 46", ["경기도 수원시 권선구 권중로 46"], [], []),
]
@pytest.mark.parametrize("text, sure, maybe, never", CASES)
def test_tiers_on_real_document_shapes(model, text, sure, maybe, never): ...
    # sure의 낱말은 sure=True 구간에 통째로, maybe는 sure=False 구간에, never는 어느 구간에도 통째로 들지 않는다

def test_verify_models_rejects_changed_file(tmp_path): ...   # 한 바이트 바꾼 사본 → ModelIntegrityError
def test_find_spans_without_model_still_uses_labels():
    assert any(s.kind == "NAME" and s.sure for s in detect.find_spans("예금주: 공채호", None))
```

- [ ] **Step 2: 실패 확인** — `PY -m pytest tests/test_redaction_detect.py -q` → `AttributeError: NameModel`.
- [ ] **Step 3: 구현** — `LAB/nlp.py`에서 `WordPiece`·`_session`·`_labels`·`_bio_spans`·`KoElectraPII`(→ `NameModel`, `MAP`에서 `NAME`·`ADDRESS`·`ZIPCODE`만 남긴다)·`SURNAMES`·`COMPOUND_SURNAMES`·`NAME_BEFORE`·`NAME_AFTER`·`FIELD_WORDS`·`STRONG_LABELS`·정규식들·`_table_name_cols`·`_before_key`·`_trim_name`·`_name_shape`·`_boundary_ok`·`tiers`·`context_names`·`merge`를 옮긴다. 판정 로직은 바꾸지 않는다. `Unigram`·`PiiSmall`·`shape_filter`는 옮기지 않는다. `verify_models`는 `screen_text.engine.verify_models`의 꼴을 따르되 역할 집합이 `{"ner", "tokenizer", "ner_config", "face"}`다. onnxruntime 세션 옵션은 `intra_op_num_threads = 4`.
- [ ] **Step 4: 통과 확인** — 전부 PASS. 숫자가 다르면 LAB과 한 문서씩 견줘 옮기다 생긴 차이를 찾는다(문턱을 낮춰 맞추지 않는다).
- [ ] **Step 5: 커밋** — `feat: 개인정보 가림 이름·주소 모델과 두 단계 거르기`

---

### Task 3: 얼굴 찾기와 상자 기록

**Files:**
- Create: `redaction/faces.py`, `redaction/marks.py`
- Test: `tests/test_redaction_faces.py`, `tests/test_redaction_marks.py`

**Interfaces:**
- Consumes: `detect.verify_models`
- Produces:
  - `faces.FaceFinder(path: Path)`, `.find(rgb: np.ndarray) -> list[tuple[float, float, float, float]]`(x0, y0, x1, y1 화소)
  - `marks.Mark`: `@dataclass` `id: int, page: int, rect: tuple[float, float, float, float]`(쪽 기준 0~1 비율 x0, y0, x1, y1), `kind: str, sure: bool, text: str = "", masked: bool = False, style: str = "black"`(`"black"`·`"mosaic"`), `manual: bool = False`
  - `marks.MarkSet`: `add_found(page, rect, kind, sure, text) -> Mark`, `draw(page, rect) -> Mark | None`(바로 가림, `kind="MANUAL"`, 4px 미만이면 None — 화소 크기는 `page_sizes[page]`로 셈), `toggle(mark_id)`, `set_rect(mark_id, rect)`, `set_style(mark_id, style)`, `remove(mark_id)`, `mask_all_sure() -> int`, `set_kind_enabled(kind, enabled)`, `mask_rects(page, rects, kind, text) -> int`(같은 글자 모두 가리기용: 겹치는 기존 상자는 가리고 없으면 새로 만든다), `undo() -> bool`, `visible(page) -> list[Mark]`, `summary() -> dict[str, int]`(가린 것만, 종류별), `unmasked_maybe() -> int`, `page_sizes: dict[int, tuple[int, int]]`
  - `MarkSet`의 모든 바꾸는 동작은 한 번의 `undo()`로 되돌아간다. `rect`는 0~1로 잘린다. 얼굴은 `style="mosaic"`, 나머지는 `"black"`이 기본.

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
def test_decode_one_face_from_synthetic_output():      # 모델 없이: 가짜 출력 텐서로 디코딩·NMS만
    ...  # stride 8 칸 (r=10, c=12)에 cls=obj=0.9, bbox=(0.5, 0.5, ln 4, ln 4) → (68, 52, 132, 116) 근처 한 상자
def test_tiles_cover_wide_image():                      # 1600×900 입력이 640 조각·겹침 128로 빠짐없이 덮인다
def test_overlapping_tile_hits_merge():                 # IoU 0.3 넘는 두 상자 → 하나

def test_toggle_and_undo():
def test_mask_all_sure_skips_maybe_and_undoes_in_one_step():
def test_draw_clamps_to_page_and_rejects_tiny():        # (-0.2, 0.1, 0.3, 0.2) → (0.0, 0.1, 0.3, 0.2); 3px 상자 → None  [Review Focus 5]
def test_draw_normalises_flipped_drag():                # (0.5, 0.5, 0.2, 0.3) → (0.2, 0.3, 0.5, 0.5)                 [Review Focus 5]
def test_kind_off_hides_and_unmasks():
def test_face_defaults_to_mosaic_and_style_change_undoes():
def test_mask_rects_reuses_overlapping_mark():
def test_summary_counts_masked_only():
```

- [ ] **Step 2: 실패 확인** — 두 파일 모두 import 오류.
- [ ] **Step 3: 구현** — `faces.py`는 `LAB/face.py`의 `YuNet`(`_run640`·`detect`·`_iou`·`_nms`)을 옮긴다(float 모델, 한 번 보기 + 조각 보기). 디코딩 부분은 시험할 수 있게 `decode(outputs, scale) -> list`로 떼어 낸다. `marks.py`는 Qt·numpy 없는 순수 Python이다.
- [ ] **Step 4: 통과 확인** — `PY -m pytest tests/test_redaction_faces.py tests/test_redaction_marks.py -q`.
- [ ] **Step 5: 실제 얼굴 자료 재기(수동 측정, 시험 아님)** — `LAB/faces/*.png` 네 장에 `FaceFinder`를 돌려 22/22·헛잡음 0인지 작업 기록에 적는다.
- [ ] **Step 6: 커밋** — `feat: 개인정보 가림 얼굴 찾기와 상자 기록`

---

### Task 4: 엔진 각도 돌려주기와 글자→상자 표

**Files:**
- Modify: `screen_text/layout.py`(`RecognizedBoxes.__init__`), `screen_text/engine.py`(`recognize`가 돌린 각도를 채움)
- Create: `redaction/textmap.py`
- Test: `tests/test_redaction_textmap.py`, 기존 `tests/test_screen_text_speed.py`·`tests/test_screen_text_engine.py`·`tests/test_screen_text_deskew.py`가 그대로 통과해야 한다

**Interfaces:**
- Produces:
  - `RecognizedBoxes(boxes=(), grids=(), rules=(), skew=0.0, straight_size=None)`: `skew`는 `straighten`에 넘긴 각도(도), `straight_size`는 세운 그림의 `(폭, 높이)`. 돌리지 않았으면 `0.0`·`None`.
  - `textmap.PageText`: `@dataclass(frozen=True)` `text: str, where: tuple, boxes: tuple, skew: float, straight_size: tuple | None, size: tuple[int, int]`. `where[i]`는 `None` 또는 `(상자 번호, 왼쪽 비율, 오른쪽 비율)`, `boxes[k]`는 `(x, y, w, h)`. `to_dict()`·`from_dict(d)`(JSON으로 오간다).
  - `textmap.assemble(recognized, size: tuple[int, int]) -> PageText`
  - `textmap.span_rects(page: PageText, start: int, end: int, pad: float = 0.10) -> list[tuple[float, float, float, float]]`: **원본 쪽 기준 0~1 비율** 네모. 구간이 걸친 상자마다 하나, 위아래로 상자 높이의 `pad`만큼 넓힘. 기운 쪽은 원본 좌표로 되돌린 기운 네모를 감싸는 바른 네모.
  - `textmap.find_all(page: PageText, needle: str) -> list[tuple[int, int]]`: 공백을 무시하고 같은 글자를 찾는다.

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
def test_recognized_boxes_default_is_unrotated():
    assert RecognizedBoxes().skew == 0.0 and RecognizedBoxes().straight_size is None

def test_assemble_groups_lines_and_weights_characters():
    boxes = [TextBox-like(x=10, y=10, w=100, h=20, text="성명 김민준"), (x=10, y=50, w=60, h=20, text="010-1")]
    page = textmap.assemble(RecognizedBoxes(boxes), (200, 100))
    assert page.text == "성명 김민준\n010-1\n"
    # "김민준"(글자 3~5)의 네모: 폭 가중치 한글 1.0·공백 0.3 → x 비율 (10 + 100*2.3/5.3)/200 … (10 + 100)/200
    (rect,) = textmap.span_rects(page, 3, 6)
    assert rect == pytest.approx((0.267, 0.08, 0.55, 0.32), abs=0.005)

def test_boxes_on_one_line_are_joined_with_two_spaces(): ...    # 같은 줄의 두 상자 → "A  B\n"
def test_span_rects_unrotates_skewed_page():
    # 400×300 원본을 2도 세운 그림(straight_size는 deskew.straighten의 캔버스 계산과 같게)의 가운데 상자는 원본 가운데로 돌아온다
    # 세운 그림 왼쪽 위 구석 근처 상자는 원본에서 2도만큼 옮겨진 자리의 바른 네모가 된다(deskew.straighten의 역변환과 한 화소 안에서 일치)
def test_find_all_ignores_spaces():
    # text "김 민 준 과장, 김민준 주무관" → [(0, 5), (10, 13)]
def test_page_text_round_trips_through_dict(): ...
```

- [ ] **Step 2: 실패 확인** — `PY -m pytest tests/test_redaction_textmap.py -q`.
- [ ] **Step 3: 엔진** — `RecognizedBoxes`에 두 속성을 더하고, `engine.recognize`의 `if skew:` 갈래에서 `straighten(plain, skew)` 결과의 크기와 `skew`를 결과에 싣는다. 다른 줄은 건드리지 않는다. `recognize` 독스트링에 한 줄 더한다.
- [ ] **Step 4: textmap** — `assemble`은 `LAB/eval_image.py`의 `ocr_text`·`_weight`를, `span_rects`는 `spans_to_rects`를 옮기고 `pad`와 되돌림을 더한다. 되돌림은 `screen_text/deskew.py`의 `straighten`이 쓰는 식(세운 그림 가운데 기준 `u, v` → 원본 `x = (W-1)/2 + cos·u + sin·v`, `y`도 같은 꼴)을 읽고 그 역이 되게 쓴다. 엔진이 여백을 뺀 좌표로 돌려주는지 코드로 확인한다.
- [ ] **Step 5: 통과 확인** — `PY -m pytest tests/test_redaction_textmap.py tests/test_screen_text_speed.py tests/test_screen_text_engine.py tests/test_screen_text_deskew.py tests/test_screen_text_layout.py -q` 전부 PASS.
- [ ] **Step 6: 커밋** — `feat: 글자 따기 결과에 돌린 각도 싣기, 가림용 글자→상자 표`

---

### Task 5: 쪽 그림·가림 칠하기·내보내기

**Files:**
- Create: `redaction/pages.py`
- Test: `tests/test_redaction_pages.py`

**Interfaces:**
- Consumes: `marks.Mark`; `file_conversion.image_reader`·`read_image`·`clean_image`·`pdf_reader`·`write_image(image, output, extension, quality=85)`·`publish_output(staged, directory, name, is_directory=False)`·`FileConversionError`
- Produces:
  - `pages.RedactionError(ValueError)`(사용자에게 보일 문구를 든다)
  - `pages.SOURCE_DPI = 200`, `pages.MAX_PAGES = 100`, `pages.MAX_LONG_EDGE = 4096`
  - `pages.Source`: `@dataclass(frozen=True)` `path: Path, kind: str`(`"image"`·`"pdf"`), `extension: str`(`jpg`·`png`·`webp`·`bmp`·`pdf`), `pages: int, stamp: tuple[int, int]`(크기, 수정 시각 ns)
  - `pages.open_source(path) -> Source`: 형식·암호·손상·쪽 수 한도를 보고 아니면 `RedactionError`. 문구: `지원하지 않는 형식이에요(사진 JPG·PNG·WEBP·BMP, PDF)`, `열 수 없는 PDF예요(암호·손상)`, `쪽이 너무 많아요(100쪽까지)`, `사진을 읽을 수 없어요(손상)`.
  - `pages.unchanged(source: Source) -> bool`
  - `pages.render(source: Source, index: int) -> QImage`: 사진은 EXIF 방향을 바로 세운 그림, PDF는 200dpi(긴 변이 4096px를 넘으면 그만큼 줄임). 투명이 없으면 `Format_RGB32`, 있으면 `Format_ARGB32`.
  - `pages.to_rgb(image: QImage) -> np.ndarray`(H, W, 3, uint8. 투명은 흰 바탕에 얹음)
  - `pages.paint(image: QImage, marks: Iterable[Mark]) -> QImage`: `masked`인 것만 칠한 새 그림. 모자이크 칸은 `max(8, 짧은 변 / 6)`화소.
  - `pages.output_name(source: Source) -> str`(`<stem>_가림.<extension>`)
  - `pages.export(source: Source, marks_by_page: dict[int, list[Mark]], stage: Path, progress: Callable[[int], None]) -> Path`: `stage` 폴더에 결과를 쓰고 그 경로를 돌려준다. 확정(`publish_output`)은 본체가 한다. JPG 품질 92. PDF는 쪽마다 원래 포인트 크기·여백 0의 그림 쪽, `setCreator("기후노트")`. 쓴 뒤 결과를 다시 열어 쪽 수·크기가 맞지 않으면 `RedactionError("결과를 확인할 수 없어요")`. 너무 큰 사진은 `file_conversion.image_reader`의 할당 한도 오류 문구를 그대로 쓴다.

- [ ] **Step 1: 실패하는 시험 쓰기** — 시험 입력은 `QImage`·`QPdfWriter`로 `tmp_path`에 만든다.

```python
@pytest.mark.parametrize("extension", ["jpg", "png", "webp", "bmp"])
def test_image_round_trip_keeps_format_and_blacks_out_mark(tmp_path, extension):
    # 400×300 흰 바탕에 빨간 네모(100..200, 100..150)를 그린 파일 → 그 자리를 masked Mark로 → export
    # 결과: 같은 확장자·같은 크기, 네모 안 가운데 화소 == #000000, 네모 밖 화소는 흰색(±JPEG 오차 8)
def test_jpeg_exif_orientation_is_applied_and_dropped(tmp_path):                       # [Review Focus 1]
    # QImageWriter.setTransformation(TransformationRotate90)로 쓴 300×400 JPG → render()는 바로 선 그림
    # export 결과를 autoTransform 없이 읽어도 같은 크기이고 QImageReader.transformation() == TransformationNone
def test_png_alpha_survives_outside_mark(tmp_path):                                    # [Review Focus 2]
    # 투명 PNG → 가린 자리 alpha 255·검정, 나머지 alpha 0
def test_pdf_round_trip_keeps_page_count_and_size(tmp_path):
    # 2쪽 A4 PDF(QPdfWriter로 글자 "홍길동 010-1234-5678"을 그림) → 1쪽 한 곳만 가림 → 결과 2쪽, 쪽 포인트 크기 같음(±1pt)
    # 가린 자리 화소 검정, 2쪽은 원본과 같은 그림(평균 차 < 3)
def test_mosaic_block_is_flat_and_coarse(tmp_path):
    # 120×120 얼굴 자리 → 칸 20px, 한 칸 안 화소가 모두 같은 값, 원본 화소와 다름
def test_unmasked_marks_change_nothing(tmp_path):
def test_open_source_rejects_wrong_kinds(tmp_path):
    # .txt, 내용이 PNG가 아닌 .png, 101쪽 PDF → RedactionError(문구는 Interfaces의 것)
def test_unchanged_detects_edit(tmp_path):
def test_output_name_appends_suffix():
    # "민원 회신.PDF" → "민원 회신_가림.pdf"
def test_publish_adds_number_when_name_taken(tmp_path):                                # [Review Focus 3]
    # 같은 폴더에 "a_가림.png"가 있으면 publish_output 결과는 "a_가림 (1).png", 원래 파일은 그대로
```

- [ ] **Step 2: 실패 확인** — `PY -m pytest tests/test_redaction_pages.py -q`.
- [ ] **Step 3: 구현** — PDF 쪽 그리기는 `file_conversion.convert_item`의 PDF 갈래(`jumpToImage`·72dpi 포인트 크기·`setScaledSize`)와 같은 방식, PDF 쓰기는 `file_conversion.write_pdf`의 `QPdfWriter` 쓰임을 따르되 쪽 크기는 `QPageSize(QSizeF(w_pt, h_pt), QPageSize.Point, "", QPageSize.ExactMatch)`·여백 0·해상도 `SOURCE_DPI`. 사진은 `clean_image`로 메타데이터를 떼고 `write_image`로 쓴다(JPG·BMP는 `opaque=True`).
- [ ] **Step 4: 통과 확인** — 전부 PASS.
- [ ] **Step 5: 결과 용량 재기(수동 측정)** — A4 10쪽 PDF의 결과 크기를 작업 기록에 적는다. 쪽당 2MB를 넘으면 내보내기 해상도를 150으로 내릴지 사용자에게 보고한다(혼자 바꾸지 않는다).
- [ ] **Step 6: 커밋** — `feat: 개인정보 가림 쪽 그림·가림 칠하기·내보내기`

---

### Task 6: 별도 프로세스와 주고받기

**Files:**
- Create: `redaction/protocol.py`, `redaction/worker.py`, `redaction/runner.py`
- Modify: `main.py`(`--hwp-convert-worker` 갈래 바로 아래에 같은 꼴로 `--redaction-worker` 갈래: `from redaction.worker import worker_main`)
- Test: `tests/test_redaction_protocol.py`, `tests/test_redaction_runner.py`

**Interfaces:**
- Consumes: `pages.*`, `detect.find_spans`·`NameModel`·`verify_models`, `faces.FaceFinder`, `textmap.assemble`·`span_rects`·`PageText`, `marks.Mark`, `screen_text.engine.OcrEngine`·`RecognitionLimitError`, `hwp_conversion_runner.ConversionJob`
- Produces:
  - `protocol.pack(header: dict, payload: bytes = b"") -> bytes`: 4바이트 big-endian 머리 길이 + UTF-8 JSON 머리(`"bytes": len(payload)` 포함) + payload
  - `protocol.Reader()`, `.feed(data: bytes) -> list[tuple[dict, bytes]]`(조각나 들어와도 완성된 것만)
  - 본체 → worker: `{"op": "go"}`, `{"op": "open", "path": str}`, `{"op": "read", "start": int}`, `{"op": "export", "stage": str, "marks": [Mark를 dict로]}`, `{"op": "quit"}`
  - worker → 본체: `{"ev": "hello"}`, `{"ev": "opened", "kind", "extension", "pages", "stamp"}`, `{"ev": "page", "index", "width", "height", "status": "ok"|"unread", "found": [{"rect", "kind", "sure", "text"}], "text": PageText dict | None}` + payload(쪽 그림 PNG), `{"ev": "read_done"}`, `{"ev": "exported", "path": str}`, `{"ev": "failed", "message": str, "fatal": bool}`
  - `worker.worker_main(arguments: list[str]) -> int`: 인수 `[소켓 이름, Job 이름]`. Job 가입 → 소켓 연결 → `hello` → `go`를 15초 기다림 → 그 뒤에만 Qt 디코더·모델을 부른다(`file_conversion_worker.worker_main`과 같은 순서).
  - `runner.worker_command(server_name: str, job_name: str) -> tuple[str, list[str]]`
  - `runner.RedactionRunner(QObject)`: 신호 `opened(dict)`, `page_ready(int, QImage, list, object, str)`(쪽, 그림, found, PageText 또는 None, status), `read_finished()`, `exported(str)`, `failed(str, bool)`. 메서드 `open(path)`, `read_from(start: int)`, `export(marks: list[Mark], directory: Path) -> None`(임시 `stage`를 `directory` 안 `.climatenote-redact-…`에 만들고 끝나면 `publish_output`으로 확정, 실패·취소면 지움), `stop()`(프로세스 종료·임시 정리), `busy -> bool`. `TIMEOUT_SECONDS = 60`(어떤 프레임도 없이 흐른 시간).
  - 소켓: `QLocalServer`에 `setSocketOptions(QLocalServer.UserAccessOption)`, 이름은 `climatenote-redact-<uuid4 hex>`. worker의 표준 출력·오류는 `QProcess.nullDevice()`.

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
def test_pack_and_feed_round_trip_in_fragments():
    data = protocol.pack({"ev": "page", "index": 2}, b"\x89PNG..") + protocol.pack({"ev": "read_done"})
    reader, out = protocol.Reader(), []
    for i in range(0, len(data), 7):
        out += reader.feed(data[i:i + 7])
    assert [h["ev"] for h, _ in out] == ["page", "read_done"] and out[0][1] == b"\x89PNG.."
def test_reader_rejects_oversized_header(): ...          # 머리 길이 1MiB 초과 → ValueError

# 아래는 실제 worker 프로세스를 띄운다(qtbot). 합성 PNG(Qt로 그린 "성명 김민준 010-2345-6789")를 tmp_path에.
def test_open_read_export_end_to_end(qtbot, tmp_path):
    # opened(pages=1) → page_ready(0, …) found에 PHONE(sure)·NAME(sure)이 있고 rect가 글자 자리와 겹친다
    # 그 found를 masked Mark로 export → exported 경로가 "<stem>_가림.png", 가린 자리 가운데 화소 검정, 원본 파일 바이트 그대로
def test_nothing_is_written_before_export(qtbot, tmp_path):
    # read가 끝난 시점에 tmp_path와 tempfile.gettempdir()에 새 파일·폴더가 없다(원본 제외)
def test_stop_mid_read_then_resume_from_page(qtbot, tmp_path):                          # [Review Focus 4]
    # 3쪽 PDF: 0쪽 page_ready 직후 stop() → 프로세스 없음; 다시 open + read_from(1) → 1·2쪽만 온다
def test_unreadable_page_is_reported_not_fatal(qtbot, tmp_path, monkeypatch):
    # worker 환경 변수 CLIMATENOTE_REDACT_TEST_LIMIT=1 이면 1쪽에서 RecognitionLimitError를 낸 것처럼 → status "unread", 다음 쪽은 계속
def test_silent_worker_is_killed_after_timeout(qtbot, tmp_path, monkeypatch):
    # TIMEOUT_SECONDS를 1로 줄이고 CLIMATENOTE_REDACT_TEST_STALL=1(worker가 open 뒤 멈춤) → failed("읽는 데 너무 오래 걸려 멈췄습니다", fatal=True), 프로세스 없음
def test_export_refuses_when_source_changed(qtbot, tmp_path):
    # read 뒤 원본을 고쳐 쓰고 export → failed("파일이 바뀌었어요. 다시 넣어 주세요", fatal=True), 결과 파일 없음
def test_export_to_unwritable_folder_fails_cleanly(qtbot, tmp_path):                    # [Review Focus 3]
    # 없는 폴더로 export → failed(…, fatal=False), runner는 다시 export할 수 있다
```

- [ ] **Step 2: 실패 확인** — `PY -m pytest tests/test_redaction_protocol.py tests/test_redaction_runner.py -q`.
- [ ] **Step 3: 구현** — worker의 한 쪽 처리 순서: `pages.render` → `to_rgb` → `OcrEngine.recognize`(한 번 만든 엔진을 쪽마다 다시 씀) → `textmap.assemble` → `detect.find_spans` → `span_rects` → `FaceFinder.find` → `page` 보냄. `RecognitionLimitError`·그 쪽의 `MemoryError`는 `status: "unread"`(얼굴은 그래도 찾는다). 모델 확인 실패는 `failed("가림 기능 파일이 손상되었습니다", fatal=True)`. 시험용 환경 변수 갈래는 `sys.frozen`이면 무시한다. 로그·예외 문구에 파일 이름·읽은 글자를 넣지 않는다.
- [ ] **Step 4: 통과 확인** — 전부 PASS. worker가 남지 않는지 시험 끝에 프로세스 수를 본다.
- [ ] **Step 5: 커밋** — `feat: 개인정보 가림 별도 프로세스와 주고받기`

---

### Task 7: 쪽 캔버스

**Files:**
- Create: `redaction/canvas.py`
- Test: `tests/test_redaction_canvas.py`

**Interfaces:**
- Consumes: `marks.Mark`·`MarkSet`
- Produces: `canvas.PageCanvas(QWidget)`
  - `set_page(image: QImage | None, marks: list[Mark])`, `set_zoom(factor: float)`(0.25~4.0), `fit_width(width: int)`, `set_draw_mode(on: bool)`, `select(mark_id: int | None)`, `center_on(mark_id: int)`
  - 신호: `toggled(int)`(상자를 눌렀다 뗌, 끌지 않았을 때만), `moved(int, tuple)`(옮기거나 크기를 바꾼 뒤의 rect 0~1), `drawn(tuple)`, `removed(int)`(Delete)
  - 캔버스는 `MarkSet`을 고치지 않는다. 신호만 내고 창이 고친 뒤 `set_page`로 다시 그린다.
  - 그림: 확실 `#D92D20` 실선 2px, 확인 필요 `#C2710C` 점선 2px, 가림은 `pages.paint`와 같은 모양(검정 채움·모자이크는 미리보기용으로 같은 칸 크기), 고른 상자는 손잡이 8개(8px), 올리면 `KIND_LABELS` 말풍선.
  - 키보드: Tab으로 상자 사이를 옮기고 Space·Enter로 가림/풀기, Delete로 지움. 접근 이름은 `<종류> 상자, 가림/안 가림`.

- [ ] **Step 1: 실패하는 시험 쓰기** (pytest-qt, `QTest.mouseClick`·`mousePress/Move/Release`)

```python
def test_click_emits_toggled_not_moved(qtbot):
def test_drag_emits_moved_with_normalised_rect(qtbot):       # 400×300 그림 배율 1.0에서 (40, 30) 끌기 → rect가 (0.1, 0.1)만큼 옮겨짐
def test_handle_drag_resizes(qtbot):
def test_drag_past_edge_is_clamped(qtbot):                    # [Review Focus 5] 왼쪽 밖으로 끌어도 x0 >= 0.0
def test_draw_mode_emits_drawn_and_ignores_tiny(qtbot):       # 2px 끌기 → 신호 없음
def test_delete_key_emits_removed(qtbot):
def test_space_toggles_focused_mark(qtbot):
def test_masked_mark_pixels_are_black(qtbot):                 # grab() 한 그림의 가린 자리 가운데 화소
def test_zoom_keeps_mark_under_same_image_point(qtbot):
```

- [ ] **Step 2: 실패 확인** — `PY -m pytest tests/test_redaction_canvas.py -q`.
- [ ] **Step 3: 구현** — 직접 그리는 `QWidget`(`paintEvent`·마우스 세 사건·`keyPressEvent`). 4px 넘게 움직여야 끌기로 본다.
- [ ] **Step 4: 통과 확인**.
- [ ] **Step 5: 커밋** — `feat: 개인정보 가림 쪽 캔버스`

---

### Task 8: 창(넣기·확인·내보내기)과 수명 지점

**Files:**
- Create: `redaction/window.py`
- Test: `tests/test_redaction_ui.py`

**Interfaces:**
- Consumes: `runner.RedactionRunner`, `canvas.PageCanvas`, `marks.MarkSet`, `textmap.PageText`·`find_all`·`span_rects`, `detect.KIND_LABELS`, `ui_mini_app_frame.MiniAppTitleBar`, `pages.output_name`
- Produces: `window.RedactionWindow(QWidget)`(생성자 `(parent=None, runner_factory=RedactionRunner)` — 시험은 가짜 runner를 넣는다)
  - 수명 규약: `show_near(anchor, available)`, `hide_owned_popups(*, restore=False)`(파일 고르기·저장 위치 창을 닫는다), `cancel_work()`(runner.stop, 읽은 쪽·MarkSet·되돌리기 기록은 남김), `fit_to_screen(available=None)`, `shutdown()`(runner.stop, 모든 상태 버림, 넣기 화면으로)
  - `CONTENT_WIDTH, CONTENT_HEIGHT = 960, 680`, 목록 폭 250
  - 화면 네 장: 넣기 / 읽는 중(진행 막대·취소) / 확인 / 끝. 배치와 문구는 화면 시안 그대로. 다음 문구는 글자 그대로 쓴다:
    - 넣기: `가릴 파일을 여기에 놓으세요`, `파일 고르기`, `파일은 이 PC 안에서만 읽습니다. 인터넷으로 보내지 않습니다.`
    - 여러 파일을 놓음: `한 번에 파일 하나만 가릴 수 있어요`
    - 확인: `확실한 것 모두 가리기`, `직접 그려서 가리기`, `되돌리기`, `내보내기`, `같은 글자 모두 가리기`, `자동 찾기는 놓칠 수 있습니다. 내보내기 전에 쪽마다 확인하세요.`
    - 읽지 못한 쪽: `이 쪽은 자동으로 읽지 못했습니다. 직접 가려 주세요.`
    - 아직 읽는 쪽: `읽는 중`
    - 하나도 안 가림: `가린 곳이 없습니다`
    - 끝: `가린 파일을 저장했습니다`, `원본은 그대로 두었습니다`, `가리지 않고 남긴 '확인 필요' {n}곳이 있습니다.`, `자동으로 읽지 못한 쪽: {쪽 번호들}`, `폴더 열기`, `다른 파일 가리기`
  - 확대·축소는 아래 줄의 `−`·`＋` 단추와 Ctrl+휠, 처음에는 폭에 맞춘다. 고른 상자가 얼굴이면 아래 줄에 `모자이크`·`검은 상자` 전환이 뜬다.
  - 내보내기 단추는 모든 쪽이 `ok`·`unread`로 정해지고 가린 곳이 하나 이상일 때만 켜진다. 저장 위치 기본은 원본 폴더.
  - 숨겨졌다 다시 보이면(`show_near`) 읽지 않은 쪽이 있을 때 `runner.open` + `read_from(첫 미완 쪽)`으로 이어 읽는다.

- [ ] **Step 1: 실패하는 시험 쓰기** (가짜 runner: 신호를 손으로 낸다)

```python
def test_drop_one_file_starts_open(qtbot, fake):              # 드롭과 파일 고르기가 같은 메서드로 들어간다
def test_drop_two_files_shows_one_at_a_time_notice(qtbot, fake):
def test_first_page_switches_to_review_and_lists_found(qtbot, fake):
    # page_ready(0, img, [PHONE sure, NAME sure, NAME maybe], text, "ok") → 목록 3줄, "가림 0 / 3"
def test_list_click_toggles_and_jumps_page(qtbot, fake):
def test_mask_all_sure_spans_every_page_but_not_maybe(qtbot, fake):
def test_kind_checkbox_off_hides_group(qtbot, fake):
def test_same_text_everywhere_adds_missed_occurrence(qtbot, fake):
    # 1쪽 PageText에 "김민준"이 두 번, found에는 한 번 → 누르면 두 자리 모두 가림, 2쪽의 "김 민 준"도
def test_face_style_switch_shows_only_for_face(qtbot, fake):
def test_ctrl_z_undoes_last_action(qtbot, fake):
def test_export_disabled_until_all_pages_settled_and_something_masked(qtbot, fake):
def test_unread_page_shows_notice_and_allows_manual(qtbot, fake):
def test_done_screen_reports_summary_leftover_maybe_and_unread_pages(qtbot, fake):
def test_export_failure_keeps_marks(qtbot, fake):              # [Review Focus 3] failed(…, False) → 확인 화면 그대로, MarkSet 그대로, 문구 표시
def test_cancel_work_keeps_state_and_show_resumes(qtbot, fake): # [Review Focus 4] 3쪽 중 1쪽 읽고 cancel_work → show_near → fake.read_from(1) 호출, 가린 것 유지
def test_shutdown_discards_everything(qtbot, fake):
def test_hide_owned_popups_closes_file_dialog(qtbot, fake):
def test_fits_small_screen(qtbot, fake):                       # available 800×600 → 창이 그 안
def test_fatal_failure_returns_to_drop_screen_with_message(qtbot, fake):
```

- [ ] **Step 2: 실패 확인** — `PY -m pytest tests/test_redaction_ui.py -q`.
- [ ] **Step 3: 구현** — 창 틀·그림자·`fit_to_screen`은 `screen_text/window.py`의 같은 메서드를 본뜬다. 파일 창은 비모달로 열어 `hide_owned_popups`가 닫을 수 있게 한다. 색·글꼴 크기는 `src/ui_document_converter.py`의 QSS 값(`#2563EB` 주 단추, `#DDE1E9` 선, `#687080` 보조 글)을 쓴다. QSS는 `#objectName`·타입 선택자로만 건다.
- [ ] **Step 4: 통과 확인**.
- [ ] **Step 5: 커밋** — `feat: 개인정보 가림 창과 수명 지점`

---

### Task 9: 등록·주머니·빌드·고지

**Files:**
- Modify: `redaction/__init__.py`(`APP = MiniAppSpec(app_id="redaction", title="개인정보\n가림", accessible_name="개인정보 가림 실행", description="사진·PDF의 개인정보와 얼굴을 찾아 가림", icon_path=resource_root() / "redaction" / "icon.svg", create_window=…)` — 창 모듈은 타일을 눌렀을 때만 import)
- Create: `redaction/icon.svg`(빨강 바탕 `#F87171→#B91C1C`에 흰 가림 띠. `docs/agent-guides/UI.md`의 아이콘 규칙을 읽고 따른다), `redaction/licenses/components.json`·고지 원문
- Modify: `src/optional_mini_apps.py`(등록 한 줄, 순서: 글자 따기·가림·정부대전), `src/ui_mini_apps.py`(`MAX_VISIBLE_ROWS = 4`, `pocket_body_height` 독스트링), `src/ui_licenses.py`(`OPTIONAL_LICENSE_FOLDERS`에 `redaction`), `build.spec`(`_REDACTION = _SCREEN_TEXT and (_SPEC_DIR / "redaction").is_dir()`, datas `redaction/models`·`redaction/icon.svg`·`redaction/licenses`)
- Test: `tests/test_redaction_app.py`, 기존 `tests/test_optional_mini_apps.py`·`tests/test_ui_mini_apps.py`·`tests/test_packaging.py`·`tests/test_ui_licenses.py`·`tests/test_mini_app_icons.py` 갱신

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
def test_app_is_registered_between_screen_text_and_game():
def test_importing_redaction_does_not_import_window_or_onnxruntime():    # 하위 프로세스에서 sys.modules 확인
def test_pocket_height_by_tile_count():
    assert [pocket_body_height(n) for n in (4, 5, 6, 7, 8)] == [280, 390, 390, 500, 500]
def test_license_catalog_lists_redaction_models():                        # koelectra·yunet 항목과 파일이 실제로 있다
def test_build_spec_includes_redaction_data_only_with_screen_text():      # test_packaging의 글자 따기 검사와 같은 방식
def test_main_branches_to_redaction_worker_before_app_imports():          # main.py 글에서 갈래가 `import database` 앞에 있다
```

- [ ] **Step 2: 실패 확인**.
- [ ] **Step 3: 구현.** 주머니가 4줄일 때 낮은 화면(작업 영역 높이 600px)에서 넘치지 않는지 `tests/test_ui_mini_apps.py`의 기존 좁은 화면 검사에 4줄 경우를 더한다.
- [ ] **Step 4: 모델 권리 원문 넣기** — 모델 카드와 OpenCV Zoo의 라이선스 원문이 필요하다. **원문 파일을 내려받기 전에 사용자에게 허락을 구한다**(파일 이름·출처를 말한다). Apache-2.0 원문은 `screen_text/models/LICENSE`와 같은 글이다. `components.json`에 출처 URL·개정·라이선스(YuNet MIT, KoELECTRA 개인정보 모델 Apache-2.0·학습 자료 CC BY 4.0 출처 표시)를 적는다. 확인하지 못한 항목은 릴리스 이력의 보류 과제로 남긴다.
- [ ] **Step 5: 통과 확인** — `PY tools/verify.py quick --tests tests/test_redaction_app.py tests/test_optional_mini_apps.py tests/test_ui_mini_apps.py tests/test_ui_licenses.py tests/test_mini_app_icons.py`. 실행 ID를 작업 기록에 적는다.
- [ ] **Step 6: 커밋** — `feat: 개인정보 가림 미니앱 등록·주머니 4줄·빌드·고지`

---

### Task 10: 전체 경로 측정·문서·마무리 검증

**Files:**
- Create: `tests/test_redaction_pipeline.py`, `docs/REDACTION.md`
- Modify: `AGENTS.md`(작업 표에 한 줄, 32KiB 한도 확인), `docs/agent-guides/MINI_APPS.md`, `docs/ARCHITECTURE.md`, `docs/TESTING.md`, `README_detail.md`, `docs/RELEASE_HISTORY.md`(보류 과제), 작업 기록

- [ ] **Step 1: 전체 경로 시험 쓰기** — 합성 문서를 Qt로 그려(맑은 고딕 15px, `LAB/eval_image.py`의 `render` 배치) 엔진 → 찾기 → 네모까지 돌린다. 틀마다 한 쪽씩 8쪽.

```python
def test_sure_tier_covers_rendered_documents(engine, model):
    # 정답 네모 넓이의 70% 이상이 확실 단계 네모에 덮인 것 / 전체 >= 0.97, 정답과 30% 미만 겹치는 확실 네모 0
def test_skewed_scan_still_covers(engine, model):
    # 같은 쪽을 2도 돌린 그림 → 덮인 비율 >= 0.90 (되돌린 좌표가 맞는지)
```

- [ ] **Step 2: 통과 확인** — `PY -m pytest tests/test_redaction_pipeline.py -q`. 기운 쪽이 0.90에 못 미치면 과제 4의 되돌림을 고친다(문턱을 내리지 않는다).
- [ ] **Step 3: 실제 자료 재기(수동 측정)** — 작업 폴더의 제품 경로로 (가) 합성 64쪽 전체(`LAB/eval_image.py` 방식), (나) 실제 문서 877쪽 원본 그림(`output/screen_text_lab/koocr-v2-20261126`)을 재고 새 기준 수를 작업 기록에 고정한다. 확실 단계 보기를 갈래별로 훑어 사람 이름이 아닌 것의 몫을 적는다. 약 설명서·특허·회계 갈래의 확실 가림이 0~1을 넘거나 2단 문서에서 헛가림이 눈에 띄게 늘면 멈추고 사용자에게 보고한다(설계: 그때 `screen_text.layout` 조립으로 바꿀지 정한다). 다른 무거운 검사와 겹쳐 돌리지 않는다.
- [ ] **Step 4: 문서** — `docs/REDACTION.md`에 범위·찾기 규칙·가림 보장·한도·걷어내기 절차(폴더, 등록 줄, `main.py` 갈래, `ui_licenses`·`build.spec`·`.gitattributes` 줄, `tests/test_redaction_*.py`·`tests/redaction_corpus.py`, 문서 항목, `MAX_VISIBLE_ROWS`는 그대로 둬도 됨)를 적는다. 나머지 문서에는 안내 한 줄씩. `docs/SCREEN_TEXT.md`에 `RecognizedBoxes.skew`·`straight_size` 한 줄.
- [ ] **Step 5: `full`** — `PY tools/verify.py full`(PowerShell). 도는 동안 추적 파일을 고치지 않는다. 실행 ID와 `output/harness/<run-id>/summary.md`를 기록한다.
- [ ] **Step 6: `release`와 교대 검증** — PowerShell에서 mingw64를 PATH에서 뺀 프로세스로 `PY tools/verify.py release`, 이어 이전 EXE와 `tools/exe_handoff_check.py`. EXE 크기(150MB 미만, 어림 113~117MB), 가림을 열지 않은 시작 시간, 가림 worker 최대 메모리, A4 한 쪽 읽기 시간을 재서 기록한다. 중간 빌드를 배포 EXE라 부르지 않는다.
- [ ] **Step 7: 커밋** — `docs: 개인정보 가림 계약·검증 기록`
- [ ] **Step 8: 수동 확인 목록을 사용자에게 넘긴다** — 실제 스캔 문서·휴대폰 사진, 125/150% 배율, 작은 화면, 잠금 중 동작. 자동 검사 통과와 구분해 보고한다. main 합치기·push는 사용자가 말할 때만.

---

## 과제 순서와 의존

0 → 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 → 10. 3(얼굴·상자 기록)과 4(엔진·글자표), 5(쪽 그림)는 서로 다른 파일이라 나란히 할 수 있지만, 6이 셋을 모두 쓰므로 6 전에 끝낸다. 7은 3의 `marks`만 쓴다.
