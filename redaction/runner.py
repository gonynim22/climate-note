"""본체 쪽: 가림 worker 프로세스를 띄우고 이름 있는 파이프로 일을 시킨다. 결과 확정(이름 정하기·옮기기)은 본체만 한다.

worker는 본체의 Windows Job에 묶여 본체가 죽으면 같이 끝난다. 일을 시킨 뒤 어떤 틀도 없이 TIMEOUT_SECONDS가 지나면 끝낸다.
stop()은 프로세스를 끝낼 뿐 어느 파일을 보고 있었는지는 잊지 않는다: 그 뒤의 read_from·export는 조용히 다시 열고 이어 한다.
다시 열 때는 처음 연 파일과 같은지(크기·수정 시각)를 worker가 다시 본다.
worker가 보낸 틀은 믿지 않는다: 붙은 상대가 우리 Job의 프로세스인지 보고, 틀의 꼴이 어긋나면 일을 끝낸다.
"""
import os
import shutil
import sys
import time
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

import pywintypes
from PySide6.QtCore import QObject, QProcess, QTimer, Signal
from PySide6.QtGui import QImage
from PySide6.QtNetwork import QLocalServer

from app_paths import resource_root
from file_conversion import FileConversionError, publish_output
from hwp_conversion_runner import ConversionJob
from redaction import protocol
from redaction.textmap import PageText

STAGE_PREFIX = ".climatenote-redact-"
BROKEN_TEXT = "가림 작업이 비정상 종료되었습니다"
READ_STALLED_TEXT = "읽는 데 너무 오래 걸려 멈췄습니다"
EXPORT_STALLED_TEXT = "저장하다가 멈췄습니다. 다시 내보내 주세요"
STATUSES = ("ok", "unread")


def worker_command(server_name, job_name):
    arguments = [] if getattr(sys, "frozen", False) else [str(resource_root() / "main.py")]
    return sys.executable, [*arguments, "--redaction-worker", server_name, job_name]


@dataclass(frozen=True)
class PagePicture:
    """화면에 보일 쪽 그림. 눌러 담은 바이트로 들고 있다가 보는 쪽만 푼다(100쪽을 다 풀어 두면 1GB를 넘는다)."""
    data: bytes
    width: int
    height: int

    def image(self) -> QImage:
        return QImage.fromData(self.data)


def _found(items):
    """worker가 보낸 찾은 곳 목록을 꼴을 확인해 새로 만든다. 어긋나면 ValueError."""
    checked = []
    for item in items:
        rect = [float(value) for value in item["rect"]]
        if len(rect) != 4 or not isinstance(item["kind"], str) or not isinstance(item["sure"], bool):
            raise ValueError("found")
        checked.append({"rect": rect, "kind": item["kind"], "sure": item["sure"], "text": str(item.get("text", ""))})
    return checked


