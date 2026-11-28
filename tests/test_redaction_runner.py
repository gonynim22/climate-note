"""개인정보 가림: 실제 worker 프로세스와 이름 있는 파이프로 열기·읽기·내보내기·멈춤·시간 초과를 본다. 합성 파일만 쓴다."""
import os
import sys
import tempfile
from pathlib import Path

import pytest
from PySide6.QtCore import QSizeF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPageSize, QPainter, QPdfWriter
from PySide6.QtNetwork import QLocalSocket

from redaction import protocol
from redaction import runner as module
from redaction.marks import Mark

WAIT = 120000


def text_png(path, lines=("성명 김민준 주무관", "연락처 010-2345-6789")):
    image = QImage(700, 60 + 50 * len(lines), QImage.Format_RGB32)
    image.fill(Qt.white)
    painter = QPainter(image)
    painter.setFont(QFont("Malgun Gothic", 14))
    painter.setPen(QColor(20, 20, 20))
    for row, line in enumerate(lines):
        painter.drawText(40, 60 + 50 * row, line)
    painter.end()
    assert image.save(str(path))
    return path


def text_pdf(path, pages=3, thin_first=False):
    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QSizeF(600, 240), QPageSize.Point, "", QPageSize.ExactMatch))
    writer.setResolution(72)
    painter = QPainter(writer)
    for index in range(pages):
        if index:
            assert writer.newPage()
        if thin_first and index == 0:
            painter.setFont(QFont("Malgun Gothic", 3))          # 가늘고 아주 긴 한 줄: 엔진의 종횡비 한도를 넘는다
            painter.drawText(10, 100, "가나다라마바사아자차카타파하" * 22)
        else:
            painter.setFont(QFont("Malgun Gothic", 14))
            painter.drawText(40, 80, f"담당자 김민준 주무관 044-201-12{index}4")
    painter.end()
    del writer
    return path


class Events:
    def __init__(self, runner):
        self.opened, self.pages, self.done, self.exported, self.failed = [], [], [], [], []
        runner.opened.connect(self.opened.append)
        runner.page_ready.connect(lambda *args: self.pages.append(args))
        runner.read_finished.connect(lambda: self.done.append(True))
        runner.exported.connect(self.exported.append)
        runner.failed.connect(lambda message, fatal: self.failed.append((message, fatal)))


@pytest.fixture
def runner(qtbot):
    made = module.RedactionRunner()
    yield made
    made.stop()


def read_all(qtbot, runner, events, path):
    runner.open(path)
    runner.read_from(0)
    qtbot.waitUntil(lambda: bool(events.done or events.failed), timeout=WAIT)
    assert not events.failed, events.failed


def test_open_read_export_end_to_end(qtbot, runner, tmp_path):
    path = text_png(tmp_path / "민원.png")
    before = path.read_bytes()
    events = Events(runner)
    read_all(qtbot, runner, events, path)
    assert events.opened == [{"kind": "image", "extension": "png", "pages": 1, "hidden": []}]
    (index, picture, found, text, status), = events.pages
    assert (index, status) == (0, "ok") and (picture.width, picture.height) == (700, 160)
    shown = picture.image()                                          # 화면용 그림은 눌러 담아 온다(본체는 보는 쪽만 푼다)
    assert (shown.width(), shown.height()) == (700, 160) and len(picture.data) < 700 * 160 * 4 / 4
    kinds = {(item["kind"], item["sure"]) for item in found}
    assert ("PHONE", True) in kinds and ("NAME", True) in kinds
    phone = next(item for item in found if item["kind"] == "PHONE")
    assert phone["text"].replace(" ", "") == "010-2345-6789"
    x0, y0, x1, y1 = phone["rect"]
    assert 0.1 < x0 < x1 < 0.6 and 0.45 < y0 < y1 < 0.9             # 둘째 줄, '연락처' 뒤
    assert "김민준" in text.text.replace(" ", "")
    marks = [Mark(id=n, page=0, rect=tuple(item["rect"]), kind=item["kind"], sure=item["sure"], masked=True)
             for n, item in enumerate(found, 1)]
    runner.export(marks, tmp_path)
    qtbot.waitUntil(lambda: bool(events.exported or events.failed), timeout=WAIT)
    assert not events.failed, events.failed
    output = Path(events.exported[0])
    assert output == tmp_path / "민원_가림.png"
    result = QImage(str(output))
    center = result.pixelColor(int((x0 + x1) / 2 * 700), int((y0 + y1) / 2 * 160))
    assert (center.red(), center.green(), center.blue()) == (0, 0, 0)
    assert path.read_bytes() == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["민원.png", "민원_가림.png"]      # 임시 폴더가 남지 않는다


