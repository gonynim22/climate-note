"""full·release의 두 묶음 동시 실행기(tools/pytest_groups.py): 빠짐·겹침 없는 나눔, 격리, 합친 결과, 종료 코드."""

import os
from pathlib import Path
import shutil
import sys

import pytest

from tools import pytest_groups as groups_tool
from tools import verify

ROOT = Path(__file__).resolve().parent.parent
EMPTY_RUN = "def test_ok():\n    assert True\n"


HAS_GAME = (ROOT / "ministry_fighter").is_dir()
needs_game = pytest.mark.skipif(not HAS_GAME, reason="정부대전을 걷어낸 빌드: app 묶음 하나만 돈다")


def test_without_the_game_this_repository_runs_one_group():
    if HAS_GAME:
        assert set(groups_tool.plan()) == {"app", "game"}
    else:
        assert groups_tool.plan() == {"app": ["tests"]}


def test_game_files_use_the_pytest_file_pattern():
    """game은 파일을 직접 넘겨 pytest의 python_files 거름을 건너뛴다. 규칙이 test_*.py 그대로여야 두 묶음 합이 `pytest tests`다."""
    import configparser
    config = configparser.ConfigParser()
    config.read(ROOT / "pytest.ini", encoding="utf-8")
    assert config["pytest"]["testpaths"].split() == ["tests"]
    assert config["pytest"]["python_files"].split() == ["test_*.py"]
    assert "norecursedirs" not in config["pytest"] and "addopts" not in config["pytest"]


@needs_game
def test_app_group_is_the_whole_suite_without_the_game_files():
    """app은 pytest가 tests를 스스로 모으고 game 파일만 뺀다: 합치면 예전 `pytest tests`와 같다."""
    plan = groups_tool.plan()
    assert plan["app"] == ["tests", *(f"--ignore={name}" for name in plan["game"])]
    assert plan["game"] and len(plan["game"]) == len(set(plan["game"]))
    for name in plan["game"]:
        path = ROOT / name
        assert path.is_file() and path.parent == ROOT / "tests" and path.name.startswith("test_ministry_fighter_")


@needs_game
def test_game_group_keeps_away_from_windows_and_harness_folders():
    """창·포커스·클립보드, output/harness 실행 폴더를 쓰는 시험은 app에만 있다(두 프로세스가 다투지 않게)."""
    plan = groups_tool.plan()
    for kept in groups_tool.KEEP_WITH_APP:
        assert f"tests/{kept}" not in plan["game"]
    markers = (".show()", "showFullScreen", "waitExposed", "qWaitForWindow", "activateWindow", "clipboard",
               "qtbot", '"harness"', "output/harness", "create_run_dir", "prepare_run", "dev_ministry_fighter_preview", "theme_preview")
    for name in plan["game"]:
        text = (ROOT / name).read_text(encoding="utf-8")
        for marker in markers:
            assert marker not in text, (name, marker)


