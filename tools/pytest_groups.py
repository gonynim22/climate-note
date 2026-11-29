"""full·release의 전체 pytest를 두 묶음으로 동시에 돌리고 결과를 하나로 합친다(2026-11-29).

한 프로세스로 돌던 전체 시험(9,525건, 31분)의 절반이 정부대전 계산 시험이었다. 시험은 하나도 빼지 않고, 두 묶음
(정부대전 계산 `game` / 나머지 `app`)으로 나눠 따로 띄운 pytest 두 개로 동시에 돈다.

- `app`은 `pytest tests --ignore=<game 파일>…`이다. 수집 규칙(pytest.ini의 python_files·하위 폴더 등)은 pytest가 그대로
  정하고 game 파일만 뺀다. 그래서 두 묶음을 합치면 예전 `pytest tests`와 같은 시험이 빠짐·겹침 없이 돈다.
- `game`은 `tests/test_ministry_fighter_*.py` 가운데 아래 `KEEP_WITH_APP`을 뺀 파일이다. 창·포커스·클립보드를 쓰거나
  `output/harness`에 실행 폴더를 만들고 그 목록을 비교하는 시험은 `app`에 둔다(두 프로세스가 다투지 않게).
- 묶음마다 앱 데이터 폴더(`<실행 폴더>/appdata-<묶음>`)·임시·캐시·junit·로그를 따로 쓴다. 앱 데이터 폴더의 부모가
  실행 폴더라, 시험이 `CLIMATENOTE_TEST_APPDATA`의 부모에 남기는 증거 그림은 예전처럼 실행 폴더에 남는다.
- 두 junit을 `<실행 폴더>/pytest.xml` 하나로 합친다. 하나라도 junit이 없으면 합치지 않는다(검사기가 실패로 본다).
- 한 묶음이라도 통과한 시험이 0건(전부 skip·0건 수집)이면 그 묶음은 0건(5)으로 본다. 예전 한 프로세스에서는 전체가
  전부 skip일 때만 잡혔다.
- 종료 코드는 더 나쁜 쪽을 돌려준다: 수집·사용 오류(2·3·4 등) > 실패(1) > 0건(5) > 통과(0).
- 정부대전을 걷어낸 빌드(`ministry_fighter/` 없음)는 `app` 하나만 돈다. 게임 폴더가 있는데 game 시험이 없으면 실패다.

`tools/verify.py`가 `full`·`release`의 pytest 단계로 부른다(시간 초과·중단 때 Job이 자식까지 정리한다).
직접 부를 때: `python tools/pytest_groups.py --run-dir output/harness/<실행 폴더>`.
"""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import time

from defusedxml import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
GAME_PREFIX = "test_ministry_fighter_"
# 정부대전 시험이지만 app 묶음에 두는 파일
KEEP_WITH_APP = frozenset({
    "test_ministry_fighter_app.py",       # 앱 창에서 게임 타일을 누른다(포커스)
    "test_ministry_fighter_window.py",    # 게임 창을 띄운다(포커스)
    "test_ministry_fighter_tools.py",     # 미리보기 도구가 output/harness에 실행 폴더를 만들고 그 목록을 비교한다
})
PYTEST_OPTIONS = ("-q", "--timeout=120")
FAILED_TAIL_LINES = 60
POLL_SECONDS = 0.5


def game_files(root=ROOT):
    """game 묶음 파일(저장소 기준 posix 경로). tests 바로 아래의 정부대전 시험에서 KEEP_WITH_APP을 뺀 것."""
    tests = Path(root) / "tests"
    return sorted(path.relative_to(root).as_posix() for path in tests.glob(f"{GAME_PREFIX}*.py")
                  if path.name not in KEEP_WITH_APP)


def plan(root=ROOT):
    """{묶음 이름: pytest 대상 인자}. 게임 폴더가 없으면 app 하나다."""
    game = game_files(root)
    if not game and not (Path(root) / "ministry_fighter").is_dir():
        return {"app": ["tests"]}
    return {"app": ["tests", *(f"--ignore={name}" for name in game)], "game": game}


def group_command(name, targets, run_dir):
    run_dir = Path(run_dir)
    return [sys.executable, "-m", "pytest", *targets, *PYTEST_OPTIONS,
            "--basetemp", str(run_dir / f"pytest-tmp-{name}"),
            "-o", f"cache_dir={run_dir / f'pytest-cache-{name}'}",
            "--junitxml", str(run_dir / f"pytest-{name}.xml")]


def harness_run_dir(run_dir, root=ROOT, names=()):
    """실행 폴더가 저장소 output/harness 바로 아래의 있는 폴더이고, 묶음 산출물이 아직 없는지 확인한다
    (conftest와 같은 경계, 폴더를 만들기 전에). output/harness가 저장소 밖을 가리키는 연결(정션)이어도 거부한다."""
    base = Path(root).resolve()
    harness = (Path(root) / "output" / "harness").resolve()
    resolved = Path(run_dir).resolve()
    if not harness.is_relative_to(base) or resolved.parent != harness or not resolved.is_dir():
        raise ValueError(f"실행 폴더는 {harness} 바로 아래의 있는 폴더여야 합니다(저장소 안): {run_dir}")
    used = [path.name for name in names
            for path in (resolved / f"pytest-{name}.log", resolved / f"pytest-{name}.xml", resolved / f"appdata-{name}")
            if path.exists()]
    if used or (resolved / "pytest.xml").exists():
        raise ValueError(f"이미 쓴 실행 폴더입니다(새 실행 폴더를 쓰세요): {', '.join(used) or 'pytest.xml'}")
    return resolved


