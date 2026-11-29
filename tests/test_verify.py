"""개발 하네스의 실패 전파·격리·증거 기록 계약. 전체 검사 재귀 호출 없음."""

import os
from pathlib import Path
import subprocess
import sys
import urllib.error
import uuid
from types import SimpleNamespace

import pytest

import fetch_data
from tools import verify

# runner fixture가 바꾸기 전의 실제 공휴일 단계
REAL_HOLIDAY_STEP = verify.refresh_holidays_step


def test_junit_entity_rejection_preserves_report(tmp_path):
    from defusedxml import DefusedXmlException
    path = tmp_path / "pytest.xml"
    source = ('<!DOCTYPE testsuite [<!ENTITY a "synthetic">]>'
              '<testsuite><testcase name="&a;"/></testsuite>')
    path.write_text(source, encoding="utf-8")
    with pytest.raises(DefusedXmlException):
        verify.junit_result(path)
    assert path.read_text(encoding="utf-8") == source


@pytest.fixture
def runner(tmp_path, monkeypatch):
    directory = tmp_path / "run"
    directory.mkdir()
    monkeypatch.setattr(verify, "create_run_dir", lambda: directory)
    monkeypatch.setattr(verify, "isolated_env", lambda _: os.environ.copy())
    monkeypatch.setattr(verify, "doctor", lambda: {"errors": []})
    monkeypatch.setattr(verify, "source_snapshot", lambda: {"head": "test", "files": {"a.py": "abc"}})
    # 기존 release 시험이 네트워크를 타지 않게 공휴일 단계는 건너뛴다.
    monkeypatch.setattr(verify, "refresh_holidays_step", lambda run_dir, report: None)
    monkeypatch.setattr(verify, "root_dist_snapshot", lambda: {})
    return directory


def test_root_dist_observation_detects_removal_without_touching_other_files(tmp_path, monkeypatch):
    monkeypatch.setattr(verify, "ROOT", tmp_path)
    folder = tmp_path / "dist"
    folder.mkdir()
    kept = folder / "old.exe"
    kept.write_bytes(b"synthetic executable")
    report = {}
    verify.record_root_dist(report, "before")
    assert kept.read_bytes() == b"synthetic executable"
    # 시험이 소유한 파일 하나만 지워 소실 검출을 검사한다.
    kept.unlink()
    with pytest.raises(verify.VerificationFailure, match="소실"):
        verify.record_root_dist(report, "after_build")
    assert report["root_dist"][-1]["changed"] == ["old.exe"]


def mini_pytest(tmp_path, code):
    test = tmp_path / "test_mini.py"
    config = tmp_path / "pytest.ini"
    verify.atomic_text(test, code)
    verify.atomic_text(config, "[pytest]\n")
    return lambda _profile, _extra, run: [
        sys.executable, "-m", "pytest", "-c", str(config), str(test), "-q",
        "--junitxml", str(run / "pytest.xml"), "--basetemp", str(run / "tmp"),
        "-o", f"cache_dir={run / 'cache'}",
    ]


@pytest.mark.parametrize("source,expected", [
    ("def test_ok():\n    assert True\n", 0),
    ("def test_bad():\n    assert False\n", 1),
    ("raise ValueError('collection failed')\n", 2),
    ("# no tests\n", 2),
    ("import pytest\n@pytest.mark.skip(reason='not run')\ndef test_skip():\n    pass\n", 2),
])
def test_real_subprocess_results_are_not_false_green(runner, tmp_path, monkeypatch, source, expected):
    monkeypatch.setattr(verify, "pytest_command", mini_pytest(tmp_path, source))
    assert verify.execute("full") == expected
    report = verify.read_json(runner / "result.json")
    assert report["exit_code"] == expected
    assert report["status"] == ("passed" if expected == 0 else "failed")
    assert report["steps"][0]["command"][0] == sys.executable
    assert (runner / "pytest.log").is_file()
    assert report["release_decision"] == "not_evaluated"
    assert set(report["manual_checks"].values()) == {"pending"}


def test_release_does_not_build_after_failed_tests(runner, tmp_path, monkeypatch):
    monkeypatch.setattr(verify, "pytest_command", mini_pytest(tmp_path, "def test_bad():\n    assert False\n"))
    assert verify.execute("release") == 1
    assert [s["name"] for s in verify.read_json(runner / "result.json")["steps"]] == ["pytest"]


def test_doctor_mismatch_stops_before_subprocess(runner, monkeypatch):
    monkeypatch.setattr(verify, "doctor", lambda: {"errors": ["dependency drift"]})
    assert verify.execute("full") == 2
    report = verify.read_json(runner / "result.json")
    assert report["steps"] == []
    assert "dependency drift" in report["error"]


@pytest.mark.parametrize("installed", [None, "0.0.0"])
def test_doctor_detects_dependency_problem_without_importing_it(monkeypatch, installed):
    original = verify.metadata.version

    def version(name):
        if name == "cryptography":
            if installed is None:
                raise verify.metadata.PackageNotFoundError(name)
            return installed
        return original(name)

    monkeypatch.setattr(verify.metadata, "version", version)
    report = verify.doctor()
    assert report["dependencies"]["cryptography"]["actual"] == installed
    assert any("cryptography" in error for error in report["errors"])


def test_doctor_reads_lock_line_with_environment_marker(tmp_path, monkeypatch):
    # lock의 pywin32 줄에는 'Windows에서만 설치' 표시가 붙는다(2026-11-09 push 보안 검사 대응).
    # 표시 뒤를 버전으로 읽으면 설치 버전과 늘 달라 빌드 사전검사가 멈춘다.
    verify.atomic_text(tmp_path / "requirements-lock.txt",
                       'pywin32==311; sys_platform == "win32"\ncryptography==50.0.0\n')
    installed = {"pywin32": "311", "cryptography": "50.0.0"}
    monkeypatch.setattr(verify.metadata, "version", lambda name: installed.get(name, "0"))
    report = verify.doctor(root=tmp_path)
    assert report["dependencies"]["pywin32"] == {"expected": "311", "actual": "311"}
    assert report["dependencies"]["cryptography"] == {"expected": "50.0.0", "actual": "50.0.0"}
    assert not any(error.startswith(("pywin32", "cryptography")) for error in report["errors"])


def test_tool_import_has_no_app_side_effects():
    command = [sys.executable, "-c", (
        "import sys; from tools import verify, smoke_release; "
        "assert not {'security', 'database', 'main'} & set(sys.modules)"
    )]
    subprocess.run(command, cwd=verify.ROOT, check=True, timeout=20, capture_output=True)


def test_ministry_fighter_plan_loads_when_verify_runs_as_a_script(tmp_path):
    # 2026-11-20 release가 빌드 뒤 정부대전 묶음 검사에서 'No module named tools'로 멈췄다.
    # 스크립트(`python tools/verify.py`)로 돌면 sys.path에 저장소 루트가 없고 tools 폴더만 있다. 시험은 패키지로만 불렀다.
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import verify; "
            "print(len(verify._ministry_fighter_data_names(sys.argv[2])))")
    result = subprocess.run([sys.executable, "-c", code, str(verify.ROOT / "tools"), str(verify.ROOT)],
                            cwd=tmp_path, timeout=60, capture_output=True, encoding="utf-8")
    assert result.returncode == 0, result.stderr[-800:]
    assert int(result.stdout.strip()) > 0


