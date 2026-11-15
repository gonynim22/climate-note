"""「정부대전」 캐릭터 일러스트 정리(개발 도구): Codex로 그린 캐릭터 그림을 팀 짜기 소개 판용 PNG로 바꾼다.

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_art_card.py <원본 PNG> --id climate

- 원본은 밝고 고른 바탕에 인물 하나가 있는 그림이다(2026-11-15 기후부를 Codex로 다시 그린 그림이 처음).
- 네 귀퉁이와 테두리를 따라 바탕과 이어진 칸(바탕 색과 채널마다 차이 THRESH 안)을 투명으로 한다. 인물 안의 밝은 칸
  (흰 운동화 등)은 윤곽에 막혀 바탕과 이어지지 않으므로 남는다. 발밑 그림자처럼 바탕보다 진한 칸도 남는다.
- 인물(투명 아닌 칸)만 잘라 높이 HEIGHT로 줄인다. 알파를 미리 곱해 줄여 가장자리에 바탕색이 번지지 않는다.
- 결과는 ministry_fighter/data/2026/art/<id>.png이고 게임은 그 캐릭터의 소개 판에서 서 있는 도트 대신 이 그림을 그린다.
  원본은 저장소에 넣지 않는다(출처와 해시는 작업 기록에 적는다).
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다(tests/test_source_layout.py가 막는다).
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "ministry_fighter" / "data" / "2026" / "art"
HEIGHT = 480                 # 소개 판 일러스트 상자(높이 61도트)를 배율 8 가까이까지 줄여 그릴 수 있는 높이
THRESH = 24                  # 바탕과 이어진 칸으로 볼 채널마다의 차이
SENTINEL = (255, 0, 254)     # 바탕을 칠해 표시하는 색(그림에 없는 색)


def make_card(source: Path, out: Path, ident: str, height: int = HEIGHT) -> Path:
    """source → out/<ident>.png(투명 바탕, 인물만, 높이 height). 원본이 없으면 FileNotFoundError."""
    source, out = Path(source), Path(out)
    if not source.is_file():
        raise FileNotFoundError(f"{source.name}이 없습니다")
    with Image.open(source) as opened:
        image = opened.convert("RGB")
    marked = image.copy()
    width, tall = marked.size
    seeds = [(x, y) for x in range(0, width, 16) for y in (0, tall - 1)] + \
            [(x, y) for y in range(0, tall, 16) for x in (0, width - 1)]
    background = np.median(np.array([image.getpixel(seed) for seed in seeds]), axis=0)
    for seed in seeds:
        pixel = np.array(marked.getpixel(seed))
        if tuple(pixel) != SENTINEL and np.all(np.abs(pixel - background) <= THRESH):
            ImageDraw.floodfill(marked, seed, SENTINEL, thresh=THRESH)
    pixels = np.asarray(image)
    alpha = np.where(np.all(np.asarray(marked) == SENTINEL, axis=2), 0, 255).astype(np.uint8)
    card = Image.fromarray(np.dstack([pixels, alpha]), "RGBA")
    card = card.crop(card.getbbox())
    size = (max(1, round(card.width * height / card.height)), height)
    card = card.convert("RGBa").resize(size, Image.Resampling.LANCZOS).convert("RGBA")
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{ident}.png"
    card.save(target, optimize=True)
    return target


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", help="원본 캐릭터 그림(PNG).")
    parser.add_argument("--id", required=True, help="캐릭터 식별자(art/<id>.png).")
    parser.add_argument("--out", default=str(ART), help="쓸 폴더(기본: 연도판 art 폴더).")
    args = parser.parse_args(argv)
    try:
        target = make_card(Path(args.source), Path(args.out), args.id)
    except (OSError, ValueError) as error:
        print(f"일러스트를 만들지 못했습니다({Path(args.source).name}): {error}")
        return 2
    print(f"썼습니다: {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