def test_build_without_the_game_runs_only_the_app_group(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_text(EMPTY_RUN, encoding="utf-8")
    assert groups_tool.plan(tmp_path) == {"app": ["tests"]}
    (tmp_path / "ministry_fighter").mkdir()                       # 게임은 있는데 시험이 없다 → 빈 game 묶음(실패)
    assert groups_tool.plan(tmp_path) == {"app": ["tests"], "game": []}


def test_each_group_gets_its_own_folders(tmp_path):
    command = groups_tool.group_command("game", ["tests/test_a.py"], tmp_path)
    assert command[:4] == [sys.executable, "-m", "pytest", "tests/test_a.py"]
    assert "--timeout=120" in command and "-q" in command
    assert str(tmp_path / "pytest-tmp-game") in command and str(tmp_path / "pytest-game.xml") in command
    assert f"cache_dir={tmp_path / 'pytest-cache-game'}" in command


def test_each_group_gets_its_own_app_data_folder_beside_the_evidence(tmp_path):
    env = groups_tool.group_env("app", tmp_path, {"PATH": "x", "CLIMATENOTE_TEST_APPDATA": "ignored",
                                                  "PYTEST_ADDOPTS": "--deselect tests/test_a.py", "LUNAR_API_KEY": "k"})
    assert env["CLIMATENOTE_TEST_APPDATA"] == env["LOCALAPPDATA"] == str(tmp_path / "appdata-app")
    assert (tmp_path / "appdata-app").is_dir() and env["PATH"] == "x"
    assert "PYTEST_ADDOPTS" not in env and "LUNAR_API_KEY" not in env     # verify.isolated_env와 같은 정리
    assert env["PYTHONIOENCODING"] == "utf-8" and env["CLIMATENOTE_SKIP_STARTUP_REFRESH"] == "1"
    # 증거 그림은 CLIMATENOTE_TEST_APPDATA의 부모(실행 폴더)에 남는다(예: test_emoji_rendering)
    assert Path(env["CLIMATENOTE_TEST_APPDATA"]).parent == tmp_path


@pytest.mark.parametrize("outside", ["output", "output/not-harness", "output/harness"])
def test_run_dir_must_sit_directly_in_the_harness_folder(tmp_path, outside):
    (tmp_path / outside).mkdir(parents=True, exist_ok=True)
    with pytest.raises(ValueError):
        groups_tool.harness_run_dir(tmp_path / outside, root=tmp_path)
    assert list((tmp_path / outside).glob("appdata-*")) == []          # 확인 전에 폴더를 만들지 않는다


@pytest.mark.parametrize("left", ["pytest-app.log", "pytest-game.xml", "appdata-game", "pytest.xml"])
def test_a_used_run_dir_is_refused_before_writing(tmp_path, left):
    run_dir = tmp_path / "output" / "harness" / "run"
    run_dir.mkdir(parents=True)
    target = run_dir / left
    if "." in left:
        target.write_text("이전 결과", encoding="utf-8")
    else:
        target.mkdir()
    with pytest.raises(ValueError, match="이미 쓴"):
        groups_tool.harness_run_dir(run_dir, root=tmp_path, names=("app", "game"))
    assert sorted(path.name for path in run_dir.iterdir()) == [left]          # 이전 결과를 덮어쓰지 않는다


@pytest.mark.parametrize("codes, expected", [
    ([0, 0], 0), ([0, 1], 1), ([1, 1], 1), ([0, 5], 5), ([1, 5], 1), ([2, 1], 2), ([0, 4], 4),
    ([3, 2], 3), ([0, 3221225477], 3221225477), ([], 5),
])
def test_combined_exit_reports_the_worse_group(codes, expected):
    assert groups_tool.combined_exit(codes) == expected


def test_merged_junit_counts_both_groups(tmp_path):
    first, second = tmp_path / "a.xml", tmp_path / "b.xml"
    verify.atomic_text(first, "<testsuites><testsuite name='pytest'><testcase name='ok'/>"
                              "<testcase name='bad'><failure/></testcase></testsuite></testsuites>")
    verify.atomic_text(second, "<testsuite name='pytest'><testcase name='skip'><skipped/></testcase></testsuite>")
    groups_tool.merge_junit([first, second], tmp_path / "pytest.xml")
    assert verify.junit_result(tmp_path / "pytest.xml") == {
        "tests": 3, "failures": 1, "errors": 0, "skipped": 1, "passed": 1}
    assert groups_tool.junit_passed(first) == 1 and groups_tool.junit_passed(second) == 0


def test_merge_rejects_entities(tmp_path):
    from defusedxml import DefusedXmlException
    bad = tmp_path / "a.xml"
    bad.write_text('<!DOCTYPE testsuite [<!ENTITY a "x">]><testsuite><testcase name="&a;"/></testsuite>',
                   encoding="utf-8")
    with pytest.raises(DefusedXmlException):
        groups_tool.merge_junit([bad], tmp_path / "pytest.xml")
    assert not (tmp_path / "pytest.xml").exists()


def _mini_root(tmp_path, app_source, game_source):
    """작은 저장소: tests 아래 앱 쪽·게임 쪽 시험 파일 하나씩, 실행 폴더는 output/harness 바로 아래."""
    root = tmp_path / "root"
    (root / "tests").mkdir(parents=True)
    (root / "ministry_fighter").mkdir()
    verify.atomic_text(root / "pytest.ini", "[pytest]\n")
    verify.atomic_text(root / "tests" / "test_app_side.py", app_source)
    verify.atomic_text(root / "tests" / "test_ministry_fighter_side.py", game_source)
    run_dir = root / "output" / "harness" / "run"
    run_dir.mkdir(parents=True)
    return root, run_dir


SKIP_ALL = "import pytest\n@pytest.mark.skip(reason='not run')\ndef test_skip():\n    pass\n"


@pytest.mark.parametrize("app_source, game_source, expected, counts", [
    (EMPTY_RUN, EMPTY_RUN, 0, (2, 0)),
    (EMPTY_RUN, "def test_g():\n    assert False\n", 1, (2, 1)),
    ("raise ValueError('collection failed')\n", EMPTY_RUN, 2, None),
    ("# 시험 없음\n", EMPTY_RUN, 5, (1, 0)),
    (EMPTY_RUN, SKIP_ALL, 5, (2, 0)),                     # 한 묶음만 전부 skip이어도 통과가 아니다(검토 2026-11-29)
])
def test_real_groups_run_at_once_and_merge(tmp_path, app_source, game_source, expected, counts):
    root, run_dir = _mini_root(tmp_path, app_source, game_source)
    assert groups_tool.run(run_dir, root=root) == expected
    for name in ("app", "game"):
        assert (run_dir / f"pytest-{name}.log").is_file()
        assert (run_dir / f"appdata-{name}").is_dir()
    if counts is not None:
        result = verify.junit_result(run_dir / "pytest.xml")
        assert (result["tests"], result["failures"]) == counts
    # app 묶음은 game 파일을 다시 돌리지 않는다
    assert "test_ministry_fighter_side" not in (run_dir / "pytest-app.xml").read_text(encoding="utf-8")


def test_game_folder_without_game_tests_fails(tmp_path):
    root, run_dir = _mini_root(tmp_path, EMPTY_RUN, EMPTY_RUN)
    (root / "tests" / "test_ministry_fighter_side.py").unlink()
    assert groups_tool.run(run_dir, root=root) == 5


def test_build_without_the_game_passes_with_the_app_group_alone(tmp_path):
    root, run_dir = _mini_root(tmp_path, EMPTY_RUN, EMPTY_RUN)
    (root / "tests" / "test_ministry_fighter_side.py").unlink()
    shutil.rmtree(root / "ministry_fighter")
    assert groups_tool.run(run_dir, root=root) == 0
    assert verify.junit_result(run_dir / "pytest.xml")["passed"] == 1


def test_verify_full_fails_when_a_group_fails(tmp_path, monkeypatch):
    """검사기에서 끝까지: 한 묶음만 실패해도 full은 실패(1)이고 합친 결과에 두 묶음이 다 있다."""
    root, run_dir = _mini_root(tmp_path, EMPTY_RUN, "def test_g():\n    assert False\n")
    monkeypatch.setattr(verify, "create_run_dir", lambda: run_dir)
    # 실제 isolated_env처럼 출력은 UTF-8이다(cp949 콘솔에서도 로그가 깨지지 않게)
    monkeypatch.setattr(verify, "isolated_env", lambda _: {**os.environ, "PYTHONIOENCODING": "utf-8"})
    monkeypatch.setattr(verify, "doctor", lambda: {"errors": []})
    monkeypatch.setattr(verify, "source_snapshot", lambda: {"head": "test", "files": {}})
    monkeypatch.setattr(verify, "pytest_command", lambda _p, _e, run: [
        sys.executable, "-c",
        f"import sys; sys.path.insert(0, {str(ROOT)!r}); from tools import pytest_groups as g; "
        f"raise SystemExit(g.run({str(run)!r}, root={str(root)!r}))"])
    assert verify.execute("full") == 1
    report = verify.read_json(run_dir / "result.json")
    assert report["tests"]["tests"] == 2 and report["tests"]["failures"] == 1