def test_nothing_is_written_before_export(qtbot, runner, tmp_path):
    path = text_png(tmp_path / "a.png")
    temporary = Path(tempfile.gettempdir())
    before = {p.name for p in temporary.iterdir() if "redact" in p.name.lower()}
    events = Events(runner)
    read_all(qtbot, runner, events, path)
    assert [p.name for p in tmp_path.iterdir()] == ["a.png"]
    assert {p.name for p in temporary.iterdir() if "redact" in p.name.lower()} == before


def test_stop_mid_read_then_resume_from_page(qtbot, runner, tmp_path):                 # Review Focus 4
    path = text_pdf(tmp_path / "doc.pdf", 3)
    events = Events(runner)
    runner.open(path)
    runner.read_from(0)
    qtbot.waitUntil(lambda: bool(events.pages or events.failed), timeout=WAIT)
    runner.stop()
    assert not runner.busy and not events.failed
    seen = len(events.pages)
    assert 1 <= seen <= 3
    qtbot.wait(300)
    assert len(events.pages) == seen                                 # 멈춘 뒤에는 늦은 쪽이 오지 않는다
    runner.read_from(1)                                              # 다시 열지 않고 이어 읽기를 부른다
    qtbot.waitUntil(lambda: bool(events.done or events.failed), timeout=WAIT)
    assert not events.failed, events.failed
    assert [args[0] for args in events.pages[seen:]] == [1, 2]
    assert len(events.opened) == 1                                   # 이어 읽으려고 다시 연 것은 알리지 않는다


def test_unreadable_page_is_reported_not_fatal(qtbot, runner, tmp_path):
    path = text_pdf(tmp_path / "thin.pdf", 2, thin_first=True)
    events = Events(runner)
    read_all(qtbot, runner, events, path)
    assert [(args[0], args[4]) for args in events.pages] == [(0, "unread"), (1, "ok")]
    assert events.pages[0][3] is None and not events.pages[0][1].image().isNull()        # 글은 없지만 쪽 그림은 온다
    assert any(item["kind"] == "PHONE" for item in events.pages[1][2])


def test_silent_worker_is_killed_after_timeout(qtbot, runner, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "worker_command", lambda server, job: (sys.executable, ["-c", "import time; time.sleep(60)"]))
    monkeypatch.setattr(module.RedactionRunner, "TIMEOUT_SECONDS", 1)
    events = Events(runner)
    runner.open(text_png(tmp_path / "a.png"))
    qtbot.waitUntil(lambda: bool(events.failed), timeout=20000)
    assert events.failed == [("읽는 데 너무 오래 걸려 멈췄습니다", True)]
    assert not runner.busy


def test_crashed_worker_is_reported(qtbot, runner, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "worker_command", lambda server, job: (sys.executable, ["-c", "raise SystemExit(3)"]))
    events = Events(runner)
    runner.open(text_png(tmp_path / "a.png"))
    qtbot.waitUntil(lambda: bool(events.failed), timeout=20000)
    assert events.failed == [("가림 작업이 비정상 종료되었습니다", True)] and not runner.busy