def test_input_change_fails_doctor(runner, monkeypatch):
    snapshots = iter(({"files": {"a.py": "old"}}, {"files": {"a.py": "new"}}))
    monkeypatch.setattr(verify, "source_snapshot", lambda: next(snapshots))
    assert verify.execute("doctor") == 1
    assert "inputs_changed" in verify.read_json(runner / "result.json")["error"]


def test_interruption_is_recorded(runner, monkeypatch):
    def interrupted(*_args, **_kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(verify, "run_step", interrupted)
    assert verify.execute("full") == 130
    assert verify.read_json(runner / "result.json")["status"] == "interrupted"


def test_step_timeout_retains_command_and_failure(tmp_path):
    report = {"profile": "full", "status": "running", "steps": []}
    command = [sys.executable, "-c", "import time; time.sleep(30)"]
    with pytest.raises(subprocess.TimeoutExpired):
        verify.run_step("timeout", command, tmp_path, os.environ.copy(), timeout=0.1, report=report)
    assert report["steps"][0]["status"] == "failed"
    assert report["steps"][0]["command"] == command
    assert report["steps"][0]["returncode"] is not None


def test_report_write_failure_is_not_success(runner, monkeypatch):
    def denied(*_args):
        raise PermissionError("report is read-only")

    monkeypatch.setattr(verify, "save_report", denied)
    assert verify.execute("doctor") == 2


def test_final_json_failure_does_not_leave_passed_summary(runner, monkeypatch):
    original = verify.write_json

    def denied_final(path, report):
        if report["status"] == "passed":
            raise PermissionError("final result denied")
        original(path, report)

    monkeypatch.setattr(verify, "write_json", denied_final)
    assert verify.execute("doctor") == 2
    assert verify.read_json(runner / "result.json")["status"] == "running"
    with open(runner / "summary.md", encoding="utf-8") as stream:
        summary = stream.read()
    assert "`failed`" in summary
    assert "`passed`" not in summary


def test_release_artifact_failure_has_exit_one(runner, monkeypatch):
    def step(name, _command, directory, _env, **kwargs):
        record = {"name": name, "status": "passed", "returncode": 0, "log": f"{name}.log"}
        kwargs["report"]["steps"].append(record)
        if name.startswith("pytest"):  # pytest, pytest-no-openssl
            verify.atomic_text(directory / f"{name}.xml", "<testsuite><testcase name='ok'/></testsuite>")
        return record

    # 빌드 명령이 0이어도 이번 EXE가 없으면 산출물 실패다.
    monkeypatch.setattr(verify, "run_step", step)
    assert verify.execute("release") == 1
    assert "EXE" in verify.read_json(runner / "result.json")["error"]


@pytest.mark.parametrize("profile, limit", [("quick", 1800), ("data", 1800), ("full", 3600), ("release", 3600)])
def test_whole_suite_pytest_step_gets_the_longer_limit(profile, limit):
    # 2026-11-20 full의 pytest 단계가 1,746초(정부대전 시험 포함)로 1,800초 한도에 바짝 붙었다.
    # 전체 시험을 도는 full·release만 한도를 늘리고, 묶음이 작은 quick·data는 그대로 둔다.
    assert verify.pytest_limit(profile) == limit


def test_full_passes_the_whole_suite_limit_to_the_pytest_step(runner, monkeypatch):
    limits = {}

    def step(name, _command, directory, _env, **kwargs):
        limits[name] = kwargs.get("timeout")
        record = {"name": name, "status": "passed", "returncode": 0, "log": f"{name}.log"}
        kwargs["report"]["steps"].append(record)
        verify.atomic_text(directory / f"{name}.xml", "<testsuite><testcase name='ok'/></testsuite>")
        return record

    monkeypatch.setattr(verify, "run_step", step)
    assert verify.execute("full") == 0
    assert limits == {"pytest": 3600}


def test_metadata_powershell_uses_its_own_security_module():
    # 이미 설치된 Python EXE로 실제 메타데이터 명령만 검사한다.
    # 기후노트가 아니므로 마지막 버전 비교에서 실패해야 한다.
    with pytest.raises(verify.VerificationFailure, match="버전"):
        verify.artifact_metadata(Path(sys.executable), os.environ.copy())


def test_atomic_report_failure_preserves_previous_file(tmp_path, monkeypatch):
    target = tmp_path / "result.json"
    verify.write_json(target, {"status": "running"})

    def denied(*_args):
        raise PermissionError("replace denied")

    monkeypatch.setattr(verify.os, "replace", denied)
    with pytest.raises(PermissionError):
        verify.write_json(target, {"status": "passed"})
    assert verify.read_json(target) == {"status": "running"}
    assert list(tmp_path.iterdir()) == [target]


def test_runs_are_unique_and_previous_success_is_untouched(tmp_path):
    first, second = verify.create_run_dir(tmp_path), verify.create_run_dir(tmp_path)
    verify.write_json(first / "result.json", {"status": "passed"})
    verify.write_json(second / "result.json", {"status": "failed"})
    assert first != second
    assert verify.read_json(first / "result.json")["status"] == "passed"


@pytest.mark.parametrize("target", ["--collect-only", "../main.py", "main.py", "tests/missing.py", "C:/Windows/test.py"])
def test_extra_test_paths_cannot_escape(target):
    with pytest.raises(ValueError):
        verify.validate_targets([target])


def test_profiles_select_expected_scope(tmp_path):
    quick = verify.pytest_command("quick", ["tests/test_ui_sticky.py"], tmp_path)
    assert "tests/test_ui_sticky.py" in quick
    assert all(target in quick for target in verify.QUICK_TESTS)
    data = verify.pytest_command("data", [], tmp_path)
    assert all(target in data for target in verify.DATA_TESTS)
    assert "tests/test_ui.py" in data  # 저장/소유권 전환 회귀가 이 파일에도 있다.
    for profile in ("full", "release"):
        # 전체 시험은 두 묶음 실행기(tools/pytest_groups.py)가 tests 아래 파일을 모두 나눠 돈다(2026-11-29)
        command = verify.pytest_command(profile, [], tmp_path)
        assert command == [sys.executable, str(verify.ROOT / "tools/pytest_groups.py"), "--run-dir", str(tmp_path)]


def test_project_pytest_settings_keep_only_failed_test_folders(tmp_path):
    # 통과한 시험의 tmp_path가 output/harness에 실행마다 쌓이지 않게 하고(2026-11-27, 274GB), 실패한 것은 남긴다.
    sample = tmp_path / "test_sample.py"
    verify.atomic_text(sample, "def test_ok(tmp_path):\n    (tmp_path / 'ok.bin').write_bytes(b'x')\n\n"
                               "def test_bad(tmp_path):\n    (tmp_path / 'bad.bin').write_bytes(b'x')\n    assert False\n")
    base = tmp_path / "base"
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-c", str(verify.ROOT / "pytest.ini"), "--rootdir", str(tmp_path),
         str(sample), "-q", "-p", "no:cacheprovider", "--basetemp", str(base)],
        cwd=tmp_path, capture_output=True, encoding="utf-8", timeout=120)
    assert "1 failed, 1 passed" in done.stdout, done.stdout + done.stderr
    assert sorted(path.name for path in base.rglob("*.bin")) == ["bad.bin"]


