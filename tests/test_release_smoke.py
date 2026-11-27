"""EXE를 빌드하지 않고 경로 제한·프로세스 소유권·합성 데이터 도구 검증."""

from contextlib import ExitStack, closing, contextmanager
import ctypes
from ctypes import wintypes as W
import copy
import http.client
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
from types import SimpleNamespace
from urllib.parse import urlsplit

import pytest

from tools import smoke_release as smoke
from tools import verify


def test_smoke_refuses_existing_root_dist_and_outside_paths(tmp_path):
    with pytest.raises(ValueError):
        smoke.validate_paths(verify.ROOT / "dist/old.exe", tmp_path)
    directory = verify.create_run_dir()
    with pytest.raises(ValueError):
        smoke.validate_paths(verify.ROOT / "dist/old.exe", directory)
    with pytest.raises(ValueError):
        smoke.data_env(verify.ROOT / "output/not-harness")


def test_smoke_accepts_only_this_run_binary():
    directory = verify.create_run_dir()
    (directory / "dist").mkdir()
    exe = directory / "dist/test.exe"
    with open(exe, "wb") as stream:
        stream.write(b"synthetic test only")
    assert smoke.validate_paths(exe, directory) == (exe, directory)


def test_job_kills_its_descendants_but_not_other_processes(tmp_path):
    pid_file = tmp_path / "child.pid"
    pid_temp = tmp_path / "child.pid.tmp"
    child_command = (
        "import os, subprocess, sys\n"
        "with subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']) as child:\n"
        f"    with open({str(pid_temp)!r}, 'w') as stream:\n"
        "        stream.write(str(child.pid))\n"
        # exists()가 참이면 PID 내용도 완전히 기록되어 있어야 한다.
        f"    os.replace({str(pid_temp)!r}, {str(pid_file)!r})\n"
        "    child.wait()\n"
    )
    command = [sys.executable, str(verify.ROOT / "tools/smoke_release.py"), "_launch",
               sys.executable, "-c", child_command]
    with subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"]) as unrelated:
        handle = None
        try:
            with smoke.managed_launch(command, os.environ.copy(), tmp_path / "process.log") as (job, launcher):
                deadline = time.monotonic() + 10
                while not pid_file.exists() and time.monotonic() < deadline:
                    time.sleep(0.02)
                assert pid_file.exists()
                with open(pid_file) as stream:
                    child_pid = int(stream.read())
                assert job.contains(launcher.pid)
                assert job.contains(child_pid)
                assert not job.contains(unrelated.pid)
                kernel = job.kernel
                kernel.WaitForSingleObject.argtypes = [W.HANDLE, W.DWORD]
                kernel.WaitForSingleObject.restype = W.DWORD
                handle = kernel.OpenProcess(0x00100000, False, child_pid)  # SYNCHRONIZE
                assert handle
            assert launcher.poll() is not None
            assert kernel.WaitForSingleObject(handle, 5000) == 0
            assert unrelated.poll() is None
        finally:
            if handle:
                kernel.CloseHandle(handle)
            unrelated.kill()
            unrelated.wait(timeout=10)


def test_assignment_failure_never_releases_launcher(tmp_path, monkeypatch):
    marker = tmp_path / "must-not-exist"
    command = [sys.executable, str(verify.ROOT / "tools/smoke_release.py"), "_launch",
               sys.executable, "-c", f"with open({str(marker)!r}, 'w') as stream:\n    stream.write('launched')"]

    def denied(_self, _pid):
        raise PermissionError("cannot own process")

    monkeypatch.setattr(smoke.ProcessJob, "assign", denied)
    with pytest.raises(PermissionError):
        with smoke.managed_launch(command, os.environ.copy(), tmp_path / "denied.log"):
            pytest.fail("must not launch without ownership")
    assert not marker.exists()


def _system_temp():
    """onefile EXE 부트로더가 _MEI 폴더를 만드는 자리(Windows GetTempPathW)."""
    buffer = ctypes.create_unicode_buffer(32768)
    ctypes.windll.kernel32.GetTempPathW(len(buffer), buffer)
    return buffer.value


