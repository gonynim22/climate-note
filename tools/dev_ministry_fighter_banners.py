"""「정부대전」 시작·결과 글 그림 굽기: 큰 금속 글자와 결재 도장을 도트 크기 PNG로 만든다.

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_banners.py            # 굽기
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_banners.py --check    # 저장소의 그림이 최신인지 확인

- 결과는 `ministry_fighter/data/banners/<이름>.png`(열두 장)이다. 게임은 'banner:<이름>'으로 그리고(hud.py가 자리를 정하고
  render.py가 보간 없이 키운다), 대전 화면 한 도트가 그림 한 화소다(손질 1묶음 설계 4절 가안).
- 큰 글자: 게임 글꼴(Neo둥근모)을 번짐 없이 찍어 4단 계단 그러데이션으로 칠하고, 획마다 맨 윗줄을 희게, 둘레를 먹색으로
  두르고 오른쪽 아래에 반투명 그림자를 둔다. 도장: 둥근 네모 테두리 두 겹 + 두 글자, 인주가 덜 묻은 자리를 고정 무늬로
  뚫는다. 기울이지 않는다(−4도만 기울여도 16px 글자가 계단에 깨져 읽기 어려웠다). 사무실 고무도장 모양만 쓰고 기관 이름·문양은 넣지 않는다(게임 설계 2절).
  시안은 output/design/ministry-fighter-polish-20261117/mock.py(사용자 2026-11-17 C안).
- 그림은 글자에 딱 맞게 자른다(바깥 투명 여백 없음). `--check`는 파일을 쓰지 않고 다시 구운 그림과 화소(RGBA)가 다르거나
  빠지거나 남는 파일이 있으면 이름을 찍고 1로 끝난다(tests/test_ministry_fighter_tools.py).
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다(tests/test_source_layout.py가 막는다). Pillow·numpy는 개발 환경에만 있다.
"""
import argparse
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "ministry_fighter" / "fonts" / "neodgm.ttf"
OUT = ROOT / "ministry_fighter" / "data" / "banners"

INK = (27, 29, 46)
SHADOW_ALPHA = 150
RED = ((255, 150, 130), (170, 20, 30))
GOLD = ((255, 246, 170), (214, 140, 20))
BLUE = ((200, 235, 255), (40, 110, 210))
ORANGE = ((255, 230, 140), (230, 70, 20))
SILVER = ((235, 240, 248), (120, 130, 150))
STAMP_ALPHA, STAMP_ANGLE = 235, 0       # 기울이면 16px 글자가 계단에 깨진다(−16·−8·−6·−4도 비교, 손질 1묶음 과제 5)

# 이름 → ("word", 글, 글꼴 크기, (위 색, 아래 색)) 또는 ("stamp", 글, 글꼴 크기, 색)
SPECS = {
    "ready": ("word", "READY", 32, BLUE),
    "fight": ("word", "FIGHT!", 32, ORANGE),
    "ko": ("word", "K.O.", 32, RED),
    "victory": ("word", "VICTORY", 32, GOLD),
    "defeat": ("word", "DEFEAT", 32, RED),
    "draw": ("word", "DRAW", 32, SILVER),
    "victory_small": ("word", "VICTORY", 16, GOLD),
    "defeat_small": ("word", "DEFEAT", 16, RED),
    "draw_small": ("word", "DRAW", 16, SILVER),
    "stamp_approve": ("stamp", "승인", 16, (40, 110, 220)),
    "stamp_reject": ("stamp", "반려", 16, (215, 40, 40)),
    "stamp_hold": ("stamp", "보류", 16, (176, 182, 196)),   # 어두운 띠 위에서 보이게 밝은 회색
}


def _glyphs(font: Path, text: str, size: int, margin: int, bold: bool = False) -> Image.Image:
    """글자 모양(L, 255 = 획)을 사방 margin 여백과 함께. bold면 한 화소 오른쪽에 한 번 더 찍는다."""
    face = ImageFont.truetype(str(font), size)
    left, top, right, bottom = face.getbbox(text)
    mask = Image.new("L", (right - left + margin * 2 + (1 if bold else 0), bottom - top + margin * 2), 0)
    draw = ImageDraw.Draw(mask)
    draw.fontmode = "1"                                    # 번짐 없이(도트 글꼴)
    for dx in ((0, 1) if bold else (0,)):
        draw.text((margin - left + dx, margin - top), text, font=face, fill=255)
    return mask


