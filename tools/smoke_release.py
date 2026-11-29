"""하네스가 새로 빌드한 EXE를 합성 데이터로 검증한다.

Windows Job Object에 대기 중인 launcher를 먼저 넣은 뒤 EXE 실행을 허용한다.
Job handle이 닫히면 그 launcher와 자식 EXE만 종료된다. 앱 모듈 import는
격리된 데이터 작업 subprocess 안에서만 수행한다.
"""

import argparse
from contextlib import ExitStack, closing, contextmanager
import ctypes
from ctypes import wintypes as W
from datetime import date, timedelta
import hashlib
import http.server
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

if __package__:
    from .verify import ROOT, file_hash, inside, read_json, write_json
else:
    from verify import ROOT, file_hash, inside, read_json, write_json


# 앱의 ui_main.UPGRADE_NOTICE_TITLE과 같아야 한다(tests/test_upgrade_notice.py가 대조한다).
UPGRADE_NOTICE_TITLE = "기후노트 업데이트 안내"
NOTICE_SETTLE_SECONDS = 2.0  # 안내창 지연(0.8초)보다 넉넉히 더 지켜보는 시간
EXE_TEMP_PARENT_KEY = "CLIMATENOTE_HARNESS_EXE_TEMP_PARENT"  # data_env가 정하고 managed_launch가 그 아래 임시 자리를 만든다
EXE_TEMP_REMOVE_SECONDS = 10.0  # 강제 종료 뒤 임시 자리가 지워지기를 기다리는 시간
SCENARIOS = ("fresh", "existing", "blocked", "upgrade", "upgrade_v18", "update_check", "screen_text", "ministry_fighter")
# 새 버전 확인: 실패가 화면에 보이지 않는 기능이라 EXE에서 안 돌아도 로그로만 알 수 있다.
# 로컬 프록시가 터널 요청(CONNECT)에 407로 답한다. EXE가 프록시를 읽고 WinHTTP로 실제로 나가야만
# 'http-407'이 남는다(winhttp.dll을 못 열거나 ctypes 호출이 깨지면 'connection'이라 구별된다). 인터넷은 쓰지 않는다.
UPDATE_CHECK_TUNNEL = "gitlab.aigov.go.kr:443"  # 앱 고정 주소(update_check.RELEASES_URL)의 호스트. 테스트가 대조한다
UPDATE_CHECK_REFUSED = "http-407"
UPDATE_CHECK_FAILED = "새 버전 확인 실패"
UPDATE_CHECK_WAIT_SECONDS = 90  # 첫 확인이 창이 뜬 뒤 60초
UPDATE_CHECK_LIVE_SECONDS = 105  # 첫 확인 60초 + 요청 전체 상한 30초 + 마지막 읽기 10초가 끝난 뒤까지 지켜본다
# 글자 따기: EXE가 모델을 불러 실제로 읽는지 본다. 빠진 모듈·모델은 빌드를 통과하고 고른 영역을 읽을 때만 드러난다.
SCREEN_TEXT_SAMPLE = "2026년 기후변화 대응 추진계획 안내\n사업비 1,234,567천원 집행률 87.3%\n미세먼지 25㎍/㎥ 이하, 기온 3.5℃ 상승\nⅡ. 추진 현황"
SCREEN_TEXT_MUST = ("기후변화", "1,234,567", "87.3%", "㎥", "℃", "Ⅱ.")
SCREEN_TEXT_READ_SECONDS = 40   # 처음 읽을 때는 모델을 불러온다
SCREEN_TEXT_SIZE = (640, 200)
SCREEN_TEXT_AT = (120, 120)     # 주 화면 왼쪽 위 근처. 시험 창을 여기 띄우고 고른다
SCREEN_TEXT_UIA = r"""
param([string]$Action, [string]$Name, [int]$ProcessId)
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$A = [System.Windows.Automation.AutomationElement]
$tops = $A::RootElement.FindAll([System.Windows.Automation.TreeScope]::Children,
    (New-Object System.Windows.Automation.PropertyCondition($A::ProcessIdProperty, $ProcessId)))
foreach ($top in $tops) {
  $all = $top.FindAll([System.Windows.Automation.TreeScope]::Subtree, [System.Windows.Automation.Condition]::TrueCondition)
  foreach ($e in $all) {
    $p = $null
    if ($Action -eq 'invoke' -and $e.Current.Name -eq $Name) {
      if ($e.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$p)) { $p.Invoke(); Write-Output 'invoked'; exit 0 }
    }
    if ($Action -eq 'text' -and $e.Current.ControlType.ProgrammaticName -eq 'ControlType.Edit') {
      if ($e.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern, [ref]$p)) { Write-Output ('VALUE:' + $p.Current.Value); exit 0 }
    }
  }
}
Write-Output 'notfound'
"""
SCREEN_TEXT_WINDOW = r"""
import sys
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QLabel, QWidget
app = QApplication(sys.argv)
window = QWidget(None, Qt.Tool | Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
window.setStyleSheet("background:#ffffff;color:#000000")
window.setGeometry(int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]))
label = QLabel(sys.argv[5], window)
font = QFont("Malgun Gothic")
font.setPixelSize(16)
label.setFont(font)
label.setGeometry(12, 8, int(sys.argv[3]) - 20, int(sys.argv[4]) - 16)
label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
window.show()
print(int(window.winId()), flush=True)
app.exec()
"""


class _BasicLimits(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong),
                ("PerJobUserTimeLimit", ctypes.c_longlong), ("LimitFlags", W.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", W.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", W.DWORD),
                ("SchedulingClass", W.DWORD)]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", _BasicLimits),
                ("IoInfo", ctypes.c_ulonglong * 6),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


