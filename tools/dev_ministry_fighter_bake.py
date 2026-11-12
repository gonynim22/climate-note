"""「정부대전」 캐릭터 시트 굽기: 자세 자료와 겉모습에서 게임이 읽는 PNG 시트와 목록을 만든다.

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_bake.py            # 굽기
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_bake.py --check    # 저장소의 시트가 최신인지 확인

- 결과는 `ministry_fighter/data/2026/sprites/<캐릭터>.png`·`.json`과 `effects.png`·`.json`이다. 그림 자료를 고치면 다시 구워 함께 커밋한다.
- `--check`는 파일을 쓰지 않고, 다시 구운 결과와 다르면 이름을 찍고 1로 끝난다(tests/test_ministry_fighter_tools.py).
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
    parser.add_argument("--check", action="store_true", help="쓰지 않고 저장된 시트가 최신인지만 본다.")
    parser.add_argument("--out", metavar="DIR", help="시트 폴더(기본: ministry_fighter/data/2026/sprites).")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    from PySide6.QtGui import QGuiApplication

    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])  # noqa: F841  (그리기에 필요하다)
    from tools.ministry_fighter_art import sheet

    folder = Path(args.out) if args.out else sheet.SPRITES
    stale = []
    for name, built in sheet.build_all().items():
        if args.check:
            if not sheet.matches(built, folder, name):
                stale.append(name)
        else:
            sheet.save(built, folder, name)
            cells = sum(len(items) for items in built.manifest["animations"].values())
            print(f"{name}: {len(built.manifest['animations'])}개 동작, {cells}장 → {folder / (name + '.png')}")
    if stale:
        print("다시 구워야 하는 시트: " + ", ".join(stale))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