def test_data_tests_include_openssl_free_vectors():
    assert "tests/test_openssl_free.py" in verify.DATA_TESTS
    # 과거에 만든 암호문을 제품 경로로 읽는 고정 벡터도 OpenSSL을 막은 실행에 든다(설계 8절).
    assert "tests/test_crypto_compat.py" in verify.DATA_TESTS


def test_no_openssl_command_runs_data_tests_through_the_blocking_runner(tmp_path):
    command = verify.no_openssl_command(tmp_path)
    assert command[:2] == [sys.executable, str(verify.ROOT / "tools/run_without_openssl.py")]
    assert all(test in command for test in verify.DATA_TESTS)
    assert str(tmp_path / "pytest-no-openssl.xml") in command and "--timeout=120" in command
    assert str(tmp_path / "pytest-tmp-no-openssl") in command  # 첫 pytest 단계와 임시 폴더를 나눠 쓴다


def recording_steps(monkeypatch, failing=()):
    """단계를 실제로 돌리지 않고 이름만 기록한다. pytest 계열은 junit 결과도 남긴다."""
    names = []

    def step(name, _command, directory, _env, **kwargs):
        names.append(name)
        code = 1 if name in failing else 0
        record = {"name": name, "status": "failed" if code else "passed", "returncode": code, "log": f"{name}.log"}
        kwargs["report"]["steps"].append(record)
        if name.startswith("pytest"):
            case = "<testcase name='bad'><failure/></testcase>" if code else "<testcase name='ok'/>"
            verify.atomic_text(directory / f"{name}.xml", f"<testsuite>{case}</testsuite>")
        return record

    monkeypatch.setattr(verify, "run_step", step)
    return names


@pytest.mark.parametrize(("profile", "expected"), [
    ("data", ["pytest", "pytest-no-openssl"]), ("quick", ["pytest"]), ("full", ["pytest"])])
def test_only_data_profiles_repeat_data_tests_without_openssl(runner, monkeypatch, profile, expected):
    names = recording_steps(monkeypatch)
    assert verify.execute(profile) == 0
    assert names == expected
    report = verify.read_json(runner / "result.json")
    assert ("tests_no_openssl" in report) == (len(expected) == 2)
    with open(runner / "summary.md", encoding="utf-8") as stream:
        assert ("OpenSSL 없는 데이터 검사" in stream.read()) == (len(expected) == 2)


def test_release_repeats_data_tests_without_openssl_before_building(runner, monkeypatch):
    names = recording_steps(monkeypatch)
    verify.execute("release")  # EXE가 없어 산출물 검사에서 멈춘다
    assert names[:3] == ["pytest", "pytest-no-openssl", "build"]


@pytest.mark.parametrize("profile", ["data", "release"])
def test_failed_no_openssl_run_fails_the_profile_and_stops_the_build(runner, monkeypatch, profile):
    names = recording_steps(monkeypatch, failing=("pytest-no-openssl",))
    assert verify.execute(profile) == 1
    assert names == ["pytest", "pytest-no-openssl"]
    assert verify.read_json(runner / "result.json")["tests_no_openssl"]["failures"] == 1


def test_source_snapshot_includes_untracked_code_but_not_private_data(tmp_path, monkeypatch):
    (tmp_path / "tools").mkdir()
    verify.atomic_text(tmp_path / "tools/new.py", "# newly added code\n")
    verify.atomic_text(tmp_path / "main.py", "# app\n")

    def git(*args, **_kwargs):
        if args[0] == "ls-files":
            return "main.py\0tools/new.py\0.env\0security/private.md\0output/result.json\0docs/work/note.md\0"
        return "dirty" if args[0] == "status" else "abc"

    monkeypatch.setattr(verify, "git_output", git)
    report = verify.source_snapshot(tmp_path)
    assert set(report["files"]) == {"main.py", "tools/new.py"}
    assert report["dirty"]


# 빌드·검사에 실제로 쓰이지만 예전 확장자/폴더 허용 목록이 놓치던 입력(교차검증 F1).
BUILD_AND_TEST_INPUTS = (
    "screen_text/engine.py", "screen_text/models/rec.onnx", "screen_text/models/MANIFEST.json",
    "screen_text/models/LICENSE", "tests/fixtures/schema_v17.sql",
    "tests/fixtures/crypto_compat_cryptography46.json", "licenses/components.json",
    "licenses/fluentui-system-icons.LICENSE", "LICENSE", "build.bat",
    "tools/screen_text_lab/assets/report.js", "diagnostics/probe.py",
)
# 실행 결과 기록·홍보 작업·비공개 자료는 검사 중에 바뀌어도 입력 변경이 아니다.
NOT_INPUTS = (
    "docs/work/note.md", "docs/superpowers/plans/plan.md", "motion/scene.mp4",
    ".env", "security/private.md", "output/result.json",
)


def test_source_snapshot_detects_content_changes_in_every_build_input(tmp_path, monkeypatch):
    for name in BUILD_AND_TEST_INPUTS + NOT_INPUTS:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        verify.atomic_text(tmp_path / name, "before\n")

    def git(*args, **_kwargs):
        if args[0] == "ls-files":
            return "\0".join(BUILD_AND_TEST_INPUTS + NOT_INPUTS) + "\0"
        return "dirty" if args[0] == "status" else "abc"

    monkeypatch.setattr(verify, "git_output", git)
    before = verify.source_snapshot(tmp_path)
    assert set(before["files"]) == set(BUILD_AND_TEST_INPUTS)
    for name in BUILD_AND_TEST_INPUTS + NOT_INPUTS:
        verify.atomic_text(tmp_path / name, "after\n")
    after = verify.source_snapshot(tmp_path)
    # 이미 dirty인 트리에서도 내용만 바뀐 것을 잡아야 한다.
    assert before["dirty"] == after["dirty"]
    assert [n for n in BUILD_AND_TEST_INPUTS if before["files"][n] == after["files"][n]] == []


def test_real_source_snapshot_covers_bundled_model_fixtures_and_notices():
    files = verify.source_snapshot()["files"]
    for name in ("screen_text/models/rec.onnx", "screen_text/models/det.onnx",
                 "screen_text/models/MANIFEST.json", "screen_text/licenses/components.json",
                 "tests/fixtures/schema_v17.sql", "tests/fixtures/crypto_compat_cryptography46.json",
                 "licenses/components.json", "LICENSE", "build.bat", "build.spec"):
        assert files.get(name), name
    assert not [n for n in files if n.startswith(("docs/work/", "docs/superpowers/", "motion/"))]


def test_test_bootstrap_honors_run_path_before_app_import():
    directory = verify.create_run_dir()
    env = verify.isolated_env(directory)
    script = (
        "import runpy; runpy.run_path('tests/conftest.py'); import security, database; "
        "print('APPDIR=' + str(security.APP_DIR)); "
        "assert database.APP_DIR == security.APP_DIR"
    )
    result = subprocess.run([sys.executable, "-c", script], cwd=verify.ROOT, env=env,
                            check=True, timeout=20, capture_output=True, encoding="utf-8")
    assert f"APPDIR={directory / 'appdata' / 'MyDesktopCalendar'}" in result.stdout