def group_env(name, run_dir, base=None):
    """묶음마다 앱 데이터 폴더를 실행 폴더 아래에 따로 둔다(conftest가 수집 전에 security·database 경로를 이 폴더로 정한다).
    run_dir은 harness_run_dir로 확인한 경로여야 한다. 환경 정리는 verify.isolated_env와 같다(직접 실행해도 같은 시험이 돈다)."""
    env = dict(os.environ if base is None else base)
    folder = Path(run_dir) / f"appdata-{name}"
    folder.mkdir(exist_ok=True)
    env.update(LOCALAPPDATA=str(folder), CLIMATENOTE_TEST_APPDATA=str(folder),
               CLIMATENOTE_SKIP_STARTUP_REFRESH="1", PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    env.pop("PYTEST_ADDOPTS", None)      # 바깥 pytest 옵션(--deselect 등)으로 시험이 빠지지 않게
    env.pop("LUNAR_API_KEY", None)       # 키는 release의 공휴일 단계에서만 쓴다
    return env


def combined_exit(codes):
    """묶음들의 pytest 종료 코드를 하나로. 통과(0)는 모두 0일 때뿐이다."""
    codes = list(codes)
    if not codes:
        return 5
    worst_usage = [code for code in codes if code not in (0, 1, 5)]
    if worst_usage:
        return max(worst_usage)
    if 1 in codes:
        return 1
    if 5 in codes:
        return 5
    return 0


def junit_passed(path):
    """junit 한 파일에서 통과한 시험 수(실패·오류·skip이 아닌 testcase)."""
    with open(path, "rb") as stream:
        cases = list(ET.parse(stream).getroot().iter("testcase"))
    return sum(1 for case in cases
               if all(case.find(tag) is None for tag in ("failure", "error", "skipped")))


def merge_junit(paths, target):
    """junit 여럿의 testsuite를 한 testsuites로 합쳐 target에 쓴다(원자적 교체)."""
    suites = []
    for path in paths:
        with open(path, "rb") as stream:
            root = ET.parse(stream).getroot()
        found = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
        suites.extend(ET.tostring(suite, encoding="unicode") for suite in found)
    target = Path(target)
    temporary = target.with_name(target.name + ".tmp")
    with open(temporary, "w", encoding="utf-8", newline="\n") as stream:
        stream.write('<?xml version="1.0" encoding="utf-8"?>\n<testsuites>')
        stream.writelines(suites)
        stream.write("</testsuites>\n")
    os.replace(temporary, target)


def _tail(path, count):
    try:
        with open(path, encoding="utf-8", errors="replace") as stream:
            return stream.readlines()[-count:]
    except OSError as exc:
        return [f"(로그를 읽지 못했습니다: {exc})\n"]


def _wait_all(processes, started, logs):
    """모든 묶음이 끝날 때까지 기다리며 묶음마다 실제로 끝난 시각을 적는다."""
    codes, pending = {}, dict(processes)
    while pending:
        for name, process in list(pending.items()):
            code = process.poll()
            if code is None:
                continue
            codes[name] = code
            del pending[name]
            seconds = round(time.monotonic() - started[name], 1)
            last = "".join(_tail(logs[name], 1)).strip()
            print(f"[{name}] 종료 코드 {code} ({seconds}초) {last}", flush=True)
        if pending:
            time.sleep(POLL_SECONDS)
    return codes


def run(run_dir, root=ROOT):
    groups = plan(root)
    run_dir = harness_run_dir(run_dir, root, names=tuple(groups))
    if "game" in groups and not groups["game"]:
        print("정부대전 폴더가 있는데 game 묶음 시험 파일이 없습니다.", flush=True)
        return 5
    started, processes, logs = {}, {}, {}
    try:
        for name, targets in groups.items():
            command = group_command(name, targets, run_dir)
            logs[name] = run_dir / f"pytest-{name}.log"
            files = len(targets) if name == "game" else "tests 전체 - game"
            print(f"[{name}] 시작(대상 {files}) - {logs[name]}", flush=True)
            with open(logs[name], "wb") as log:
                processes[name] = subprocess.Popen(command, cwd=root, env=group_env(name, run_dir), stdout=log,
                                                   stderr=subprocess.STDOUT, shell=False)
            started[name] = time.monotonic()
        codes = _wait_all(processes, started, logs)
    except BaseException:
        # Ctrl+C든 둘째 묶음 시작 실패(OSError)든, 이미 띄운 묶음을 남기지 않는다(verify 경로에서는 Job도 정리한다)
        for process in processes.values():
            if process.poll() is None:
                process.terminate()
        for process in processes.values():
            process.wait()
        raise
    xmls = {name: run_dir / f"pytest-{name}.xml" for name in groups}
    for name, path in xmls.items():
        if codes[name] == 0 and path.is_file() and junit_passed(path) == 0:
            print(f"[{name}] 통과한 시험이 0건입니다(전부 skip 또는 0건 수집).", flush=True)
            codes[name] = 5
    for name, code in codes.items():
        if code != 0:
            print(f"\n-- [{name}] 로그 끝 {FAILED_TAIL_LINES}줄 --", flush=True)
            print("".join(_tail(logs[name], FAILED_TAIL_LINES)), end="", flush=True)
    missing = [path.name for path in xmls.values() if not path.is_file()]
    if missing:
        print(f"junit이 없어 합치지 않았습니다: {', '.join(missing)}", flush=True)
        return combined_exit([*codes.values(), 3])
    merge_junit(list(xmls.values()), run_dir / "pytest.xml")
    print(f"합친 결과: {run_dir / 'pytest.xml'}", flush=True)
    return combined_exit(codes.values())


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        return run(args.run_dir)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 4


if __name__ == "__main__":
    raise SystemExit(main())
