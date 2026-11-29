# 화면 글자 따기 '향상된 읽기' Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 넓게 고른 작은 글씨 화면에서 결과 위에 팝업을 띄워, 사용자가 고르면 2배로 다시 읽고 처음 결과와 오갈 수 있게 한다.

**Architecture:** 엔진은 `recognize(..., enhanced=False)`에 선택 인자를 더해, 기본 읽기에서는 "향상된 읽기 가능" 표시만 남기고 `enhanced=True`일 때만 넓은 영역을 배율 1.5로 2배 읽는다. 창은 그 표시가 있는 결과의 잘라낸 화면을 메모리에 쥐고, 결과 화면 위에 창 안 팝업을 띄워 같은 작업 스레드·취소 길로 다시 읽는다. 처음 결과와 향상된 결과는 각자 문서와 블록을 지닌 상태 묶음으로 보관해 버튼으로 오간다.

**Tech Stack:** Python 3.13, PySide6, numpy, onnxruntime(기존), pytest-qt.

**Spec:** [docs/superpowers/specs/2026-11-29-screen-text-enhanced-read-design.md](../specs/2026-11-29-screen-text-enhanced-read-design.md). 근거 측정은 [작업 기록](../../work/2026-11-29-screen-text-wide-x2-optin.md).

> **구현하며 바뀐 것(2026-11-29):** 결과를 오갈 때 문서를 갈아 끼우지 않고 글과 확인 필요 칸의 커서 자리를 떠 두었다가 다시 채운다(글자 탭의 실행 취소 기록은 비워진다). 팝업은 `self.surface`가 아니라 쪽 묶음 `self.stack`의 자식이다. 검토에서 나온 셋(팝업 직후 0.4초 입력 무시, 한 엔진 읽기 직렬화, 오갈 때 보던 높이 유지)을 더했다. 경위는 [작업 기록](../../work/2026-11-29-screen-text-wide-x2-optin.md).

## Global Constraints

- `enhanced`를 주지 않은 `recognize`의 판독·상자·점수·격자·확인 필요 표시는 비트 하나도 달라지지 않는다(`tests/test_screen_text_speed.py`).
- 조건: 1배로 다시 찾은 뒤 2배가 아니고, 다시 잰 상자 높이 중앙값 < 16, `MAX_SIDE` < 2×(여백 포함 긴 변) ≤ 5,248. 향상된 읽기의 위치 찾기 배율 하한은 1.5. 제품의 `DET_SMALL_MIN_SCALE` 1.6은 그대로 둔다.
- 화면 문구(그대로 쓴다): 팝업 "글자가 작아 틀린 곳이 있을 수 있습니다." / "향상된 읽기를 시도할까요? 몇 초 더 걸립니다.", 버튼 "향상된 읽기 시도"·"그대로 보기", 왕복 버튼 "처음 결과로"·"향상된 결과로", 실패 안내 "향상된 읽기를 하지 못했습니다. 처음 결과를 그대로 둡니다."
- 잘라낸 화면은 메모리에만 둔다. 파일로 쓰지 않고, 창을 닫으면 바로 버린다. 로그에는 오류 종류만 남긴다.
- 새 설정 키·DB·파일·네트워크·의존성이 없다. 시험용 가짜 엔진(`recognize(rgb, cancelled)` 두 인자)과 개인정보 가림의 호출이 그대로 돌아야 하므로, 평소 읽기는 지금처럼 두 인자로만 부른다.
- 팝업은 별도 창이 아니라 글자 따기 창 안의 자식 위젯이다. QSS는 `#objectName`으로 범위를 좁힌다.
- 시험은 가짜 엔진·가짜 스크린샷만 쓴다. 실사용 AppData·DB·salt와 실행 중인 앱을 건드리지 않는다.
- 커밋·push 단계는 없다. 사용자가 요청할 때만 한다.
- 답변·주석·문서는 한국어. `bare except` 금지, 이름 끝 `ip` 금지, `random` import 금지.

## Review Focus

1. 팝업이 떠 있는 동안 키보드로 뒤의 [복사]·[다시 고르기]·편집에 닿는 것 → 닿지 않아야 한다(Task 2, `test_popup_blocks_result_page_until_answered`).
2. 향상된 읽기 도중 창을 닫음(X·Esc) → 늦게 온 결과는 버리고, 다시 열면 처음 결과만 있고 팝업·버퍼가 없어야 한다(Task 2, `test_close_during_enhanced_read_drops_buffer_and_late_result`).
3. 향상된 읽기 도중 잠금·트레이(`cancel_work()` 뒤 숨김) → 다시 보이면 처음 결과와 팝업이 그대로여야 한다(Task 2, `test_forced_cancel_brings_popup_back`).
4. 향상된 읽기에서 모델 오류 → 모델 안내와 버튼 막힘이 지금 규칙대로, 팝업은 다시 뜨지 않아야 한다(Task 2, `test_model_error_during_enhanced_read`).
5. 한 쌍이 있는 상태에서 [다시 고르기]가 실패(글자 없음·상한) → 한 쌍과 왕복 버튼, 고친 내용이 그대로 남아야 한다(Task 3, `test_failed_recapture_keeps_the_pair`).