def test_test_bootstrap_rejects_outside_before_creating_it(tmp_path):
    # 하네스로 실행하면 tmp_path 자체도 허용된 output/harness 안이다.
    outside = verify.ROOT / "output" / f"rejected-{uuid.uuid4().hex}"
    env = {**os.environ, "CLIMATENOTE_TEST_APPDATA": str(outside)}
    result = subprocess.run(
        [sys.executable, "-c", "import runpy; runpy.run_path('tests/conftest.py')"],
        cwd=verify.ROOT, env=env, timeout=20, capture_output=True,
    )
    assert result.returncode != 0
    assert not outside.exists()


def test_invalid_option_combination_exits_two():
    with pytest.raises(SystemExit) as exc:
        verify.main(["full", "--tests", "tests/test_ui.py"])
    assert exc.value.code == 2


def test_fixture_cleanup_disposes_only_new_app_windows(qapp, qtbot):
    from conftest import _dispose_test_windows
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QWidget
    from shiboken6 import isValid

    class AppWindow(QWidget):
        __module__ = "ui_fixture_probe"

    existing = AppWindow()
    qtbot.addWidget(existing)
    previous = set(qapp.topLevelWidgets())
    created = AppWindow()
    timer = QTimer(created)
    timer.start(500)
    helper = QWidget()
    qtbot.addWidget(helper)

    _dispose_test_windows(previous)

    assert isValid(existing)
    assert isValid(helper)
    assert not isValid(created)
    assert not isValid(timer)


def use_fake_fetch(monkeypatch, *, result=None, error=None):
    """공휴일 단계를 실제로 돌리되 fetch_data는 가짜로 바꾼다."""
    def fake_refresh(path, backup_dir=None, **_kwargs):
        if error is not None:
            raise error
        return result

    monkeypatch.setattr(verify, "refresh_holidays_step", REAL_HOLIDAY_STEP)
    module = SimpleNamespace(refresh_holidays=fake_refresh, FetchError=fetch_data.FetchError)
    monkeypatch.setattr(verify, "_fetch_data_module", lambda: module)


def refresh_result(status, *, added=None, removed=None, renamed=None):
    diff = fetch_data.HolidayDiff(added=added or {}, removed=removed or {}, renamed=renamed or {})
    return fetch_data.RefreshResult(
        status=status, diff=diff, excluded_years=[], checked_at="2026-10-20T09:00:00+09:00",
        years=(2025, 2050), backup=None)


def test_release_refreshes_holidays_before_input_snapshot(runner, monkeypatch):
    calls = []
    monkeypatch.setattr(verify, "refresh_holidays_step", lambda run_dir, report: calls.append("holidays"))

    def snapshot():
        calls.append("snapshot")
        return {"head": "test", "files": {}}

    monkeypatch.setattr(verify, "source_snapshot", snapshot)
    monkeypatch.setattr(verify, "pytest_command", lambda *_: [sys.executable, "-c", "raise SystemExit(1)"])
    verify.execute("release")
    assert calls[:2] == ["holidays", "snapshot"]


def test_non_release_profiles_skip_holiday_refresh(runner, tmp_path, monkeypatch):
    def forbidden(run_dir, report):
        raise AssertionError("release 밖에서 공휴일 단계가 실행됨")

    monkeypatch.setattr(verify, "refresh_holidays_step", forbidden)
    monkeypatch.setattr(verify, "pytest_command", mini_pytest(tmp_path, "def test_ok():\n    assert True\n"))
    assert verify.execute("full") == 0


def test_release_stops_when_holidays_blocked(runner, monkeypatch, capsys):
    renamed = {"2025-05-05": ("부처님오신날", "어린이날·부처님오신날")}
    use_fake_fetch(monkeypatch, result=refresh_result("blocked", renamed=renamed))
    assert verify.execute("release") == 1
    assert "2025-05-05" in capsys.readouterr().out
    report = verify.read_json(runner / "result.json")
    assert report["steps"] == []
    assert report["holidays"]["status"] == "blocked"
    assert report["holidays"]["renamed"] == {"2025-05-05": ["부처님오신날", "어린이날·부처님오신날"]}
    assert "fetch_data.py" in report["error"]
    with open(runner / "summary.md", encoding="utf-8") as stream:
        assert "2025-05-05" in stream.read()


@pytest.mark.parametrize("environment,expected", [(True, 2), (False, 1)])
def test_release_holiday_fetch_failure_exit_codes(runner, monkeypatch, environment, expected):
    use_fake_fetch(monkeypatch, error=fetch_data.FetchError("받기 실패", environment=environment))
    assert verify.execute("release") == expected
    report = verify.read_json(runner / "result.json")
    assert report["holidays"]["status"] == "failed"
    assert report["steps"] == []


def test_release_continues_after_holiday_update(runner, monkeypatch, capsys):
    use_fake_fetch(monkeypatch, result=refresh_result("updated", added={"2028-01-01": "1월1일"}))

    def step(name, _command, directory, _env, **kwargs):
        record = {"name": name, "status": "passed", "returncode": 0, "log": f"{name}.log"}
        kwargs["report"]["steps"].append(record)
        if name.startswith("pytest"):  # pytest, pytest-no-openssl
            verify.atomic_text(directory / f"{name}.xml", "<testsuite><testcase name='ok'/></testsuite>")
        return record

    monkeypatch.setattr(verify, "run_step", step)
    verify.execute("release")
    assert "2028-01-01" in capsys.readouterr().out
    report = verify.read_json(runner / "result.json")
    assert [s["name"] for s in report["steps"]][0] == "pytest"
    assert report["holidays"]["added"] == {"2028-01-01": "1월1일"}
    with open(runner / "summary.md", encoding="utf-8") as stream:
        assert "2028-01-01" in stream.read()


def passing_steps(monkeypatch):
    """pytest·빌드 단계는 통과로 기록만 한다 (EXE가 없어 산출물 검사에서 멈춘다)."""
    def step(name, _command, directory, _env, **kwargs):
        record = {"name": name, "status": "passed", "returncode": 0, "log": f"{name}.log"}
        kwargs["report"]["steps"].append(record)
        if name.startswith("pytest"):  # pytest, pytest-no-openssl
            verify.atomic_text(directory / f"{name}.xml", "<testsuite><testcase name='ok'/></testsuite>")
        return record

    monkeypatch.setattr(verify, "run_step", step)


def test_release_continues_when_holidays_up_to_date(runner, monkeypatch, capsys):
    use_fake_fetch(monkeypatch, result=refresh_result("up_to_date"))
    passing_steps(monkeypatch)
    verify.execute("release")
    out = capsys.readouterr().out
    assert "API에서 확인하는 중" in out and "공휴일: 최신 확인" in out
    report = verify.read_json(runner / "result.json")
    assert [s["name"] for s in report["steps"]][0] == "pytest"
    assert report["holidays"]["status"] == "up_to_date"
    assert report["holidays"]["checked_at"] == "2026-10-20T09:00:00+09:00"
    with open(runner / "summary.md", encoding="utf-8") as stream:
        summary = stream.read()
    assert "공휴일 최신 확인" in summary and "2026-10-20T09:00:00+09:00" in summary


