"""「정부대전」 올려치기 전용 그림: Codex 준비물, A·B 비교판, 고른 그림 넣기(설계 2026-11-23).

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_launch_art.py --prepare climate,defense --out <WORK>
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_launch_art.py --board batch1 climate,defense --out <WORK>
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_launch_art.py --adopt climate:a defense:b --out <WORK>

- `--prepare`: 캐릭터마다 `<WORK>/<id>/a`·`b` 후보 폴더(canon·idle·walk·guide 그림, codex_prompt.md, generated/).
  Codex는 그 폴더에서 `generated/launch.png`(3×2 칸, 첫 칸 대기)를 그린다(계획 과제 2 Step 2의 명령).
- `--board NAME IDS`: 후보마다 `<WORK>/<id>/<후보>/sheet/`에 넣어 보고 재서 `<WORK>/<NAME>_board.png`·
  `<NAME>_numbers.md`와 캐릭터마다 `<WORK>/<id>/board.png`를 쓴다. 넣지 못한 후보는 이유를 적고 넘어간다.
- `--adopt id:후보 ...`: 저장소 `sprites_hd/<id>`에 넣고 `characters/<id>.json`의 launch를 바꾼다(이미 바꿨으면 둔다).
  그 뒤 `sheet.LAUNCH_DRAWN`에 더하고 도트 시트를 다시 굽는다(`dev_ministry_fighter_bake.py`). 목록에 없는 캐릭터는
  남은 단계를 출력한다(그 전에는 도트 시트에 launch가 없어 연도판이 읽히지 않는다).
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다(tests/test_source_layout.py가 막는다).
"""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
for _path in (ROOT, ROOT / "src"):                   # `python tools/...` 직접 실행에서 `tools`와 app_paths를 찾게 한다
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
CANDIDATES = ("a", "b")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--prepare", metavar="IDS", help="쉼표로 캐릭터: 후보 a·b 준비물 폴더를 만든다.")
    parser.add_argument("--board", nargs=2, metavar=("NAME", "IDS"), help="묶음 이름과 캐릭터: 후보를 넣어 보고 잰다.")
    parser.add_argument("--adopt", nargs="+", metavar="ID:CAND", help="고른 후보를 저장소 시트와 자료에 넣는다.")
    parser.add_argument("--out", required=True, metavar="DIR", help="작업 폴더(추적 안 함).")
    return parser


def _board(name: str, ids: list[str], work: Path, edition) -> None:
    from tools.ministry_fighter_art import hd_pilot, launch_art

    rows, report = [], [f"# {name} 올려치기 후보", ""]
    for ident in ids:
        columns = [(launch_art.current_label(ident), launch_art.FINE, None, "")]
        report += [f"## {ident}", ""]
        for cand in CANDIDATES:
            strip = work / ident / cand / "generated" / "launch.png"
            if not strip.is_file():
                columns.append((cand.upper(), None, None, "그림 없음"))
                report.append(f"- {cand.upper()}: 그림 없음")
                continue
            folder = work / ident / cand / "sheet"
            try:
                added = launch_art.add_launch(ident, strip, out=folder)
            except (hd_pilot.PilotError, ValueError) as error:
                columns.append((cand.upper(), None, None, str(error)[:60]))
                report.append(f"- {cand.upper()}: 넣지 못함 — {error}")
                continue
            measured = launch_art.measure(ident, folder, edition=edition)
            columns.append((cand.upper(), folder, measured, ""))
            report.append(f"- {cand.upper()}: 배율 {added.scale}, 옮김 {list(added.moves)}, 얼굴 {list(measured.faces)}, "
                          f"앞끝 {measured.reach['fine']}(상자 {measured.reach['box']}, 빌린 장 {measured.reach['dot']}), "
                          f"헛침 {'있음' if measured.worse else '없음'}, 벽 {measured.walls}")
        report.append("")
        rows.append((ident, columns))
        launch_art.board([(ident, columns)], work / ident / "board.png")
    launch_art.board(rows, work / f"{name}_board.png")
    (work / f"{name}_numbers.md").write_text("\n".join(report), encoding="utf-8", newline="\n")
    print(f"{work / f'{name}_board.png'}, {work / f'{name}_numbers.md'}")


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if not (args.prepare or args.board or args.adopt):
        print("--prepare, --board, --adopt 가운데 하나를 준다")
        return 2
    from PySide6.QtGui import QGuiApplication

    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])  # noqa: F841  (그림 읽기에 필요하다)
    from ministry_fighter import content
    from tools.ministry_fighter_art import launch_art

    work = Path(args.out)
    if args.prepare:
        edition = content.load_edition(content.data_folder())
        for ident in args.prepare.split(","):
            for cand in CANDIDATES:
                print(launch_art.prepare(ident, work / ident / cand, edition=edition))
    if args.board:
        _board(args.board[0], args.board[1].split(","), work, content.load_edition(content.data_folder()))
    if args.adopt:
        adopted = []
        for item in args.adopt:
            ident, cand = item.split(":")
            added = launch_art.add_launch(ident, work / ident / cand / "generated" / "launch.png")
            path = launch_art.CHARACTERS / f"{ident}.json"
            if not launch_art.uses_own_art(path):
                launch_art.retarget_data(path)
            adopted.append(ident)
            print(f"{ident}: 후보 {cand.upper()} 칸 {list(added.cells)}, 옮김 {list(added.moves)}")
        for line in launch_art.steps_left(adopted):
            print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
