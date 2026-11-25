"""「정부대전」 2027 예고 그림의 가슴 상징만 색을 살린다(개발 도구, 손질 다섯 설계 9절, 2026-11-25).

    .\\.venv\\Scripts\\python.exe -m tools.ministry_fighter_art.teaser_logos --original <원본> --colored <Codex 결과> --out <PNG>
    .\\.venv\\Scripts\\python.exe -m tools.ministry_fighter_art.teaser_logos --original <원본> --tint --out <PNG>

- 사용자 2026-11-25: "가운데 심볼(로고)이 PC에서 잘 안 보인다, 캐릭터는 흑백, 로고만 컬러풀하게."
- 캐릭터·배경 화소는 원본 그대로 두고, teaser_logos.json의 상자 안에서만 바꾼다. 덧붙인 뒤(WebP로 줄이기 전) 상자 밖
  화소가 원본과 하나라도 다르면 멈춘다.
- composite: Codex가 상징만 다시 칠한 그림에서 상자 안이면서 원본보다 채도가 오른 화소만 가장자리를 흐려 덧붙인다.
- tint(갈래 3, Codex 결과가 어긋났을 때): 원본 상자 안의 밝은 획을 가면 삼아 표의 색을 입힌다.
- 결과 PNG는 tools/dev_ministry_fighter_ending_art.py <PNG> --name teaser 로 게임 자료(WebP 품질 75)가 된다.
- 개발 도구라 배포에 넣지 않는다.
"""
import argparse
import json
from pathlib import Path
import re
import sys

from PIL import Image, ImageChops, ImageFilter

MARKS = Path(__file__).resolve().parent / "teaser_logos.json"
LIFT = 24                    # 상자 안에서 이만큼(0~255) 채도가 오른 화소만 상징으로 본다
FEATHER = 2                  # 가면 가장자리 흐림(화소)


def is_color(value) -> bool:
    return isinstance(value, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", value) is not None


def load_marks(path: Path = MARKS) -> list:
    """상징 표: [{"name", "box": [x, y, w, h], "color"}] (1344×756 그림 좌표)."""
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)["marks"]


def _box_mask(size: tuple, boxes) -> Image.Image:
    mask = Image.new("L", size, 0)
    for x, y, w, h in boxes:
        mask.paste(255, (x, y, x + w, y + h))
    return mask


def outside_changed(a: Image.Image, b: Image.Image, boxes) -> int:
    """상자 밖에서 a와 b가 다른 화소 수."""
    diff = ImageChops.difference(a.convert("RGB"), b.convert("RGB")).convert("L").point(lambda v: 255 if v else 0)
    outside = ImageChops.invert(_box_mask(a.size, boxes))
    return sum(ImageChops.multiply(diff, outside).histogram()[1:])


def _quantile(grey: Image.Image, share: float) -> int:
    """회색 그림 밝기의 share 분위(0~255)."""
    counts, goal, seen = grey.histogram(), share * grey.width * grey.height, 0
    for value, count in enumerate(counts):
        seen += count
        if seen >= goal:
            return value
    return 255


def _soft(mask: Image.Image, boxes, feather: int) -> Image.Image:
    """가장자리를 feather 화소만큼 흐리되 상자 밖으로는 번지지 않게 상자 가면으로 다시 자른다."""
    return ImageChops.multiply(mask.filter(ImageFilter.GaussianBlur(feather)), _box_mask(mask.size, boxes))


def composite(original: Image.Image, colored: Image.Image, boxes, feather: int = FEATHER) -> Image.Image:
    """상자 안이면서 colored의 채도가 original보다 LIFT 넘게 오른 화소만 colored에서 가져온다."""
    original, colored = original.convert("RGB"), colored.convert("RGB").resize(original.size, Image.LANCZOS)
    rise = ImageChops.subtract(colored.convert("HSV").getchannel("S"), original.convert("HSV").getchannel("S"))
    picked = ImageChops.multiply(rise.point(lambda v: 255 if v > LIFT else 0), _box_mask(original.size, boxes))
    if feather:
        picked = ImageChops.lighter(picked, _soft(picked, boxes, feather))
    return Image.composite(colored, original, picked)


def tint(original: Image.Image, boxes, colors) -> Image.Image:
    """상자마다 원본 밝기에서 바탕(상자 안 어두운 쪽)을 뺀 만큼을 가면으로 그 색을 입힌다."""
    out = original.convert("RGB").copy()
    for (x, y, w, h), color in zip(boxes, colors):
        piece = out.crop((x, y, x + w, y + h))
        grey = piece.convert("L")
        floor = _quantile(grey, 0.25)
        mask = grey.point(lambda v: max(0, min(255, (v - floor) * 6)))
        paint = Image.new("RGB", piece.size, color)
        out.paste(Image.composite(paint, piece, mask), (x, y))
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--original", required=True, help="예고 그림 원본(teaser-2027-shadow-hanbok.webp).")
    parser.add_argument("--colored", help="Codex가 상징만 다시 칠한 그림.")
    parser.add_argument("--tint", action="store_true", help="Codex 없이 표의 색을 입힌다.")
    parser.add_argument("--out", required=True, help="쓸 PNG.")
    args = parser.parse_args(argv)
    marks = load_marks()
    boxes = [tuple(mark["box"]) for mark in marks]
    with Image.open(args.original) as source:
        original = source.convert("RGB")
    if args.tint:
        out = tint(original, boxes, [mark["color"] for mark in marks])
    elif args.colored:
        with Image.open(args.colored) as source:
            out = composite(original, source.convert("RGB"), boxes)
    else:
        parser.error("--colored 또는 --tint가 필요합니다")
    changed = outside_changed(original, out, boxes)
    if changed:
        print(f"상자 밖 화소 {changed}개가 바뀌었습니다", file=sys.stderr)
        return 1
    out.save(args.out)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