def _dilate(mask: Image.Image, radius: int) -> Image.Image:
    return mask.filter(ImageFilter.MaxFilter(radius * 2 + 1))


def _crop(image: Image.Image) -> Image.Image:
    return image.crop(image.getchannel("A").getbbox())


def word(font: Path, text: str, size: int, colors: tuple) -> Image.Image:
    """큰 금속 글자: 그림자 → 먹 테두리 → 4단 계단 그러데이션 → 획 맨 윗줄 흰 빛."""
    outline = 2 if size >= 32 else 1
    shadow = outline
    mask = _glyphs(font, text, size, outline + shadow + 1)
    outer = _dilate(mask, outline)
    image = Image.new("RGBA", mask.size, (0, 0, 0, 0))
    image.paste(Image.new("RGBA", mask.size, INK + (SHADOW_ALPHA,)), (shadow, shadow), outer)
    image.paste(Image.new("RGBA", mask.size, INK + (255,)), (0, 0), outer)
    strokes = np.array(mask) > 0
    rows = np.where(strokes.any(axis=1))[0]
    first, last = int(rows.min()), int(rows.max())
    top, bottom = colors
    fill = np.zeros(strokes.shape + (4,), dtype=np.uint8)
    for y in range(first, last + 1):
        step = round((y - first) / max(1, last - first) * 4) / 4          # 4단 계단(도트 그림처럼)
        fill[y, :, :3] = [round(a + (b - a) * step) for a, b in zip(top, bottom)]
    fill[..., 3] = 255
    shine = strokes & ~np.vstack([np.zeros((1, strokes.shape[1]), bool), strokes[:-1]])   # 획마다 맨 윗줄
    fill[shine, :3] = 255
    image.paste(Image.fromarray(fill, "RGBA"), (0, 0), mask)
    return _crop(image)


def stamp(font: Path, text: str, size: int, color: tuple) -> Image.Image:
    """결재 도장: 둥근 네모 테두리 두 겹(바깥 2, 안 1) + 굵게 찍은 글자, 테두리의 덜 묻은 자리(기울이지 않는다)."""
    letters = _glyphs(font, text, size, 0, bold=True)
    pad = 5
    width, height = letters.width + pad * 2, letters.height + pad * 2
    shape = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(shape)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=4, outline=255, width=2)
    draw.rounded_rectangle((3, 3, width - 4, height - 4), radius=2, outline=255, width=1)
    ink = np.array(shape)
    ys, xs = np.indices(ink.shape)
    ink[(ink > 0) & ((xs * 7 + ys * 13) % 37 == 0)] = 0                 # 테두리에 인주가 덜 묻은 자리(고정 무늬)
    words = Image.new("L", (width, height), 0)
    words.paste(letters, (pad, pad))
    ink = np.maximum(ink, np.array(words))                               # 글자는 뚫지 않는다(작아서 읽기 어려워진다)
    tilted = Image.fromarray(ink, "L").rotate(STAMP_ANGLE, resample=Image.NEAREST, expand=True)   # 음수 = 시계 방향
    image = Image.new("RGBA", tilted.size, (0, 0, 0, 0))
    image.paste(Image.new("RGBA", tilted.size, color + (STAMP_ALPHA,)), (0, 0), tilted)
    return _crop(image)


def bake(font: Path = FONT) -> dict:
    """이름 → 그림(RGBA)."""
    made = {}
    for name, (kind, text, size, colors) in SPECS.items():
        made[name] = word(font, text, size, colors) if kind == "word" else stamp(font, text, size, colors)
    return made


def _same(image: Image.Image, path: Path) -> bool:
    if not path.is_file():
        return False
    saved = Image.open(path).convert("RGBA")
    return saved.size == image.size and np.array_equal(np.array(saved), np.array(image))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="쓰지 않고 저장된 그림이 최신인지만 본다.")
    parser.add_argument("--out", metavar="DIR", help="그림 폴더(기본: ministry_fighter/data/banners).")
    args = parser.parse_args(argv)
    folder = Path(args.out) if args.out else OUT
    made = bake()
    if args.check:
        stale = [name for name, image in made.items() if not _same(image, folder / f"{name}.png")]
        stale += sorted(path.stem for path in folder.glob("*.png") if path.stem not in made)
        for name in stale:
            print(f"다시 구워야 함: {name}")
        return 1 if stale else 0
    folder.mkdir(parents=True, exist_ok=True)
    for name, image in made.items():
        image.save(folder / f"{name}.png")
        print(f"{name}: {image.width}×{image.height}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