class ProcessJob:
    """이 객체가 소유한 handle과 프로세스에만 native 작업을 수행한다."""

    def __init__(self):
        self.handle = None
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        declarations = {
            "CreateJobObjectW": ([ctypes.c_void_p, W.LPCWSTR], W.HANDLE),
            "SetInformationJobObject": ([W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD], W.BOOL),
            "AssignProcessToJobObject": ([W.HANDLE, W.HANDLE], W.BOOL),
            "IsProcessInJob": ([W.HANDLE, W.HANDLE, ctypes.POINTER(W.BOOL)], W.BOOL),
            "OpenProcess": ([W.DWORD, W.BOOL, W.DWORD], W.HANDLE),
            "CloseHandle": ([W.HANDLE], W.BOOL),
        }
        for name, (args, result) in declarations.items():
            function = getattr(self.kernel, name)
            function.argtypes, function.restype = args, result
        self.handle = self.kernel.CreateJobObjectW(None, None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        limits = _ExtendedLimits()
        limits.BasicLimitInformation.LimitFlags = 0x2000  # KILL_ON_JOB_CLOSE
        if not self.kernel.SetInformationJobObject(self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            error = ctypes.WinError(ctypes.get_last_error())
            self.close()
            raise error

    def assign(self, pid):
        process = self.kernel.OpenProcess(0x0100 | 0x0001, False, pid)  # SET_QUOTA | TERMINATE
        if not process:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            if not self.kernel.AssignProcessToJobObject(self.handle, process):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            self.kernel.CloseHandle(process)

    def contains(self, pid):
        process = self.kernel.OpenProcess(0x1000, False, pid)
        if not process:
            return False  # 이미 종료됐거나 조회할 수 없는 다른 창은 대상에서 제외.
        try:
            found = W.BOOL()
            return bool(self.kernel.IsProcessInJob(process, self.handle, ctypes.byref(found)) and found.value)
        finally:
            self.kernel.CloseHandle(process)

    def close(self):
        if self.handle:
            handle, self.handle = self.handle, None
            if not self.kernel.CloseHandle(handle):
                raise ctypes.WinError(ctypes.get_last_error())


def _remove_exe_temp(folder):
    """강제 종료 직후에는 DLL 잠금이 잠깐 남아 지워질 때까지 기다린다. 끝내 안 되면 알리고 둔다(검사 결과는 바꾸지 않는다)."""
    deadline = time.monotonic() + EXE_TEMP_REMOVE_SECONDS
    while True:
        try:
            shutil.rmtree(folder)
            return
        except OSError as exc:
            if time.monotonic() >= deadline:
                print(f"EXE 임시 폴더를 지우지 못했습니다: {folder} ({exc})", file=sys.stderr, flush=True)
                return
            time.sleep(0.2)


@contextmanager
def managed_launch(command, env, log_path):
    """자식이 stdin GO를 기다리는 프로토콜. 할당 실패 시 실행하지 않는다.

    data_env로 만든 환경(합성 데이터 EXE 실행)이면 임시 자리를 검사 폴더에 새로 만들고 끝난 뒤 지운다. onefile EXE는
    임시 자리에 약 200MB(_MEI*)를 풀고 정상 종료 때 지우는데, Job을 닫으면 부트로더까지 강제 종료돼 그대로 남는다
    (2026-11-26 확인: C 드라이브 임시 폴더에 57개 11.3GB).
    """
    job = ProcessJob()
    process = None
    exe_temp = None
    try:
        if env.get(EXE_TEMP_PARENT_KEY):
            exe_temp = tempfile.mkdtemp(prefix="exe-temp-", dir=env[EXE_TEMP_PARENT_KEY])
            env = {**env, "TEMP": exe_temp, "TMP": exe_temp}
        with open(log_path, "wb") as log:
            process = subprocess.Popen(command, cwd=ROOT, env=env, stdin=subprocess.PIPE,
                                       stdout=log, stderr=subprocess.STDOUT, shell=False)
            job.assign(process.pid)
            process.stdin.write(b"GO\n")
            process.stdin.flush()
            process.stdin.close()
            yield job, process
    finally:
        try:
            job.close()  # 할당된 launcher와 모든 후손의 handle 소유권 범위만 정리.
        finally:
            if process is not None:
                if process.stdin is not None and not process.stdin.closed:
                    process.stdin.close()  # GO 전 실패하면 EOF로 launcher가 종료된다.
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()  # 할당 실패 시에도 우리가 만든 launcher 하나만 대상.
                    process.wait(timeout=10)
            if exe_temp is not None:
                _remove_exe_temp(exe_temp)  # 이 호출이 만든 폴더만 지운다.


def windows_in_job(job):
    user = ctypes.WinDLL("user32", use_last_error=True)
    callback_type = ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    declarations = {
        "EnumWindows": ([callback_type, W.LPARAM], W.BOOL),
        "GetWindowThreadProcessId": ([W.HWND, ctypes.POINTER(W.DWORD)], W.DWORD),
        "IsWindowVisible": ([W.HWND], W.BOOL),
        "GetWindowTextW": ([W.HWND, W.LPWSTR, ctypes.c_int], ctypes.c_int),
        "GetWindowRect": ([W.HWND, ctypes.POINTER(W.RECT)], W.BOOL),
        "SendMessageTimeoutW": ([W.HWND, W.UINT, W.WPARAM, W.LPARAM, W.UINT,
                                 W.UINT, ctypes.POINTER(ctypes.c_size_t)], ctypes.c_size_t),
    }
    for name, (args, result) in declarations.items():
        function = getattr(user, name)
        function.argtypes, function.restype = args, result
    windows = []

    @callback_type
    def visit(hwnd, _):
        pid = W.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if job.contains(pid.value) and user.IsWindowVisible(hwnd):
            title, rect, reply = ctypes.create_unicode_buffer(512), W.RECT(), ctypes.c_size_t()
            user.GetWindowTextW(hwnd, title, len(title))
            user.GetWindowRect(hwnd, ctypes.byref(rect))
            responding = bool(user.SendMessageTimeoutW(hwnd, 0, 0, 0, 2, 300, ctypes.byref(reply)))
            windows.append({"hwnd": int(hwnd), "pid": pid.value, "title": title.value,
                            "width": rect.right - rect.left, "height": rect.bottom - rect.top,
                            "responding": responding})
        return True

    if not user.EnumWindows(visit, 0):
        raise ctypes.WinError(ctypes.get_last_error())
    return windows


def accept_first_run_setup(job, window):
    """이번 검사 Job의 실제 최초 설정창에만 Enter를 보낸다 (제품 우회 없음)."""
    current = next((w for w in windows_in_job(job) if w["hwnd"] == window["hwnd"]
                    and w["pid"] == window["pid"]
                    and w["title"] == "기후노트 — 처음 설정" and w["responding"]), None)
    if current is None:
        raise ValueError("소유한 최초 설정창을 확인하지 못했습니다.")
    user = ctypes.WinDLL("user32", use_last_error=True)
    user.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
    user.PostMessageW.restype = W.BOOL
    for message in (0x0100, 0x0101):  # WM_KEYDOWN / WM_KEYUP, VK_RETURN
        if not user.PostMessageW(current["hwnd"], message, 0x0D, 0):
            raise ctypes.WinError(ctypes.get_last_error())


def validate_paths(exe, run_dir):
    boundary = inside(ROOT / "output" / "harness", ROOT)
    directory = inside(run_dir, boundary)
    if not directory.is_dir():
        raise ValueError("하네스 실행 폴더가 없습니다.")
    binary = inside(exe, directory / "dist")
    if binary.suffix.lower() != ".exe" or not binary.is_file():
        raise ValueError("이번 실행의 dist 하위 EXE만 검사할 수 있습니다.")
    return binary, directory


def data_env(data_root):
    boundary = inside(ROOT / "output" / "harness", ROOT)
    directory = inside(data_root, boundary)
    env = os.environ.copy()
    env.update(LOCALAPPDATA=str(directory), CLIMATENOTE_SKIP_STARTUP_REFRESH="1",
               PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    env[EXE_TEMP_PARENT_KEY] = str(directory.parent)  # EXE를 띄울 때(managed_launch) 임시 자리를 만들 곳
    env.pop("CLIMATENOTE_TEST_APPDATA", None)
    return env


def data_step(action, data_root, result_path):
    completed = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "_data", action,
         str(data_root), str(result_path)], cwd=ROOT, env=data_env(data_root),
        timeout=30, capture_output=True, encoding="utf-8",
    )
    if completed.returncode:
        raise RuntimeError(f"합성 데이터 {action} 실패 ({completed.returncode}): {completed.stderr}")
    return read_json(result_path)


def _dataset_snapshot(db, security):
    tables = ("schedules", "memos", "sticky_notes", "dday_widgets", "focus_widgets",
              "focus_sessions", "shortcuts", "app_settings")
    with db._connection(read_only=True, enable_wal=False) as conn:
        rows = {name: [dict(row) for row in conn.execute(f"SELECT * FROM {name} ORDER BY 1")]
                for name in tables}  # table는 위 고정 allowlist에서만 선택.
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        integrity = [row[0] for row in conn.execute("PRAGMA integrity_check")]
    logical = json.loads(json.dumps(rows))
    for table, field in (("schedules", "content"), ("memos", "content"),
                         ("sticky_notes", "content"), ("dday_widgets", "name"),
                         ("focus_widgets", "goal"), ("focus_sessions", "goal")):
        for row in logical[table]:
            if row[field]:
                row[field] = security.decrypt(row[field])
    def digest(value):
        return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    return {"version": version, "integrity": integrity,
            "raw_hashes": {name: digest(value) for name, value in rows.items()},
            "logical_hashes": {name: digest(value) for name, value in logical.items()},
            "ids": {name: [row.get("id", row.get("key")) for row in value] for name, value in rows.items()},
            # 해시만으로는 어떤 값이 바뀌었는지 모르므로 합성 일정의 세부 설정은 값으로 남긴다.
            "schedule_options": [[row["id"], *(row[c] for c in V18_COLUMNS)]
                                 for row in rows["schedules"]],
            "schedule_links": [[row["id"], row["series_id"], row["original_date"]]
                               for row in rows["schedules"]],
            "salt_sha256": file_hash(security.SALT_FILE)}


def _check_seed_options(seeded):
    """기존 데이터 seed에 시각+알림·기간·반복(끝 날짜·건너뛴 날) 일정이 모두 있어야 한다."""
    options = [row[1:] for row in seeded["schedule_options"]]
    kinds = {
        "시각+알림": any(start and alarm is not None for start, _, _, _, _, alarm in options),
        "기간": any(end for _, end, _, _, _, _ in options),
        "반복": any(rule and until and skip for _, _, rule, until, skip, _ in options),
        "수정 회차": any(parent is not None and day for _, parent, day in seeded["schedule_links"]),
    }
    missing = [name for name, found in kinds.items() if not found]
    if missing:
        raise ValueError(f"기존 데이터 seed에 세부 설정 일정이 없습니다: {', '.join(missing)}")


def _check_existing(seeded, after):
    """기존 데이터 실행 뒤 값·세부 설정·salt가 같고 최초 보호 백업이 있는지 검사한다."""
    for key in ("raw_hashes", "logical_hashes", "ids", "schedule_options", "schedule_links", "salt_sha256"):
        if seeded[key] != after[key]:
            raise ValueError(f"기존 합성 데이터 변경: {key}")
    if not any(name.startswith("calendar_pre_v35_") for name in after["backups"]):
        raise ValueError("기존 데이터 최초 보호 백업이 없습니다.")


def _data_worker(action, data_root, result_path):
    boundary = inside(ROOT / "output" / "harness", ROOT)
    directory = inside(data_root, boundary)
    result_path = inside(result_path, directory.parent)
    os.environ["LOCALAPPDATA"] = str(directory)
    os.environ["CLIMATENOTE_SKIP_STARTUP_REFRESH"] = "1"
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "src"))  # 앱 모듈(B안)
    import database as db
    import security

    if action == "seed":
        if db.DB_FILE.exists():
            raise ValueError("새 합성 데이터 폴더만 초기화할 수 있습니다.")
        from schedule_rules import ScheduleOptions

        db.migrate()
        db.upgrade_privacy_pin()  # 현재 버전 기존 데이터 시나리오는 승격이 끝난 상태로 시작.
        today = date.today()
        day = today.isoformat()
        for color, _ in db.SCHEDULE_COLORS:
            db.add_schedule(day, "하네스 합성 일정 " + color, color)
        # 세부 설정 일정(v4.1). 알림은 검사 중에 울려 처리 시각을 쓰지 않도록 한 달 뒤로 둔다.
        db.add_schedule((today + timedelta(days=30)).isoformat(), "하네스 시각·알림 일정",
                        options=ScheduleOptions(start_time="09:30", alarm_before=10))
        db.add_schedule(day, "하네스 기간 일정",
                        options=ScheduleOptions(end_date=(today + timedelta(days=2)).isoformat()))
        series = db.add_schedule(day, "하네스 반복 일정", options=ScheduleOptions(
            repeat_rule="weekly", repeat_until=(today + timedelta(weeks=8)).isoformat(),
            repeat_skip=((today + timedelta(weeks=1)).isoformat(),)))
        db.update_schedule_occurrence(series, (today + timedelta(weeks=2)).isoformat(),
                                      "하네스 수정 회차", "#4CC9F0", options=ScheduleOptions(start_time="14:00"))
        db.save_memo(day, "하네스 합성 메모")
        # 닫힌 스티키로 둔다. 열린 스티키는 앱이 시작 뒤 창 크기를 5mm 격자에 맞춰 다시 저장하므로
        # (300×400→306×396 등, v4.0부터 같은 동작) '기존 데이터 불변' 비교가 시점에 따라 흔들린다.
        kept = db.create_sticky_note()
        db.update_sticky_note(kept, content="하네스 닫힌 스티키", is_open=0)
        trashed = db.create_sticky_note()
        db.update_sticky_note(trashed, content="하네스 휴지통 스티키")
        db.trash_sticky_note(trashed)
        db.create_dday_widget("하네스 D-Day", "2027-01-01")
        focus = db.create_focus_widget("하네스 집중 목표")
        db.create_focus_session(focus, "하네스 집중 기록", "25/5", 25, 5,
                                day + " 09:00:00", day + " 09:25:00", 1500, True)
        db.update_shortcut(1, "하네스 폴더", str(directory))
        db.save_setting(db.SETTING_KEEP_ON_SHOW_DESKTOP, "0")
        db.save_setting(db.SETTING_CALENDAR_SCALE, "compact")
        db.save_setting(db.SETTING_SHOW_SIDEBAR, "0")
        db.save_schedule_palette(("#FF9F68", "#80CFA9", "#B197FC"))
        result = _dataset_snapshot(db, security)
    elif action == "corrupt":
        # 시작 차단 때 이미 존재하던 정상 보호본도 불변인지 검사한다.
        db.backup_before_operation("import")
        # 합성 DB의 salt만 손상. 원본 사용자 데이터 입력 경로는 제공하지 않는다.
        with open(security.SALT_FILE, "wb") as stream:
            stream.write(b"x" * 32)
        # backup 검증이 채운 캐시를 비워 손상된 디스크 salt로 다시 검사한다.
        security._fernet_cache = None
        security._legacy_fernet_cache = None
        result = {"code": db.inspect_startup_data_health().code}
    elif action in ("seed_v17", "seed_v18"):
        if db.DB_FILE.exists():
            raise ValueError("새 합성 데이터 폴더만 초기화할 수 있습니다.")
        db.DB_FILE.parent.mkdir(parents=True, exist_ok=True)
        day = date.today().isoformat()
        stamp = day + " 09:00:00"
        # _connection은 마이그레이션하지 않는다. v17 틀 그대로 user_version 17을 만든다.
        with db._connection(enable_wal=False) as conn:
            with open(V17_FIXTURE, encoding="utf-8") as fixture:
                conn.executescript(fixture.read())
            for color, _ in db.SCHEDULE_COLORS:
                conn.execute(
                    "INSERT INTO schedules (date, content, created_at, color) VALUES (?, ?, ?, ?)",
                    (day, security.encrypt("v17 합성 일정 " + color), stamp, color))
            conn.execute("INSERT INTO memos (date, content, updated_at) VALUES (?, ?, ?)",
                         (day, security.encrypt("v17 합성 메모"), stamp))
            # 닫힌 스티키로 둔다. 열린 스티키는 앱이 창 크기를 5mm 격자에 맞춰(300×400→306×396 등)
            # 저장하는 기존 동작이 있어, 실행 시간에 따라 값 비교가 흔들린다(v4.0부터 같은 동작).
            conn.execute("INSERT INTO sticky_notes (content, is_open) VALUES (?, 0)",
                         (security.encrypt("v17 스티키"),))
            # 나머지 세 표도 값이 있어야 해시가 손상을 잡는다. 같은 이유로 위젯은 닫힌 채로 둔다.
            conn.execute("INSERT INTO dday_widgets (name, target_date, is_open) VALUES (?, ?, 0)",
                         (security.encrypt("v17 D-Day"), "2027-01-01"))
            conn.execute(
                "INSERT INTO focus_widgets (goal, is_open, created_at) VALUES (?, 0, ?)",
                (security.encrypt("v17 집중 목표"), stamp))
            conn.execute(
                "INSERT INTO focus_sessions (widget_id, goal, started_at, ended_at, "
                "elapsed_seconds, completed, created_at) VALUES (1, ?, ?, ?, 1500, 1, ?)",
                (security.encrypt("v17 집중 기록"), stamp, day + " 09:25:00", stamp))
            conn.execute("PRAGMA user_version = 17")
            if action == "seed_v18":
                for _, statement in db.SCHEDULE_V18_COLUMNS:
                    conn.execute(statement)
                # 본문 외에도 v18의 시간·반복·알림 원문을 보존하는지 검사한다.
                future = date.today() + timedelta(days=30)
                conn.execute("UPDATE schedules SET date=?, start_time='14:30', repeat_rule='weekly', "
                             "repeat_until=?, repeat_skip=?, alarm_before=30 WHERE id=1",
                             (future.isoformat(), (future + timedelta(weeks=8)).isoformat(),
                              (future + timedelta(weeks=1)).isoformat()))
                conn.execute("PRAGMA user_version = 18")
            conn.commit()
        result = _original_columns_snapshot(db.DB_FILE, from_version=18 if action == "seed_v18" else 17)
        result["salt_sha256"] = file_hash(security.SALT_FILE)
    elif action == "upgrade_source":
        # EXE 없이 같은 시작 경로를 소스로 실행한다(검사 도구 자체 시험용).
        import main as app_main
        app_main._initialize_database()
        result = {"ok": True}
    elif action in ("inspect_upgrade", "inspect_upgrade_v18"):
        from_version = 18 if action == "inspect_upgrade_v18" else 17
        health = db.inspect_startup_data_health()
        if not health.ok:
            raise ValueError(f"업그레이드 뒤 데이터 건강 검사 실패: {health.code}")
        if health.version != db.CURRENT_SCHEMA_VERSION:
            raise ValueError("업그레이드 뒤 DB 버전이 최신이 아닙니다.")
        snapshot = db.APP_DIR / "backups" / f"calendar_pre_v{db.CURRENT_SCHEMA_VERSION}_v{from_version}.db"
        if not snapshot.is_file():
            raise ValueError("마이그레이션 전 스냅샷이 없습니다.")
        with closing(sqlite3.connect(f"{snapshot.as_uri()}?mode=ro", uri=True)) as original:
            previous_pin = original.execute(
                "SELECT value FROM app_settings WHERE key='privacy_pin'").fetchone()[0]
        stored_pin = db.get_setting(db.SETTING_PRIVACY_PIN)
        if security.is_legacy_privacy_pin(stored_pin) or not security.verify_privacy_pin(previous_pin, stored_pin):
            raise ValueError("기존 PIN의 검증값 승격을 확인하지 못했습니다.")
        # 검증한 PIN 값만 이전 값으로 정규화한다. 나머지 모든 열/설정은 원문 해시 대조.
        result = _original_columns_snapshot(db.DB_FILE, privacy_pin=previous_pin, from_version=from_version)
        result["privacy_pin_upgraded"] = True
        if result["version"] != db.CURRENT_SCHEMA_VERSION:
            raise ValueError("업그레이드 뒤 DB 버전이 최신이 아닙니다.")
        with db._connection(read_only=True, enable_wal=False) as conn:
            result["integrity"] = [row[0] for row in conn.execute("PRAGMA integrity_check")]
            conditions = "series_id IS NOT NULL OR original_date != ''"
            if from_version == 17:
                conditions += (" OR start_time != '' OR end_date != '' OR repeat_rule != '' "
                               "OR repeat_until != '' OR repeat_skip != '' OR alarm_before IS NOT NULL")
            changed = conn.execute("SELECT COUNT(*) FROM schedules WHERE " + conditions).fetchone()[0]
        if changed:
            raise ValueError("업그레이드 뒤 새 칸이 기본값이 아닙니다.")
        result["pre_snapshot"] = _original_columns_snapshot(snapshot, from_version=from_version)
        result["salt_sha256"] = file_hash(security.SALT_FILE)
        log = db.APP_DIR / "error.log"
        result["error_log_bytes"] = log.stat().st_size if log.exists() else 0
    elif action == "enable_internet_access":
        db.save_setting(db.SETTING_INTERNET_ACCESS, "1")
        result = {"internet_access": db.get_setting(db.SETTING_INTERNET_ACCESS, "")}
    elif action == "inspect":
        health = db.inspect_startup_data_health()
        if not health.ok:
            raise ValueError(f"실행 후 데이터 건강 검사 실패: {health.code}")
        result = _dataset_snapshot(db, security)
        result["salt_bytes"] = security.SALT_FILE.stat().st_size
        result["calendar_scale"] = db.get_setting(db.SETTING_CALENDAR_SCALE)
        if result["salt_bytes"] != 32:
            raise ValueError("salt 크기가 32바이트가 아닙니다.")
        if result["version"] != db.CURRENT_SCHEMA_VERSION or result["integrity"] != ["ok"]:
            raise ValueError("DB 버전 또는 무결성 불일치")
        bundles = sorted((db.APP_DIR / "backups").glob("*.cnbak"))
        result["backups"] = {p.name: db.validate_backup_bundle(p)["app_version"] for p in bundles}
        if not any(p.name.startswith("calendar_auto_") for p in bundles):
            raise ValueError("검증 가능한 일일 백업이 없습니다.")
        log = db.APP_DIR / "error.log"
        result["error_log_bytes"] = log.stat().st_size if log.exists() else 0
        if result["error_log_bytes"]:
            raise ValueError("격리 실행 오류 로그가 비어 있지 않습니다.")
    else:
        raise ValueError(f"지원하지 않는 데이터 작업: {action}")
    write_json(result_path, result)