---

### Task 1: 엔진의 `enhanced` 인자와 결과 표시

**Files:**
- Modify: `screen_text/engine.py`(상수 블록 59~61행 부근, `recognize` 941행, `_recognize`의 2배 판단 1000~1018행, `_detect_again` 1081~1095행, 반환 1079행)
- Modify: `screen_text/layout.py:119-129`(`RecognizedBoxes`)
- Test: `tests/test_screen_text_small_text.py`(파일 끝에 추가)

**Interfaces:**
- Produces:
  - `engine.ENHANCED_TEXT_PX = 16`, `engine.ENHANCED_MAX_SIDE = 5248`, `engine.ENHANCED_MIN_SCALE = 1.5`
  - `OcrEngine.recognize(image, cancelled=lambda: False, *, enhanced=False) -> RecognizedBoxes`
  - `RecognizedBoxes(boxes=(), grids=(), rules=(), *, turned=None, can_enhance=False, enhanced=False)`와 같은 이름의 속성 둘(bool)
  - `OcrEngine._detect_again(image, factor, cancelled, first=(), min_scale=DET_SMALL_MIN_SCALE)`

- [ ] **Step 1: 실패하는 시험을 쓴다**

같은 파일의 `InkDetector`·`fake_engine`을 쓴다. `InkDetector`에 입력 크기를 적는 `shapes`가 없으므로 시험 쪽에서 하위 클래스로 적는다. 그림 크기는 랩 사본으로 미리 확인한 값이다(폭 2,300·획 5px이면 다시 잰 높이 13, 획 7px이면 18).

```python
class ShapeInk(InkDetector):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.shapes = []

    def run(self, _, feed):
        self.shapes.append(feed["x"].shape[2:])
        return super().run(_, feed)


def wide_small_text(ink=5, width=2300):
    """넓게 고른 작은 글씨 세 줄. 획 5px이면 1배로 다시 찾은 상자 높이가 13, 7px이면 18이다."""
    image = np.full((200, width, 3), 255, np.uint8)
    for top in (30, 80, 130):
        image[top:top + ink, 40:width - 40:3] = 0
    return image


def test_wide_small_text_is_not_doubled_but_marked_enhanceable():
    det = ShapeInk()
    boxes = fake_engine(det).recognize(wide_small_text())
    assert det.calls == 2                                  # 줄여 찾기, 1배로 다시 찾기. 2배는 하지 않는다
    assert boxes.can_enhance is True and boxes.enhanced is False


def test_enhanced_read_doubles_wide_small_text_at_scale_1_5():
    det = ShapeInk()
    boxes = fake_engine(det).recognize(wide_small_text(), enhanced=True)
    assert det.calls == 3
    assert det.shapes[2][1] == 3552                        # (2300+64)×2×0.75=3546 → 32 배수 3552. 1.6배면 3808이다
    assert boxes.enhanced is True and boxes.can_enhance is False
    assert len(boxes) == 3 and all(box.x < 2300 for box in boxes)   # 결과는 원본 좌표다


@pytest.mark.parametrize("image", [wide_small_text(ink=7), wide_small_text(width=2700)], ids=["높이 18", "긴 변 2,764"])
def test_outside_the_condition_enhanced_read_is_the_plain_read(image):
    plain, det = fake_engine(ShapeInk()).recognize(image), ShapeInk()
    boxes = fake_engine(det).recognize(image, enhanced=True)
    assert det.calls == 2
    assert plain.can_enhance is False and boxes.can_enhance is False and boxes.enhanced is False
    assert [(b.x, b.y, b.w, b.h) for b in boxes] == [(b.x, b.y, b.w, b.h) for b in plain]


def test_region_the_product_already_doubles_keeps_scale_1_6():
    det = ShapeInk()
    boxes = fake_engine(det).recognize(wide_small_text(width=1900), enhanced=True)
    assert det.calls == 3 and det.shapes[2][1] == 3168     # (1900+64)×2×0.8=3142 → 3168. 제품의 2배는 그대로다
    assert boxes.can_enhance is False and boxes.enhanced is False


@pytest.mark.parametrize("error", [MemoryError, RuntimeException])
def test_enhanced_read_that_runs_out_of_memory_is_not_marked_enhanced(error):
    det = ShapeInk(fail={3: error})
    boxes = fake_engine(det).recognize(wide_small_text(), enhanced=True)
    assert len(boxes) == 3 and boxes.enhanced is False and boxes.can_enhance is False


def test_other_errors_in_the_enhanced_read_are_not_hidden():
    with pytest.raises(ValueError):
        fake_engine(ShapeInk(fail={3: ValueError})).recognize(wide_small_text(), enhanced=True)
```