class RedactionRunner(QObject):
    opened = Signal(dict)                              # {"kind", "extension", "pages", "hidden"}
    page_ready = Signal(int, object, list, object, str)   # 쪽, PagePicture, 찾은 곳, PageText 또는 None, "ok"/"unread"
    read_finished = Signal()
    export_progress = Signal(int)
    exported = Signal(str)                             # 확정한 결과 경로
    failed = Signal(str, bool)                         # 문구, 치명적인가(참이면 이 파일로는 더 못 한다)
    TIMEOUT_SECONDS = 60

    def __init__(self, parent=None):
        super().__init__(parent)
        self._process = self._job = self._server = self._socket = None
        self._reader = protocol.Reader()
        self._queue = []               # 'go' 전에 쌓아 두는 요청
        self._ready = self._greeted = self._assigned = False
        self._path = None              # 보고 있는 파일(stop 뒤에도 기억한다)
        self._info = None              # 처음 열었을 때의 {"kind", "extension", "pages", "hidden", "stamp"}
        self._opened_here = False      # 지금 프로세스가 그 파일을 열었는가
        self._waiting = 0              # worker의 답을 기다리는 요청 수
        self._last_frame = 0.0
        self._export = None            # (임시 폴더 경로, 저장 폴더)
        self._stale = []               # 지우지 못한 임시 폴더(다음에 다시 지운다)
        self._timer = QTimer(self)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self._check_timeout)

    @property
    def busy(self):
        return self._process is not None and self._waiting > 0

    # ── 요청 ──
    def open(self, path):
        """새 파일을 연다. 하던 일은 끝낸다."""
        self.stop()
        self._path = Path(path)
        self._info = None
        self._send_open()

    def read_from(self, start: int):
        """start 쪽부터 끝까지 읽는다. 쪽마다 page_ready, 끝나면 read_finished."""
        if self._path is None:
            return
        self._reopen_if_needed()
        self._request({"op": "read", "start": int(start)})

    def export(self, marks, directory):
        """가린 결과를 directory에 쓴다. 숨김 작업 폴더에 다 쓴 뒤 이름을 정해 옮긴다(덮어쓰지 않는다)."""
        if self._path is None or self._export is not None:
            return
        stage = Path(directory) / (STAGE_PREFIX + uuid.uuid4().hex)
        try:
            os.mkdir(stage)            # 한 번만 해 본다. tempfile.mkdtemp는 쓰기 거부 폴더에서 끝없이 다시 시도한다
        except OSError:
            self.failed.emit("저장 폴더에 쓸 수 없어요", False)
            return
        self._export = (stage, Path(directory))
        self._reopen_if_needed()
        self._request({"op": "export", "stage": str(stage), "marks": [asdict(mark) for mark in marks]})

    def stop(self):
        """worker를 끝낸다. 늦게 오는 결과는 버리고 임시 결과를 지운다. 보고 있던 파일은 기억한다."""
        self._timer.stop()
        process, self._process = self._process, None
        if self._job is not None:
            self._job.close()          # Job을 닫으면 worker가 끝난다
            self._job = None
        if self._socket is not None:
            self._socket.readyRead.disconnect(self._read)
            self._socket.abort()
            self._socket.deleteLater()
            self._socket = None
        if self._server is not None:
            self._server.newConnection.disconnect(self._connected)
            self._server.close()
            self._server.deleteLater()
            self._server = None
        if process is not None:
            process.started.disconnect(self._started)
            process.finished.disconnect(self._finished)
            process.errorOccurred.disconnect(self._process_error)
            if process.state() != QProcess.NotRunning:
                process.kill()
                process.waitForFinished(3000)
            process.deleteLater()
        self._reader = protocol.Reader()
        self._queue = []
        self._ready = self._greeted = self._assigned = self._opened_here = False
        self._waiting = 0
        self._drop_export()

    # ── 안쪽 ──
    def _drop_export(self):
        """내보내기 작업 폴더를 지운다. 못 지운 것은 기억해 두었다가 다음에 다시 지운다(안에는 가린 결과만 있다)."""
        if self._export is not None:
            self._stale.append(self._export[0])
            self._export = None
        remaining = []
        for stage in self._stale:
            shutil.rmtree(stage, ignore_errors=True)
            if stage.exists():
                remaining.append(stage)
        self._stale = remaining

    def _send_open(self):
        self._opened_here = True
        header = {"op": "open", "path": str(self._path)}
        if self._info is not None:
            header["stamp"] = self._info["stamp"]      # 다시 여는 것: 처음 읽은 파일과 같아야 한다
        self._request(header)

    def _reopen_if_needed(self):
        if not self._opened_here:
            self._send_open()

    def _request(self, header):
        if self._waiting == 0:
            self._last_frame = time.monotonic()        # 이 일의 시계를 여기서 시작한다(검토하던 시간을 세지 않는다)
        self._waiting += 1
        if self._process is None:
            self._start()
        if self._process is None:
            return                     # 시작 실패는 _start가 알렸다
        if self._ready:
            self._write(header)
        else:
            self._queue.append(header)

    def _write(self, header):
        self._socket.write(protocol.pack(header))
        self._socket.flush()

    def _start(self):
        name = "climatenote-redact-" + uuid.uuid4().hex
        server = QLocalServer(self)
        server.setSocketOptions(QLocalServer.UserAccessOption)      # 이 사용자만 붙을 수 있다
        try:
            if not server.listen(name):
                raise RuntimeError("listen")
            self._job = ConversionJob()
        except (RuntimeError, pywintypes.error):
            server.close()
            server.deleteLater()
            self._job = None
            self._fail("가림 작업을 안전하게 분리할 수 없습니다", True)
            return
        server.newConnection.connect(self._connected)
        self._server = server
        process = QProcess(self)
        process.started.connect(self._started)
        process.finished.connect(self._finished)
        process.errorOccurred.connect(self._process_error)
        program, arguments = worker_command(name, self._job.name)
        process.setProgram(program)
        process.setArguments(arguments)
        # 디코더 진단에 원본 정보가 섞여도 지속 로그·본체 버퍼에 남기지 않는다
        process.setStandardOutputFile(QProcess.nullDevice())
        process.setStandardErrorFile(QProcess.nullDevice())
        self._process = process
        self._last_frame = time.monotonic()
        process.start()
        self._timer.start()

    def _started(self):
        if self.sender() is not self._process:
            return
        try:
            self._job.assign(int(self._process.processId()))
        except (OSError, RuntimeError, pywintypes.error):
            self._fail("가림 작업을 안전하게 분리할 수 없습니다", True)
            return
        self._assigned = True
        self._go_if_ready()

    def _peer_is_worker(self, socket):
        """붙은 상대가 우리 Job에 든 프로세스인가. worker는 붙기 전에 Job에 가입한다(onefile의 자식 프로세스도 같다)."""
        import win32api
        import win32job
        import win32pipe
        try:
            pid = win32pipe.GetNamedPipeClientProcessId(int(socket.socketDescriptor()))
            process = win32api.OpenProcess(0x1000, False, pid)       # PROCESS_QUERY_LIMITED_INFORMATION
            try:
                return bool(win32job.IsProcessInJob(process, self._job.handle))
            finally:
                process.Close()
        except (pywintypes.error, TypeError, ValueError):
            return False

    def _connected(self):
        while self._server is not None and self._server.hasPendingConnections():
            socket = self._server.nextPendingConnection()
            if self._socket is not None or self._job is None or not self._peer_is_worker(socket):
                socket.abort()         # worker가 아닌 상대: 아무것도 보내지 않고 끊는다
                socket.deleteLater()
                continue
            self._socket = socket
            socket.readyRead.connect(self._read)
            self._read()

    def _go_if_ready(self):
        """Job 배정과 worker의 'hello'가 모두 끝난 뒤에만 일을 시킨다."""
        if self._ready or not (self._assigned and self._greeted):
            return
        self._ready = True
        self._write({"op": "go"})
        for header in self._queue:
            self._write(header)
        self._queue = []

    def _read(self):
        socket = self._socket
        if socket is None:
            return
        try:
            frames = self._reader.feed(bytes(socket.readAll()))
        except ValueError:
            self._broken()
            return
        for header, payload in frames:
            if self._socket is not socket:
                return                 # 처리하는 사이에 멈췄다: 남은 틀을 버린다
            self._last_frame = time.monotonic()
            self._handle(header, payload)

    def _handle(self, header, payload):
        """worker가 보낸 틀 하나. 꼴이 어긋나거나 시키지 않은 답이면 일을 끝낸다(원문을 문구·로그에 넣지 않는다)."""
        try:
            self._dispatch(header, payload)
        except (KeyError, TypeError, ValueError, AttributeError):
            self._broken()

    def _answered(self):
        if self._waiting <= 0:
            raise ValueError("unexpected answer")
        self._waiting -= 1

    def _dispatch(self, header, payload):
        event = header["ev"]
        if event == "hello":
            self._greeted = True
            self._go_if_ready()
        elif event == "opened":
            info = {"kind": str(header["kind"]), "extension": str(header["extension"]), "pages": int(header["pages"]),
                    "hidden": [str(item) for item in header["hidden"]], "stamp": [int(value) for value in header["stamp"]]}
            if info["pages"] < 1 or len(info["stamp"]) != 2:
                raise ValueError("opened")
            self._answered()
            if self._info is None:
                self._info = info
                self.opened.emit({key: info[key] for key in ("kind", "extension", "pages", "hidden")})
        elif event == "page":
            index, status = header["index"], header["status"]
            if not isinstance(index, int) or isinstance(index, bool) or self._info is None or not 0 <= index < self._info["pages"] \
                    or status not in STATUSES:
                raise ValueError("page")
            picture = PagePicture(payload, int(header["width"]), int(header["height"]))
            if picture.width < 1 or picture.height < 1 or not payload:
                raise ValueError("page picture")
            text = None if header["text"] is None else PageText.from_dict(header["text"])
            self.page_ready.emit(index, picture, _found(header["found"]), text, status)
        elif event == "read_done":
            self._answered()
            self.read_finished.emit()
        elif event == "progress":
            if "page" in header and self._export is not None:
                self.export_progress.emit(int(header["page"]))
        elif event == "exported":
            if self._export is None:
                raise ValueError("exported")
            self._answered()
            self._publish()
        elif event == "failed":
            message, fatal = str(header["message"]), bool(header["fatal"])
            if fatal:
                self._fail(message, True)
            else:
                self._answered()
                self._drop_export()
                self.failed.emit(message, False)
        else:
            raise ValueError("event")

    def _expected_name(self):
        return f"{self._path.stem}_가림.{self._info['extension']}"

    def _publish(self):
        """결과 이름과 자리는 본체가 정한다. worker가 알려 준 경로는 쓰지 않는다."""
        stage, directory = self._export
        name = self._expected_name()
        staged = stage / name
        try:
            if staged.is_symlink() or not staged.is_file():
                raise FileConversionError("결과가 맞지 않습니다")
            final = publish_output(staged, directory, name)
        except (OSError, FileConversionError):
            self._drop_export()
            self.failed.emit("가린 결과를 저장하지 못했어요. 원본은 그대로 두었어요", False)
            return
        self._drop_export()
        self.exported.emit(str(final))

    def _fail(self, message, fatal):
        self.stop()
        if fatal:
            self._path = self._info = None
        self.failed.emit(message, fatal)

    def _broken(self):
        """worker가 죽었거나 어긋난 틀을 보냈다. 내보내는 중이었으면 그 내보내기만 실패다(문서와 고친 내용은 남는다)."""
        self._fail(BROKEN_TEXT, self._export is None)

    def _check_timeout(self):
        if self._process is not None and self._waiting > 0 and time.monotonic() - self._last_frame > self.TIMEOUT_SECONDS:
            exporting = self._export is not None
            self._fail(EXPORT_STALLED_TEXT if exporting else READ_STALLED_TEXT, not exporting)

    def _process_error(self, error):
        if self.sender() is self._process and error == QProcess.FailedToStart:
            self._fail("가림 작업 프로그램을 실행하지 못했습니다", True)

    def _finished(self, _code, _status):
        if self.sender() is not self._process:
            return
        if self._waiting > 0:
            self._broken()
        else:
            self.stop()                # 할 일 없이 끝났다: 다음 요청 때 다시 띄운다
