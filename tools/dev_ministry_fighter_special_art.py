"""「정부대전」 특수기 그림 다시 그리기: Codex 준비물, A·B 비교판, 고른 그림 넣기(2026-11-27).

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_special_art.py --prepare culture,interior --out <WORK>
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_special_art.py --board specials culture,interior --out <WORK>
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_special_art.py --adopt culture:a interior:b --out <WORK>

- `--prepare`: 캐릭터마다 `<WORK>/<id>/a`·`b` 후보 폴더(canon·idle·walk·guide 그림, codex_prompt.md, generated/).
  Codex는 그 폴더에서 `generated/special.png`(4×2 칸, 첫 칸 대기)를 그린다.
- `--board NAME IDS`: 후보마다 `<WORK>/<id>/<후보>/sheet/`에 넣어 보고 재서 `<WORK>/<NAME>_board.png`·
  `<NAME>_numbers.md`와 캐릭터마다 `<WORK>/<id>/board.png`를 쓴다. 넣지 못한 후보는 이유를 적고 넘어간다.
- `--adopt id:후보 ...`: 저장소 `sprites_hd/<id>.png`의 그 동작 칸을 덮어쓴다(목록·자료·도트 시트는 그대로).
- 다시 그릴 기술과 동작안은 `tools/ministry_fighter_art/special_art.py`의 REDRAWS.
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
    parser.add_argument("--adopt", nargs="+", metavar="ID:CAND", help="고른 후보를 저장소 새 그림 시트에 넣는다.")
    parser.add_argument("--out", required=True, metavar="DIR", help="작업 폴더(추적 안 함).")
    return parser


def _board(name: str, ids: list[str], work: Path, edition) -> None:
    from tools.ministry_fighter_art import hd_pilot, special_art

    rows, report = [], [f"# {name} 특수기 후보", ""]
    for ident in ids:
        columns = [("지금", special_art.FINE, special_art.measure(ident, special_art.FINE, edition=edition), "")]
        report += [f"## {ident} {special_art.REDRAWS[ident].anim}", ""]
        for cand in CANDIDATES:
            strip = work / ident / cand / "generated" / special_art.STRIP
            if not strip.is_file():
                columns.append((cand.upper(), None, None, "그림 없음"))
                report.append(f"- {cand.upper()}: 그림 없음")
                continue
            folder = work / ident / cand / "sheet"
            try:
                done = special_art.replace_special(ident, strip, out=folder)
            except (hd_pilot.PilotError, ValueError) as error:
                columns.append((cand.upper(), None, None, str(error)[:60]))
                report.append(f"- {cand.upper()}: 넣지 못함 — {error}")
                continue
            measured = special_art.measure(ident, folder, edition=edition)
            columns.append((cand.upper(), folder, measured, ""))
            reach = ", ".join(f"{row['move'].rsplit('_', 1)[-1]} {row['hit']}타 {row['fine']}(상자 {row['box']}, "
                              f"도트 {row['dot']})" for row in measured.reach)
            report.append(f"- {cand.upper()}: 배율 {done.scale}, 옮김 {list(done.moves)}, 얼굴 {list(measured.faces)}, "
                          f"키 {list(measured.heights)}, 앞끝 {reach}, "
                          f"헛침 {len(measured.worse) or '없음'}, 벽 {measured.walls}")
        report.append("")
        rows.append((ident, columns))
        special_art.board([(ident, columns)], work / ident / "board.png", edition=edition)
    special_art.board(rows, work / f"{name}_board.png", edition=edition)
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
    from tools.ministry_fighter_art import special_art

    work = Path(args.out)
    if args.prepare:
        edition = content.load_edition(content.data_folder())
        for ident in args.prepare.split(","):
            for cand in CANDIDATES:
                print(special_art.prepare(ident, work / ident / cand, edition=edition))
    if args.board:
        _board(args.board[0], args.board[1].split(","), work, content.load_edition(content.data_folder()))
    if args.adopt:
        for item in args.adopt:
            ident, cand = item.split(":")
            done = special_art.replace_special(ident, work / ident / cand / "generated" / special_art.STRIP)
            print(f"{ident}: 후보 {cand.upper()} 칸 {list(done.cells)}, 옮김 {list(done.moves)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