def test_release_stops_when_holidays_only_removed(runner, monkeypatch, capsys):
    removed = {"2026-10-05": "대체공휴일(개천절)"}
    use_fake_fetch(monkeypatch, result=refresh_result("blocked", removed=removed))
    assert verify.execute("release") == 1
    assert "삭제 2026-10-05" in capsys.readouterr().out
    report = verify.read_json(runner / "result.json")
    assert report["steps"] == []
    assert report["holidays"]["removed"] == removed
    assert report["holidays"]["added"] == {} and report["holidays"]["renamed"] == {}
    assert "fetch_data.py" in report["error"]
    with open(runner / "summary.md", encoding="utf-8") as stream:
        assert "- 삭제 2026-10-05: 대체공휴일(개천절)" in stream.read()


def use_real_fetch(monkeypatch, tmp_path, holidays_bytes, key, opener):
    """실제 fetch_data 받기 경로를 쓰되 holidays.py 위치·키·네트워크만 시험용으로 바꾼다."""
    root = tmp_path / "root"
    root.mkdir()
    (root / "src").mkdir()
    (root / "src" / "holidays.py").write_bytes(holidays_bytes)
    monkeypatch.setattr(verify, "ROOT", root)
    monkeypatch.setattr(verify, "refresh_holidays_step", REAL_HOLIDAY_STEP)
    monkeypatch.setattr(fetch_data, "API_KEY", key)
    monkeypatch.setattr(fetch_data._OPENER, "open", opener)


@pytest.mark.parametrize("key", ["", "synthetic-key-7"], ids=["no_key", "network_error"])
def test_release_real_fetch_failure_keeps_key_out_of_reports(runner, tmp_path, monkeypatch, capsys, key):
    seen = []

    def failing_open(url, timeout):
        seen.append(url)
        raise urllib.error.URLError(f"no route: {url}")  # 오류 문자열에 키가 든 URL이 있다

    use_real_fetch(monkeypatch, tmp_path, (verify.ROOT / "src" / "holidays.py").read_bytes(), key, failing_open)
    assert verify.execute("release") == 2
    report = verify.read_json(runner / "result.json")
    assert report["holidays"]["status"] == "failed"
    assert report["steps"] == []
    if not key:
        assert seen == []
        assert "LUNAR_API_KEY" in report["holidays"]["error"]
        return
    assert key in seen[0]
    assert "URLError" in report["holidays"]["error"]
    captured = capsys.readouterr()
    with open(runner / "result.json", encoding="utf-8") as stream:
        report_text = stream.read()
    with open(runner / "summary.md", encoding="utf-8") as stream:
        summary = stream.read()
    for text in (report_text, summary, captured.out, captured.err):
        assert key not in text and "serviceKey" not in text


def test_release_corrupt_holidays_file_is_data_failure(runner, tmp_path, monkeypatch):
    def no_network(*_args, **_kwargs):
        pytest.fail("읽지 못한 holidays.py인데 API를 부름")

    conflict = "<<<<<<< HEAD\nKOREAN_HOLIDAYS = {}\n=======\n>>>>>>> other\n".encode("utf-8")
    use_real_fetch(monkeypatch, tmp_path, conflict, "synthetic-key-7", no_network)
    assert verify.execute("release") == 1
    report = verify.read_json(runner / "result.json")
    assert report["status"] == "failed" and report["exit_code"] == 1
    assert report["holidays"]["status"] == "failed"
    assert "SyntaxError" in report["holidays"]["error"]
    assert report["steps"] == []
    assert (tmp_path / "root" / "src" / "holidays.py").read_bytes() == conflict


def test_isolated_env_drops_api_key(tmp_path, monkeypatch):
    monkeypatch.setattr(verify, "ROOT", tmp_path)
    monkeypatch.setenv("LUNAR_API_KEY", "synthetic-key-7")
    run = verify.create_run_dir(root=tmp_path)
    assert "LUNAR_API_KEY" not in verify.isolated_env(run)


def _bundle_env(tmp_path, monkeypatch):
    """가짜 가상환경·기본 Python·System32와 그 안의 원본 DLL(교차검증 F4)."""
    venv, base, windows = tmp_path / "venv", tmp_path / "base", tmp_path / "Windows"
    for folder in (venv / "PySide6", base / "DLLs", windows / "System32"):
        folder.mkdir(parents=True)
    monkeypatch.setattr(sys, "prefix", str(venv))
    monkeypatch.setattr(sys, "base_prefix", str(base))
    monkeypatch.setenv("SystemRoot", str(windows))
    files = {
        "PySide6\Qt6Core.dll": venv / "PySide6/Qt6Core.dll",
        "PySide6\pyside6.abi3.dll": venv / "PySide6/pyside6.abi3.dll",
        "python313.dll": base / "python313.dll",
        "libssl-3.dll": base / "DLLs/libssl-3.dll",
        "vcruntime140.dll": windows / "System32/vcruntime140.dll",
        "msvcp140.dll": windows / "System32/msvcp140.dll",
    }
    for name, path in files.items():
        path.write_bytes(b"original " + name.encode())
    return files


def _write_toc(path, files):
    # 실제 Analysis-00.toc처럼 BINARY 항목이 중첩 목록 안에 있다.
    entries = [(name, str(source), "BINARY") for name, source in files.items()]
    path.write_text(repr(([("main", "main.py", "PYSOURCE")], entries, [("data", "x", "DATA")])),
                    encoding="utf-8")


def test_bundle_check_accepts_environment_binaries_and_matching_qt(tmp_path, monkeypatch):
    files = _bundle_env(tmp_path, monkeypatch)
    toc = tmp_path / "Analysis-00.toc"
    _write_toc(toc, files)
    monkeypatch.setattr(verify, "_embedded_archive", lambda _exe: (list(files), lambda name: files[name].read_bytes()))
    result = verify.bundle_check(toc, tmp_path / "app.exe")
    assert result["binary_entries"] == len(files)
    assert result["outside_environment"] == []
    assert [item["name"] for item in result["qt_dlls"]] == ["PySide6/Qt6Core.dll"]


def test_bundle_check_skips_qt_files_trimmed_for_size(tmp_path, monkeypatch):
    # 용량 줄이기(2026-11-29): build.spec이 묶기 전에 빼는 Qt 파일은 TOC에는 있고 EXE에는 없다.
    # 첫 release가 여기서 KeyError로 멈췄다(TOC의 Qt6VirtualKeyboard.dll을 EXE에서 찾으려 했다).
    files = _bundle_env(tmp_path, monkeypatch)
    plugin = tmp_path / "venv/PySide6/plugins/platforminputcontexts/qtvirtualkeyboardplugin.dll"
    plugin.parent.mkdir(parents=True)
    trimmed = {r"PySide6\Qt6Quick.dll": tmp_path / "venv/PySide6/Qt6Quick.dll",
               r"PySide6\plugins\platforminputcontexts\qtvirtualkeyboardplugin.dll": plugin}
    for path in trimmed.values():
        path.write_bytes(b"trimmed")
    toc = tmp_path / "Analysis-00.toc"
    _write_toc(toc, {**files, **trimmed})
    monkeypatch.setattr(verify, "_embedded_archive", lambda _exe: (list(files), lambda name: files[name].read_bytes()))
    result = verify.bundle_check(toc, tmp_path / "app.exe")
    assert [item["name"] for item in result["qt_dlls"]] == ["PySide6/Qt6Core.dll"]
    assert result["trimmed_qt"] == ["PySide6/Qt6Quick.dll",
                                    "PySide6/plugins/platforminputcontexts/qtvirtualkeyboardplugin.dll"]


