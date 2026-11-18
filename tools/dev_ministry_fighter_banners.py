"""「정부대전」 시작·결과 글 그림 굽기: 큰 금속 글자와 결재 도장을 도트 크기 PNG로 만든다.

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_banners.py            # 굽기
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_banners.py --check    # 저장소의 그림이 최신인지 확인

- 결과는 `ministry_fighter/data/banners/<이름>.png`(열두 장)이다. 게임은 'banner:<이름>'으로 그리고(hud.py가 자리를 정하고
  render.py가 보간 없이 키운다), 대전 화면 한 도트가 그림 한 화소다(손질 1묶음 설계 4절 가안).
- 큰 글자: 게임 글꼴(Neo둥근모)을 번짐 없이 찍어 4단 계단 그러데이션으로 칠하고, 획마다 맨 윗줄을 희게, 둘레를 먹색으로
  두르고 오른쪽 아래에 반투명 그림자를 둔다. 도장: 둥근 네모 테두리 두 겹 + 두 글자, 인주가 덜 묻은 자리를 고정 무늬로
  뚫는다. 16px 그대로 기울이면 글자가 계단에 깨져서(−4도만 기울여도) 글자·테두리를 두 배로 키워 4배 크기에서 −10도
  기울인 뒤 줄인다(사용자 2026-11-18 '크게, 기울여'). 사무실 고무도장 모양만 쓰고 기관 이름·문양은 넣지 않는다(게임 설계 2절).
  시안은 output/design/ministry-fighter-polish-20261117/mock.py(사용자 2026-11-17 C안).
- 초필살기 마무리(2026-11-18 컷인 설계): `super_burst`(열두 갈래 흰 별·금빛 속·먹 테두리)와 `super_ring`(흰 고리)은 글이
  아니라 게임이 상자 크기로 부드럽게 키워 그리는 그림이라 크게(128·256화소) 굽고 네 배로 그려 줄여 가장자리를 매끈하게 한다.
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
STAMP_ALPHA, STAMP_ANGLE = 240, -10     # 시계 방향 10도(사용자 2026-11-18 '크게, 기울여'). 16px 그대로 기울이면 글자가 계단에
                                        # 깨져서(손질 1묶음 과제 5) 글자·테두리를 STAMP_SCALE배로 키운 뒤 기울인다
STAMP_SCALE, STAMP_SUPER, STAMP_CUT = 2, 4, 120   # 획 두께 2도트, 4배로 그려 기울인 뒤 줄이고 이 밝기 위만 남긴다
STAMP_SHADOW = (27, 29, 46, 120)        # 오른쪽 아래 1도트 반투명 먹 그림자(배경 위에서 떨어져 보이게)

# 이름 → ("word", 글, 글꼴 크기, (위 색, 아래 색)) 또는 ("stamp", 글, 글꼴 크기, 색[, 배율])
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
    "stamp_approve": ("stamp", "승인", 16, (30, 90, 210)),     # 하늘 배경에서 묻히지 않게 조금 진한 파랑(2026-11-18)
    "stamp_reject": ("stamp", "반려", 16, (215, 40, 40)),
    "stamp_hold": ("stamp", "보류", 16, (176, 182, 196)),     # 어두운 띠 위에서 보이게 밝은 회색
    # 결과 판 모서리의 도장(판의 글을 가리지 않게 1.25배, 2026-11-18)
    "stamp_approve_small": ("stamp", "승인", 16, (30, 90, 210), 1.25),
    "stamp_reject_small": ("stamp", "반려", 16, (215, 40, 40), 1.25),
    "stamp_hold_small": ("stamp", "보류", 16, (176, 182, 196), 1.25),
    # 초필살기 마무리(그림 화소 = 굽는 크기, 게임이 키워 그린다)
    "super_burst": ("burst", "", 128, None),
    "super_ring": ("ring", "", 256, None),
}
FX_SUPER = 4                            # 마무리 그림은 네 배로 그려 줄인다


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


def stamp(font: Path, text: str, size: int, color: tuple, unit: float = STAMP_SCALE) -> Image.Image:
    """결재 도장(2026-11-18 크게·기울여): 굵게 찍은 size px 글자와 둥근 네모 테두리 두 겹(바깥 2, 안 1)을 STAMP_SCALE배로
    키워 STAMP_SUPER배 크기에서 STAMP_ANGLE만큼 기울인 뒤 줄이고, 밝기 STAMP_CUT 위만 남겨 도트로 만든다(계단이 덜 깨진다).
    인주가 덜 묻은 자리는 고정 무늬로 뚫고, 오른쪽 아래에 1도트 먹 그림자를 둔다."""
    k = STAMP_SUPER
    letters = _glyphs(font, text, size, 0, bold=True)
    pad, inset = round(5 * unit), round(3 * unit)
    width, height = round(letters.width * unit) + pad * 2, round(letters.height * unit) + pad * 2
    big = Image.new("L", (width * k, height * k), 0)
    draw = ImageDraw.Draw(big)
    draw.rounded_rectangle((0, 0, width * k - 1, height * k - 1), radius=round(4 * unit * k), outline=255,
                           width=round(2 * unit * k))
    draw.rounded_rectangle((inset * k, inset * k, (width - inset) * k - 1, (height - inset) * k - 1),
                           radius=round(2 * unit * k), outline=255, width=round(unit * k))
    big.paste(255, (pad * k, pad * k), letters.resize((round(letters.width * unit * k), round(letters.height * unit * k)),
                                                       Image.NEAREST))
    tilted = big.rotate(STAMP_ANGLE, resample=Image.BICUBIC, expand=True)          # 음수 = 시계 방향
    ink = np.array(tilted.resize((tilted.width // k, tilted.height // k), Image.BOX)) > STAMP_CUT
    ys, xs = np.indices(ink.shape)
    ink[(xs * 7 + ys * 13) % 31 == 0] = False                                      # 인주가 덜 묻은 자리(고정 무늬)
    ink = np.pad(ink, 1)
    pixels = np.zeros(ink.shape + (4,), np.uint8)
    pixels[1:, 1:][ink[:-1, :-1]] = STAMP_SHADOW
    pixels[ink] = color + (STAMP_ALPHA,)
    return _crop(Image.fromarray(pixels, "RGBA"))


def burst(size: int) -> Image.Image:
    """초필살기 마무리 터짐: 열두 갈래 흰 별 + 금빛 속 + 흰 심, 둘레에 먹 테두리 한 겹(밝은 무대에서도 보이게)."""
    big = size * FX_SUPER
    middle = big / 2

    def star(points: int, outer: float, inner: float, turn: float) -> list:
        return [(middle + np.cos(turn + i * np.pi / points) * (inner if i % 2 else outer),
                 middle + np.sin(turn + i * np.pi / points) * (inner if i % 2 else outer)) for i in range(points * 2)]

    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    edge = FX_SUPER * 2
    draw.polygon(star(12, middle - 1, middle * 0.46, 0.1), fill=INK + (255,))
    draw.polygon(star(12, middle - 1 - edge, middle * 0.46 - edge, 0.1), fill=(255, 255, 255, 255))
    draw.polygon(star(12, middle * 0.62, middle * 0.3, 0.36), fill=(255, 204, 51, 255))
    draw.ellipse((middle - middle * 0.2, middle - middle * 0.2, middle + middle * 0.2, middle + middle * 0.2),
                 fill=(255, 255, 255, 255))
    return image.resize((size, size), Image.LANCZOS)


def ring(size: int) -> Image.Image:
    """초필살기 마무리 고리: 흰 고리 안쪽에 옅은 금빛 줄(굽는 크기의 2.5% 두께)."""
    big = size * FX_SUPER
    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    width = max(FX_SUPER, round(big * 0.025))
    draw.ellipse((1, 1, big - 2, big - 2), outline=(255, 255, 255, 255), width=width)
    inset = width + FX_SUPER
    draw.ellipse((inset, inset, big - 1 - inset, big - 1 - inset), outline=(255, 224, 120, 150), width=FX_SUPER)
    return image.resize((size, size), Image.LANCZOS)


def bake(font: Path = FONT) -> dict:
    """이름 → 그림(RGBA)."""
    made = {}
    for name, (kind, text, size, colors, *unit) in SPECS.items():
        if kind == "burst":
            made[name] = burst(size)
        elif kind == "ring":
            made[name] = ring(size)
        else:
            made[name] = word(font, text, size, colors) if kind == "word" else stamp(font, text, size, colors, *unit)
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
