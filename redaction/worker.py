"""앱 초기화 전에 갈리는 가림 worker. 파일 풀기·글자 읽기·찾기·내보내기를 본체 밖에서 한다.

깨진 파일이 달력 본체를 죽이지 못하게 하고, 글자 따기 엔진의 메모리를 일이 끝나면 통째로 돌려주려는 것이다.
본체와는 이름 있는 파이프(redaction.protocol)로만 주고받는다. 가리기 전의 쪽 그림·읽은 글자를 디스크에 쓰지 않고,
오류 문구와 로그에 파일 이름·읽은 글자를 넣지 않는다. 순서는 파일 변환 worker와 같다: Job 가입 → 연결 → 본체의 'go' →
그 뒤에만 Qt 디코더와 모델을 부른다.
"""
import time
from dataclasses import fields

from redaction import protocol

GO_SECONDS = 15           # 본체의 'go'를 기다리는 시간
CONNECT_SECONDS = 10      # 본체의 파이프가 열리기를 기다리는 시간
PAGE_SECONDS = 45         # 한 쪽의 글자 읽기에 주는 시간. 넘으면 그 쪽만 '읽지 못함'으로 두고 다음 쪽으로 간다
PICTURE_QUALITY = 85      # 화면에 보일 쪽 그림(JPEG). 내보낼 때는 원본을 다시 그리므로 화면용은 눌러 보낸다


class _Channel:
    """본체의 QLocalServer(이름 있는 파이프)에 붙는 동기 통로. Qt 없이 pywin32로 읽고 쓴다."""

    def __init__(self, name):
        import pywintypes
        import win32file
        self._win32file, self._error = win32file, pywintypes.error
        deadline = time.monotonic() + CONNECT_SECONDS
        while True:
            try:
                self._handle = win32file.CreateFile("\\\\.\\pipe\\" + name, win32file.GENERIC_READ | win32file.GENERIC_WRITE,
                                                    0, None, win32file.OPEN_EXISTING, 0, None)
                break
            except pywintypes.error:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.05)
        self._reader = protocol.Reader()
        self._frames = []

    def send(self, header, payload=b""):
        self._win32file.WriteFile(self._handle, protocol.pack(header, payload))

    def receive(self, seconds=None):
        """다음 틀의 머리. 본체가 끊었거나 seconds 안에 오지 않으면 None."""
        import win32pipe
        deadline = None if seconds is None else time.monotonic() + seconds
        while not self._frames:
            try:
                if deadline is not None:
                    if win32pipe.PeekNamedPipe(self._handle, 0)[1] == 0:
                        if time.monotonic() >= deadline:
                            return None
                        time.sleep(0.02)
                        continue
                _, data = self._win32file.ReadFile(self._handle, 65536)
            except self._error:
                return None            # 본체가 끊었다(창을 닫았거나 본체가 끝났다)
            if not data:
                return None
            self._frames += self._reader.feed(bytes(data))
        return self._frames.pop(0)[0]

    def close(self):
        try:
            self._handle.Close()
        except self._error:
            return


def _join_job(job_name):
    """onefile 부트로더가 본체의 Job 배정 전에 이 프로세스를 만든 경우도 직접 가입한다."""
    import pywintypes
    import win32api
    import win32job
    try:
        job = win32job.OpenJobObject(win32job.JOB_OBJECT_ASSIGN_PROCESS | win32job.JOB_OBJECT_QUERY, False, job_name)
        try:
            process = win32api.GetCurrentProcess()
            if not win32job.IsProcessInJob(process, job):
                win32job.AssignProcessToJobObject(job, process)
        finally:
            job.Close()             # 이 프로세스가 Job 핸들을 쥐고 있으면 본체의 Close로 끝나지 않는다
    except pywintypes.error:
        return False
    return True


def worker_main(arguments):
    if len(arguments) != 2:
        return 2
    pipe_name, job_name = arguments
    if not _join_job(job_name):
        return 2
    import pywintypes
    try:
        channel = _Channel(pipe_name)
    except pywintypes.error:
        return 2
    try:
        channel.send({"ev": "hello"})
        first = channel.receive(GO_SECONDS)
        if first is None or first.get("op") != "go":
            return 2
        # 가입 확인을 마친 뒤에만 Qt·디코더를 초기화한다
        from PySide6.QtGui import QGuiApplication
        app = QGuiApplication(["climatenote-redaction-worker", "-platform", "offscreen"])
        try:
            session = _Session(channel)
            while True:
                header = channel.receive()
                if header is None or header.get("op") == "quit":
                    return 0
                session.handle(header)
        finally:
            app.quit()
    except pywintypes.error:
        return 0                    # 쓰는 중에 본체가 끊었다: 할 일이 없다
    except (ValueError, KeyError, TypeError):
        return 2                    # 틀이 어긋난 요청은 믿지 않는다. 본체가 비정상 종료로 알린다
    finally:
        channel.close()