`RuntimeException`은 같은 파일의 기존 메모리 부족 시험(`test_out_of_memory_on_retry_keeps_the_double_size_result`)이 쓰는 이름이다.

- [ ] **Step 2: 실패를 확인한다**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_screen_text_small_text.py -k "enhance or 1_6 or outside_the_condition" -q`
Expected: `TypeError: ... unexpected keyword argument 'enhanced'` 또는 `AttributeError: ... 'can_enhance'`로 실패.

- [ ] **Step 3: 구현한다**

- `RecognizedBoxes.__init__`에 키워드 `can_enhance=False, enhanced=False`를 더해 속성으로 둔다.
- `recognize`는 `enhanced`를 `_recognize(image, cancelled, enhanced)`로 넘긴다. `finally` 블록은 그대로다.
- `_recognize`의 1배 다시 찾기 가지(1008~1011행)에서만 조건을 잰다:

```python
recheck = _median_height(boxes)
double = bool(boxes) and recheck < SMALL_TEXT_RECHECK_PX and 2 * side <= MAX_SIDE
wide = bool(boxes) and not double and recheck < ENHANCED_TEXT_PX and MAX_SIDE < 2 * side <= ENHANCED_MAX_SIDE
```

- `wide and enhanced`이면 `_detect_again(work, 2, cancelled, boxes, ENHANCED_MIN_SCALE)`로 2배 읽고, 그 호출이 `None`이 아닐 때만 결과에 `enhanced=True`를 남긴다. `wide and not enhanced`이면 결과에 `can_enhance=True`만 남긴다. 그 밖의 길은 한 글자도 바꾸지 않는다.
- `_detect_again`의 `limit` 식에서 `DET_SMALL_MIN_SCALE` 자리에 `min_scale`을 쓴다.
- 상수 주석에 근거를 적는다: 16은 11-24 진단과 11-29 재확인, 5,248은 QHD 폭+여백의 2배, 1.5는 배율 1.6에서 넓은 입력의 글자 확률이 꺼져 줄이 조각난 측정(작업 기록).

- [ ] **Step 4: 통과와 기존 계약을 확인한다**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_screen_text_small_text.py tests/test_screen_text_speed.py tests/test_screen_text_engine.py -q`
Expected: 모두 통과.

---

### Task 2: 창의 팝업과 향상된 읽기 실행

**Files:**
- Modify: `screen_text/window.py`(`MESSAGES`·`STYLE`, `__init__` 상태, `_build`의 결과 화면, `cancel_work`, `shutdown`, `_reappear`, `_on_captured`, `_work`, `_on_finished`, `_on_failed`, `_show_result`, `keyPressEvent`, `closeEvent`)
- Test: `tests/test_screen_text_ui.py`(파일 끝에 추가)

**Interfaces:**
- Consumes: Task 1의 `recognize(..., enhanced=True)`, `RecognizedBoxes.can_enhance`·`.enhanced`. 가짜 엔진은 속성이 없는 `list`를 돌려주므로 `getattr(boxes, "can_enhance", False)`로 읽는다.
- Produces(Task 3이 쓴다):
  - 위젯 `win.enhance_popup`(`objectName` `screenTextEnhancePopup`), `win.enhance_try_button`, `win.enhance_skip_button`
  - 상태 `win._enhance_buffer`(없으면 `None`), `win._enhancing`(bool)
  - `MESSAGES["enhance"]`
  - `_on_finished`가 향상된 결과를 받아들이는 자리에서 부르는 훅 `self._accept_enhanced(blocks)`(이 Task에서는 새 결과로 바꾸기만 한다)

**동작 규칙(한 가지로 묶는다):** 팝업은 "결과 화면이 보이고, `_enhance_buffer`가 있고, 향상된 읽기가 돌고 있지 않을 때" 보인다. `_show_result`·`_close_guide` 끝에서 이 규칙을 맞추는 `_sync_enhance_popup()`을 부른다. 팝업이 보이는 동안 `result_page.setEnabled(False)`로 뒤를 막고, 팝업은 `result_page`가 아닌 `self.surface`의 자식으로 `self.stack` 자리 위에 얹어 함께 꺼지지 않게 한다. 제목 줄의 닫기 버튼은 막지 않되 Tab은 팝업의 두 버튼만 돈다(`focusNextPrevChild`).

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
ENHANCED = [TextBox(0, 0, 200, 16, "향상된 결과 글자", 0.99)]


class EnhanceEngine(FakeEngine):
    """평소 읽기는 '향상된 읽기 가능' 결과를, enhanced=True면 enhanced_result(예외·상자 목록)를 돌려준다."""

    def __init__(self, boxes=SENTENCE, enhanced_result=None, gate=None, marked=True):
        super().__init__(boxes)
        self.modes, self.enhanced_gate, self.marked = [], gate, marked
        self.enhanced_result = ENHANCED if enhanced_result is None else enhanced_result

    def recognize(self, rgb, cancelled, enhanced=False):
        self.modes.append(enhanced)
        if not enhanced:
            return RecognizedBoxes(self.boxes, can_enhance=True)
        if self.enhanced_gate is not None:
            self.enhanced_gate.wait(5)
        if cancelled():
            raise RecognitionCancelled
        if isinstance(self.enhanced_result, Exception):
            raise self.enhanced_result
        return RecognizedBoxes(self.enhanced_result, enhanced=self.marked)