V18_COLUMNS = ("start_time", "end_date", "repeat_rule", "repeat_until", "repeat_skip", "alarm_before")
V17_FIXTURE = ROOT / "tests" / "fixtures" / "schema_v17.sql"


def _original_columns_snapshot(path, *, privacy_pin=None, from_version=17):
    """업그레이드 전 버전에 존재하는 모든 열의 원문 해시와 user_version."""
    boundary = inside(ROOT / "output" / "harness", ROOT)
    resolved = inside(path, boundary)
    excluded = ("series_id", "original_date") + (V18_COLUMNS if from_version == 17 else ())
    # 상위 프로세스(리허설)도 부르므로 database를 import하지 않고 직접 읽기 전용으로 연다.
    conn = sqlite3.connect(f"{resolved.as_uri()}?mode=ro", uri=True)
    try:
        tables = [row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
        hashes = {}
        for table in tables:  # 표·열 이름은 sqlite_master·table_info에서만 온다.
            columns = [row[1] for row in conn.execute(f"PRAGMA table_info({table})")
                       if row[1] not in excluded]
            rows = conn.execute(f"SELECT {', '.join(columns)} FROM {table} ORDER BY rowid").fetchall()
            if table == "app_settings" and privacy_pin is not None:
                key_index, value_index = columns.index("key"), columns.index("value")
                rows = [tuple(privacy_pin if row[key_index] == "privacy_pin" and i == value_index else value
                              for i, value in enumerate(row)) for row in rows]
            hashes[table] = hashlib.sha256(
                json.dumps(rows, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()
        version = conn.execute("PRAGMA user_version").fetchone()[0]
    finally:
        conn.close()
    return {"tables": hashes, "version": version}


def _check_upgrade(seeded, after):
    """업그레이드 뒤 값·스냅샷·salt·무결성·오류 로그가 시작 전과 같은지 검사한다."""
    if after["tables"] != seeded["tables"]:
        raise ValueError("업그레이드가 기존 값을 바꿨습니다.")
    if after.get("privacy_pin_upgraded") is not True:
        raise ValueError("기존 PIN의 검증값 승격을 확인하지 못했습니다.")
    if after["pre_snapshot"] != {"tables": seeded["tables"], "version": seeded["version"]}:
        raise ValueError("마이그레이션 전 스냅샷이 원본과 다릅니다.")
    if after["salt_sha256"] != seeded["salt_sha256"]:
        raise ValueError("업그레이드가 salt를 바꿨습니다.")
    if after["integrity"] != ["ok"]:
        raise ValueError("업그레이드 뒤 DB 무결성 검사가 통과하지 못했습니다.")
    if after["error_log_bytes"]:
        raise ValueError("업그레이드 뒤 오류 로그가 비어 있지 않습니다.")


def protected_hashes(data_root):
    """시작 차단 시 DB/salt/기존 백업이 그대로인지 확인한다."""
    folder = data_root / "MyDesktopCalendar"
    paths = [folder / "calendar.db", folder / ".salt"]
    paths.extend(sorted((folder / "backups").glob("*")))
    return {path.relative_to(folder).as_posix(): file_hash(path) for path in paths if path.is_file()}


class _RefusingProxy(http.server.BaseHTTPRequestHandler):
    """HTTPS 터널 요청(CONNECT)을 기록하고 407로 거절한다. 어디에도 연결하지 않는다."""

    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):
        pass

    def do_CONNECT(self):
        self.server.seen.append(self.path)
        self.send_response(407)
        self.send_header("Proxy-Authenticate", 'Basic realm="smoke"')
        self.send_header("Content-Length", "0")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True


@contextmanager
def refusing_proxy():
    """이 검사 프로세스 안의 로컬 프록시(127.0.0.1의 빈 포트). 받은 터널 대상은 server.seen에 쌓인다."""
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _RefusingProxy)
    server.daemon_threads = True
    server.seen = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


def update_check_scenario(exe, run_dir, *, live=False):
    """스위치를 켠 EXE가 실제로 새 버전을 확인하는지 error.log로 본다.

    기본: 터널 요청에 407로 답하는 로컬 프록시를 주면 약 60초 뒤 'http-407'이 기록되고, 프록시는 앱의
    고정 호스트로 가는 터널 요청을 받아야 한다(프록시 읽기와 WinHTTP 통신 층이 EXE에서 실제로 왕복한다는
    근거. EXE에는 Python용 OpenSSL이 없다). 통신 층이 EXE에서 깨지면 'connection'이 남아 실패한다.
    live: 프록시를 건드리지 않고 기록되는 실패가 없어야 한다. 기본 시나리오와 함께 보면 TLS까지 성공했다는 근거다.
    """
    folder = run_dir / "smoke" / ("update_check_live" if live else "update_check")
    folder.mkdir(parents=True)
    data_root = folder / "appdata"
    data_root.mkdir()
    data_step("seed", data_root, folder / "before.json")
    data_step("enable_internet_access", data_root, folder / "enabled.json")
    env = data_env(data_root)
    marker = UPDATE_CHECK_FAILED if live else f"{UPDATE_CHECK_FAILED}: {UPDATE_CHECK_REFUSED}"
    log = data_root / "MyDesktopCalendar" / "error.log"
    command = [sys.executable, str(Path(__file__).resolve()), "_launch", str(exe)]
    found, requests = "", []
    with ExitStack() as stack:
        proxy = None
        if not live:
            proxy = stack.enter_context(refusing_proxy())
            env["HTTPS_PROXY"] = f"http://127.0.0.1:{proxy.server_address[1]}"
            env.pop("NO_PROXY", None)
        with managed_launch(command, env, folder / "exe.log") as (_job, process):
            deadline = time.monotonic() + (UPDATE_CHECK_LIVE_SECONDS if live else UPDATE_CHECK_WAIT_SECONDS)
            while not found and time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError(f"update_check: 시간 전에 EXE 종료 ({process.returncode})")
                found = next((line for line in (log.read_text(encoding="utf-8").splitlines() if log.is_file() else [])
                              if marker in line), "")
                time.sleep(0.2)
        if proxy is not None:
            requests = list(proxy.seen)
    if live and found:
        raise RuntimeError(f"update_check: 실제 확인 실패 기록: {found}")
    if not live and not found:
        raise TimeoutError(f"update_check: {marker} 기록이 없습니다.")
    if not live and UPDATE_CHECK_TUNNEL not in requests:
        raise RuntimeError(f"update_check: 프록시가 {UPDATE_CHECK_TUNNEL} 터널 요청을 받지 못했습니다: {requests}")
    return {"status": "passed", "live": live, "log_line": found, "proxy_requests": requests}


def _uia(script, action, name, pid):
    """앱 창의 접근성 트리로 버튼을 누르거나 글자를 읽는다. 마우스를 움직이지 않는다."""
    done = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), action, name, str(pid)],
                          capture_output=True, timeout=60, check=False)
    return done.stdout.decode("utf-8", "replace").strip()