def test_open_reports_unsupported_file(qtbot, runner, tmp_path):
    path = tmp_path / "memo.txt"
    path.write_text("x", encoding="utf-8")
    events = Events(runner)
    runner.open(path)
    qtbot.waitUntil(lambda: bool(events.failed), timeout=WAIT)
    assert events.failed == [("지원하지 않는 형식이에요(사진 JPG·PNG·WEBP·BMP, PDF)", True)]


def test_export_refuses_when_source_changed(qtbot, runner, tmp_path):
    path = text_png(tmp_path / "a.png")
    events = Events(runner)
    read_all(qtbot, runner, events, path)
    text_png(path, ("다른 내용 한 줄",))
    runner.export([Mark(1, 0, (0.1, 0.1, 0.5, 0.5), "PHONE", True, masked=True)], tmp_path)
    qtbot.waitUntil(lambda: bool(events.exported or events.failed), timeout=WAIT)
    assert events.failed == [("파일이 바뀌었어요. 다시 넣어 주세요", True)] and not events.exported
    assert [p.name for p in tmp_path.iterdir()] == ["a.png"]


def test_export_to_unwritable_folder_fails_cleanly(qtbot, runner, tmp_path):           # Review Focus 3
    path = text_png(tmp_path / "a.png")
    events = Events(runner)
    read_all(qtbot, runner, events, path)
    marks = [Mark(1, 0, (0.1, 0.1, 0.5, 0.5), "PHONE", True, masked=True)]
    runner.export(marks, tmp_path / "없는 폴더")
    qtbot.waitUntil(lambda: bool(events.failed), timeout=WAIT)
    assert events.failed == [("저장 폴더에 쓸 수 없어요", False)]
    runner.export(marks, tmp_path)                                    # 같은 runner로 다시 내보낼 수 있다
    qtbot.waitUntil(lambda: bool(events.exported), timeout=WAIT)
    assert Path(events.exported[0]).name == "a_가림.png"


def test_worker_command_points_at_main_entry():
    program, arguments = module.worker_command("server-name", "job-name")
    assert program == sys.executable
    assert arguments[-3:] == ["--redaction-worker", "server-name", "job-name"]
    assert getattr(sys, "frozen", False) or os.path.basename(arguments[0]) == "main.py"


def test_unwritable_save_folder_fails_at_once_without_hanging(qtbot, runner, tmp_path, monkeypatch):
    """쓰기 거부 폴더: tempfile.mkdtemp는 Windows에서 끝없이 다시 시도해 본체가 멈췄다(최종 검토 C1). 한 번 해 보고 알린다."""
    path = text_png(tmp_path / "a.png")
    events = Events(runner)
    read_all(qtbot, runner, events, path)

    def denied(*_args, **_kwargs):
        raise PermissionError(13, "거부")

    monkeypatch.setattr(module.os, "mkdir", denied)
    marks = [Mark(1, 0, (0.1, 0.1, 0.5, 0.5), "PHONE", True, masked=True)]
    runner.export(marks, tmp_path)
    assert events.failed == [("저장 폴더에 쓸 수 없어요", False)]           # 기다리지 않고 바로 알린다
    monkeypatch.undo()
    runner.export(marks, tmp_path)
    qtbot.waitUntil(lambda: bool(events.exported), timeout=WAIT)


def test_reopen_after_stop_still_detects_changed_source(qtbot, runner, tmp_path):
    """숨김·잠금으로 멈췄다 다시 열 때도 처음 읽은 파일과 같은지 본다(최종 검토: 다시 열며 검사가 풀렸다)."""
    path = text_png(tmp_path / "a.png")
    events = Events(runner)
    read_all(qtbot, runner, events, path)
    runner.stop()
    text_png(path, ("전혀 다른 내용", "두 줄"))
    runner.export([Mark(1, 0, (0.1, 0.1, 0.5, 0.5), "PHONE", True, masked=True)], tmp_path)
    qtbot.waitUntil(lambda: bool(events.exported or events.failed), timeout=WAIT)
    assert events.failed == [("파일이 바뀌었어요. 다시 넣어 주세요", True)] and not events.exported
    assert [p.name for p in tmp_path.iterdir()] == ["a.png"]