def _temp_probe(report, *, unpack=True):
    """EXE처럼 임시 자리를 알아내 파일을 풀어 놓고, 강제 종료될 때까지 기다리는 자식."""
    pending = str(report) + ".tmp"
    code = (
        "import ctypes, os, time\n"
        "buffer = ctypes.create_unicode_buffer(32768)\n"
        "ctypes.windll.kernel32.GetTempPathW(len(buffer), buffer)\n"
        + ("os.makedirs(os.path.join(buffer.value, '_MEI-probe'))\n"
           "with open(os.path.join(buffer.value, '_MEI-probe', 'payload.bin'), 'wb') as stream:\n"
           "    stream.write(b'x' * 1024)\n" if unpack else "")
        + f"with open({pending!r}, 'w', encoding='utf-8') as stream:\n"
        "    stream.write(buffer.value)\n"
        f"os.replace({pending!r}, {str(report)!r})\n"
        "time.sleep(30)\n"
    )
    return [sys.executable, str(verify.ROOT / "tools/smoke_release.py"), "_launch", sys.executable, "-c", code]


def _reported_temp(report):
    deadline = time.monotonic() + 10
    while not report.exists() and time.monotonic() < deadline:
        time.sleep(0.02)
    return Path(report.read_text(encoding="utf-8"))


def _synthetic_exe_run(tmp_path):
    """합성 EXE 실행 환경. 시스템 임시 자리는 tmp_path의 가짜 폴더라 실제 C 드라이브에는 아무것도 남지 않는다."""
    folder = verify.create_run_dir() / "scenario"
    data_root = folder / "appdata"
    data_root.mkdir(parents=True)
    system = tmp_path / "system-temp"
    system.mkdir()
    env = {**smoke.data_env(data_root), "TEMP": str(system), "TMP": str(system)}
    return folder, data_root, system, env


def test_exe_temp_goes_to_the_run_folder_and_is_removed_after_forced_close(tmp_path):
    folder, data_root, system, env = _synthetic_exe_run(tmp_path)
    report = tmp_path / "temp.txt"
    with smoke.managed_launch(_temp_probe(report), env, folder / "exe.log"):
        used = _reported_temp(report)
        assert used.resolve().is_relative_to(folder.resolve())
        assert (used / "_MEI-probe" / "payload.bin").is_file()
    assert not used.exists()
    assert list(system.iterdir()) == []
    assert data_root.is_dir()
    assert env["TEMP"] == str(system)  # 넘겨받은 환경은 고치지 않는다


def test_data_steps_keep_the_system_temp():
    data_root = verify.create_run_dir() / "appdata"
    data_root.mkdir()
    env = smoke.data_env(data_root)
    assert (env.get("TEMP"), env.get("TMP")) == (os.environ.get("TEMP"), os.environ.get("TMP"))


def test_exe_temp_is_removed_when_the_check_fails(tmp_path):
    folder, _data_root, _system, env = _synthetic_exe_run(tmp_path)
    report = tmp_path / "temp.txt"
    with pytest.raises(RuntimeError, match="검사 실패"):
        with smoke.managed_launch(_temp_probe(report), env, folder / "exe.log"):
            used = _reported_temp(report)
            assert used.resolve().is_relative_to(folder.resolve())
            raise RuntimeError("검사 실패")
    assert not used.exists()