def popup_shown(win):
    return win.enhance_popup.isVisible()


def test_popup_appears_only_for_enhanceable_results(qtbot, make):
    plain = make(FakeEngine(SENTENCE))
    recognized(qtbot, plain)
    assert not popup_shown(plain) and plain._enhance_buffer is None
    win = make(EnhanceEngine())
    recognized(qtbot, win)
    assert win.stack.currentWidget() is win.result_page and popup_shown(win)
    assert win.text_edit.toPlainText() == "환경 점검 결과 알림"          # 결과는 뒤에 그대로 있다
    assert win.enhance_try_button.text() == "향상된 읽기 시도" and win.enhance_skip_button.text() == "그대로 보기"
    assert win.enhance_try_button.hasFocus()


def test_popup_blocks_result_page_until_answered(qtbot, make):
    win = make(EnhanceEngine())
    recognized(qtbot, win)
    assert not win.result_page.isEnabled()
    QTest.keyClick(win.enhance_try_button, Qt.Key_Tab)
    assert win.enhance_skip_button.hasFocus()
    QTest.keyClick(win.enhance_skip_button, Qt.Key_Tab)
    assert win.enhance_try_button.hasFocus()                              # 두 버튼만 돈다
    win.start_capture()
    assert win.isVisible() and not win._capture_timer.isActive()          # 뒤의 [다시 고르기]는 막혀 있다


@pytest.mark.parametrize("how", ["button", "escape"])
def test_skip_closes_popup_and_drops_buffer(qtbot, make, how):
    win = make(EnhanceEngine())
    recognized(qtbot, win)
    if how == "button":
        win.enhance_skip_button.click()
    else:
        QTest.keyClick(win.enhance_try_button, Qt.Key_Escape)
    assert win.isVisible() and not popup_shown(win) and win._enhance_buffer is None   # Esc는 창을 닫지 않는다
    assert win.result_page.isEnabled() and win.copy_button.hasFocus()
    win.hide(); win._reappear()
    assert not popup_shown(win)                                           # 그 결과에서는 다시 띄우지 않는다


def test_try_replaces_result_and_passes_the_same_image(qtbot, make):
    engine = EnhanceEngine()
    win = make(engine)
    recognized(qtbot, win)
    win.enhance_try_button.click()
    qtbot.waitUntil(lambda: win.stack.currentWidget() is win.result_page and not win._enhancing, timeout=5000)
    assert engine.modes == [False, True]
    assert win.text_edit.toPlainText() == "향상된 결과 글자"
    assert not popup_shown(win) and win._enhance_buffer is None and not win.result_message_label.isVisible()


@pytest.mark.parametrize("result", [RecognitionLimitError(), RuntimeError("x"), [], "unmarked"], ids=["상한", "오류", "글자 없음", "2배 못 함"])
def test_failed_enhanced_read_keeps_first_result_with_message(qtbot, make, result):
    engine = EnhanceEngine(marked=result != "unmarked", enhanced_result=None if result == "unmarked" else result)
    win = make(engine)
    recognized(qtbot, win)
    win.text_edit.setPlainText("고친 글자")
    win.enhance_try_button.click()
    qtbot.waitUntil(lambda: win.stack.currentWidget() is win.result_page and not win._enhancing, timeout=5000)
    assert win.text_edit.toPlainText() == "고친 글자"
    assert win.result_message_label.isVisible()
    assert win.result_message_label.text() == "향상된 읽기를 하지 못했습니다. 처음 결과를 그대로 둡니다."
    assert not popup_shown(win) and win._enhance_buffer is None and win.result_page.isEnabled()


def test_user_cancel_returns_to_first_result_and_asks_again(qtbot, make):
    gate = threading.Event()
    win = make(EnhanceEngine(gate=gate))
    recognized(qtbot, win)
    win.enhance_try_button.click()
    assert win.stack.currentWidget() is win.busy_page and not popup_shown(win)
    win.cancel_button.click()
    gate.set()
    assert win.stack.currentWidget() is win.result_page and popup_shown(win) and win._enhance_buffer is not None
    assert win.text_edit.toPlainText() == "환경 점검 결과 알림" and not win.result_message_label.isVisible()


def test_forced_cancel_brings_popup_back(qtbot, make):
    gate = threading.Event()
    win = make(EnhanceEngine(gate=gate))
    recognized(qtbot, win)
    win.enhance_try_button.click()
    win.hide_owned_popups(); win.cancel_work(); win.hide()               # 잠금·트레이 경로
    gate.set()
    win._reappear()
    assert win.stack.currentWidget() is win.result_page and popup_shown(win)
    assert win.enhance_try_button.hasFocus()


