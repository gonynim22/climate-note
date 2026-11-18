"""「정부대전」 128 동작 시험판: 캐릭터 준비물 만들기·조립·검사(tools/ministry_fighter_art/hd_pilot.py).

    .\\.venv\\Scripts\\python.exe -B tools/dev_ministry_fighter_pilot.py brief --character defense --out <폴더>
    .\\.venv\\Scripts\\python.exe -B tools/dev_ministry_fighter_pilot.py build --out <폴더>
    .\\.venv\\Scripts\\python.exe -B tools/dev_ministry_fighter_pilot.py check --out <폴더>

- brief: 목표 키의 대기 자세(idle.png), 옛 도트 동작 띠(old/), 판정 목표(brief.json), 참고 그림(refs/), Codex
  요청서(REQUEST.md)를 쓴다. Codex는 그 폴더에서 poses.json과 generated/ 그림 묶음을 만든다.
- build: 그림 묶음을 잘라 시트(<캐릭터>.png·.json)·자세(poses/)·자세 모음(review.png)으로 조립한다. 막히면 종료 코드 2.
- check: 판정 목표와 앞뒤 한계를 대 보고 check.md를 쓴다. 어긋남이 있으면 종료 코드 1.
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다. Codex가 이 명령을 돌리므로 Qt 없이 돈다.
"""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # `python tools/...` 직접 실행에서 `tools`를 찾게 한다.


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    steps = parser.add_subparsers(dest="step", required=True)
    brief = steps.add_parser("brief", help="캐릭터 준비물 폴더를 만든다.")
    brief.add_argument("--character", required=True, help="캐릭터 id.")
    brief.add_argument("--out", required=True, metavar="DIR")
    for name, text in (("build", "그림 묶음을 시트로 조립한다."), ("check", "판정 목표와 대 본다.")):
        steps.add_parser(name, help=text).add_argument("--out", required=True, metavar="DIR")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    from tools.ministry_fighter_art import hd_pilot

    folder = Path(args.out).resolve()
    if args.step == "brief":
        if str(ROOT / "src") not in sys.path:
            sys.path.insert(0, str(ROOT / "src"))      # ministry_fighter.content가 app_paths를 쓴다
        data = hd_pilot.brief(args.character, folder)
        print(f"{args.character}: 목표 키 {data['target_height']}(옛 키×3 {data['fit']['plain_height']}, 겹침 "
              f"{data['fit']['iou']}), 칸 {data['cell']}, 동작 {len(data['anims'])}, 타격 {len(data['hits'])} → {folder}")
        return 0
    if args.step == "build":
        try:
            built = hd_pilot.build(folder)
        except hd_pilot.PilotError as error:
            print(f"조립 멈춤: {error}", file=sys.stderr)
            return 2
        print(f"조립: 자세 {built.poses}개, 묶음 {built.sheets}개, 장 {built.slots}개 → {folder}")
        return 0
    misses = hd_pilot.check(folder)
    print(f"검사: 어긋남 {len(misses)}개 → {folder / 'check.md'}")
    for miss in misses:
        print(f"  {miss.kind} {miss.pose} ({miss.anim} {miss.frame}장): {miss.measured:g}, 목표 {miss.target}")
    return 1 if misses else 0


if __name__ == "__main__":
    raise SystemExit(main())
