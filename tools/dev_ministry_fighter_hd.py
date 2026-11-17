"""「정부대전」 128 새 그림을 옛 도트의 몸통 자리에 맞춰 sprites_hd로 굽고, 판정 대조표를 쓴다.

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_hd.py --source <Codex 시험판 폴더>           # 굽기
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_hd.py --source <폴더> --report reach.md     # 굽고 대조표
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_hd.py --report reach.md                     # 대조표만

- 시험판 폴더에는 `<캐릭터>.png`·`.json`(칸 256×208 같은 Codex 결과)이 있어야 한다. `animations.json`이 있으면
  대조표에 자세 이름을 적는다(Codex에 다시 그려 달랄 자세를 가리킨다).
- 결과는 `ministry_fighter/data/2026/sprites_hd/<캐릭터>.png`·`.json`이다(`--out`으로 바꾼다). 맞추는 규칙은
  `tools/ministry_fighter_art/hd_align.py` 머리말.
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다(tests/test_source_layout.py가 막는다).
"""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # `python tools/...` 직접 실행에서 `tools`를 찾게 한다.


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--character", default="climate", help="캐릭터 id(기본: climate).")
    parser.add_argument("--source", metavar="DIR", help="Codex 시험판 폴더(<캐릭터>.png·.json). 없으면 굽지 않는다.")
    parser.add_argument("--out", metavar="DIR", help="시트 폴더(기본: ministry_fighter/data/2026/sprites_hd).")
    parser.add_argument("--dot-scale", type=int, default=3, help="새 그림 몇 화소가 도트 1칸인지(기본 3).")
    parser.add_argument("--report", metavar="MD", help="판정 대조표를 쓸 파일(--out 폴더의 시트를 잰다).")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if not args.source and not args.report:
        build_parser().error("--source나 --report 중 하나는 있어야 합니다")
    if args.dot_scale < 2:
        build_parser().error("--dot-scale은 2 이상이어야 합니다")
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))          # ministry_fighter.content가 app_paths를 쓴다
    from PySide6.QtGui import QGuiApplication

    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])  # noqa: F841  (그림 읽기에 필요하다)
    from tools.ministry_fighter_art import hd_align

    out = Path(args.out) if args.out else hd_align.FINE
    poses = None
    if args.source:
        baked = hd_align.bake(Path(args.source), args.character, out, args.dot_scale)
        cells = sum(len(row) for row in baked.moves.values())
        print(f"{args.character}: {cells}장 중 옮긴 장 {baked.moved}, 가장 크게 {baked.largest:.1f}칸 → "
              f"{out / (args.character + '.png')}")
        poses = hd_align.pilot_poses(Path(args.source))
    if args.report:
        from dataclasses import replace

        from ministry_fighter import content

        if not (out / f"{args.character}.json").is_file():
            print(f"{out}: {args.character} 시트가 없습니다")
            return 1
        character = content.load_edition(content.data_folder()).characters[args.character]
        character = replace(character, sheet_hd=hd_align.fine_sheet(out, args.character))   # --out 시트를 잰다
        report = Path(args.report)
        report.parent.mkdir(parents=True, exist_ok=True)
        with open(report, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(hd_align.report(character, poses))
        print(f"판정 대조표 → {report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