def test_locked_exe_temp_is_reported_without_failing_the_check(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(smoke, "EXE_TEMP_REMOVE_SECONDS", 0.3, raising=False)
    folder, _data_root, _system, env = _synthetic_exe_run(tmp_path)
    report = tmp_path / "temp.txt"
    with ExitStack() as held:
        with smoke.managed_launch(_temp_probe(report), env, folder / "exe.log"):
            used = _reported_temp(report)
            assert used.resolve().is_relative_to(folder.resolve())
            held.enter_context(open(used / "held.bin", "wb"))  # 열어 둔 파일은 Windows에서 지워지지 않는다
        assert (used / "held.bin").is_file()
    assert "임시 폴더를 지우지 못했습니다" in capsys.readouterr().err


def test_launch_without_synthetic_data_keeps_the_system_temp(tmp_path):
    report = tmp_path / "temp.txt"
    with smoke.managed_launch(_temp_probe(report, unpack=False), os.environ.copy(), tmp_path / "plain.log"):
        used = _reported_temp(report)
    assert used.resolve() == Path(_system_temp()).resolve()


def test_seed_is_isolated_and_cannot_overwrite_existing_dataset():
    directory = verify.create_run_dir()
    data_root = directory / "synthetic"
    data_root.mkdir()
    before = smoke.data_step("seed", data_root, directory / "seed.json")
    assert before["version"] == 19
    assert before["integrity"] == ["ok"]
    assert len(before["ids"]["schedules"]) == 7  # 색 3개 + 세부 설정 3개 + 수정 회차
    assert len(before["ids"]["sticky_notes"]) == 2
    assert len(before["ids"]["focus_sessions"]) == 1
    protected = smoke.protected_hashes(data_root)
    with pytest.raises(RuntimeError, match="seed"):
        smoke.data_step("seed", data_root, directory / "again.json")
    assert smoke.protected_hashes(data_root) == protected
    corrupt = smoke.data_step("corrupt", data_root, directory / "corrupt.json")
    assert corrupt["code"] != "ok"
    assert smoke.protected_hashes(data_root)["calendar.db"] == protected["calendar.db"]


def test_existing_seed_has_time_alarm_period_and_repeat_schedules():
    """기존 데이터 시나리오가 v4.1 세부 설정 값의 불변까지 확인하게 한다(교차검증 F2)."""
    directory = verify.create_run_dir()
    data_root = directory / "synthetic"
    data_root.mkdir()
    before = smoke.data_step("seed", data_root, directory / "seed.json")
    smoke._check_seed_options(before)
    options = [row[1:] for row in before["schedule_options"]]
    assert any(start and alarm is not None for start, _, _, _, _, alarm in options)
    assert any(end for _, end, _, _, _, _ in options)
    assert any(rule and until and skip for _, _, rule, until, skip, _ in options)


def test_seed_option_check_rejects_missing_kinds():
    full = {"schedule_options": [
        [1, "", "", "", "", "", None],
        [2, "09:30", "", "", "", "", 10],
        [3, "", "2026-01-03", "", "", "", None],
        [4, "", "", "weekly", "2026-03-01", "2026-01-08", None],
    ], "schedule_links": [[5, 4, "2026-01-15"]]}
    smoke._check_seed_options(full)
    for removed in (1, 2, 3):
        partial = {**full, "schedule_options": [r for i, r in enumerate(full["schedule_options"]) if i != removed]}
        with pytest.raises(ValueError, match="세부 설정"):
            smoke._check_seed_options(partial)
    with pytest.raises(ValueError, match="수정 회차"):
        smoke._check_seed_options({**full, "schedule_links": []})


def test_existing_check_rejects_changed_schedule_options():
    seeded = {"raw_hashes": {"schedules": "a"}, "logical_hashes": {"schedules": "b"},
              "ids": {"schedules": [1]}, "salt_sha256": "c",
              "schedule_options": [[1, "09:30", "", "", "", "", 10]], "schedule_links": [[1, None, ""]]}
    after = copy.deepcopy(seeded)
    after["backups"] = {"calendar_pre_v35_x.cnbak": "v4.4b"}
    smoke._check_existing(seeded, after)
    after["schedule_options"] = [[1, "09:30", "", "", "", "", None]]
    with pytest.raises(ValueError, match="schedule_options"):
        smoke._check_existing(seeded, after)
    del after["backups"]["calendar_pre_v35_x.cnbak"]
    after["schedule_options"] = seeded["schedule_options"]
    with pytest.raises(ValueError, match="보호 백업"):
        smoke._check_existing(seeded, after)


def test_smoke_failure_and_interruption_are_recorded(tmp_path, monkeypatch):
    exe = tmp_path / "test.exe"
    with open(exe, "wb") as stream:
        stream.write(b"synthetic")
    monkeypatch.setattr(smoke, "validate_paths", lambda *_: (exe, tmp_path))

    def failed(*_args):
        raise ValueError("unexpected data change")

    monkeypatch.setattr(smoke, "scenario", failed)
    assert smoke.main(["--exe", str(exe), "--run-dir", str(tmp_path)]) == 1
    assert verify.read_json(tmp_path / "smoke.json")["status"] == "failed"

    def interrupted(*_args):
        raise KeyboardInterrupt

    monkeypatch.setattr(smoke, "scenario", interrupted)
    assert smoke.main(["--exe", str(exe), "--run-dir", str(tmp_path)]) == 130
    assert verify.read_json(tmp_path / "smoke.json")["status"] == "interrupted"


def test_update_check_scenario_runs_in_release():
    assert smoke.SCENARIOS == ("fresh", "existing", "blocked", "upgrade", "upgrade_v18", "update_check", "screen_text",
                               "ministry_fighter")


def test_enable_internet_access_writes_only_that_key():
    directory = verify.create_run_dir()
    data_root = directory / "synthetic"
    data_root.mkdir()
    before = smoke.data_step("seed", data_root, directory / "seed.json")
    database = data_root / "MyDesktopCalendar" / "calendar.db"
    with closing(sqlite3.connect(database)) as conn:
        settings = dict(conn.execute("SELECT key, value FROM app_settings"))
    assert smoke.data_step("enable_internet_access", data_root, directory / "on.json") == {"internet_access": "1"}
    with closing(sqlite3.connect(database)) as conn:
        after = dict(conn.execute("SELECT key, value FROM app_settings"))
        schedules = [row[0] for row in conn.execute("SELECT id FROM schedules ORDER BY id")]
    assert after == {**settings, "internet_access_enabled": "1"}
    assert schedules == sorted(before["ids"]["schedules"])


def _fake_launch(monkeypatch, log_text="", tunnel=None):
    """EXE 없이 시나리오 흐름만 돌린다. 합성 폴더 만들기·실행을 가짜로 바꾼다.

    tunnel을 주면 EXE 대신 HTTPS_PROXY의 프록시에 그 대상으로 터널(CONNECT)을 요청한다.
    """
    def data_step(action, data_root, result_path):
        if action == "enable_internet_access" and log_text:
            folder = data_root / "MyDesktopCalendar"
            folder.mkdir()
            (folder / "error.log").write_text(log_text, encoding="utf-8")
        return {}

    launches = []

    @contextmanager
    def managed_launch(command, env, log_path):
        launches.append(env)
        if tunnel is not None:
            connection = http.client.HTTPConnection(env["HTTPS_PROXY"].removeprefix("http://"), timeout=5)
            connection.request("CONNECT", tunnel)
            assert connection.getresponse().status == 407
            connection.close()
        yield None, SimpleNamespace(poll=lambda: None, returncode=None)

    monkeypatch.setattr(smoke, "data_step", data_step)
    monkeypatch.setattr(smoke, "managed_launch", managed_launch)
    return launches


def test_update_check_scenario_detects_missing_log(monkeypatch):
    _fake_launch(monkeypatch)
    monkeypatch.setattr(smoke, "UPDATE_CHECK_WAIT_SECONDS", 0)
    with pytest.raises(TimeoutError, match="update_check"):
        smoke.update_check_scenario("x.exe", verify.create_run_dir())


def test_update_check_tunnel_is_the_apps_fixed_host():
    import update_check
    assert smoke.UPDATE_CHECK_TUNNEL == urlsplit(update_check.RELEASES_URL).hostname + ":443"


def test_update_check_scenario_passes_when_exe_reaches_the_local_proxy(monkeypatch):
    launches = _fake_launch(monkeypatch, "새 버전 확인 실패: http-407\n", tunnel=smoke.UPDATE_CHECK_TUNNEL)
    result = smoke.update_check_scenario("x.exe", verify.create_run_dir())
    assert result["status"] == "passed" and result["proxy_requests"] == [smoke.UPDATE_CHECK_TUNNEL]
    assert launches[0]["HTTPS_PROXY"].startswith("http://127.0.0.1:") and "NO_PROXY" not in launches[0]


def test_update_check_scenario_fails_when_proxy_was_never_asked(monkeypatch):
    # 기록만 있고 프록시가 터널 요청을 받지 못했다면 통신 층이 실제로 나간 것이 아니다.
    _fake_launch(monkeypatch, "새 버전 확인 실패: http-407\n")
    with pytest.raises(RuntimeError, match="터널"):
        smoke.update_check_scenario("x.exe", verify.create_run_dir())


def test_update_check_scenario_does_not_accept_a_bare_connection_failure(monkeypatch):
    # winhttp.dll을 못 열거나 ctypes 호출이 깨져도 'connection'이 남는다. 그것을 통과로 보지 않는다.
    _fake_launch(monkeypatch, "새 버전 확인 실패: connection\n")
    monkeypatch.setattr(smoke, "UPDATE_CHECK_WAIT_SECONDS", 0)
    with pytest.raises(TimeoutError, match="http-407"):
        smoke.update_check_scenario("x.exe", verify.create_run_dir())


def test_live_scenario_fails_on_logged_failure(monkeypatch):
    launches = _fake_launch(monkeypatch, "새 버전 확인 실패: http-503\n")
    with pytest.raises(RuntimeError, match="http-503"):
        smoke.update_check_scenario("x.exe", verify.create_run_dir(), live=True)
    assert launches[0].get("HTTPS_PROXY") == os.environ.get("HTTPS_PROXY")  # 실제 확인은 프록시를 건드리지 않는다


def test_live_scenario_passes_when_nothing_is_logged(monkeypatch):
    _fake_launch(monkeypatch)
    monkeypatch.setattr(smoke, "UPDATE_CHECK_LIVE_SECONDS", 0)
    assert smoke.update_check_scenario("x.exe", verify.create_run_dir(), live=True)["status"] == "passed"


def test_early_exit_fails_the_scenario(monkeypatch):
    _fake_launch(monkeypatch)

    @contextmanager
    def exited(command, env, log_path):
        yield None, SimpleNamespace(poll=lambda: 3, returncode=3)

    monkeypatch.setattr(smoke, "managed_launch", exited)
    with pytest.raises(RuntimeError, match="종료"):
        smoke.update_check_scenario("x.exe", verify.create_run_dir())


def test_live_flag_runs_only_that_scenario(tmp_path, monkeypatch):
    exe = tmp_path / "test.exe"
    exe.write_bytes(b"synthetic")
    monkeypatch.setattr(smoke, "validate_paths", lambda *_: (exe, tmp_path))
    monkeypatch.setattr(smoke, "scenario", lambda *_: pytest.fail("다른 시나리오를 돌렸다"))

    def live(_exe, run_dir, *, live=False):
        assert live
        (run_dir / "smoke" / "update_check_live").mkdir(parents=True)
        return {"status": "passed"}

    monkeypatch.setattr(smoke, "update_check_scenario", live)
    assert smoke.main(["--exe", str(exe), "--run-dir", str(tmp_path), "--live-update-check"]) == 0
    assert verify.read_json(tmp_path / "smoke" / "update_check_live" / "result.json")["status"] == "passed"

    def failed(*_args, **_kwargs):
        raise RuntimeError("실제 확인 실패")

    monkeypatch.setattr(smoke, "update_check_scenario", failed)
    assert smoke.main(["--exe", str(exe), "--run-dir", str(tmp_path), "--live-update-check"]) == 1


@pytest.mark.parametrize("version", [17, 18])
def test_upgrade_tooling_detects_kept_values_and_snapshot(version):
    directory = verify.create_run_dir()
    data_root = directory / "legacy"
    data_root.mkdir()
    before = smoke.data_step(f"seed_v{version}", data_root, directory / "seed.json")
    assert before["version"] == version
    conn = sqlite3.connect(data_root / "MyDesktopCalendar" / "calendar.db")
    try:
        assert [r[1] for r in conn.execute("PRAGMA table_info(schedules)")] == [
            "id", "date", "content", "created_at", "color", *(smoke.V18_COLUMNS if version == 18 else ())]
        # 위젯·집중 표에도 합성 행이 있어야 해시가 손상을 잡는다.
        for table in ("dday_widgets", "focus_widgets", "focus_sessions"):
            assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 1
    finally:
        conn.close()
    # 마이그레이션 전에는 DB 버전이 최신이 아니라서 거절된다.
    inspect = "inspect_upgrade_v18" if version == 18 else "inspect_upgrade"
    with pytest.raises(RuntimeError, match="DB 버전이 최신이 아닙니다"):
        smoke.data_step(inspect, data_root, directory / "too-early.json")

    smoke.data_step("upgrade_source", data_root, directory / "upgrade.json")
    after = smoke.data_step(inspect, data_root, directory / "after.json")
    assert after["version"] == 19
    assert after["privacy_pin_upgraded"] is True
    assert after["tables"] == before["tables"]
    assert after["pre_snapshot"]["tables"] == before["tables"]
    assert after["pre_snapshot"]["version"] == version
    assert after["salt_sha256"] == before["salt_sha256"]
    assert after["integrity"] == ["ok"]
    assert after["error_log_bytes"] == 0
    smoke._check_upgrade(before, after)


def test_upgrade_check_rejects_changed_values_snapshot_salt_and_health():
    seeded = {"tables": {"schedules": "a" * 64, "memos": "b" * 64}, "version": 17,
              "salt_sha256": "c" * 64}
    good = {"tables": dict(seeded["tables"]), "version": 18,
            "pre_snapshot": {"tables": dict(seeded["tables"]), "version": 17},
            "salt_sha256": seeded["salt_sha256"], "integrity": ["ok"], "error_log_bytes": 0,
            "privacy_pin_upgraded": True}
    smoke._check_upgrade(seeded, good)

    def tampered(change):
        after = copy.deepcopy(good)
        change(after)
        return after

    cases = (
        (lambda a: a.update(privacy_pin_upgraded=False), "PIN"),
        (lambda a: a["tables"].update(memos="0" * 64), "기존 값을 바꿨습니다"),
        (lambda a: a["pre_snapshot"]["tables"].update(schedules="0" * 64), "스냅샷이 원본과 다릅니다"),
        (lambda a: a["pre_snapshot"].update(version=16), "스냅샷이 원본과 다릅니다"),
        (lambda a: a.update(salt_sha256="0" * 64), "salt를 바꿨습니다"),
        (lambda a: a.update(integrity=["row 1 missing from index"]), "무결성"),
        (lambda a: a.update(error_log_bytes=12), "오류 로그"),
    )
    for change, reason in cases:
        with pytest.raises(ValueError, match=reason):
            smoke._check_upgrade(seeded, tampered(change))


def test_original_columns_snapshot_refuses_paths_outside_harness():
    # tmp_path는 verify.py 실행에서 output/harness 아래(--basetemp)라 '밖' 예시가 될 수 없다.
    # 경계 검사는 파일을 열기 전에 하므로 만들지 않은 저장소 루트 경로로 확인한다.
    outside = verify.ROOT / "calendar.db"
    assert not outside.exists()
    with pytest.raises(ValueError, match="허용된 하위 경로가 아닙니다"):
        smoke._original_columns_snapshot(outside)
    with pytest.raises(ValueError, match="허용된 하위 경로가 아닙니다"):
        smoke._original_columns_snapshot(verify.ROOT / "output" / "harness")


def test_screen_text_result_needs_digits_units_and_numbers():
    """글자 따기 시나리오는 EXE가 수·단위·번호까지 읽었는지 본다. 빠진 모듈은 고른 영역을 읽을 때만 드러난다."""
    good = "VALUE:" + smoke.SCREEN_TEXT_SAMPLE
    assert smoke.check_screen_text(good) == smoke.SCREEN_TEXT_SAMPLE
    with pytest.raises(RuntimeError, match="㎥"):
        smoke.check_screen_text(good.replace("㎥", "m"))
    with pytest.raises(TimeoutError):
        smoke.check_screen_text("")


def test_screen_text_scenario_is_skipped_without_the_optional_app(monkeypatch, tmp_path):
    monkeypatch.setattr(smoke, "ROOT", tmp_path)
    assert smoke.screen_text_scenario("x.exe", tmp_path)["status"] == "skipped"


def test_ministry_fighter_scenario_is_skipped_without_the_game(monkeypatch, tmp_path):
    monkeypatch.setattr(smoke, "ROOT", tmp_path)
    assert smoke.ministry_fighter_scenario("x.exe", tmp_path)["status"] == "skipped"


def test_ministry_fighter_log_check_finds_game_errors(tmp_path):
    """EXE 시나리오 뒤 오류 기록(error.log)에 정부대전 줄이 있으면 실패, 다른 줄만 있으면 통과."""
    folder = tmp_path / "app"
    folder.mkdir()
    log = folder / "error.log"
    log.write_text("[2026-11-17 10:00:00] ERROR\n정부대전 자료 오류: 1건\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="정부대전"):
        smoke.check_ministry_fighter_log(tmp_path)
    log.write_text("[2026-11-17 10:00:00] ERROR\n새 버전 확인: connection\n", encoding="utf-8")
    assert smoke.check_ministry_fighter_log(tmp_path) == 1          # 본 기록 파일 하나, 정부대전 줄 없음
    log.unlink()
    assert smoke.check_ministry_fighter_log(tmp_path) == 0


def test_ministry_fighter_scenario_writes_a_music_off_save(tmp_path):
    """EXE 시나리오는 게임을 열기 전에 음악·효과음 끔 저장을 써서 소리 없이 검사한다(음악 설계 11절, 효과음 설계 4.5절)."""
    from ministry_fighter import savefile
    folder = smoke.write_quiet_ministry_fighter_save(tmp_path)
    assert folder == tmp_path / "MyDesktopCalendar" / savefile.SUBFOLDER
    loaded = savefile.read(folder)
    assert loaded.status == "ok" and loaded.data["music"] is False and loaded.data["sfx"] is False


def test_quiet_save_has_the_shape_the_game_writes(edition_year=2026):
    from ministry_fighter import progress
    assert smoke.quiet_ministry_fighter_progress() == progress.to_dict(progress.Progress(music=False, sfx=False), edition_year)


def test_quiet_save_writer_needs_no_app_modules(tmp_path):
    """검사 프로세스에는 src/ 경로가 없다: 저장 쓰기가 앱 모듈(app_paths 등)을 불러오지 않는다(2026-11-18 실제 EXE 시나리오에서 찾음)."""
    from pathlib import Path
    tools = Path(__file__).resolve().parents[1] / "tools"
    script = tmp_path / "write_save.py"
    lines = ["import sys", f"sys.path.insert(0, {str(tools)!r})", "import smoke_release as smoke",
             f"smoke.write_quiet_ministry_fighter_save({str(tmp_path)!r})"]
    script.write_text("\n".join(lines) + "\n", encoding="utf-8")
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(script)], capture_output=True, text=True,
                          encoding="utf-8", timeout=120)
    assert done.returncode == 0, done.stderr
    assert (tmp_path / "MyDesktopCalendar" / "ministry_fighter" / "save.json").is_file()