def test_time_spent_reviewing_does_not_count_as_a_stalled_export(qtbot, runner, tmp_path, monkeypatch):
    """다 읽고 오래 들여다본 뒤 내보내면 그 시간이 시간 초과로 계산돼 고친 것을 잃었다(최종 검토)."""
    monkeypatch.setattr(module.RedactionRunner, "TIMEOUT_SECONDS", 3)
    path = text_png(tmp_path / "a.png")
    events = Events(runner)
    read_all(qtbot, runner, events, path)
    qtbot.wait(3600)                                                   # 검토하는 동안
    assert not events.failed
    runner.export([Mark(1, 0, (0.1, 0.1, 0.5, 0.5), "PHONE", True, masked=True)], tmp_path)
    qtbot.waitUntil(lambda: bool(events.exported or events.failed), timeout=WAIT)
    assert events.exported and not events.failed


def test_export_that_stalls_keeps_the_document(qtbot, runner, tmp_path, monkeypatch):
    """내보내다 멈추면 그 내보내기만 실패다. 문서와 고친 내용은 남고 다시 내보낼 수 있다."""
    path = text_png(tmp_path / "a.png")
    events = Events(runner)
    read_all(qtbot, runner, events, path)
    marks = [Mark(1, 0, (0.1, 0.1, 0.5, 0.5), "PHONE", True, masked=True)]
    monkeypatch.setattr(module.RedactionRunner, "TIMEOUT_SECONDS", 0)
    runner.export(marks, tmp_path)
    runner._check_timeout()
    assert events.failed == [("저장하다가 멈췄습니다. 다시 내보내 주세요", False)] and not runner.busy
    assert [p.name for p in tmp_path.iterdir()] == ["a.png"]           # 임시 결과를 지웠다
    monkeypatch.setattr(module.RedactionRunner, "TIMEOUT_SECONDS", 60)
    runner.export(marks, tmp_path)
    qtbot.waitUntil(lambda: bool(events.exported), timeout=WAIT)


def test_connection_from_another_process_is_dropped(qtbot, runner, tmp_path):
    """파이프에 먼저 붙은 다른 프로세스(이 시험 프로세스)는 worker가 아니다. 일을 시키지 않고 끊는다."""
    path = text_png(tmp_path / "a.png")
    events = Events(runner)
    runner.open(path)
    impostor = QLocalSocket()
    impostor.connectToServer(runner._server.fullServerName())
    assert impostor.waitForConnected(3000)
    impostor.write(protocol.pack({"ev": "hello"}))
    impostor.flush()
    runner.read_from(0)
    qtbot.waitUntil(lambda: bool(events.done or events.failed), timeout=WAIT)
    assert not events.failed and len(events.opened) == 1               # 진짜 worker가 일을 마쳤다
    qtbot.waitUntil(lambda: impostor.state() == QLocalSocket.UnconnectedState, timeout=5000)
    assert bytes(impostor.readAll()) == b""                            # 가짜는 'go'도 파일 경로도 받지 못했다


@pytest.mark.parametrize("header", [
    {"ev": "page", "index": "x", "width": 1, "height": 1, "status": "ok", "found": [], "text": None},
    {"ev": "page", "index": 0, "width": 1, "height": 1, "status": "ok", "found": [{"rect": [0, 0, 1], "kind": "NAME"}], "text": None},
    {"ev": "opened", "kind": "pdf"},
    {"ev": "exported", "path": "C:/elsewhere/x.png"},
])
def test_malformed_event_ends_the_work_without_raising(qtbot, runner, tmp_path, header):
    events = Events(runner)
    runner._path = tmp_path / "a.png"
    runner._waiting = 1
    runner._handle(header, b"")
    assert events.failed and events.failed[0][0] == "가림 작업이 비정상 종료되었습니다" and not runner.busy
    assert not events.pages and not events.opened and not events.exported
