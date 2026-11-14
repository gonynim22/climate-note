"""「정부대전」 무대 그림 만들기(개발 도구): 배경 그림 한 장을 무대 크기(320×126 도트) 그림으로 줄인다.

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_stage.py <원본 PNG> --name plaza

- 폭을 무대 폭(320)에 맞춰 줄이고(LANCZOS) 위(하늘)를 잘라 126줄을 남긴다. 바닥은 원본의 아래 끝 그대로다.
  줄였을 때 126줄이 안 되는 납작한 그림은 받지 않는다(2로 끝낸다).
- 색을 64개로 줄여(번짐 없이) 캐릭터 도트처럼 또렷하게 한다. 같은 원본이면 같은 그림이 나온다.
- 결과는 ministry_fighter/data/2026/stages/<name>.png이고 연도판 edition.json의 stages가 그 이름을 가리킨다.
  원본은 저장소에 넣지 않는다(출처와 해시는 작업 기록에 적는다).
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다(tests/test_source_layout.py가 막는다).
"""
import argparse
from pathlib import Path
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:                       # `python tools/...` 직접 실행에서 게임 모듈을 찾게 한다
    sys.path.insert(0, str(ROOT))

from ministry_fighter.view_math import STAGE_W, VIEW_H  # noqa: E402

STAGES = ROOT / "ministry_fighter" / "data" / "2026" / "stages"
COLORS = 64


def stage_image(source: Image.Image, colors: int = COLORS) -> Image.Image:
    """원본 → 무대 크기(STAGE_W×VIEW_H) RGB 그림. 줄인 높이가 VIEW_H보다 작으면 ValueError."""
    height = round(source.height * STAGE_W / source.width)
    if height < VIEW_H:
        raise ValueError(f"그림이 너무 납작합니다: 폭 {STAGE_W}로 줄이면 높이 {height} < {VIEW_H}")
    small = source.convert("RGB").resize((STAGE_W, height), Image.Resampling.LANCZOS)
    small = small.crop((0, height - VIEW_H, STAGE_W, height))
    return small.quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", help="원본 배경 그림(PNG 등).")
    parser.add_argument("--name", required=True, help="무대 이름(stages/<name>.png).")
    parser.add_argument("--out", default=str(STAGES), help="쓸 폴더(기본: 연도판 stages 폴더).")
    args = parser.parse_args(argv)
    source = Path(args.source)
    try:
        with Image.open(source) as opened:
            stage = stage_image(opened)
    except (OSError, ValueError) as error:
        print(f"무대 그림을 만들지 못했습니다({source.name}): {error}")
        return 2
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stage.save(out / f"{args.name}.png", optimize=True)
    print(f"썼습니다: {out / (args.name + '.png')} ({STAGE_W}×{VIEW_H}, 색 {len(stage.getcolors(1 << 16))}개)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
