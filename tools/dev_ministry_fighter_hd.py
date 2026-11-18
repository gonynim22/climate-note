"""「정부대전」 128 새 그림을 옛 도트의 몸통 자리에 맞춰 sprites_hd로 굽고, 판정 대조표를 쓴다.

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_hd.py --source <Codex 시험판 폴더>           # 굽기
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_hd.py --source <폴더> --report reach.md     # 굽고 대조표
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_hd.py --report reach.md                     # 대조표만
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_hd.py --character all --source-root <motion-128> --report-dir <폴더>
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_hd.py --menu            # 메뉴용 작은 시트·얼굴 모음 다시 만들기
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_hd.py --menu --check    # 대전 시트와 맞는지만 본다

- 시험판 폴더에는 `<캐릭터>.png`·`.json`(칸 256×208 같은 Codex 결과)이 있어야 한다. `animations.json`이 있으면
  대조표에 자세 이름을 적는다(Codex에 다시 그려 달랄 자세를 가리킨다).
- 결과는 `ministry_fighter/data/2026/sprites_hd/<캐릭터>.png`·`.json`이다(`--out`으로 바꾼다). 맞추는 규칙은
  `tools/ministry_fighter_art/hd_align.py` 머리말.
- 대전 시트를 구운 뒤에는 `--menu`로 메뉴·오프닝·엔딩용 작은 시트(`sprites_hd/menu/`)도 다시 만든다
  (`tools/ministry_fighter_art/hd_menu.py` 머리말). 시험이 대전 시트와 장마다 화소를 대 본다.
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
    parser.add_argument("--character", default="climate",
                        help="캐릭터 id(기본: climate). all이면 --source-root 아래 시험판이 있는 캐릭터 모두.")
    parser.add_argument("--source", metavar="DIR", help="Codex 시험판 폴더(<캐릭터>.png·.json). 없으면 굽지 않는다.")
    parser.add_argument("--source-root", metavar="DIR", help="--character all: <DIR>/<캐릭터>/ 시험판 폴더들.")
    parser.add_argument("--out", metavar="DIR", help="시트 폴더(기본: ministry_fighter/data/2026/sprites_hd).")
    parser.add_argument("--dot-scale", type=int, default=3, help="새 그림 몇 화소가 도트 1칸인지(기본 3).")
    parser.add_argument("--report", metavar="MD", help="판정 대조표를 쓸 파일(--out 폴더의 시트를 잰다).")
    parser.add_argument("--report-dir", metavar="DIR",
                        help="--character all: 캐릭터마다 <DIR>/<캐릭터>.md와 요약 <DIR>/summary.md.")
    parser.add_argument("--menu", action="store_true",
                        help="sprites_hd의 대전 시트에서 메뉴용 작은 시트·얼굴 모음(sprites_hd/menu)을 다시 만든다.")
    parser.add_argument("--check", action="store_true", help="--menu와 함께: 쓰지 않고 맞는지만 본다(다르면 1).")
    return parser


def _bake_all(args, out: Path) -> int:
    from dataclasses import replace

    from ministry_fighter import content
    from tools.ministry_fighter_art import hd_align

    root = Path(args.source_root)
    edition = content.load_edition(content.data_folder())
    reports = Path(args.report_dir) if args.report_dir else None
    rows = []
    for ident, fighter in edition.fighters.items():
        source = root / ident
        if not (source / f"{ident}.png").is_file():
            continue
        baked = hd_align.bake(source, ident, out, args.dot_scale)
        poses = hd_align.pilot_poses(source)
        fighter = replace(fighter, sheet_hd=hd_align.fine_sheet(out, ident))
        row = hd_align.summary_row(fighter, baked, poses)
        rows.append(row)
        print(f"{ident}: 옮긴 장 {baked.moved}, 가장 크게 {baked.largest:.1f}칸, 판정 {hd_align.REACH_SLACK}칸 넘게 "
              f"다른 타격 {row['far']}(옛 도트보다 나빠짐 {row['worse']}), 벽 {row['walls']}(대기 아님 "
              f"{row['walls_posed']}), 몸통 모름 {row['unknown']}")
        if reports:
            reports.mkdir(parents=True, exist_ok=True)
            with open(reports / f"{ident}.md", "w", encoding="utf-8", newline="\n") as handle:
                handle.write(hd_align.report(fighter, poses))
            from PIL import Image                     # 개발 도구라 Pillow를 쓴다

            Image.fromarray(hd_align.torso_check(fighter), "RGBA").save(reports / f"{ident}-torso.png")
    if not rows:
        print(f"{root}: 구울 시험판이 없습니다")
        return 1
    if reports:
        lines = ["# 128 한꺼번에 굽기 요약", "", f"시험판: `{root}`, 시트: `{out}`", "",
                 f"| 캐릭터 | id | 옮긴 장 | 가장 크게(칸) | 판정 {hd_align.REACH_SLACK}칸 넘게 다른 타격 | "
                 "그중 옛 도트보다 나빠짐 | 벽 장 | 그중 대기 아님 | 몸통 모름 장 |", "|---|---|---|---|---|---|---|---|---|"]
        lines += [f"| {r['name']} | {r['id']} | {r['moved']} | {r['largest']:.1f} | {r['far']} | {r['worse']} | "
                  f"{r['walls']} | {r['walls_posed']} | {r['unknown']} |" for r in rows]
        with open(reports / "summary.md", "w", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join(lines) + "\n")
        print(f"요약 → {reports / 'summary.md'}")
    return 0


def _menu(check: bool) -> int:
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))          # ministry_fighter.content가 app_paths를 쓴다
    from tools.ministry_fighter_art import hd_menu

    if check:
        problems = hd_menu.stale()
        for problem in problems:
            print(problem)
        print("메뉴 시트가 대전 시트와 맞습니다" if not problems else f"다른 곳 {len(problems)}개")
        return 1 if problems else 0
    for line in hd_menu.build():
        print(line)
    print(f"→ {hd_menu.MENU}")
    return 0


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.check and not args.menu:
        build_parser().error("--check는 --menu와 함께 씁니다")
    if args.menu:
        return _menu(args.check)
    every = args.character == "all"
    if every and not args.source_root:
        build_parser().error("--character all에는 --source-root가 있어야 합니다")
    if not every and not args.source and not args.report:
        build_parser().error("--source나 --report 중 하나는 있어야 합니다")
    if args.dot_scale < 2:
        build_parser().error("--dot-scale은 2 이상이어야 합니다")
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))          # ministry_fighter.content가 app_paths를 쓴다
    from PySide6.QtGui import QGuiApplication

    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])  # noqa: F841  (그림 읽기에 필요하다)
    from tools.ministry_fighter_art import hd_align

    out = Path(args.out) if args.out else hd_align.FINE
    if every:
        return _bake_all(args, out)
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
        character = content.load_edition(content.data_folder()).fighters[args.character]    # 진화 보스 포함
        character = replace(character, sheet_hd=hd_align.fine_sheet(out, args.character))   # --out 시트를 잰다
        report = Path(args.report)
        report.parent.mkdir(parents=True, exist_ok=True)
        with open(report, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(hd_align.report(character, poses))
        print(f"판정 대조표 → {report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