def test_close_during_enhanced_read_drops_buffer_and_late_result(qtbot, make):
    gate = threading.Event()
    engine = EnhanceEngine(gate=gate)
    win = make(engine)
    recognized(qtbot, win)
    win.enhance_try_button.click()
    win.close()
    gate.set()
    qtbot.wait(100)
    assert win._enhance_buffer is None
    win._reappear()
    assert win.stack.currentWidget() is win.result_page and not popup_shown(win)
    assert win.text_edit.toPlainText() == "환경 점검 결과 알림"


def test_close_with_unanswered_popup_counts_as_skip(qtbot, make):
    win = make(EnhanceEngine())
    recognized(qtbot, win)
    win.close()
    assert win._enhance_buffer is None
    win._reappear()
    assert not popup_shown(win) and win.result_page.isEnabled()


def test_model_error_during_enhanced_read(qtbot, make):
    win = make(EnhanceEngine(enhanced_result=ModelIntegrityError("x")))
    recognized(qtbot, win)
    win.enhance_try_button.click()
    qtbot.waitUntil(lambda: win.stack.currentWidget() is win.result_page and not win._enhancing, timeout=5000)
    assert win.result_message_label.text() == "인식 모델을 확인하지 못했습니다."
    assert not win.again_button.isEnabled() and not popup_shown(win) and win._enhance_buffer is None


def test_shutdown_and_new_result_drop_the_buffer(qtbot, make):
    win = make(EnhanceEngine())
    recognized(qtbot, win)
    win.shutdown()
    assert win._enhance_buffer is None and not popup_shown(win)
    engine = FakeEngine(SENTENCE)
    win._engine_factory = lambda: engine
    recognized(qtbot, win)
    assert win._enhance_buffer is None and not popup_shown(win)          # 조건 밖 새 결과


def test_help_round_trip_after_skip_does_not_ask_again(qtbot, make):
    win = make(EnhanceEngine())
    recognized(qtbot, win)
    win.enhance_skip_button.click()
    win._show_guide(); win._close_guide()
    assert not popup_shown(win)


def test_window_fits_with_popup_and_popup_stays_inside(qtbot, make):
    win = make(EnhanceEngine())
    recognized(qtbot, win)
    assert win.minimumSizeHint().width() <= win.width() and win.minimumSizeHint().height() <= win.height()
    inside = QRect(win.enhance_popup.mapTo(win.surface, QPoint(0, 0)), win.enhance_popup.size())
    assert win.surface.rect().contains(inside)
```

파일 머리의 `from screen_text.engine import ...`에 `RecognitionLimitError`를 더한다.

- [ ] **Step 2: 실패를 확인한다**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_screen_text_ui.py -k "popup or enhanced or skip or cancel_returns or buffer" -q`
Expected: `AttributeError: ... 'enhance_popup'`로 실패.

- [ ] **Step 3: 구현한다**

- `MESSAGES["enhance"]`에 실패 안내 문구를 넣는다.
- 상태: `_pending_buffer`(읽는 중인 영역의 버퍼), `_enhance_buffer`, `_enhancing`.
- `_on_captured`: 만든 버퍼를 `_pending_buffer`에 두고 지금처럼 `_work(generation, buffer, event)`를 띄운다.
- `_work(generation, buffer, event, enhanced=False)`: `enhanced`일 때만 `recognize(rgb, event.is_set, enhanced=True)`로 부른다. 평소에는 지금의 두 인자 호출을 그대로 둔다.
- `_on_finished`
  - 평소 결과: `_show_result()`를 부르기 전에 `_enhance_buffer = _pending_buffer if getattr(boxes, "can_enhance", False) else None`, `_pending_buffer = None`. 글자가 없거나 실패한 다시 고르기는 지금처럼 이전 결과를 두고 `_pending_buffer`만 버린다(이전 결과의 `_enhance_buffer`는 건드리지 않는다).
  - 향상된 결과(`_enhancing`): `_enhancing = False`, 버퍼를 버린다. `getattr(boxes, "enhanced", False)`가 아니거나 블록이 없으면 `_show_problem("enhance")`. 맞으면 `_accept_enhanced(blocks)`.