def test_bundle_check_rejects_trimmed_qt_file_left_in_exe(tmp_path, monkeypatch):
    files = _bundle_env(tmp_path, monkeypatch)
    left = {r"PySide6\Qt6Quick.dll": tmp_path / "venv/PySide6/Qt6Quick.dll"}
    left[r"PySide6\Qt6Quick.dll"].write_bytes(b"left")
    both = {**files, **left}
    toc = tmp_path / "Analysis-00.toc"
    _write_toc(toc, both)
    monkeypatch.setattr(verify, "_embedded_archive", lambda _exe: (list(both), lambda name: both[name].read_bytes()))
    with pytest.raises(verify.VerificationFailure, match="Qt6Quick.dll"):
        verify.bundle_check(toc, tmp_path / "app.exe")


def test_bundle_check_rejects_standalone_onnxruntime_in_final_exe(tmp_path, monkeypatch):
    files = _bundle_env(tmp_path, monkeypatch)
    toc = tmp_path / "Analysis-00.toc"
    _write_toc(toc, files)
    monkeypatch.setattr(verify, "_embedded_archive", lambda _exe: ([r"onnxruntime\capi\onnxruntime.dll"], None))
    with pytest.raises(verify.VerificationFailure, match=r"onnxruntime\.dll"):
        verify.bundle_check(toc, tmp_path / "app.exe")


def test_bundle_check_rejects_git_mingw_and_other_outside_binaries(tmp_path, monkeypatch):
    files = _bundle_env(tmp_path, monkeypatch)
    mingw = tmp_path / "Git/mingw64/bin/libcrypto-3-x64.dll"
    mingw.parent.mkdir(parents=True)
    mingw.write_bytes(b"mingw")
    other = tmp_path / "Windows/System32/foreign.dll"  # System32는 VC 런타임만 허용
    other.write_bytes(b"foreign")
    toc = tmp_path / "Analysis-00.toc"
    _write_toc(toc, {**files, "libcrypto-3-x64.dll": mingw, "foreign.dll": other})
    with pytest.raises(verify.VerificationFailure, match="검증 환경 밖") as caught:
        verify.bundle_check(toc, tmp_path / "app.exe")
    assert "libcrypto-3-x64.dll" in str(caught.value) and "foreign.dll" in str(caught.value)


def test_bundle_check_rejects_qt_dll_that_differs_from_environment(tmp_path, monkeypatch):
    files = _bundle_env(tmp_path, monkeypatch)
    toc = tmp_path / "Analysis-00.toc"
    _write_toc(toc, files)
    monkeypatch.setattr(verify, "_embedded_archive", lambda _exe: (list(files), lambda _name: b"other Qt build"))
    with pytest.raises(verify.VerificationFailure, match="Qt6Core.dll"):
        verify.bundle_check(toc, tmp_path / "app.exe")


def test_app_module_check_accepts_exe_with_every_tracked_src_module(tmp_path, monkeypatch):
    monkeypatch.setattr(verify, "git_output", lambda *args, root: "src/app_info.py\nsrc/ui_main.py\n")
    monkeypatch.setattr(verify, "_pyz_module_names", lambda _exe: {"app_info", "ui_main", "json"})
    assert verify.app_module_check(tmp_path / "app.exe") == {"expected": 2, "missing": []}


def test_app_module_check_rejects_exe_missing_src_modules(tmp_path, monkeypatch):
    # build.spec이 src/를 못 보면 빌드는 성공하고 진입 스크립트가 직접 부른 모듈만 남는다.
    monkeypatch.setattr(verify, "git_output", lambda *args, root: "src/app_fonts.py\nsrc/app_info.py\n")
    monkeypatch.setattr(verify, "_pyz_module_names", lambda _exe: {"app_info"})
    with pytest.raises(verify.VerificationFailure, match="app_fonts"):
        verify.app_module_check(tmp_path / "app.exe")


def test_app_module_check_lists_tracked_src_modules_of_this_repository():
    # 위 두 시험이 가짜로 바꾼 git 목록이 실제 저장소에서도 앱 모듈을 돌려주는지 확인한다.
    names = verify.git_output("ls-files", "--", f"{verify.APP_SOURCE_DIR}/*.py").splitlines()
    assert "src/app_info.py" in names and "src/database.py" in names


def test_release_bundle_failure_has_exit_one_and_skips_smoke(runner, monkeypatch):
    steps = []

    def step(name, _command, directory, _env, **kwargs):
        steps.append(name)
        record = {"name": name, "status": "passed", "returncode": 0, "log": f"{name}.log"}
        kwargs["report"]["steps"].append(record)
        if name.startswith("pytest"):  # pytest, pytest-no-openssl
            verify.atomic_text(directory / f"{name}.xml", "<testsuite><testcase name='ok'/></testsuite>")
        if name == "build":
            (directory / "build/build").mkdir(parents=True)
            verify.atomic_text(directory / "build/build/Analysis-00.toc", "()")
        return record

    def failed(_toc, _exe):
        raise verify.VerificationFailure("검증 환경 밖 BINARY 포함")

    monkeypatch.setattr(verify, "run_step", step)
    monkeypatch.setattr(verify, "artifact_metadata", lambda exe, _env: {"path": str(exe)})
    monkeypatch.setattr(verify, "bundle_check", failed)
    assert verify.execute("release") == 1
    assert steps == ["pytest", "pytest-no-openssl", "build"]  # smoke는 돌지 않는다
    assert "검증 환경 밖" in verify.read_json(runner / "result.json")["error"]


WIDE_BANNER = "OpenSSL 3.5.4 30 Sep 2025".encode("utf-16-le")  # Qt 플러그인 안의 표시는 UTF-16이다


def test_find_openssl_banners_reads_ascii_and_utf16():
    assert verify.find_openssl_banners(b"\x00..OpenSSL 3.0.16 11 Feb 2025\x00") == ["OpenSSL 3.0.16"]
    assert verify.find_openssl_banners(b"\x01\x02" + WIDE_BANNER + b"\x00\x00") == ["OpenSSL 3.5.4"]
    assert verify.find_openssl_banners(b"OpenSSL 4.0.1 x" + WIDE_BANNER + b" OpenSSL 4.0.1") == \
        ["OpenSSL 3.5.4", "OpenSSL 4.0.1"]
    assert verify.find_openssl_banners(b"built with OpenSSL 1.1.1w") == ["OpenSSL 1.1.1w"]
    assert verify.find_openssl_banners(b"OpenSSL backend, OpenSSL 3 only, openssl 1.2.3") == []


@pytest.mark.parametrize("path", [
    Path(sys.prefix) / "Lib/site-packages/PySide6/plugins/tls/qopensslbackend.dll",  # UTF-16 표시
    Path(sys.prefix) / "Lib/site-packages/cryptography/hazmat/bindings/_rust.pyd",
    Path(sys.base_prefix) / "DLLs/libcrypto-3.dll",
    Path(sys.base_prefix) / "DLLs/_hashlib.pyd",
], ids=lambda path: path.name)
def test_find_openssl_banners_on_installed_binaries(path):
    if not path.is_file():
        pytest.skip(f"이 환경에 없는 파일: {path.name}")
    found = verify.find_openssl_banners(path.read_bytes())
    assert found and all(item.startswith("OpenSSL ") for item in found)


