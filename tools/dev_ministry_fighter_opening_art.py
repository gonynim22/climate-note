"""「정부대전」 오프닝 그림 정리(개발 도구, 오프닝 설계 6절).

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_opening_art.py <원본 PNG> --name burst
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_opening_art.py <원본 PNG> --name eyes_climate --crop 0,480,1760,314
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_opening_art.py --contact <모아 보기 PNG>
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_opening_art.py --placeholder          (임시 그림 열넷)

- Codex로 그린 오프닝 그림 열넷(ministry_fighter.opening.PICTURES, 요청서 틀 ministry_fighter_art/opening_prompt.md)을
  게임 자료 `ministry_fighter/data/2026/opening/<이름>.png`로 바꾼다.
- SIZES는 게임 자료 그림의 최대 크기(화소)다. 배율 6 화면(1344×756)에 맞추고 키우지는 않는다.
- KEYED는 오려 낸 그림이다: #FF00FF 바탕(무대 도구와 같은 거리 KEY_DISTANCE)과 분홍이 섞인 가장자리(min(빨강, 파랑) −
  초록 > FRINGE)를 투명으로 하고 주제만 남겨 자른다. 나머지는 꽉 찬 그림이다. Codex는 가로 띠를 2:1로 그리므로 눈매 띠는
  crop(x, y, w, h)으로 잘라 쓴다.
- 알파를 미리 곱해 LANCZOS로 줄이고 256색 이하로 저장한다. 원본 SHA-256 앞 16자와 crop은 TABLE에 적는다.
- 임시 그림(placeholder)은 Codex 그림이 오기 전에 엔진을 만들려고 쓰는 단순 도형이다(글자 없음).
- 원본은 저장소에 넣지 않는다(메인 작업 폴더 output/design/ministry-fighter-opening/<이름>/).
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다(tests/test_source_layout.py가 막는다).
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OPENING = ROOT / "ministry_fighter" / "data" / "2026" / "opening"
TABLE = Path(__file__).resolve().parent / "ministry_fighter_art" / "opening_art.json"

SIZES = {
    "logo_title": (1100, 320), "logo_year": (420, 160), "hall": (1512, 756),
    "eyes_climate": (1344, 240), "eyes_defense": (1344, 240), "clash": (1344, 756), "bosses": (1344, 756),
    "burst": (768, 768), "speed": (1344, 756), "wind": (768, 768), "spirit": (768, 768), "versus": (640, 400),
    "ink": (1344, 320), "sparkle": (256, 256), "group": (1344, 756),
    "title_backdrop": (1344, 756), "title_band": (5760, 108),     # 제목 명단 띠(실제 그림은 dev_ministry_fighter_title_art가 만든다)
}
KEYED = frozenset({"logo_title", "logo_year", "bosses", "burst", "speed", "wind", "spirit", "versus", "ink", "sparkle"})
KEY = np.array([255, 0, 255])
KEY_DISTANCE = 120                                  # 이보다 #FF00FF에 가까우면(채널 차이 합) 바탕
FRINGE = 60                                         # min(빨강, 파랑) − 초록이 이보다 크면 분홍과 섞인 가장자리
_PLACEHOLDER = {                                    # 임시 그림의 바탕·도형 색
    "logo_title": "#f2c94c", "logo_year": "#f2994a", "hall": "#7fb3d5", "eyes_climate": "#25a797",
    "eyes_defense": "#6f8a3c", "clash": "#f5f0e6", "bosses": "#101018", "burst": "#fff4b0", "speed": "#ffffff",
    "wind": "#7fe0d0", "spirit": "#c8d870", "versus": "#e0b040", "ink": "#c0202a", "sparkle": "#fff8d0",
    "group": "#f0c890", "title_backdrop": "#4a2440", "title_band": "#0b0d16",
}


def _key_out(image: Image.Image) -> Image.Image:
    """#FF00FF 바탕과 분홍이 섞인 가장자리를 투명으로 한 RGBA, 주제의 상자로 자른다."""
    pixels = np.asarray(image.convert("RGB")).astype(np.int16)
    fringe = np.minimum(pixels[..., 0], pixels[..., 2]) - pixels[..., 1] > FRINGE
    keep = (np.abs(pixels - KEY).sum(axis=2) >= KEY_DISTANCE) & ~fringe
    alpha = np.where(keep, 255, 0).astype(np.uint8)
    cut = Image.fromarray(np.dstack([pixels.astype(np.uint8), alpha]), "RGBA")
    box = cut.getchannel("A").getbbox()
    return cut.crop(box) if box is not None else cut


def _fit(image: Image.Image, size: tuple) -> Image.Image:
    """size 안에 비율을 지켜 줄인다(키우지 않는다). 알파를 미리 곱해 가장자리에 바탕색이 번지지 않게."""
    scale = min(size[0] / image.width, size[1] / image.height, 1.0)
    target = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
    if target == image.size:
        return image
    return image.convert("RGBa").resize(target, Image.Resampling.LANCZOS).convert("RGBA")