def _wait_for(find, seconds, every=0.3):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        found = find()
        if found:
            return found
        time.sleep(every)
    return None


def _drag(hwnd, origin, start, end):
    """고르기 화면에 마우스 메시지를 직접 보낸다. 실제 커서는 움직이지 않는다."""
    user = ctypes.WinDLL("user32", use_last_error=True)
    user.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
    user.PostMessageW.restype = W.BOOL

    def point(x, y):
        return ((y - origin[1]) << 16) | ((x - origin[0]) & 0xFFFF)
    user.PostMessageW(hwnd, 0x0200, 0, point(*start))        # WM_MOUSEMOVE
    user.PostMessageW(hwnd, 0x0201, 1, point(*start))        # WM_LBUTTONDOWN
    for step in range(1, 6):
        user.PostMessageW(hwnd, 0x0200, 1, point(start[0] + (end[0] - start[0]) * step // 5, start[1] + (end[1] - start[1]) * step // 5))
        time.sleep(0.05)
    user.PostMessageW(hwnd, 0x0202, 0, point(*end))          # WM_LBUTTONUP


def _rect(hwnd):
    user = ctypes.WinDLL("user32", use_last_error=True)
    user.GetWindowRect.argtypes = [W.HWND, ctypes.POINTER(W.RECT)]
    rect = W.RECT()
    if not user.GetWindowRect(hwnd, ctypes.byref(rect)):
        raise ctypes.WinError(ctypes.get_last_error())
    return rect.left, rect.top, rect.right, rect.bottom


def check_screen_text(read):
    """EXE가 읽은 글자에 숫자·단위·번호가 맞게 들어 있는가."""
    if not read.startswith("VALUE:"):
        raise TimeoutError(f"screen_text: 결과 글자를 읽지 못했습니다: {read[:80]!r}")
    missing = [word for word in SCREEN_TEXT_MUST if word not in read]
    if missing:
        raise RuntimeError(f"screen_text: {missing} 없음: {read[:200]!r}")
    return read[len("VALUE:"):]


def screen_text_scenario(exe, run_dir):
    """EXE에서 글자 따기를 끝까지 돌린다. 주머니를 열고 시험 창의 글자를 고른 영역으로 읽는다. 선택형 미니앱을 걷어낸 빌드는 건너뛴다."""
    if not (ROOT / "screen_text").is_dir():
        return {"status": "skipped", "reason": "선택형 미니앱을 걷어낸 빌드"}
    ctypes.WinDLL("user32").SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))    # 창 좌표를 실제 픽셀로 받는다
    folder = run_dir / "smoke" / "screen_text"
    folder.mkdir(parents=True)
    data_root = folder / "appdata"
    data_root.mkdir()
    uia = folder / "uia.ps1"
    uia.write_text("\ufeff" + SCREEN_TEXT_UIA, encoding="utf-8")
    sample = folder / "sample_window.py"
    sample.write_text(SCREEN_TEXT_WINDOW, encoding="utf-8")
    command = [sys.executable, str(Path(__file__).resolve()), "_launch", str(exe)]
    shown = None
    with managed_launch(command, data_env(data_root), folder / "exe.log") as (job, process):
        try:
            setup = _wait_for(lambda: next((w for w in windows_in_job(job) if w["title"] == "기후노트 — 처음 설정" and w["responding"]), None), 60)
            if setup is None or process.poll() is not None:
                raise TimeoutError("screen_text: 처음 설정 창이 뜨지 않았습니다.")
            accept_first_run_setup(job, setup)
            main_window = _wait_for(lambda: next((w for w in windows_in_job(job) if w["title"] == "기후노트" and w["width"] >= 350 and w["height"] >= 450 and w["responding"]), None), 60)
            if main_window is None or process.poll() is not None:
                raise TimeoutError("screen_text: 메인 창이 뜨지 않았습니다.")
            time.sleep(2)
            pid = main_window["pid"]
            if _uia(uia, "invoke", "미니앱 주머니", pid) != "invoked":
                raise RuntimeError("screen_text: 미니앱 주머니를 찾지 못했습니다.")
            time.sleep(1)
            if _uia(uia, "invoke", "화면 글자 따기 실행", pid) != "invoked":
                raise RuntimeError("screen_text: 화면 글자 따기 타일을 찾지 못했습니다.")
            time.sleep(1.5)
            shown = subprocess.Popen([sys.executable, str(sample), *map(str, SCREEN_TEXT_AT + SCREEN_TEXT_SIZE), SCREEN_TEXT_SAMPLE], stdout=subprocess.PIPE)
            left, top, right, bottom = _rect(int(shown.stdout.readline().strip()))
            time.sleep(0.6)
            if _uia(uia, "invoke", "영역 고르기", pid) != "invoked":
                raise RuntimeError("screen_text: 영역 고르기 버튼을 찾지 못했습니다.")

            def overlay():
                for window in windows_in_job(job):
                    box = _rect(window["hwnd"])
                    if window["width"] >= 600 and box[0] <= left and right <= box[2] and box[1] <= top and bottom <= box[3]:
                        return window["hwnd"], box
                return None
            found = _wait_for(overlay, 6, 0.1)
            if found is None:
                raise TimeoutError("screen_text: 고르기 화면이 뜨지 않았습니다(잠긴 화면이면 캡처할 수 없다).")
            time.sleep(0.5)
            _drag(found[0], found[1][:2], (left + 4, top + 2), (right - 4, bottom - 2))
            read = _wait_for(lambda: (lambda text: text if len(text) > 12 and text.startswith("VALUE:") else None)(_uia(uia, "text", "", pid)), SCREEN_TEXT_READ_SECONDS, 1)
        finally:
            if shown is not None:
                shown.kill()
                shown.wait(timeout=10)
                shown.stdout.close()
    return {"status": "passed", "read": check_screen_text(read or "")}