# ── 근무시간 잠금(2026-11-20): EXE 시나리오는 근무시간이면 게임 창 대신 잠금을 확인한다 ──
CLOSED_AT_TEN = "근무시간에는 열리지 않습니다\n오늘 12:00부터 할 수 있습니다"


@pytest.mark.parametrize("moment, notice", [
    ((2026, 11, 20, 10, 0), CLOSED_AT_TEN),                                                  # 금 10시
    ((2026, 11, 20, 12, 30), None), ((2026, 11, 21, 10, 0), None),                           # 점심·토요일
    ((2026, 10, 9, 10, 0), None),                                                            # 한글날(공휴일 자료)
])
def test_ministry_fighter_closed_now_matches_the_game(monkeypatch, moment, notice):
    from datetime import datetime
    from ministry_fighter import playtime
    monkeypatch.setattr(playtime, "now", lambda: datetime(*moment))
    assert smoke.ministry_fighter_closed_now() == notice


@pytest.mark.parametrize("notice, name", [
    (None, "정부대전 2026 실행"),
    (CLOSED_AT_TEN, "정부대전 2026 실행 (근무시간에는 열리지 않습니다)"),
])
def test_ministry_fighter_tile_name_follows_the_pocket(notice, name):
    """주머니가 닫힌 타일 접근 이름 끝에 안내 첫 줄을 붙인다(ui_mini_apps). 화면 자동화는 이름이 정확히 같아야 누른다."""
    assert smoke.ministry_fighter_tile_name(notice) == name


def test_closed_now_needs_no_app_modules(tmp_path):
    """검사 프로세스에는 src/ 경로가 없다: 공휴일 자료는 파일로만 읽고 앱 모듈(app_paths·security 등)을 불러오지 않는다."""
    from pathlib import Path
    tools = Path(__file__).resolve().parents[1] / "tools"
    script = tmp_path / "closed_now.py"
    lines = ["import sys", f"sys.path.insert(0, {str(tools)!r})", "import smoke_release as smoke",
             "smoke.ministry_fighter_closed_now()",
             "bad = sorted(name for name in ('app_paths', 'security', 'database', 'holidays', 'PySide6') if name in sys.modules)",
             "print(bad)", "sys.exit(1 if bad else 0)"]
    script.write_text("\n".join(lines) + "\n", encoding="utf-8")
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(script)], capture_output=True, text=True,
                          encoding="utf-8", timeout=120)
    assert done.returncode == 0, done.stdout + done.stderr