def prepare(source: Path, out: Path, name: str, crop: tuple | None = None, colors: int = 256) -> Path:
    """Codex 원본 → out/<name>.png. crop(x, y, w, h)은 맞추기 전에 자르는 원본 상자."""
    with Image.open(source) as opened:
        image = opened.convert("RGB")
    if crop is not None:
        x, y, w, h = crop
        image = image.crop((x, y, x + w, y + h))
    if name in KEYED:
        picture = _fit(_key_out(image), SIZES[name]).quantize(colors, method=Image.Quantize.FASTOCTREE)
    else:
        picture = _fit(image.convert("RGBA"), SIZES[name]).convert("RGB").quantize(colors)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{name}.png"
    picture.save(target, optimize=True)
    return target


def placeholder(out: Path, name: str) -> Path:
    """name의 임시 그림(SIZES 크기). 꽉 찬 그림은 색 바탕에 사선 띠, 오려 낸 그림은 투명 바탕에 테두리 있는 타원."""
    width, height = SIZES[name]
    color = _PLACEHOLDER[name]
    if name in KEYED:
        image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        ImageDraw.Draw(image).ellipse((width // 10, height // 10, width * 9 // 10, height * 9 // 10), fill=color,
                                      outline="#202030", width=max(2, min(width, height) // 40))
    else:
        image = Image.new("RGB", (width, height), color)
        draw = ImageDraw.Draw(image)
        for left in range(-height, width, height // 2):
            draw.polygon(((left, height), (left + height // 4, height), (left + height + height // 4, 0),
                          (left + height, 0)), fill="#e8e8f0")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{name}.png"
    image.save(target, optimize=True)
    return target


def contact(folder: Path, out: Path) -> Path:
    """게임 자료 그림 열넷을 바둑판 바탕(투명 자리가 보이게)에 한 장으로 모은다(승인용)."""
    tiles = []
    for name in SIZES:
        with Image.open(Path(folder) / f"{name}.png") as opened:
            picture = opened.convert("RGBA")
        picture.thumbnail((448, 252))
        tile = Image.new("RGB", (460, 280), (48, 52, 64))
        board = Image.new("RGB", picture.size, (200, 200, 200))
        draw = ImageDraw.Draw(board)
        for y in range(0, picture.height, 12):
            for x in range(y // 12 % 2 * 12, picture.width, 24):
                draw.rectangle((x, y, x + 11, y + 11), fill=(160, 160, 160))
        board.paste(picture, (0, 0), picture)
        tile.paste(board, ((460 - picture.width) // 2, 4))
        ImageDraw.Draw(tile).text((6, 262), name, fill=(255, 220, 80))
        tiles.append(tile)
    sheet = Image.new("RGB", (460 * 4, 280 * ((len(tiles) + 3) // 4)), (20, 20, 28))
    for index, tile in enumerate(tiles):
        sheet.paste(tile, (index % 4 * 460, index // 4 * 280))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def _digest(path: Path) -> str:
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()[:16]


def _read_table() -> dict:
    if not TABLE.is_file():
        return {}
    with open(TABLE, encoding="utf-8") as handle:
        return json.load(handle)


def _write_table(table: dict) -> None:
    with open(TABLE, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(table, ensure_ascii=False, indent=1, sort_keys=True) + "\n")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", nargs="?", help="Codex 원본 PNG.")
    parser.add_argument("--name", choices=sorted(SIZES), help="그림 이름(게임 자료 <이름>.png).")
    parser.add_argument("--crop", help="맞추기 전에 자를 원본 상자 x,y,w,h.")
    parser.add_argument("--placeholder", action="store_true", help="임시 그림 열넷을 만든다.")
    parser.add_argument("--contact", metavar="PNG", help="게임 자료 그림 열넷의 모아 보기를 쓴다.")
    parser.add_argument("--out", default=str(OPENING), help="쓸 폴더(기본: 연도판 opening 폴더).")
    args = parser.parse_args(argv)
    if args.placeholder:
        for name in SIZES:
            print(f"썼습니다: {placeholder(Path(args.out), name)}")
        return 0
    if args.contact:
        print(f"썼습니다: {contact(Path(args.out), Path(args.contact))}")
        return 0
    if not (args.source and args.name):
        parser.print_help()
        return 2
    try:
        crop = tuple(int(value) for value in args.crop.split(",")) if args.crop else None
        if crop is not None and len(crop) != 4:
            raise ValueError("crop은 x,y,w,h 넷입니다")
        target = prepare(Path(args.source), Path(args.out), args.name, crop)
    except (OSError, ValueError) as error:
        print(f"그림을 만들지 못했습니다({args.name}): {error}")
        return 2
    table = _read_table()
    table[args.name] = {"source": _digest(Path(args.source)), "crop": list(crop) if crop else None}
    _write_table(table)
    with Image.open(target) as made:
        print(f"썼습니다: {target} {made.size} ({target.stat().st_size // 1024}KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