MINISTRY_FIGHTER_TITLE = "정부대전 2026 · 기후노트"      # 게임 창 제목(창 모듈의 TITLE + 앱 이름)
MINISTRY_FIGHTER_SECONDS = 6                         # 창이 뜬 뒤 오프닝을 돌리며 지켜보는 시간
MINISTRY_FIGHTER_TILE = "정부대전 2026 실행"            # 주머니 타일 접근 이름(ministry_fighter/app.py)
MINISTRY_FIGHTER_CLOSED_SECONDS = 4                  # 근무시간에 타일을 누른 뒤 게임 창이 뜨지 않는지 지켜보는 시간


def ministry_fighter_closed_now() -> str | None:
    """EXE와 같은 판단(PC 시계·앱 공휴일 자료)으로 지금 근무시간이면 주머니 안내 글, 아니면 None(근무시간 잠금 2026-11-20).

    검사 프로세스에는 앱 모듈 경로(src/)가 없다. 공휴일 자료 src/holidays.py는 표준 라이브러리만 쓰는 자료 파일이라
    다른 이름으로 파일에서 읽는다(앱 데이터 폴더에 손대는 앱 모듈은 부르지 않는다)."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from ministry_fighter import playtime
    spec = importlib.util.spec_from_file_location("_smoke_holiday_data", ROOT / "src" / "holidays.py")
    holiday_data = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(holiday_data)
    return playtime.notice(playtime.status(playtime.now(), holiday_data.is_holiday))


def ministry_fighter_tile_name(notice: str | None) -> str:
    """주머니 타일의 접근 이름. 닫힌 시간이면 끝에 안내 첫 줄을 붙인다(ui_mini_apps.MiniAppsPocket)."""
    return MINISTRY_FIGHTER_TILE if notice is None else f"{MINISTRY_FIGHTER_TILE} ({notice.splitlines()[0]})"


def check_ministry_fighter_log(data_root) -> int:
    """합성 데이터 폴더의 오류 기록(error.log)에 정부대전 줄이 있으면 RuntimeError. 본 기록 파일 수를 돌려준다."""
    logs = sorted(Path(data_root).rglob("error.log*"))
    for log in logs:
        text = log.read_text(encoding="utf-8", errors="replace")
        if "정부대전" in text or "ministry_fighter" in text:
            raise RuntimeError(f"ministry_fighter: 오류 기록에 정부대전 줄이 있습니다: {log.name}")
    return len(logs)


def write_quiet_ministry_fighter_save(data_root) -> Path:
    """합성 데이터 폴더의 정부대전 저장에 음악·효과음 끔을 쓴다(EXE 시나리오가 소리를 내지 않게, 음악 설계 11절). 쓴 폴더를 돌려준다.

    EXE 안의 numpy·곡 파일은 게임 창이 처음 열릴 때 startup_check가 오류 기록으로 확인한다(check_ministry_fighter_log).
    검사 프로세스는 앱 모듈 경로(src/)가 없으므로 표준 라이브러리만 쓰는 savefile만 읽고, 내용은 progress.to_dict
    (Progress(music=False, sfx=False))와 같은 모양으로 적는다(tests/test_release_smoke.py가 둘이 같은지 본다)."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from ministry_fighter import savefile
    folder = Path(data_root) / "MyDesktopCalendar" / savefile.SUBFOLDER
    folder.mkdir(parents=True, exist_ok=True)
    savefile.write(folder, quiet_ministry_fighter_progress())
    return folder