class _Session:
    """파일 하나에 대한 일. 엔진과 모델은 읽을 때만 들고, 읽기가 끝나면 버려 메모리를 돌려준다."""

    def __init__(self, channel):
        self._channel = channel
        self._source = None

    def handle(self, header):
        operation = header.get("op")
        if operation == "open":
            self._open(header["path"], header.get("stamp"))
        elif operation == "read":
            self._read(int(header["start"]))
        elif operation == "export":
            self._export(header["stage"], header["marks"])

    def _fail(self, message, fatal):
        self._channel.send({"ev": "failed", "message": message, "fatal": fatal})

    def _open(self, path, expected=None):
        """expected는 다시 여는 경우에 본체가 주는 처음의 (크기, 수정 시각)이다. 다르면 그 사이에 파일이 바뀐 것이다."""
        from redaction import pages
        try:
            self._source = pages.open_source(path)
        except pages.RedactionError as error:
            self._source = None
            self._fail(str(error), True)
            return
        source = self._source
        if expected is not None and list(source.stamp) != list(expected):
            self._source = None
            self._fail("파일이 바뀌었어요. 다시 넣어 주세요", True)
            return
        self._channel.send({"ev": "opened", "kind": source.kind, "extension": source.extension, "pages": source.pages,
                            "hidden": list(source.hidden), "stamp": list(source.stamp)})

    def _read(self, start):
        from redaction import detect, faces, pages
        from screen_text.engine import ModelIntegrityError, OcrEngine
        if self._source is None:
            self._fail("파일을 먼저 열어 주세요", True)
            return
        try:
            files = detect.verify_models()
            engine, model, finder = OcrEngine(), detect.NameModel(files), faces.FaceFinder(files["face"])
        except (detect.ModelIntegrityError, ModelIntegrityError, ImportError):
            self._fail("가림 기능 파일이 손상되었습니다", True)
            return
        self._channel.send({"ev": "progress", "stage": "ready"})      # 모델을 다 불렀다: 본체가 시간을 다시 잰다
        for index in range(start, self._source.pages):
            if not pages.unchanged(self._source):
                self._fail("파일이 바뀌었어요. 다시 넣어 주세요", True)
                return
            try:
                image = pages.render(self._source, index)
            except pages.RedactionError as error:
                self._fail(str(error), True)
                return
            header, payload = _page(index, image, engine, model, finder)
            self._channel.send(header, payload)
        self._channel.send({"ev": "read_done"})

    def _export(self, stage, marks):
        from redaction import pages
        from redaction.marks import Mark
        if self._source is None:
            self._fail("파일을 먼저 열어 주세요", True)
            return
        if not pages.unchanged(self._source):
            self._fail("파일이 바뀌었어요. 다시 넣어 주세요", True)
            return
        names = {field.name for field in fields(Mark)}
        by_page = {}
        for item in marks:
            mark = Mark(**{key: (tuple(value) if key == "rect" else value) for key, value in item.items() if key in names})
            by_page.setdefault(mark.page, []).append(mark)
        try:
            output = pages.export(self._source, by_page, stage, lambda index: self._channel.send({"ev": "progress", "page": index}))
        except pages.RedactionError as error:
            self._fail(str(error), False)
            return
        except (OSError, MemoryError):
            self._fail("파일을 읽거나 저장할 수 없어요. 권한과 저장 공간을 확인해 주세요", False)
            return
        self._channel.send({"ev": "exported", "path": str(output)})


def _page(index, image, engine, model, finder):
    """한 쪽: 글자 읽기 → 찾기 → 네모, 얼굴. 글자를 못 읽은 쪽은 status가 'unread'이고 얼굴만 찾는다."""
    from PySide6.QtCore import QBuffer, QIODevice
    from redaction import detect, pages, textmap
    from screen_text.engine import RecognitionCancelled, RecognitionLimitError
    width, height = image.width(), image.height()
    rgb = pages.to_rgb(image)
    found, text, status = [], None, "ok"
    try:
        deadline = time.monotonic() + PAGE_SECONDS
        page_text = textmap.assemble(engine.recognize(rgb, lambda: time.monotonic() > deadline), (width, height))
        for span in detect.find_spans(page_text.text, model):
            piece = page_text.text[span.start:span.end]
            found += [{"rect": list(rect), "kind": span.kind, "sure": span.sure, "text": piece}
                      for rect in textmap.span_rects(page_text, span.start, span.end)]
        text = page_text.to_dict()
    except (RecognitionLimitError, RecognitionCancelled, MemoryError):
        found, text, status = [], None, "unread"     # 글자가 너무 빽빽하거나 크거나 오래 걸린 쪽: 그 쪽만 직접 가리게 한다
    try:
        found += [{"rect": [x0 / width, y0 / height, x1 / width, y1 / height], "kind": "FACE", "sure": True, "text": ""}
                  for x0, y0, x1, y1 in finder.find(rgb)]
    except MemoryError:
        status = "unread"
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    image.save(buffer, "JPEG", PICTURE_QUALITY)
    return ({"ev": "page", "index": index, "width": width, "height": height, "status": status, "found": found, "text": text},
            bytes(buffer.data()))
