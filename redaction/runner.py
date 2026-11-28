"""본체 쪽: 가림 worker 프로세스를 띄우고 이름 있는 파이프로 일을 시킨다. 결과 확정(이름 정하기·옮기기)은 본체만 한다.

worker는 본체의 Windows Job에 묶여 본체가 죽으면 같이 끝난다. 어떤 틀도 없이 TIMEOUT_SECONDS가 지나면 끝낸다.
stop()은 프로세스를 끝낼 뿐 어느 파일을 보고 있었는지는 잊지 않는다: 그 뒤의 read_from·export는 조용히 다시 열고 이어 한다.
"""
import sys
import tempfile
import time
import uuid
from dataclasses import asdict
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


def worker_command(server_name, job_name):
    arguments = [] if getattr(sys, "frozen", False) else [str(resource_root() / "main.py")]
    return sys.executable, [*arguments, "--redaction-worker", server_name, job_name]


class RedactionRunner(QObject):
    opened = Signal(dict)                              # {"kind", "extension", "pages", "hidden"}
    page_ready = Signal(int, QImage, list, object, str)   # 쪽, 쪽 그림, 찾은 곳, PageText 또는 None, "ok"/"unread"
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
        self._opened_here = False      # 지금 프로세스가 그 파일을 열었는가
        self._quiet_open = False       # 다시 여는 것이라 opened를 알리지 않는다
        self._waiting = 0              # worker의 답을 기다리는 요청 수
        self._last_frame = 0.0
        self._export = None            # (임시 폴더, 저장 폴더)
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
        self._send_open(quiet=False)

    def read_from(self, start: int):
        """start 쪽부터 끝까지 읽는다. 쪽마다 page_ready, 끝나면 read_finished."""
        if self._path is None:
            return
        self._reopen_if_needed()
        self._request({"op": "read", "start": int(start)})

    def export(self, marks, directory):
        """가린 결과를 directory에 쓴다. 임시 폴더에 다 쓴 뒤 이름을 정해 옮긴다(덮어쓰지 않는다)."""
        if self._path is None or self._export is not None:
            return
        try:
            temporary = tempfile.TemporaryDirectory(prefix=".climatenote-redact-", dir=str(directory))
        except OSError:
            self.failed.emit("저장 폴더에 쓸 수 없어요", False)
            return
        self._export = (temporary, Path(directory))
        self._reopen_if_needed()
        self._request({"op": "export", "stage": temporary.name, "marks": [asdict(mark) for mark in marks]})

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
        self._ready = self._greeted = self._assigned = self._opened_here = self._quiet_open = False
        self._waiting = 0
        self._drop_export()

    # ── 안쪽 ──
    def _drop_export(self):
        if self._export is not None:
            temporary, self._export = self._export[0], None
            try:
                temporary.cleanup()
            except OSError:
                return                 # 이 작업이 만든 폴더만 지운다. 못 지우면 다음 정리에 맡긴다

    def _send_open(self, quiet):
        self._quiet_open = quiet
        self._opened_here = True
        self._request({"op": "open", "path": str(self._path)})

    def _reopen_if_needed(self):
        if not self._opened_here:
            self._send_open(quiet=True)

    def _request(self, header):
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
        server.setMaxPendingConnections(1)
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

    def _connected(self):
        if self._socket is not None or self._server is None:
            return
        self._socket = self._server.nextPendingConnection()
        self._socket.readyRead.connect(self._read)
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
            self._fail("가림 작업이 비정상 종료되었습니다", True)
            return
        for header, payload in frames:
            if self._socket is not socket:
                return                 # 처리하는 사이에 멈췄다: 남은 틀을 버린다
            self._last_frame = time.monotonic()
            self._handle(header, payload)

    def _handle(self, header, payload):
        event = header.get("ev")
        if event == "hello":
            self._greeted = True
            self._go_if_ready()
        elif event == "opened":
            self._waiting -= 1
            quiet, self._quiet_open = self._quiet_open, False
            if not quiet:
                self.opened.emit({key: header[key] for key in ("kind", "extension", "pages", "hidden")})
        elif event == "page":
            image = QImage.fromData(payload, "PNG")
            text = None if header["text"] is None else PageText.from_dict(header["text"])
            self.page_ready.emit(int(header["index"]), image, header["found"], text, header["status"])
        elif event == "read_done":
            self._waiting -= 1
            self.read_finished.emit()
        elif event == "progress":
            self.export_progress.emit(int(header["page"]))
        elif event == "exported":
            self._waiting -= 1
            self._publish(header["path"])
        elif event == "failed":
            if header.get("fatal"):
                self._fail(header["message"], True)
            else:
                self._waiting -= 1
                self._drop_export()
                self.failed.emit(header["message"], False)

    def _publish(self, staged):
        temporary, directory = self._export
        staged = Path(staged)
        try:
            if staged.parent != Path(temporary.name) or staged.is_symlink() or not staged.is_file():
                raise FileConversionError("결과가 맞지 않습니다")
            final = publish_output(staged, directory, staged.name)
        except (OSError, FileConversionError):
            self._drop_export()
            self.failed.emit("가린 결과를 저장하지 못했어요. 원본은 그대로 두었어요", False)
            return
        self._drop_export()
        self.exported.emit(str(final))

    def _fail(self, message, fatal):
        self.stop()
        if fatal:
            self._path = None
        self.failed.emit(message, fatal)

    def _check_timeout(self):
        if self._process is not None and self._waiting > 0 and time.monotonic() - self._last_frame > self.TIMEOUT_SECONDS:
            self._fail("읽는 데 너무 오래 걸려 멈췄습니다", True)

    def _process_error(self, error):
        if self.sender() is self._process and error == QProcess.FailedToStart:
            self._fail("가림 작업 프로그램을 실행하지 못했습니다", True)

    def _finished(self, _code, _status):
        if self.sender() is not self._process:
            return
        if self._waiting > 0:
            self._fail("가림 작업이 비정상 종료되었습니다", True)
        else:
            self.stop()                # 할 일 없이 끝났다: 다음 요청 때 다시 띄운다