def test_build_filter_names_all_match_the_release_pattern():
    import build_app
    assert all(verify.OPENSSL_FILE.match(name) for name in build_app.OPENSSL_FILE_NAMES)
    assert verify.OPENSSL_FILE.match("libcrypto-3-x64.dll") and verify.OPENSSL_FILE.match("_ssl.cp313-win_amd64.pyd")
    assert not verify.OPENSSL_FILE.match("qschannelbackend.dll") and not verify.OPENSSL_FILE.match("_sqlite3.pyd")


RUST = r"cryptography\hazmat\bindings\_rust.pyd"
CLEAN_BLOBS = {"python313.dll": b"plain", RUST: b"..OpenSSL 4.0.1 9 Jun 2026..", "base_library.zip": WIDE_BANNER,
               r"PySide6\plugins\tls\qschannelbackend.dll": b"schannel"}


def _openssl_case(tmp_path, monkeypatch, blobs, toc_entries=()):
    toc = tmp_path / "Analysis-00.toc"
    entries = [(name, "C:/src/" + name, "BINARY") for name in blobs] + list(toc_entries)
    toc.write_text(repr(([("main", "main.py", "PYSOURCE")], entries, [("ssl", "x.py", "PYMODULE")])), encoding="utf-8")
    monkeypatch.setattr(verify, "_embedded_archive", lambda _exe: (list(blobs), lambda name: blobs[name]))
    return toc


def test_openssl_check_accepts_exe_with_only_the_cryptography_copy(tmp_path, monkeypatch):
    toc = _openssl_case(tmp_path, monkeypatch, CLEAN_BLOBS)
    result = verify.openssl_check(toc, tmp_path / "app.exe")
    assert result["files"] == [] and result["scanned"] == 3 and result["upx_packed"] == []  # zip은 보지 않는다
    assert result["banners"] == [{"name": "cryptography/hazmat/bindings/_rust.pyd", "found": ["OpenSSL 4.0.1"]}]


def test_openssl_check_reports_files_filtered_after_analysis(tmp_path, monkeypatch):
    # Analysis TOC는 build.spec이 a.binaries를 거르기 전 목록이다. 거기에만 있고 EXE에 없으면 실패가 아니라
    # '묶기 전에 걸러졌다'는 기록이다(2026-11-10 첫 release가 이 차이로 잘못 실패했다).
    plugin = (r"PySide6\plugins\tls\qopensslbackend.dll", "C:/venv/qopensslbackend.dll", "BINARY")
    toc = _openssl_case(tmp_path, monkeypatch, CLEAN_BLOBS, [plugin])
    result = verify.openssl_check(toc, tmp_path / "app.exe")
    assert result["files"] == [] and result["filtered"] == ["PySide6/plugins/tls/qopensslbackend.dll"]


def test_openssl_check_rejects_file_listed_in_analysis_and_still_inside_exe(tmp_path, monkeypatch):
    blobs = {**CLEAN_BLOBS, "_ssl.pyd": b"extension"}
    toc = _openssl_case(tmp_path, monkeypatch, blobs)
    with pytest.raises(verify.VerificationFailure, match="OpenSSL 파일") as caught:
        verify.openssl_check(toc, tmp_path / "app.exe")
    assert "_ssl.pyd" in str(caught.value)


def test_openssl_check_rejects_openssl_file_inside_exe(tmp_path, monkeypatch):
    blobs = {**CLEAN_BLOBS, r"PySide6\plugins\tls\qopensslbackend.dll": b"plugin"}
    toc = _openssl_case(tmp_path, monkeypatch, CLEAN_BLOBS)
    monkeypatch.setattr(verify, "_embedded_archive", lambda _exe: (list(blobs), lambda name: blobs[name]))
    with pytest.raises(verify.VerificationFailure, match="OpenSSL 파일") as caught:
        verify.openssl_check(toc, tmp_path / "app.exe")
    assert "qopensslbackend.dll" in str(caught.value)


def test_openssl_check_rejects_banner_outside_allowed_file(tmp_path, monkeypatch):
    blobs = {**CLEAN_BLOBS, r"PySide6\Qt6Network.dll": b"head" + WIDE_BANNER + b"tail"}
    toc = _openssl_case(tmp_path, monkeypatch, blobs)
    with pytest.raises(verify.VerificationFailure, match="버전 표시") as caught:
        verify.openssl_check(toc, tmp_path / "app.exe")
    assert "Qt6Network.dll" in str(caught.value) and "OpenSSL 3.5.4" in str(caught.value)


def test_openssl_check_rejects_upx_packed_binaries(tmp_path, monkeypatch):
    # 압축된 파일은 안의 OpenSSL 버전 표시를 볼 수 없다. 확인하지 못한 것을 통과로 두지 않는다.
    blobs = {**CLEAN_BLOBS, "packed.dll": b"MZ" + b"\x00" * 100 + b"UPX!" + b"\x00" * 100}
    with pytest.raises(verify.VerificationFailure, match="UPX") as caught:
        verify.openssl_check(_openssl_case(tmp_path, monkeypatch, blobs), tmp_path / "app.exe")
    assert "packed.dll" in str(caught.value)


def test_runner_names_the_module_imported_before_blocking():
    # 종료 코드 3은 OpenSSL을 막지 못했다는 뜻이다. 무엇이 먼저 불렸는지 밝혀야 원인을 찾는다.
    runner = verify.ROOT / "tools" / "run_without_openssl.py"
    code = f"import hashlib, runpy, sys; sys.argv = ['run_without_openssl.py']; runpy.run_path(r'{runner}', run_name='__main__')"
    done = subprocess.run([sys.executable, "-X", "utf8", "-c", code], capture_output=True, encoding="utf-8",
                          timeout=60)
    assert done.returncode == 3
    assert "이미 불린 모듈: hashlib" in done.stderr


def _release_until_bundle(runner, monkeypatch, openssl):
    """pytest·빌드는 통과로 기록하고 산출물 검사까지 간다. openssl은 openssl_check 자리의 함수다."""
    steps = []

    def step(name, _command, directory, _env, **kwargs):
        steps.append(name)
        record = {"name": name, "status": "passed", "returncode": 0, "log": f"{name}.log"}
        kwargs["report"]["steps"].append(record)
        if name.startswith("pytest"):
            verify.atomic_text(directory / f"{name}.xml", "<testsuite><testcase name='ok'/></testsuite>")
        if name == "build":
            (directory / "build/build").mkdir(parents=True)
            verify.atomic_text(directory / "build/build/Analysis-00.toc", "()")
        return record

    monkeypatch.setattr(verify, "run_step", step)
    monkeypatch.setattr(verify, "artifact_metadata", lambda exe, _env: {"path": str(exe)})
    monkeypatch.setattr(verify, "bundle_check", lambda _toc, _exe: {
        "binary_entries": 1, "outside_environment": [], "qt_dlls": []})
    monkeypatch.setattr(verify, "app_module_check", lambda _exe: {"expected": 1, "missing": []})
    monkeypatch.setattr(verify, "ministry_fighter_check", lambda _exe: {"status": "skipped"})
    monkeypatch.setattr(verify, "openssl_check", openssl)
    code = verify.execute("release")
    return code, steps, verify.read_json(runner / "result.json")


