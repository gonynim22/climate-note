"""「정부대전」 제목 화면 그림 두 장 만들기(개발 도구, 제목 명단 띠 설계 2026-11-27 4절).

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_title_art.py [--out <폴더>]

- `title_backdrop.png`(1344×756): 왼쪽 빨강·오른쪽 파랑 사선 바탕, 경계에 흰 선, 그 위에 대회장 그림(`hall.png`)을 옅게 섞는다.
- `title_band.png`(5760×108): 검은 띠(위아래 금색 1도트) 안에 출전 순서 스무 명의 얼굴(16도트)을 이어 붙인 것을 세 바퀴.
  화면은 이 그림을 -8° 돌려 그리고 `source` 창을 틱마다 옮겨 흐르게 한다(`screens.title_backdrop`). 한 도트는 6px.
- 두 그림은 오프닝 그림(`data/2026/opening/`, `opening.json`의 pictures)이라 앱과 웹 체험판이 같은 이름으로 읽는다.
  기본 출력 폴더가 그 자리다. 같은 입력이면 같은 그림이 나온다(`tests/test_ministry_fighter_tools.py`가 저장소 그림과 맞춰 본다).
- 기본 폴더에 쓰면 오프닝 그림 표(`ministry_fighter_art/opening_art.json`)에 만든 그림의 SHA-256 앞 16자와 이 도구 이름을 적는다
  (Codex 원본이 없는 그림이라 원본 해시 대신 결과 해시).
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다(tests/test_source_layout.py가 막는다).
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OPENING = ROOT / "ministry_fighter" / "data" / "2026" / "opening"
FACES = ROOT / "ministry_fighter" / "data" / "2026" / "faces"
TABLE = Path(__file__).resolve().parent / "ministry_fighter_art" / "opening_art.json"

SCALE = 6                                   # 그림 1도트 = 6px(배율 6 화면과 같다)
VIEW = (224, 126)                           # 게임 화면 도트
RED, BLUE = (0x7D, 0x1A, 0x28), (0x1A, 0x34, 0x74)
SPLIT_TOP, SPLIT_BOTTOM = 134, 90           # 빨강·파랑 경계의 x(도트, 위·아래)
SLASH_HALF, SLASH_ALPHA = 1, 0.85           # 경계 흰 선 반폭(도트)·불투명도
HALL_ALPHA = 0.14                           # 대회장 그림을 섞는 정도
GOLD, BAND_GROUND = (0xF2, 0xB6, 0x32), (0x0B, 0x0D, 0x16)
BAND_FACE, BAND_H, BAND_LAPS = 16, 18, 3    # 얼굴 한 칸·띠 높이(도트), 스무 명을 몇 바퀴 붙일지


def _backdrop(hall: Path) -> Image.Image:
    width, height = VIEW[0] * SCALE, VIEW[1] * SCALE
    image = Image.new("RGB", (width, height), BLUE)
    draw = ImageDraw.Draw(image)
    top, bottom = SPLIT_TOP * SCALE, SPLIT_BOTTOM * SCALE
    draw.polygon(((0, 0), (top, 0), (bottom, height), (0, height)), fill=RED)
    slash = Image.new("L", (width, height), 0)
    half = SLASH_HALF * SCALE
    ImageDraw.Draw(slash).polygon(((top - half, 0), (top + half, 0), (bottom + half, height), (bottom - half, height)),
                                  fill=round(255 * SLASH_ALPHA))
    image.paste((255, 255, 255), (0, 0), slash)
    with Image.open(hall) as opened:
        source = opened.convert("RGB")
    ratio = max(width / source.width, height / source.height)
    scaled = source.resize((round(source.width * ratio), round(source.height * ratio)), Image.Resampling.LANCZOS)
    left, upper = (scaled.width - width) // 2, (scaled.height - height) // 2
    return Image.blend(image, scaled.crop((left, upper, left + width, upper + height)), HALL_ALPHA)


def _band(roll_call: tuple, faces: Path) -> Image.Image:
    cell, height = BAND_FACE * SCALE, BAND_H * SCALE
    edge = (BAND_H - BAND_FACE) // 2 * SCALE
    image = Image.new("RGBA", (cell * len(roll_call) * BAND_LAPS, height), BAND_GROUND + (255,))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, image.width - 1, edge - 1), fill=GOLD + (255,))
    draw.rectangle((0, height - edge, image.width - 1, height - 1), fill=GOLD + (255,))
    for lap in range(BAND_LAPS):
        for index, ident in enumerate(roll_call):
            with Image.open(faces / f"{ident}.png") as opened:
                face = opened.convert("RGBA").resize((cell, cell), Image.Resampling.NEAREST)
            image.alpha_composite(face, ((lap * len(roll_call) + index) * cell, edge))
    return image.convert("RGB")


def build(out: Path, roll_call: tuple, hall: Path, faces: Path) -> tuple:
    """out/title_backdrop.png·out/title_band.png를 쓰고 두 경로를 낸다."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    backdrop, band = out / "title_backdrop.png", out / "title_band.png"
    _backdrop(hall).save(backdrop, optimize=True)
    _band(tuple(roll_call), faces).save(band, optimize=True)
    return backdrop, band


def _record(paths: tuple) -> None:
    """오프닝 그림 표에 만든 그림의 해시를 적는다(다른 줄은 그대로)."""
    with open(TABLE, encoding="utf-8") as handle:
        table = json.load(handle)
    for path in paths:
        table[path.stem] = {"crop": None, "made_by": "tools/dev_ministry_fighter_title_art.py",
                            "source": hashlib.sha256(path.read_bytes()).hexdigest()[:16]}
    with open(TABLE, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(table, ensure_ascii=False, indent=1, sort_keys=True) + "\n")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(OPENING), help="쓸 폴더(기본: 연도판 opening 폴더).")
    args = parser.parse_args(argv)
    with open(OPENING / "opening.json", encoding="utf-8") as handle:
        roll_call = tuple(json.load(handle)["roll_call"])
    made = build(Path(args.out), roll_call, OPENING / "hall.png", FACES)
    for path in made:
        print(f"썼습니다: {path} ({path.stat().st_size // 1024}KB)")
    if Path(args.out).resolve() == OPENING.resolve():
        _record(made)
    return 0


if __name__ == "__main__":
    sys.exit(main())