- `_accept_enhanced(blocks)`: 지금의 평소 결과 받기와 같은 채우기(블록·표·글자·탭·확인 필요·미리보기는 그대로)를 한다.
- `_on_failed`: `_enhancing`이면 `_enhancing = False`, 버퍼를 버리고 `kind`가 `"model"`이면 그대로, 아니면 `"enhance"`로 `_show_problem`.
- `_start_enhanced()`([향상된 읽기 시도]): `_enhancing = True`, 실행 번호·취소 이벤트를 새로 만들고 `first_load_label`을 `_on_captured`와 같은 규칙으로 보이고 '읽는 중' 화면으로 바꾼 뒤 `_work(..., enhanced=True)`를 띄운다. 미리보기는 처음 결과의 것을 그대로 둔다(`_restore_preview`가 되돌릴 것이 같도록 `_pending_preview`에 같은 그림을 둔다).
- `_skip_enhanced()`([그대로 보기]·Esc): 버퍼를 버리고 팝업을 닫은 뒤 `copy_button`에 포커스.
- `cancel_work`: 지금 동작에 `_enhancing = False`만 더한다. 버퍼는 유지한다(되돌아간 결과 화면에서 `_sync_enhance_popup()`이 팝업을 다시 띄운다). 평소 읽기의 취소는 `_pending_buffer`를 버린다.
- `closeEvent`: `cancel_work()` 앞에서 `_enhance_buffer`·`_pending_buffer`를 버린다. `shutdown`도 버리고 팝업을 닫는다.
- `_reappear`: 팝업이 보이면 `enhance_try_button`에 포커스.
- `keyPressEvent`: 팝업이 보이면 Esc는 `_skip_enhanced()`.
- `start_capture`: `result_page`가 꺼져 있으면(팝업 중) 아무것도 하지 않는다.
- 팝업 모양(크기·둥근 모서리·뒤 흐림)은 지금 `STYLE`의 색을 따라 정한다. 두 버튼은 `eventFilter`가 Enter를 누름으로 바꾸도록 기존 버튼 등록 루프 뒤에 `installEventFilter`를 건다.

- [ ] **Step 4: 통과를 확인한다**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_screen_text_ui.py -q`
Expected: 새 시험과 기존 시험 모두 통과.

---

### Task 3: 처음 결과와 향상된 결과 오가기

**Files:**
- Modify: `screen_text/window.py`(`_build`의 행동 줄, `_accept_enhanced`, `_on_finished`의 평소 결과 받기, `shutdown`, 새 `_swap_result`)
- Test: `tests/test_screen_text_ui.py`

**Interfaces:**
- Consumes: Task 2의 `_accept_enhanced(blocks)`, `EnhanceEngine`.
- Produces: 위젯 `win.swap_button`(행동 줄에서 `again_button` 바로 뒤), 상태 `win._other_result`(없으면 `None`), `win._showing_enhanced`(bool).

**상태 보관:** 결과 하나는 `(blocks, QTextDocument, text_spans, text_dirty, text_unsure_left, had_unsure, tab, preview)` 묶음이다. 글자 탭의 고친 내용과 확인 필요 커서는 문서에 붙어 있으므로, 바꿀 때 문서를 통째로 갈아 끼운다(`text_edit.setDocument`, 문서마다 `QPlainTextDocumentLayout`). 표는 블록이 고친 내용을 지니므로 `_fill_table()`로 다시 채운다. 글자 탭이 고쳐져 있으면(`text_dirty`) `_fill_text()`를 다시 부르지 않는다.

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
def enhanced_pair(qtbot, make, boxes=SENTENCE, enhanced_result=None):
    win = make(EnhanceEngine(boxes, enhanced_result))
    recognized(qtbot, win)
    win.enhance_try_button.click()
    qtbot.waitUntil(lambda: win.stack.currentWidget() is win.result_page and not win._enhancing, timeout=5000)
    return win


def test_swap_button_appears_only_after_a_successful_enhanced_read(qtbot, make):
    win = make(EnhanceEngine())
    recognized(qtbot, win)
    assert not win.swap_button.isVisible()
    win.enhance_skip_button.click()
    assert not win.swap_button.isVisible()
    win = enhanced_pair(qtbot, make)
    assert win.swap_button.isVisible() and win.swap_button.text() == "처음 결과로"
    assert win.again_button.geometry().right() < win.swap_button.geometry().left() < win.help_button.geometry().left()


def test_swap_goes_back_and_forth_keeping_edits_on_both_sides(qtbot, make):
    win = make(EnhanceEngine())
    recognized(qtbot, win)
    win.text_edit.setPlainText("처음 결과를 고침")
    win.enhance_try_button.click()
    qtbot.waitUntil(lambda: win.stack.currentWidget() is win.result_page and not win._enhancing, timeout=5000)
    win.text_edit.setPlainText("향상된 결과를 고침")
    win.swap_button.click()
    assert win.text_edit.toPlainText() == "처음 결과를 고침" and win.swap_button.text() == "향상된 결과로"
    win.swap_button.click()
    assert win.text_edit.toPlainText() == "향상된 결과를 고침" and win.swap_button.text() == "처음 결과로"
    win.copy_result()
    assert QGuiApplication.clipboard().text() == "향상된 결과를 고침"       # 복사는 보이는 결과다


def test_swap_keeps_table_edits_tab_and_unsure_count(qtbot, make):
    win = enhanced_pair(qtbot, make, boxes=TABLE, enhanced_result=SENTENCE)
    assert win.status_label.text() == "불확실한 곳 없음" and not win.table_tab.isVisible()
    win.swap_button.click()                                               # 처음 결과: 표, 확인 필요 1곳
    assert win.table_tab.isVisible() and win.table_tab.isChecked() and win.status_label.text() == "확인 필요 1곳"
    win.table.item(2, 1).setText("51")
    assert win.status_label.text() == "확인 완료"
    win.swap_button.click(); win.swap_button.click()
    assert win.table.item(2, 1).text() == "51" and win.status_label.text() == "확인 완료"
    assert win.table.item(2, 1).background().color() != QColor("#FFE58A")


def test_unsure_highlight_follows_each_result(qtbot, make):
    win = enhanced_pair(qtbot, make, boxes=SUBSTRING, enhanced_result=SENTENCE)
    win.swap_button.click()
    assert win.status_label.text() == "확인 필요 1곳" and len(win.text_edit.extraSelections()) == 1
    win.swap_button.click()
    assert win.status_label.text() == "불확실한 곳 없음" and not win.text_edit.extraSelections()


def test_new_result_and_shutdown_drop_the_pair(qtbot, make):
    win = enhanced_pair(qtbot, make)
    recognized(qtbot, win)                                                # [다시 고르기]로 새 결과
    assert win._other_result is None and not win.swap_button.isVisible()
    win = enhanced_pair(qtbot, make)
    win.shutdown()
    assert win._other_result is None and not win.swap_button.isVisible()


@pytest.mark.parametrize("kind", ["empty", "limit"])
def test_failed_recapture_keeps_the_pair(qtbot, make, kind):
    win = enhanced_pair(qtbot, make)
    win.text_edit.setPlainText("향상된 결과를 고침")
    engine = FakeEngine([] if kind == "empty" else SENTENCE, error=None if kind == "empty" else RecognitionLimitError())
    win._engine_factory = lambda: engine
    win.release_model()
    recognized(qtbot, win)
    assert win.result_message_label.isVisible() and win.text_edit.toPlainText() == "향상된 결과를 고침"
    assert win.swap_button.isVisible() and win.swap_button.text() == "처음 결과로"
    win.swap_button.click()
    assert win.text_edit.toPlainText() == "환경 점검 결과 알림"


def test_close_and_help_keep_the_pair(qtbot, make):
    win = enhanced_pair(qtbot, make)
    win._show_guide(); win._close_guide()
    win.close(); win._reappear()
    assert win.swap_button.isVisible() and win.text_edit.toPlainText() == "향상된 결과 글자"


def test_result_page_with_swap_button_fits_without_overlap(qtbot, make):
    win = enhanced_pair(qtbot, make)
    for label in ("처음 결과로", "향상된 결과로"):
        assert win.swap_button.text() == label
        assert win.minimumSizeHint().width() <= win.width() and win.minimumSizeHint().height() <= win.height()
        assert_no_overlap(win.result_page)
        win.swap_button.click()
```

