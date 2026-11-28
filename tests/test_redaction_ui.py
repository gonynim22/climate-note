"""개인정보 가림 창: 넣기 → 확인 → 내보내기와 수명 지점. worker 대신 신호를 손으로 내는 가짜 runner를 쓴다."""
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QBuffer, QEvent, QIODevice, QMimeData, QObject, QPointF, QRect, Qt, QUrl, Signal
from PySide6.QtCore import QPoint
from PySide6.QtGui import QColor, QDragEnterEvent, QDropEvent, QImage, QMouseEvent, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from redaction import textmap
from redaction.marks import MANUAL
from redaction.runner import PagePicture
from redaction.window import RedactionWindow
from screen_text.layout import RecognizedBoxes


class FakeRunner(QObject):
    opened = Signal(dict)
    page_ready = Signal(int, object, list, object, str)
    read_finished = Signal()
    export_progress = Signal(int)
    exported = Signal(str)
    failed = Signal(str, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.calls = []
        self.busy = False

    def open(self, path):
        self.calls.append(("open", Path(path)))

    def read_from(self, start):
        self.calls.append(("read_from", start))

    def export(self, marks, directory):
        self.calls.append(("export", [mark.id for mark in marks], Path(directory)))

    def stop(self):
        self.calls.append(("stop",))


def image(width=400, height=300):
    """worker가 보내는 꼴: 눌러 담은 쪽 그림(기본 400×300)."""
    picture = QImage(width, height, QImage.Format_RGB32)
    picture.fill(QColor(250, 250, 250))
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    picture.save(buffer, "PNG")
    return PagePicture(bytes(buffer.data()), width, height)


def found(kind, sure, text, rect):
    return {"rect": list(rect), "kind": kind, "sure": sure, "text": text}


PAGE0 = [found("PHONE", True, "010-2345-6789", (0.1, 0.1, 0.4, 0.2)),
         found("NAME", True, "김민준", (0.1, 0.3, 0.25, 0.4)),
         found("NAME", False, "한솔", (0.5, 0.3, 0.6, 0.4))]


def page_text(*lines):
    """줄마다 상자 하나인 400×300 쪽의 글자표."""
    boxes = [SimpleNamespace(x=40, y=30 + 40 * row, w=320, h=24, text=line) for row, line in enumerate(lines)]
    return textmap.assemble(RecognizedBoxes(boxes), (400, 300))


@pytest.fixture(autouse=True)
def qt_dialogs(qapp):
    """시험에서는 Windows 기본 파일 창 대신 Qt 파일 창을 쓴다(파일 변환 시험과 같다)."""
    old = qapp.testAttribute(Qt.AA_DontUseNativeDialogs)
    qapp.setAttribute(Qt.AA_DontUseNativeDialogs, True)
    yield
    qapp.setAttribute(Qt.AA_DontUseNativeDialogs, old)


@pytest.fixture
def fake():
    return FakeRunner()


@pytest.fixture
def window(qtbot, fake):
    win = RedactionWindow(runner_factory=lambda parent: fake)
    qtbot.addWidget(win)
    win.show_near(QRect(100, 100, 40, 40), QRect(0, 0, 1920, 1080))
    qtbot.waitExposed(win)
    return win


def start(window, fake, tmp_path, pages=1, name="민원.pdf"):
    path = tmp_path / name
    path.write_bytes(b"x")
    window.add_files([str(path)])
    fake.opened.emit({"kind": "pdf", "extension": "pdf", "pages": pages, "hidden": []})
    return path


def items(window, masked=None):
    """목록의 상자 줄(묶음 머리 제외)."""
    tree, rows = window.found_tree, []
    for index in range(tree.topLevelItemCount()):
        group = tree.topLevelItem(index)
        rows += [group.child(n) for n in range(group.childCount())]
    return rows


def group_titles(window):
    return [window.found_tree.topLevelItem(n).text(0) for n in range(window.found_tree.topLevelItemCount())]


def masked_ids(window):
    return sorted(mark.id for found_marks in window.marks.masked_by_page().values() for mark in found_marks)


def shown_page(window):
    """쪽 번호 칸과 그 옆 글자: (1, "/ 2쪽")."""
    return window.page_box.value(), window.page_label.text()


def export(window):
    """내보내기를 누르고, 안 본 쪽·남은 '확인 필요'를 묻는 알림 줄이 뜨면 '그래도 내보내기'를 고른다."""
    window.export_button.click()
    if not window.ask_bar.isHidden():
        window.ask_yes_button.click()


def test_starts_on_drop_screen_with_privacy_line(window):
    assert window.stack.currentWidget() is window.drop_page
    assert window.drop_title.text() == "가릴 파일을 여기에 놓으세요" and window.choose_button.text() == "파일 고르기"
    assert window.privacy_label.text() == "파일은 이 PC 안에서만 읽습니다. 인터넷으로 보내지 않습니다."
    assert window.windowTitle() == "개인정보 가림 · 기후노트"


def test_drop_one_file_starts_open(window, fake, tmp_path):
    path = tmp_path / "a.png"
    path.write_bytes(b"x")
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(path))])
    enter = QDragEnterEvent(window.rect().center(), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
    QApplication.sendEvent(window, enter)
    drop = QDropEvent(QPointF(window.rect().center()), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
    QApplication.sendEvent(window, drop)
    assert enter.isAccepted() and drop.isAccepted()
    assert fake.calls == [("open", path), ("read_from", 0)]
    assert window.stack.currentWidget() is window.busy_page


def test_drop_two_files_shows_one_at_a_time_notice(window, fake, tmp_path):
    window.add_files([str(tmp_path / "a.png"), str(tmp_path / "b.png")])
    assert window.stack.currentWidget() is window.drop_page
    assert window.drop_notice.text() == "한 번에 파일 하나만 가릴 수 있어요" and window.drop_notice.isVisible()
    assert not any(call[0] == "open" for call in fake.calls)


def test_first_page_switches_to_review_and_lists_found(window, fake, tmp_path):
    start(window, fake, tmp_path, pages=2)
    assert window.stack.currentWidget() is window.busy_page
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    assert window.stack.currentWidget() is window.review_page
    assert [item.text(0) for item in items(window)] == ["1쪽 · 010-2345-6789", "1쪽 · 김민준", "1쪽 · 한솔"]
    assert group_titles(window) == ["전화 1", "이름 1", "확인 필요 · 이름 1"]
    assert window.count_label.text() == "가림 0 / 3"
    assert shown_page(window) == (1, "/ 2쪽")
    assert window.progress_label.text() == "남은 쪽 읽는 중 (1 / 2쪽)" and window.progress_label.isVisible()
    assert window.export_button.toolTip() == "모든 쪽을 읽은 뒤에 쓸 수 있습니다"
    assert window.warning_label.text() == "자동 찾기는 놓칠 수 있습니다. 내보내기 전에 쪽마다 확인하세요."
    assert not window.export_button.isEnabled()


def test_page_not_read_yet_shows_reading_notice(window, fake, tmp_path):
    start(window, fake, tmp_path, pages=2)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    window.next_button.click()
    assert shown_page(window) == (2, "/ 2쪽") and window.page_notice.text() == "읽는 중" and window.page_notice.isVisible()
    fake.page_ready.emit(1, image(), [], None, "ok")
    assert not window.page_notice.isVisible()


def test_list_click_jumps_and_selects_without_masking(window, fake, tmp_path):
    start(window, fake, tmp_path, pages=2)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fake.page_ready.emit(1, image(), [found("EMAIL", True, "kim@korea.kr", (0.2, 0.2, 0.6, 0.3))], None, "ok")
    mail = next(item for item in items(window) if "kim@korea.kr" in item.text(0))
    assert mail.text(0) == "2쪽 · kim@korea.kr"                    # 여러 쪽 문서는 쪽 번호를 붙인다
    assert window.list_hint.text().startswith("줄을 누르면 그 자리로 갑니다")
    window.found_tree.setCurrentItem(mail)
    window.found_tree.itemClicked.emit(mail, 0)
    assert window.current_page == 1 and window.canvas.selected() == 4
    assert masked_ids(window) == [] and window.count_label.text() == "가림 0 / 4"   # 고르기만 한다
    window.found_tree.itemDoubleClicked.emit(window.found_tree.currentItem(), 0)
    assert masked_ids(window) == [4]                               # 두 번 누르면 가린다
    window.found_tree.setFocus()
    QTest.keyClick(window.found_tree, Qt.Key_Space)
    assert masked_ids(window) == []                                # Space로 푼다


def test_canvas_selection_follows_into_list_and_enables_same_text(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fake.read_finished.emit()
    window.canvas.select(2)
    assert "김민준" in window.found_tree.currentItem().text(0)
    assert window.same_text_button.isEnabled()                     # 그림에서 골라도 쓸 수 있다
    window.canvas.select(None)
    assert window.found_tree.currentItem() is None and not window.same_text_button.isEnabled()


def test_canvas_click_toggles_mark(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    window.canvas.toggled.emit(1)
    assert masked_ids(window) == [1] and items(window)[0].font(0).strikeOut()


def test_mask_all_sure_spans_every_page_but_not_maybe(window, fake, tmp_path):
    start(window, fake, tmp_path, pages=2)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fake.page_ready.emit(1, image(), [found("FACE", True, "", (0.2, 0.2, 0.4, 0.5))], None, "ok")
    assert window.mask_all_button.text() == "확실한 것 모두 가리기" and not window.mask_all_button.isEnabled()
    fake.read_finished.emit()                                      # 다 읽기 전의 일괄 가림은 뒷쪽을 빠뜨린다
    window.mask_all_button.click()
    assert masked_ids(window) == [1, 2, 4]


def test_kind_checkbox_off_hides_group(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fake.read_finished.emit()
    window.mask_all_button.click()
    phone_group = window.found_tree.topLevelItem(0)
    phone_group.setCheckState(0, Qt.Unchecked)
    assert masked_ids(window) == [2]
    assert [item.text(0) for item in items(window)] == ["김민준", "한솔"]
    assert group_titles(window)[0] == "전화 1" and window.found_tree.topLevelItem(0).checkState(0) == Qt.Unchecked
    window.found_tree.topLevelItem(0).setCheckState(0, Qt.Checked)
    assert [item.text(0) for item in items(window)][0] == "010-2345-6789"


def test_same_text_everywhere_adds_missed_occurrence(window, fake, tmp_path):
    start(window, fake, tmp_path, pages=2)
    first = page_text("담당자 김민준 주무관", "검토 김민준 과장")
    (name_rect,) = textmap.span_rects(first, 4, 7)
    fake.page_ready.emit(0, image(), [found("NAME", True, "김민준", name_rect)], first, "ok")
    fake.page_ready.emit(1, image(), [], page_text("참석 김 민 준"), "ok")
    assert window.same_text_button.text() == "같은 글자 모두 가리기" and not window.same_text_button.isEnabled()
    window.found_tree.setCurrentItem(items(window)[0])
    assert not window.same_text_button.isEnabled()                 # 다 읽기 전에는 뒷쪽의 같은 글자를 찾지 못한다
    fake.read_finished.emit()
    assert window.same_text_button.isEnabled()
    window.same_text_button.click()
    by_page = window.marks.masked_by_page()
    assert len(by_page[0]) == 2 and len(by_page[1]) == 1           # 찾은 자리 + 모델이 놓친 자리 + 다른 쪽의 띄운 이름
    window.undo_button.click()
    assert masked_ids(window) == []                                # 한 번에 되돌아간다


def test_face_style_switch_shows_only_for_face(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0 + [found("FACE", True, "", (0.6, 0.6, 0.8, 0.9))], None, "ok")
    window.canvas.select(1)
    assert not window.style_box.isVisible()
    window.canvas.select(4)
    assert window.style_box.isVisible() and window.style_mosaic_button.isChecked()
    assert (window.style_mosaic_button.text(), window.style_black_button.text()) == ("모자이크", "검은 상자")
    window.style_black_button.click()
    assert window.marks.get(4).style == "black" and window.style_black_button.isChecked()


def test_draw_and_move_and_remove_from_canvas(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    assert window.draw_button.text() == "직접 그려서 가리기" and window.draw_button.isCheckable()
    window.canvas.drawn.emit((0.7, 0.7, 0.9, 0.9))
    drawn = window.marks.visible(0)[-1]
    assert drawn.kind == MANUAL and drawn.masked and "직접 가림 1" in group_titles(window)
    window.canvas.moved.emit(1, (0.2, 0.2, 0.5, 0.3))
    assert window.marks.get(1).rect == (0.2, 0.2, 0.5, 0.3)
    window.canvas.removed.emit(2)
    assert window.marks.get(2) is None and window.count_label.text() == "가림 1 / 3"


def test_ctrl_z_undoes_last_action(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    assert window.undo_button.text() == "되돌리기" and not window.undo_button.isEnabled()
    window.canvas.toggled.emit(1)
    window.canvas.toggled.emit(2)
    assert window.undo_button.isEnabled()
    QTest.keyClick(window, Qt.Key_Z, Qt.ControlModifier)
    assert masked_ids(window) == [1]
    window.undo_button.click()
    assert masked_ids(window) == [] and not window.undo_button.isEnabled()


def test_export_disabled_until_all_pages_settled_and_something_masked(window, fake, tmp_path):
    path = start(window, fake, tmp_path, pages=2)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    window.canvas.toggled.emit(1)
    assert not window.export_button.isEnabled()                    # 아직 다 읽지 않았다
    fake.page_ready.emit(1, image(), [], None, "ok")
    fake.read_finished.emit()
    assert window.export_button.isEnabled() and window.export_button.text() == "내보내기"
    window.canvas.toggled.emit(1)
    assert not window.export_button.isEnabled()                    # 가린 곳이 없다
    assert window.review_message.text() == "가린 곳이 없습니다"
    window.canvas.toggled.emit(1)
    window.export_button.click()
    assert window.ask_bar.isVisible() and fake.calls[-1][0] != "export"           # 먼저 묻는다
    assert window.ask_label.text() == "아직 보지 않은 쪽: 2 · 가리지 않은 '확인 필요' 1곳. 그래도 내보낼까요?"
    assert (window.ask_yes_button.text(), window.ask_no_button.text()) == ("그래도 내보내기", "안 본 쪽 보기")
    window.ask_yes_button.click()
    assert fake.calls[-1] == ("export", [1], path.parent)          # 저장 위치 기본은 원본 폴더
    assert window.stack.currentWidget() is window.busy_page and window.ask_bar.isHidden()


def test_unread_page_shows_notice_and_allows_manual(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), [], None, "unread")
    fake.read_finished.emit()
    assert window.stack.currentWidget() is window.review_page
    assert window.page_notice.text() == "이 쪽은 자동으로 읽지 못했습니다. 직접 가려 주세요." and window.page_notice.isVisible()
    window.canvas.drawn.emit((0.1, 0.1, 0.5, 0.2))
    assert window.export_button.isEnabled()


def test_nothing_found_still_opens_review(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), [], None, "ok")
    fake.read_finished.emit()
    assert window.stack.currentWidget() is window.review_page and window.count_label.text() == "가림 0 / 0"


def test_done_screen_reports_summary_leftover_maybe_and_unread_pages(window, fake, tmp_path):
    path = start(window, fake, tmp_path, pages=2)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fake.page_ready.emit(1, image(), [], None, "unread")
    fake.read_finished.emit()
    window.mask_all_button.click()
    export(window)
    fake.exported.emit(str(path.parent / "민원_가림.pdf"))
    assert window.stack.currentWidget() is window.done_page
    assert window.done_title.text() == "가린 파일을 저장했습니다"
    assert window.summary_label.text() == "전화 1 · 이름 1"
    assert "민원_가림.pdf" in window.path_label.text() and "원본은 그대로 두었습니다" in window.path_label.text()
    assert window.leftover_label.text() == "가리지 않고 남긴 '확인 필요' 1곳이 있습니다." and window.leftover_label.isVisible()
    assert window.unread_label.text() == "자동으로 읽지 못한 쪽: 2" and window.unread_label.isVisible()
    assert (window.open_result_button.text(), window.open_folder_button.text(), window.another_button.text()) == (
        "결과 열기", "폴더 열기", "다른 파일 가리기")
    window.review_again_button.click()
    assert window.stack.currentWidget() is window.review_page and masked_ids(window) == [1, 2]
    export(window)
    fake.exported.emit(str(path.parent / "민원_가림 (1).pdf"))
    window.another_button.click()
    assert window.stack.currentWidget() is window.drop_page and window.marks.visible(0) == []


def test_export_failure_keeps_marks(window, fake, tmp_path):                 # Review Focus 3
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fake.read_finished.emit()
    window.mask_all_button.click()
    export(window)
    fake.failed.emit("저장 폴더에 쓸 수 없어요", False)
    assert window.stack.currentWidget() is window.review_page
    assert masked_ids(window) == [1, 2] and window.review_message.text() == "저장 폴더에 쓸 수 없어요"
    assert window.export_button.isEnabled()


def test_cancel_work_keeps_state_and_show_resumes(window, fake, tmp_path):   # Review Focus 4
    start(window, fake, tmp_path, pages=3)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    window.canvas.toggled.emit(1)
    window.cancel_work()
    window.hide()
    assert fake.calls[-1] == ("stop",)
    assert masked_ids(window) == [1] and window.stack.currentWidget() is window.review_page
    window.show_near(QRect(100, 100, 40, 40), QRect(0, 0, 1920, 1080))
    assert fake.calls[-1] == ("read_from", 1)                                # 남은 쪽부터 이어 읽는다
    assert masked_ids(window) == [1]


def test_cancel_before_first_page_resumes_from_start(window, fake, tmp_path):
    start(window, fake, tmp_path, pages=3)
    window.cancel_work()
    window.show_near(QRect(100, 100, 40, 40), QRect(0, 0, 1920, 1080))
    assert fake.calls[-1] == ("read_from", 0) and window.stack.currentWidget() is window.busy_page


def test_cancel_during_export_returns_to_review(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fake.read_finished.emit()
    window.mask_all_button.click()
    export(window)
    window.cancel_work()
    assert window.stack.currentWidget() is window.review_page and masked_ids(window) == [1, 2]
    window.show_near(QRect(100, 100, 40, 40), QRect(0, 0, 1920, 1080))
    assert fake.calls[-1] == ("stop",)                                       # 다 읽은 문서는 다시 읽지 않는다


def test_busy_cancel_button_returns_to_drop_screen(window, fake, tmp_path):
    start(window, fake, tmp_path, pages=3)
    window.cancel_button.click()
    assert window.stack.currentWidget() is window.drop_page and fake.calls[-1] == ("stop",)


def test_shutdown_discards_everything(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    window.canvas.toggled.emit(1)
    window.shutdown()
    assert fake.calls[-1] == ("stop",)
    assert window.stack.currentWidget() is window.drop_page
    assert window.marks.visible(0) == [] and items(window) == [] and not window.marks.can_undo()
    window.show_near(QRect(100, 100, 40, 40), QRect(0, 0, 1920, 1080))
    assert fake.calls[-1] == ("stop",)                                       # 이어 읽을 것이 없다


def test_close_discards_like_shutdown(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    window.close()
    assert window.stack.currentWidget() is window.drop_page and window.marks.visible(0) == []


def test_hide_owned_popups_closes_file_dialog(qtbot, window, fake):
    window.choose_button.click()
    dialog = window._dialog
    assert isinstance(dialog, QFileDialog)
    window.hide_owned_popups()
    assert window._dialog is None and not dialog.isVisible()
    assert not any(call[0] == "open" for call in fake.calls)


def test_picked_file_goes_through_add_files(qtbot, window, fake, tmp_path):
    path = tmp_path / "고른 파일.png"
    path.write_bytes(b"x")
    window.choose_button.click()
    dialog = window._dialog
    qtbot.waitUntil(dialog.isVisible)
    dialog.selectFile(str(path))
    dialog.accept()
    qtbot.waitUntil(lambda: window._dialog is None)
    assert ("open", path) in fake.calls and window.stack.currentWidget() is window.busy_page


def test_fits_small_screen(window):
    window.fit_to_screen(QRect(0, 0, 800, 600))
    assert window.width() <= 800 and window.height() <= 600
    assert window.x() >= 0 and window.y() >= 0
    window.fit_to_screen(QRect(0, 0, 1920, 1080))
    assert (window.surface.width(), window.surface.height()) == (960, 680)


def test_fatal_failure_returns_to_drop_screen_with_message(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fake.failed.emit("파일이 바뀌었어요. 다시 넣어 주세요", True)
    assert window.stack.currentWidget() is window.drop_page
    assert window.drop_notice.text() == "파일이 바뀌었어요. 다시 넣어 주세요" and window.drop_notice.isVisible()
    assert window.marks.visible(0) == []


def test_hidden_pdf_layers_are_announced(window, fake, tmp_path):
    path = tmp_path / "form.pdf"
    path.write_bytes(b"x")
    window.add_files([str(path)])
    fake.opened.emit({"kind": "pdf", "extension": "pdf", "pages": 1, "hidden": ["입력란", "주석"]})
    fake.page_ready.emit(0, image(), [], None, "ok")
    assert "입력란·주석" in window.hidden_label.text() and window.hidden_label.isVisible()


def test_zoom_buttons_and_first_fit(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fitted = window.canvas.zoom()
    assert fitted > 1.0                                                      # 400px 그림을 넓은 화면 폭에 맞췄다
    window.zoom_out_button.click()
    assert window.canvas.zoom() == pytest.approx(fitted / 1.25)
    window.zoom_in_button.click()
    assert window.canvas.zoom() == pytest.approx(fitted)


def test_save_folder_can_be_changed_before_export(qtbot, window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fake.read_finished.emit()
    window.mask_all_button.click()
    other = tmp_path / "내보낼 곳"
    other.mkdir()
    assert window.folder_button.text() == "저장 위치" and str(tmp_path) in window.folder_button.toolTip()
    window.folder_button.click()
    dialog = window._dialog
    qtbot.waitUntil(dialog.isVisible)
    dialog.selectFile(str(other))
    dialog.accept()
    qtbot.waitUntil(lambda: window._dialog is None)
    assert window.output_directory == other and str(other) in window.folder_button.toolTip()
    assert window.stack.currentWidget() is window.review_page      # 고르기만 하고 내보내지는 않는다
    export(window)
    assert fake.calls[-1] == ("export", [1, 2], other)


# ── 최종 검토에서 나온 것 ──
def test_maybe_group_off_keeps_sure_names_masked(window, fake, tmp_path):
    """'확인 필요 · 이름'만 치워도 가려 둔 확실한 이름은 그대로다."""
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fake.read_finished.emit()
    window.mask_all_button.click()
    maybe_group = window.found_tree.topLevelItem(2)
    assert maybe_group.text(0) == "확인 필요 · 이름 1"
    maybe_group.setCheckState(0, Qt.Unchecked)
    assert masked_ids(window) == [1, 2]
    assert [item.text(0) for item in items(window)] == ["010-2345-6789", "김민준"]
    assert window.found_tree.topLevelItem(1).checkState(0) == Qt.Checked


class FailingRunner(FakeRunner):
    """내보내기를 부르는 그 자리에서 실패를 알리는 runner(쓰기 불가 폴더)."""

    def export(self, marks, directory):
        super().export(marks, directory)
        self.failed.emit("저장 폴더에 쓸 수 없어요", False)


def test_export_that_fails_at_once_returns_to_review_with_marks(qtbot, tmp_path):
    fake = FailingRunner()
    window = RedactionWindow(runner_factory=lambda parent: fake)
    qtbot.addWidget(window)
    window.show_near(QRect(100, 100, 40, 40), QRect(0, 0, 1920, 1080))
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fake.read_finished.emit()
    window.mask_all_button.click()
    export(window)
    assert window.stack.currentWidget() is window.review_page         # '저장하는 중'에 갇히지 않는다
    assert window.review_message.text() == "저장 폴더에 쓸 수 없어요" and masked_ids(window) == [1, 2]
    assert window.export_button.isEnabled()


def test_undo_keeps_marks_of_pages_that_arrived_later(window, fake, tmp_path):
    start(window, fake, tmp_path, pages=2)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    window.canvas.toggled.emit(1)
    fake.page_ready.emit(1, image(), [found("RRN", True, "900101-1234567", (0.1, 0.1, 0.5, 0.2))], None, "ok")
    window.undo_button.click()
    assert [mark.kind for mark in window.marks.visible(1)] == ["RRN"] and window.count_label.text() == "가림 0 / 4"


def test_later_page_arriving_keeps_drag_and_list_selection(window, fake, tmp_path):
    start(window, fake, tmp_path, pages=3)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    window.found_tree.setCurrentItem(items(window)[1])
    canvas, moved = window.canvas, []
    canvas.moved.connect(lambda mark_id, rect: moved.append(mark_id))
    area = canvas._to_widget(window.marks.get(1).rect)
    press = QPointF(area.center())

    def mouse(kind, point, button, buttons):
        QApplication.sendEvent(canvas, QMouseEvent(kind, point, canvas.mapToGlobal(point), button, buttons, Qt.NoModifier))

    mouse(QEvent.MouseButtonPress, press, Qt.LeftButton, Qt.LeftButton)
    mouse(QEvent.MouseMove, press + QPointF(30, 20), Qt.NoButton, Qt.LeftButton)
    fake.page_ready.emit(1, image(), [found("EMAIL", True, "kim@korea.kr", (0.2, 0.2, 0.6, 0.3))], None, "ok")   # 끄는 중에 다음 쪽 도착
    mouse(QEvent.MouseButtonRelease, press + QPointF(60, 40), Qt.LeftButton, Qt.NoButton)
    assert moved == [1]                                                # 끌던 상자가 그대로 옮겨진다
    assert window.found_tree.currentItem() is not None and "010-2345-6789" in window.found_tree.currentItem().text(0)   # 끈 상자를 따라간다
    assert any("kim@korea.kr" in item.text(0) for item in items(window))   # 새 쪽의 줄은 목록에 덧붙는다


def test_only_the_shown_page_is_decoded(window, fake, tmp_path):
    """본체는 쪽 그림을 눌러 담은 채 들고 보는 쪽만 푼다(100쪽을 다 풀면 1GB를 넘는다)."""
    start(window, fake, tmp_path, pages=3)
    for index in range(3):
        fake.page_ready.emit(index, image(), [], None, "ok")
    assert all(isinstance(page["picture"], PagePicture) for page in window._pages.values())
    assert not any(isinstance(value, QImage) for page in window._pages.values() for value in page.values())
    assert window._shown[0] == 0
    window.next_button.click()
    assert window._shown[0] == 1 and (window._shown[1].width(), window._shown[1].height()) == (400, 300)


def test_hidden_between_last_page_and_read_done_can_still_export(window, fake, tmp_path):
    start(window, fake, tmp_path, pages=2)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fake.page_ready.emit(1, image(), [], None, "ok")
    window.cancel_work()                                               # read_done이 오기 전에 숨겨졌다
    window.hide()
    window.show_near(QRect(100, 100, 40, 40), QRect(0, 0, 1920, 1080))
    assert fake.calls[-1] == ("stop",)                                 # 다 읽었으니 다시 읽지 않는다
    window.canvas.toggled.emit(1)
    assert window.export_button.isEnabled() and window.mask_all_button.isEnabled()


def test_hide_during_export_tells_the_user_it_stopped(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fake.read_finished.emit()
    window.mask_all_button.click()
    export(window)
    window.cancel_work()
    assert window.review_message.text() == "창이 숨겨져 내보내기를 멈췄습니다. 다시 내보내 주세요." and window.review_message.isVisible()


def test_copy_key_on_the_list_does_not_reach_the_clipboard(window, fake, tmp_path, qapp):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    qapp.clipboard().setText("이전 내용")
    window.found_tree.setCurrentItem(items(window)[0])
    window.found_tree.setFocus()
    QTest.keyClick(window.found_tree, Qt.Key_C, Qt.ControlModifier)
    assert qapp.clipboard().text() == "이전 내용"


def test_unchecked_pdf_parts_are_announced(window, fake, tmp_path):
    path = tmp_path / "form.pdf"
    path.write_bytes(b"x")
    window.add_files([str(path)])
    fake.opened.emit({"kind": "pdf", "extension": "pdf", "pages": 1, "hidden": ["주석", "확인 못 한 부분"]})
    fake.page_ready.emit(0, image(), [], None, "ok")
    assert "주석" in window.hidden_label.text() and "드러" in window.hidden_label.text()
    assert "확인하지 못한" in window.hidden_label.text()


# ── 사용 편의(2026-11-29) ──
def test_close_button_asks_before_discarding_review(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    window.canvas.toggled.emit(1)
    window.title_bar.close_button.click()
    assert window.isVisible() and window.ask_bar.isVisible()
    assert window.ask_label.text() == "창을 닫으면 읽은 쪽과 고친 내용이 모두 사라집니다. 닫을까요?"
    assert (window.ask_yes_button.text(), window.ask_no_button.text()) == ("닫기", "계속 고치기")
    assert window.ask_no_button.hasFocus()                         # 기본은 되돌아가는 쪽
    window.ask_no_button.click()
    assert window.ask_bar.isHidden() and masked_ids(window) == [1] and window.stack.currentWidget() is window.review_page
    window.title_bar.close_button.click()
    window.ask_yes_button.click()
    assert not window.isVisible() and window.stack.currentWidget() is window.drop_page and window.marks.visible(0) == []
    assert fake.calls[-1] == ("stop",)


def test_close_button_without_a_document_closes_at_once(window):
    window.title_bar.close_button.click()
    assert not window.isVisible() and window.ask_bar.isHidden()


def test_done_screen_closes_without_asking(window, fake, tmp_path):
    path = start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fake.read_finished.emit()
    window.mask_all_button.click()
    export(window)
    fake.exported.emit(str(path.parent / "민원_가림.pdf"))
    window.title_bar.close_button.click()
    assert not window.isVisible() and window.ask_bar.isHidden()


def test_os_close_message_asks_too(qtbot, window, fake, tmp_path):
    import ctypes
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    ctypes.windll.user32.SendMessageW(int(window.winId()), 0x0010, 0, 0)      # WM_CLOSE(Alt+F4와 같은 길)
    qtbot.waitUntil(window.ask_bar.isVisible)
    assert window.isVisible() and window.marks.visible(0) != []


def test_hide_and_lock_take_down_the_ask_but_screen_change_keeps_it(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    window.title_bar.close_button.click()
    window.hide_owned_popups(restore=True)                         # 화면 변경: 창을 숨기지 않는다
    assert window.ask_bar.isVisible()
    window.cancel_work()
    window.hide_owned_popups()
    assert window.ask_bar.isHidden()
    window.ask_yes_button.click()                                  # 거둔 뒤의 단추는 아무것도 하지 않는다
    assert window.marks.visible(0) != []


def test_export_ask_back_button_shows_first_unseen_page(window, fake, tmp_path):
    start(window, fake, tmp_path, pages=8)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    for index in range(1, 8):
        fake.page_ready.emit(index, image(), [], None, "ok")
    fake.read_finished.emit()
    assert window.progress_label.text() == "아직 보지 않은 쪽 7개"
    window.canvas.toggled.emit(1)
    window.export_button.click()
    assert window.ask_label.text().startswith("아직 보지 않은 쪽: 2, 3, 4, 5, 6 외 2쪽 · ")
    window.ask_no_button.click()
    assert window.current_page == 1 and window.ask_bar.isHidden() and not any(call[0] == "export" for call in fake.calls)
    assert window.progress_label.text() == "아직 보지 않은 쪽 6개"


def test_edit_after_the_export_ask_takes_it_down(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fake.read_finished.emit()
    window.mask_all_button.click()
    window.export_button.click()
    assert "'확인 필요' 1곳" in window.ask_label.text()
    window.canvas.toggled.emit(3)                                  # 남은 '확인 필요'를 가렸다: 묻던 수가 낡았다
    assert window.ask_bar.isHidden()
    window.export_button.click()
    assert fake.calls[-1] == ("export", [1, 2, 3], tmp_path)       # 다 보고 다 가렸으면 묻지 않는다
    assert window.ask_bar.isHidden()


def test_fit_button_zoom_label_and_ctrl_0(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fitted = window.canvas.zoom()
    assert window.zoom_label.text() == f"{round(fitted * 100)}%" and window.fit_button.text() == "폭 맞춤"
    window.zoom_in_button.click()
    assert window.zoom_label.text() == f"{round(fitted * 125)}%"
    window.fit_button.click()
    assert window.canvas.zoom() == pytest.approx(fitted)
    window.zoom_out_button.click()
    window.canvas.setFocus()
    QTest.keyClick(window.canvas, Qt.Key_0, Qt.ControlModifier)
    assert window.canvas.zoom() == pytest.approx(fitted)


def test_page_number_box_and_page_keys(window, fake, tmp_path):
    start(window, fake, tmp_path, pages=3)
    for index in range(3):
        fake.page_ready.emit(index, image(), [], None, "ok")
    window.page_box.setValue(3)
    assert window.current_page == 2 and shown_page(window) == (3, "/ 3쪽")
    window.canvas.setFocus()
    window.scroll.verticalScrollBar().setValue(window.scroll.verticalScrollBar().minimum())
    QTest.keyClick(window.canvas, Qt.Key_PageUp)                   # 맨 위에서 PageUp은 앞 쪽으로
    assert window.current_page == 1
    bar = window.scroll.verticalScrollBar()
    bar.setValue(bar.maximum())
    QTest.keyClick(window.canvas, Qt.Key_PageDown)                 # 맨 아래에서 PageDown은 다음 쪽으로
    assert window.current_page == 2


def test_open_result_opens_the_saved_file(window, fake, tmp_path, monkeypatch):
    from redaction import window as window_module
    opened = []
    monkeypatch.setattr(window_module.QDesktopServices, "openUrl", lambda url: opened.append(url.toLocalFile()))
    path = start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fake.read_finished.emit()
    window.mask_all_button.click()
    export(window)
    saved = path.parent / "민원_가림.pdf"
    fake.exported.emit(str(saved))
    window.open_result_button.click()
    assert [Path(item) for item in opened] == [saved]


# ── Codex 검토에서 나온 것(2026-11-29) ──
def test_page_viewed_before_it_arrived_is_drawn_and_counted_only_after_arrival(window, fake, tmp_path):
    start(window, fake, tmp_path, pages=2)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    window.next_button.click()                                     # 2쪽은 아직 오지 않았다
    assert window.canvas._image is None and 1 not in window._seen
    fake.page_ready.emit(1, image(), [], None, "ok")
    assert window.canvas._image is not None and 1 in window._seen  # 도착하면 그려지고 그때 '본 쪽'이 된다


def test_list_row_scrolls_its_box_into_view(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(400, 3000), [found("NAME", True, "김민준", (0.1, 0.95, 0.3, 0.97))], None, "ok")
    bar = window.scroll.verticalScrollBar()
    bar.setValue(0)
    window.found_tree.itemClicked.emit(items(window)[0], 0)
    assert bar.value() > bar.maximum() // 2                        # 맨 아래 이름까지 내려갔다


def test_close_during_export_offers_to_keep_saving(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fake.read_finished.emit()
    window.mask_all_button.click()
    export(window)
    window.title_bar.close_button.click()
    assert window.ask_no_button.text() == "계속 저장하기"
    window.ask_no_button.click()
    assert window.stack.currentWidget() is window.busy_page and fake.calls[-1][0] == "export"


def test_group_header_clears_the_chosen_box(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    fake.read_finished.emit()
    window.found_tree.setCurrentItem(items(window)[1])
    assert window.same_text_button.isEnabled()
    window.found_tree.setCurrentItem(window.found_tree.topLevelItem(0))
    assert window.canvas.selected() is None and not window.same_text_button.isEnabled()


def test_typed_page_number_is_committed_before_the_close_ask(window, fake, tmp_path):
    start(window, fake, tmp_path, pages=3)
    for index in range(3):
        fake.page_ready.emit(index, image(), [], None, "ok")
    window.page_box.setFocus()
    window.page_box.lineEdit().selectAll()
    QTest.keyClicks(window.page_box.lineEdit(), "2")
    window.title_bar.close_button.click()
    assert window.current_page == 1 and window.ask_bar.isVisible()


def test_ctrl_wheel_updates_zoom_label(window, fake, tmp_path):
    start(window, fake, tmp_path)
    fake.page_ready.emit(0, image(), PAGE0, None, "ok")
    viewport = window.scroll.viewport()
    wheel = QWheelEvent(QPointF(10, 10), QPointF(viewport.mapToGlobal(QPoint(10, 10))), QPoint(0, 0), QPoint(0, 120),
                        Qt.NoButton, Qt.ControlModifier, Qt.NoScrollPhase, False)
    QApplication.sendEvent(viewport, wheel)
    assert window.zoom_label.text() == f"{round(window.canvas.zoom() * 100)}%"


def test_fit_width_fits_a_wide_photo(window, fake, tmp_path):
    start(window, fake, tmp_path, name="사진.jpg")
    fake.page_ready.emit(0, image(4000, 3000), [], None, "ok")
    assert window.canvas.width() <= window.surface.width() - 250 - 40