def test_release_records_openssl_check_before_smoke(runner, monkeypatch):
    found = {"files": [], "filtered": ["PySide6/plugins/tls/qopensslbackend.dll"], "scanned": 5, "upx_packed": [],
             "banners": [{"name": "cryptography/hazmat/bindings/_rust.pyd", "found": ["OpenSSL 4.0.1"]}]}
    _code, steps, report = _release_until_bundle(runner, monkeypatch, lambda _toc, _exe: found)
    assert steps == ["pytest", "pytest-no-openssl", "build", "smoke"]
    assert report["bundle"]["openssl"] == found
    with open(runner / "summary.md", encoding="utf-8") as stream:
        summary = stream.read()
    assert "OpenSSL: Python용·Qt 연결 파일 없음" in summary and "_rust.pyd(OpenSSL 4.0.1)" in summary
    assert "묶기 전에 거른 파일 1개" in summary


def test_release_openssl_failure_has_exit_one_and_skips_smoke(runner, monkeypatch):
    def failed(_toc, _exe):
        raise verify.VerificationFailure("EXE에 OpenSSL 파일 포함: ['libcrypto-3.dll']")

    code, steps, report = _release_until_bundle(runner, monkeypatch, failed)
    assert code == 1 and steps == ["pytest", "pytest-no-openssl", "build"]
    assert "libcrypto-3.dll" in report["error"]


def test_ministry_fighter_check_requires_game_files_modules_and_webp_plugin(tmp_path, monkeypatch):
    """정부대전이 든 EXE: 글꼴·아이콘·고지·엔딩 WebP 스물다섯·첫판 이야기 WebP 마흔·Qt WebP 플러그인(없으면 EXE에서만
    그림이 검다)과 게임 모듈(창 모듈은 타일을 누를 때 import한다)이 모두 묶였는가(5단계 ② 과제 7, 첫판 이야기 2026-11-26)."""
    root = tmp_path / "repo"
    (root / "ministry_fighter").mkdir(parents=True)
    data = ([f"2026/ending/e{i}.webp" for i in range(25)] + [f"2026/prologue/prologue_p{i}.webp" for i in range(40)]
            + ["2026/prologue/prologue.json", "2026/edition.json", "2026/sprites_hd/a.webp"])
    names = {*verify.MINISTRY_FIGHTER_FILES, *(f"ministry_fighter/data/{name}" for name in data)}
    modules = {"ministry_fighter", "ministry_fighter.window"}
    monkeypatch.setattr(verify, "_ministry_fighter_data_names", lambda _root: data)
    monkeypatch.setattr(verify, "git_output",
                        lambda *args, root: "ministry_fighter/__init__.py\nministry_fighter/window.py\n")
    monkeypatch.setattr(verify, "_pyz_module_names", lambda _exe: modules)
    monkeypatch.setattr(verify, "_embedded_names", lambda _exe: names)
    assert verify.ministry_fighter_check("app.exe", root=root) == {"status": "passed", "endings": 25, "prologues": 40,
                                                                  "modules": 2, "data_files": 68}
    # 게임 자료는 묶음 계획과 이름이 정확히 같아야 한다: PNG·옛 도트가 남았거나(용량) 그림이 빠지면 실패
    for extra in ("ministry_fighter/data/2026/sprites_hd/a.png", "ministry_fighter/data/2026/sprites/a.webp"):
        monkeypatch.setattr(verify, "_embedded_names", lambda _exe, more=extra: names | {more})
        with pytest.raises(verify.VerificationFailure, match="묶음 계획과 다릅니다"):
            verify.ministry_fighter_check("app.exe", root=root)
    monkeypatch.setattr(verify, "_embedded_names", lambda _exe: names - {"ministry_fighter/data/2026/sprites_hd/a.webp"})
    with pytest.raises(verify.VerificationFailure, match="묶음 계획과 다릅니다"):
        verify.ministry_fighter_check("app.exe", root=root)
    for missing in verify.MINISTRY_FIGHTER_FILES:
        monkeypatch.setattr(verify, "_embedded_names", lambda _exe, gone=missing: names - {gone})
        with pytest.raises(verify.VerificationFailure, match=missing.rsplit("/", 1)[-1]):
            verify.ministry_fighter_check("app.exe", root=root)
    monkeypatch.setattr(verify, "_embedded_names", lambda _exe: names - {"ministry_fighter/data/2026/ending/e0.webp"})
    monkeypatch.setattr(verify, "_ministry_fighter_data_names", lambda _root: data[1:])
    with pytest.raises(verify.VerificationFailure, match="WebP"):
        verify.ministry_fighter_check("app.exe", root=root)
    gone = "ministry_fighter/data/2026/prologue/prologue_p0.webp"                       # 첫판 이야기 그림 하나가 빠진 계획
    monkeypatch.setattr(verify, "_embedded_names", lambda _exe: names - {gone})
    monkeypatch.setattr(verify, "_ministry_fighter_data_names", lambda _root: [n for n in data if not gone.endswith(n)])
    with pytest.raises(verify.VerificationFailure, match="첫판 이야기 WebP"):
        verify.ministry_fighter_check("app.exe", root=root)
    monkeypatch.setattr(verify, "_ministry_fighter_data_names", lambda _root: data)
    monkeypatch.setattr(verify, "_embedded_names", lambda _exe: names)
    monkeypatch.setattr(verify, "_pyz_module_names", lambda _exe: {"ministry_fighter"})
    with pytest.raises(verify.VerificationFailure, match="ministry_fighter.window"):
        verify.ministry_fighter_check("app.exe", root=root)
    assert verify.ministry_fighter_check("app.exe", root=tmp_path / "absent")["status"] == "skipped"


# ── 근무시간 잠금(2026-11-20): 근무시간에 돌린 release는 게임 창을 EXE에서 열어 보지 않았다고 요약에 적는다 ──
def fighter_report(mode=None):
    report = {"profile": "release", "status": "passed", "exit_code": 0, "steps": []}
    if mode is not None:
        report["smoke"] = {"status": "passed",
                           "scenarios": {"ministry_fighter": {"status": "passed", "mode": mode}}}
    return report


def test_summary_marks_a_work_hours_release_as_unchecked_game_window(tmp_path):
    verify.save_report(tmp_path, fighter_report("work_hours"))
    summary = (tmp_path / "summary.md").read_text(encoding="utf-8")
    assert "## 정부대전 게임 창" in summary
    assert "근무시간이라 EXE에서 게임 창을 열어 보지 않았다" in summary
    assert "- [ ] 정부대전 게임 창을 EXE에서 열어 보기(근무시간 release라 미확인" in summary


def test_summary_records_an_opened_game_window(tmp_path):
    verify.save_report(tmp_path, fighter_report("open"))
    summary = (tmp_path / "summary.md").read_text(encoding="utf-8")
    assert "## 정부대전 게임 창" in summary and "mode `open`" in summary
    assert "근무시간 release라 미확인" not in summary


def test_summary_without_smoke_says_nothing_about_the_game(tmp_path):
    verify.save_report(tmp_path, fighter_report())
    assert "정부대전 게임 창" not in (tmp_path / "summary.md").read_text(encoding="utf-8")