- [ ] **Step 2: 실패를 확인한다**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_screen_text_ui.py -k "swap or pair" -q`
Expected: `AttributeError: ... 'swap_button'`으로 실패.

- [ ] **Step 3: 구현한다**

- `swap_button`을 `again_button` 뒤에 넣고 처음에는 숨긴다. 기존 버튼 등록 루프(Enter 처리)에 함께 들어가게 그 루프 앞에서 만든다.
- `_accept_enhanced(blocks)`: 지금 보이는 결과를 상태 묶음으로 떠서 `_other_result`에 두고, 새 문서에 향상된 결과를 채운다. `_showing_enhanced = True`, 버튼 글자 "처음 결과로".
- `_swap_result()`: 보이는 결과를 떠 두고 `_other_result`를 올린다. `_showing_enhanced`를 뒤집고 버튼 글자를 바꾼다. 올린 뒤 `_fill_table()`, `_highlight_text()`, `_show_result()`를 불러 표·노란 표시·탭·상태 줄을 맞춘다. 미리보기도 묶음의 것을 쓴다.
- 평소 결과 받기(`_on_finished`의 성공 길)와 `shutdown`: `_other_result = None`, `_showing_enhanced = False`, 버튼 숨김. 문서를 갈아 끼운 적이 있으면 새 문서로 시작한다.
- 실패한 다시 고르기(`_show_problem`)는 한 쌍을 건드리지 않는다.

- [ ] **Step 4: 통과를 확인한다**

Run: `.\.venv\Scripts\python.exe -m pytest tests/test_screen_text_ui.py tests/test_screen_text_priority_fixes.py tests/test_ui_mini_app_frame.py -q`
Expected: 모두 통과.

---

### Task 4: 실제 모델로 값 확인(랩)

**Files:**
- Create: `output/screen_text_lab/analysis-20261106/scripts/x2_product_check.py`(랩 스크립트, 저장소에 넣지 않는다)

**Interfaces:**
- Consumes: Task 1의 제품 엔진. 랩 결과 `results/{x2v,x2b,x2c}/tm_b1.json`(기준)·`sc15.json`(배율 1.5), 사례 목록 `results/{x2v,x2b,x2c}/tm_only.txt`, 자료 `output/screen_text_lab/{x2v,x2b,x2c}-20261129`.

- [ ] **Step 1: 대조 스크립트를 쓴다**

제품 `screen_text/`(사본이 아니라 저장소 루트의 것)를 스레드 4로 올려, 세 자료의 `tm_only.txt` 43장을 한 장씩 `recognize(rgb)`와 `recognize(rgb, enhanced=True)`로 읽는다. 장마다 다음을 견주고 다른 장의 id를 낸다.
- 평소 읽기의 `(x, y, w, h, text, round(score, 4))` 목록과 판독 글(`to_plain(build_blocks(boxes))`)이 `tm_b1.json`과 같은가, `can_enhance`가 True인가.
- 향상된 읽기의 같은 값이 `sc15.json`과 같은가, `enhanced`가 True인가. `sc15.json`에 오류(`RecognitionLimitError`)로 적힌 장은 같은 예외가 나는가.

- [ ] **Step 2: 돌려서 확인한다**

Run: `.\.venv\Scripts\python.exe output/screen_text_lab/analysis-20261106/scripts/x2_product_check.py`
Expected: `평소 43/43 같음, 향상 43/43 같음(오류 1장 포함)`. 다르면 Task 1로 돌아간다.

- [ ] **Step 3: 시간·메모리를 다시 잰다**

다른 평가·검사가 돌지 않을 때 한 번에 한 프로세스로, 제품 엔진의 평소·향상 읽기를 네 장(`qhd3s-04`, `qhd2-web-06`, `bq3-patent_exp-02`, `bq3-gwanbo_table-03`)에서 새 프로세스로 잰다(`x2_mem.py`를 제품 엔진·`enhanced` 인자용으로 고쳐 쓴다).
Expected: 향상 읽기 최대 작업 집합이 521MB(4K 한 장) 이하, 시간이 작업 기록의 값(4.2→8.5초, 13→19초)과 ±10% 안.

---

### Task 5: 문서, quick, 검토

**Files:**
- Modify: `docs/SCREEN_TEXT.md`(8~12행 흐름, 96행 자원 제한, 145행 데이터와 보안, 151행 수명)
- Modify: `docs/agent-guides/SCREEN_TEXT.md`(7행의 2배 읽기 설명 뒤)
- Modify: `docs/work/2026-11-29-screen-text-wide-x2-optin.md`(완료 조건·검증 증거)

- [ ] **Step 1: 계약 문서를 고친다**

- `docs/SCREEN_TEXT.md`: 흐름에 팝업·향상된 읽기·왕복 버튼을, 자원 제한에 조건(높이 16 미만, 여백 포함 긴 변 2,624px 이하)과 배율 1.5를, 데이터와 보안에 "향상된 읽기 가능 결과만 잘라낸 화면을 답할 때까지 메모리에 두고 닫을 때 버린다"를, 수명에 취소·닫기·`shutdown()`의 팝업·버퍼·한 쌍 처리를 적는다.
- `docs/agent-guides/SCREEN_TEXT.md`: 넓은 입력의 배율 1.6에서 글자 확률이 꺼져 줄이 조각난 사실과, 향상된 읽기를 고칠 때 같이 잴 자료(`x2v`·`x2b`·`x2c`, `x2_seam.py`·`x2_product_check.py`)를 적는다.

- [ ] **Step 2: quick을 돌린다**

다른 평가·검사가 돌지 않을 때 PowerShell에서 한 번만 돌린다.
Run: `.\.venv\Scripts\python.exe tools/verify.py quick --tests tests/test_screen_text_small_text.py tests/test_screen_text_ui.py tests/test_screen_text_speed.py tests/test_screen_text_engine.py tests/test_screen_text_priority_fixes.py tests/test_ui_mini_app_frame.py`
Expected: 통과. 실행 ID와 `output/harness/<run-id>/summary.md`를 작업 기록에 적는다. 개인정보 가림 시험 파일은 `tests`에서 `redaction`으로 찾아 같은 명령에 더한다.

- [ ] **Step 3: 검토를 나눠 돌리고 반영한다**

- Claude 검토자(새 문맥): 잘못 걸릴 화면 꼴과 시험의 빈틈, 수명(잠금·숨김·닫기·초기화)에서 버퍼·팝업·한 쌍이 새는 길.
- Codex(`gpt-6.2-astra`/`xhigh`, `-s read-only`): 엔진 조건식과 좌표·배율, 기본 읽기가 비트 단위로 같은지. quick과 겹치지 않게 돌린다.
- 두 결과를 코드와 시험으로 확인한 뒤 반영하고, 고친 파일의 시험을 다시 돌린다. 사용자에게는 Codex가 한 일과 Claude가 한 일을 구분해 알린다.

- [ ] **Step 4: 작업 기록을 마무리한다**

통과·실패·미실행·수동 미확인을 구분해 적는다. 수동 미확인: 실제 QHD 화면의 팝업 모양, 잠금·트레이에서의 팝업, 실제 화면에서의 이득. EXE에는 아직 없다(release 다시 필요).