def quiet_ministry_fighter_progress() -> dict:
    """음악·효과음 끈 새 진행(progress.to_dict(Progress(music=False, sfx=False), 연도판))."""
    years = [int(path.name) for path in (ROOT / "ministry_fighter" / "data").iterdir() if path.name.isdigit()]
    return {"edition": max(years), "level": "normal", "home": None, "endings": [], "bosses_open": False,
            "unlock_notice": False, "music": False, "sfx": False, "tournament": None,
            "keys": {"up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27, "main_light": 0x5A, "main_heavy": 0x58,
                     "sub_light": 0x41, "sub_heavy": 0x53}}             # 기본 조작키(keymap.DEFAULT, 2026-11-27)


def ministry_fighter_scenario(exe, run_dir):
    """EXE에서 주머니의 정부대전 타일을 눌러 게임 창이 뜨고 오프닝이 도는 동안 멈추지 않는지 본다. 게임을 걷어낸
    빌드는 건너뛴다. 끝나면 오류 기록에 정부대전 줄이 없어야 한다(자료·글꼴·그림을 EXE에서 읽지 못하면 남는다).

    근무시간(평일 09~12·13~18시, 2026-11-20 잠금)에는 게임 창을 열 수 없다: 회색 타일을 눌러도 게임 창이 뜨지 않고
    앱이 살아 있는지 본다(mode "work_hours"). 게임 창이 EXE에서 뜨는지는 점심·퇴근 뒤·주말에 돌린 release만 본다."""
    if not (ROOT / "ministry_fighter").is_dir():
        return {"status": "skipped", "reason": "선택형 미니게임을 걷어낸 빌드"}
    folder = run_dir / "smoke" / "ministry_fighter"
    folder.mkdir(parents=True)
    data_root = folder / "appdata"
    data_root.mkdir()
    uia = folder / "uia.ps1"
    uia.write_text("\ufeff" + SCREEN_TEXT_UIA, encoding="utf-8")
    command = [sys.executable, str(Path(__file__).resolve()), "_launch", str(exe)]
    with managed_launch(command, data_env(data_root), folder / "exe.log") as (job, process):
        setup = _wait_for(lambda: next((w for w in windows_in_job(job) if w["title"] == "기후노트 — 처음 설정" and w["responding"]), None), 60)
        if setup is None or process.poll() is not None:
            raise TimeoutError("ministry_fighter: 처음 설정 창이 뜨지 않았습니다.")
        accept_first_run_setup(job, setup)
        main_window = _wait_for(lambda: next((w for w in windows_in_job(job) if w["title"] == "기후노트" and w["width"] >= 350 and w["height"] >= 450 and w["responding"]), None), 60)
        if main_window is None or process.poll() is not None:
            raise TimeoutError("ministry_fighter: 메인 창이 뜨지 않았습니다.")
        write_quiet_ministry_fighter_save(data_root)       # 첫 설정 뒤·게임 창 전: 소리 없이 검사한다
        time.sleep(2)
        pid = main_window["pid"]
        if _uia(uia, "invoke", "미니앱 주머니", pid) != "invoked":
            raise RuntimeError("ministry_fighter: 미니앱 주머니를 찾지 못했습니다.")
        time.sleep(1)
        notice = ministry_fighter_closed_now()
        if _uia(uia, "invoke", ministry_fighter_tile_name(notice), pid) != "invoked":
            raise RuntimeError("ministry_fighter: 정부대전 타일을 찾지 못했습니다(근무시간 경계 시각이었다면 다시 돌린다).")
        if notice is not None:
            time.sleep(MINISTRY_FIGHTER_CLOSED_SECONDS)
            if process.poll() is not None or any(w["title"] == MINISTRY_FIGHTER_TITLE for w in windows_in_job(job)):
                raise RuntimeError("ministry_fighter: 근무시간인데 게임 창이 떴거나 앱이 끝났습니다.")
            logs = check_ministry_fighter_log(data_root)
            return {"status": "passed", "mode": "work_hours", "window": None, "error_logs": logs}
        game = _wait_for(lambda: next((w for w in windows_in_job(job) if w["title"] == MINISTRY_FIGHTER_TITLE), None), 20)
        if game is None:
            raise TimeoutError("ministry_fighter: 게임 창이 뜨지 않았습니다.")
        time.sleep(MINISTRY_FIGHTER_SECONDS)
        still = next((w for w in windows_in_job(job) if w["title"] == MINISTRY_FIGHTER_TITLE), None)
        if still is None or not still["responding"] or process.poll() is not None:
            raise RuntimeError("ministry_fighter: 게임 창이 오프닝 도중 멈추거나 사라졌습니다.")
        size = (still["width"], still["height"])
    logs = check_ministry_fighter_log(data_root)
    return {"status": "passed", "mode": "open", "window": size, "error_logs": logs}


