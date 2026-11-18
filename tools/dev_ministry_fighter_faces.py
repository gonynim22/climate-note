"""「정부대전」 대전 얼굴 칸 그림 굽기: 대표 일러스트에서 얼굴을 정사각형으로 잘라 126×126 PNG로 만든다.

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_faces.py              # 굽기
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_faces.py --check      # 저장소의 그림이 최신인지 확인
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_faces.py --guess      # 표에 없는 캐릭터의 처음 값을 표에 더한다
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_faces.py --sheet 모음.png

- 자를 자리는 표 `ministry_fighter/data/2026/face_boxes.json`({캐릭터: [왼쪽, 위, 변]}, 대표 일러스트 화소)다. 게임도 이
  표로 초필살기 컷인의 얼굴을 맞춘다(2026-11-18 컷인 설계, 도구 폴더에서 옮겼다). 사용자 결정(2026-11-18):
  얼굴을 꽉 차게(이마~턱). 처음 값은 `--guess`가 머리 쪽 피부색 덩어리로 어림하고 모음 사진을 보며 손으로 고친다.
- 결과는 `ministry_fighter/data/2026/faces/<캐릭터>.png`(126×126 = 얼굴 칸 21도트 × 배율 6, RGBA, LANCZOS)다. 게임은 키운
  화면에 칸 크기로 부드럽게 줄여 그리고(render.ScenePainter.overlay), 그림이 없으면 도트 얼굴을 그린다(손질 3묶음 설계).
- `--check`는 파일을 쓰지 않고 다시 구운 그림과 화소(RGBA)가 다르거나 빠지거나 남는 파일이 있으면 이름을 찍고 1로 끝난다.
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다(tests/test_source_layout.py가 막는다). Pillow·numpy는 개발 환경에만 있다.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "ministry_fighter" / "data" / "2026" / "art"
OUT = ROOT / "ministry_fighter" / "data" / "2026" / "faces"
TABLE = ROOT / "ministry_fighter" / "data" / "2026" / "face_boxes.json"
SIZE = 126


def load(table: Path = TABLE) -> dict:
    return json.loads(table.read_text(encoding="utf-8")) if table.is_file() else {}


def bake_one(ident: str, box) -> Image.Image:
    art = Image.open(ART / f"{ident}.png").convert("RGBA")
    left, top, side = box
    return art.crop((left, top, left + side, top + side)).resize((SIZE, SIZE), Image.LANCZOS)


def guess(ident: str) -> list:
    """머리 쪽(불투명 부분 위 45%) 피부색 화소의 가장 큰 가로 띠 묶음으로 얼굴 정사각형을 어림한다(손으로 고칠 처음 값)."""
    art = np.asarray(Image.open(ART / f"{ident}.png").convert("RGBA")).astype(int)
    r, g, b, a = art[..., 0], art[..., 1], art[..., 2], art[..., 3]
    solid = a > 128
    rows = np.flatnonzero(solid.any(axis=1))
    first, last = rows[0], rows[-1]
    skin = solid & (r > 170) & (r > g) & (g > b) & (r - b > 35) & (r - b < 140) & (g > 110)
    skin[int(first + (last - first) * 0.45):] = False
    from scipy import ndimage                     # 개발 환경에만 있다(이 어림에서만 쓴다)
    labels, count = ndimage.label(skin)
    sizes = ndimage.sum(skin, labels, range(1, count + 1)) if count else []
    big = [index + 1 for index, size in enumerate(sizes) if size >= 0.25 * max(sizes)]
    if not big:
        side = int((last - first) * 0.22)
        middle = int(np.flatnonzero(solid[first:first + side].any(axis=0)).mean())
        return [middle - side // 2, int(first), side]
    face = min(big, key=lambda label: np.nonzero(labels == label)[0].min())      # 가장 위의 큰 피부 덩어리 = 얼굴
    ys, xs = np.nonzero(labels == face)
    top, bottom, left, right = ys.min(), ys.max(), xs.min(), xs.max()
    side = int(max(bottom - top, right - left) * 1.3)
    centre_x, centre_y = (left + right) / 2, (top + bottom) / 2 - side * 0.04
    return [int(centre_x - side / 2), int(centre_y - side / 2), side]


def sheet(table: dict, path: Path) -> None:
    names = sorted(table)
    columns = 6
    tile = SIZE + 8
    rows = -(-len(names) // columns)
    canvas = Image.new("RGBA", (columns * tile + 8, rows * tile + 8), (0x3b, 0x44, 0x66, 255))
    for index, name in enumerate(names):
        canvas.alpha_composite(bake_one(name, table[name]), (8 + (index % columns) * tile, 8 + (index // columns) * tile))
    canvas.convert("RGB").save(path)


def same(image: Image.Image, path: Path) -> bool:
    if not path.is_file():
        return False
    saved = Image.open(path).convert("RGBA")
    return saved.size == image.size and np.array_equal(np.asarray(saved), np.asarray(image))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="쓰지 않고 저장된 그림이 최신인지만 본다.")
    parser.add_argument("--guess", action="store_true", help="표에 없는 캐릭터의 처음 값을 어림해 표에 더한다.")
    parser.add_argument("--sheet", metavar="PNG", help="표의 얼굴을 한 장에 모은 사진을 쓴다.")
    parser.add_argument("--out", metavar="DIR", help="그림 폴더(기본: ministry_fighter/data/2026/faces).")
    args = parser.parse_args(argv)
    table = load()
    if args.guess:
        for path in sorted(ART.glob("*.png")):
            table.setdefault(path.stem, guess(path.stem))
        TABLE.write_text(json.dumps(table, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"표: {len(table)}명")
    if args.sheet:
        sheet(table, Path(args.sheet))
        print(f"모음: {args.sheet}")
        return 0
    folder = Path(args.out) if args.out else OUT
    if args.check:
        stale = [name for name, box in table.items() if not same(bake_one(name, box), folder / f"{name}.png")]
        stale += sorted(path.stem for path in folder.glob("*.png") if path.stem not in table)
        for name in stale:
            print(f"다시 구워야 함: {name}")
        return 1 if stale else 0
    if not args.guess:
        folder.mkdir(parents=True, exist_ok=True)
        for name, box in table.items():
            bake_one(name, box).save(folder / f"{name}.png")
        print(f"얼굴 {len(table)}장 → {folder}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