def scenario(exe, run_dir, name):
    if name == "update_check":
        return update_check_scenario(exe, run_dir)
    if name == "screen_text":
        return screen_text_scenario(exe, run_dir)
    if name == "ministry_fighter":
        return ministry_fighter_scenario(exe, run_dir)
    folder = run_dir / "smoke" / name
    folder.mkdir(parents=True)  # 기존 시나리오 폴더는 재사용하지 않는다.
    data_root = folder / "appdata"
    data_root.mkdir()
    before = None
    upgrading = name in ("upgrade", "upgrade_v18")
    if upgrading:
        before = data_step("seed_v18" if name == "upgrade_v18" else "seed_v17", data_root, folder / "before.json")
    elif name != "fresh":
        before = data_step("seed", data_root, folder / "before.json")
        _check_seed_options(before)
    if name == "blocked":
        data_step("corrupt", data_root, folder / "corrupt.json")
        before = protected_hashes(data_root)
    expected_error = "데이터 보호를 위해 실행을 중단했습니다"
    command = [sys.executable, str(Path(__file__).resolve()), "_launch", str(exe)]
    observed = []
    ready = False
    setup_seen = False
    with managed_launch(command, data_env(data_root), folder / "exe.log") as (job, process):
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"{name}: 창 준비 전 EXE 종료 ({process.returncode})")
            observed = windows_in_job(job)
            setup = [w for w in observed if w["title"] == "기후노트 — 처음 설정" and w["responding"]]
            if setup:
                if name != "fresh":
                    raise RuntimeError(f"{name}: 기존 데이터에 최초 설정이 표시됐습니다.")
                if not setup_seen:
                    app_dir = data_root / "MyDesktopCalendar"
                    if any((app_dir / p).exists() for p in ("calendar.db", ".salt", "backups")):
                        raise RuntimeError("최초 크기 선택 전에 DB/salt/백업이 생성됐습니다.")
                    accept_first_run_setup(job, setup[0])
                    setup_seen = True
            errors = [w for w in observed if w["title"] == expected_error and w["responding"]]
            notices = [w for w in observed if w["title"] == UPGRADE_NOTICE_TITLE and w["responding"]]
            if notices and not upgrading:
                raise RuntimeError(f"{name}: 업그레이드가 아닌데 업데이트 안내창이 표시됐습니다.")
            app_windows = [w for w in observed if w["width"] >= 350 and w["height"] >= 450
                           and w["responding"] and w["title"] not in
                           (expected_error, "기후노트 — 처음 설정", UPGRADE_NOTICE_TITLE)]
            if name == "blocked":
                ready = bool(errors) and not app_windows
            else:
                if errors:
                    raise RuntimeError(f"{name}: 정상 데이터로 시작이 차단됐습니다.")
                ready = bool(app_windows) and any(
                    (data_root / "MyDesktopCalendar" / "backups").glob("calendar_auto_*.cnbak")
                ) and (not upgrading or bool(notices))
            if ready:
                break
            time.sleep(0.2)
        if not ready:
            raise TimeoutError(f"{name}: 창/백업 준비 시간 초과. 관측 창={observed}")
        if not upgrading:
            # 안내창은 본 창을 띄우고 0.8초 뒤에 열리므로, 준비된 뒤에도 그보다 길게 지켜봐야
            # '업그레이드가 아닌 실행에서 안내창이 뜨면 실패'가 실제로 걸린다.
            settle = time.monotonic() + NOTICE_SETTLE_SECONDS
            while time.monotonic() < settle:
                if any(w["title"] == UPGRADE_NOTICE_TITLE for w in windows_in_job(job)):
                    raise RuntimeError(f"{name}: 업그레이드가 아닌데 업데이트 안내창이 표시됐습니다.")
                time.sleep(0.2)
    result = {"status": "passed", "windows": observed, "cleanup": "job_close_forced",
              "graceful_quit_verified": False, "first_run_setup_seen": setup_seen}
    if name == "blocked":
        after = protected_hashes(data_root)
        if before != after:
            raise ValueError("시작 차단 후 원본 DB/salt/백업이 변경됐습니다.")
        result["preserved"] = after
    else:
        if upgrading:
            after = data_step("inspect_upgrade_v18" if name == "upgrade_v18" else "inspect_upgrade",
                              data_root, folder / "after.json")
            _check_upgrade(before, after)
            result["data"] = after
            return result
        after = data_step("inspect", data_root, folder / "after.json")
        if name == "fresh" and (not setup_seen or after["calendar_scale"] != "compact"):
            raise ValueError("최초 설정 표시/선택한 크기 저장을 확인하지 못했습니다.")
        if before is not None:
            _check_existing(before, after)
        result["data"] = after
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True)
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--live-update-check", action="store_true",
                        help="실제 인터넷으로 새 버전 확인 시나리오 하나만 돌린다(release에는 포함하지 않는다).")
    args = parser.parse_args(argv)
    exe, directory = validate_paths(args.exe, args.run_dir)
    if args.live_update_check:
        try:
            result = update_check_scenario(exe, directory, live=True)
        except (OSError, ValueError, RuntimeError, sqlite3.Error, subprocess.SubprocessError) as exc:
            print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
        write_json(directory / "smoke" / "update_check_live" / "result.json", result)
        print(json.dumps(result, ensure_ascii=False), flush=True)
        return 0
    report = {"status": "running", "exe_sha256": file_hash(exe), "scenarios": {}}
    write_json(directory / "smoke.json", report)
    try:
        for name in SCENARIOS:
            print(f"[smoke] {name}", flush=True)
            report["scenarios"][name] = {"status": "running"}
            write_json(directory / "smoke.json", report)
            started = time.monotonic()
            report["scenarios"][name] = scenario(exe, directory, name)
            report["scenarios"][name]["seconds"] = round(time.monotonic() - started, 3)
            write_json(directory / "smoke.json", report)
        report["status"] = "passed"
        return 0
    except (OSError, ValueError, RuntimeError, sqlite3.Error, subprocess.SubprocessError) as exc:
        report["status"] = "failed"
        report["error"] = f"{type(exc).__name__}: {exc}"
        report["scenarios"][name] = {"status": "failed", "error": report["error"]}
        print(report["error"], file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        report["status"] = "interrupted"
        report["error"] = "사용자가 EXE 검사를 중단했습니다."
        report["scenarios"][name] = {"status": "interrupted"}
        return 130
    finally:
        write_json(directory / "smoke.json", report)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "_launch":
        if sys.stdin.buffer.readline() != b"GO\n":
            raise SystemExit(2)
        with subprocess.Popen(sys.argv[2:], cwd=ROOT, env=os.environ.copy(), shell=False) as child:
            raise SystemExit(child.wait())
    elif len(sys.argv) > 1 and sys.argv[1] == "_data":
        _data_worker(sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]))
    else:
        raise SystemExit(main())
