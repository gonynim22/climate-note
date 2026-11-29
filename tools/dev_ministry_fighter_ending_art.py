"""「정부대전」 엔딩 그림 정리(개발 도구, 엔딩 설계 6.2절).

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_ending_art.py <원본 PNG> --name dusk
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_ending_art.py --contact <모아 보기 PNG>
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_ending_art.py --placeholder          (임시 그림 스물넷)

- Codex로 그린 엔딩 그림 스물넷(공통 dusk·night·spring, captain_<식별자> 스물, 크레딧 중간 예고 teaser, 요청서 틀
  ministry_fighter_art/ending_prompt.md)을 게임 자료 `ministry_fighter/data/2026/ending/<이름>.webp`로 바꾼다.
- 꽉 찬 그림이다: 16:9 가운데로 잘라 SIZE(배율 6 화면 1344×756)로 LANCZOS 줄이고 WebP 품질 QUALITY로 저장한다(256색
  PNG는 따뜻한 빛과 밤하늘이 팔레트를 차지해 옷 색이 망가졌다, 설계 6.2).
- 원본 SHA-256 앞 16자는 TABLE(ending_art.json)에 적는다. 원본은 저장소에 넣지 않는다(메인 작업 폴더
  output/design/ministry-fighter-ending/<이름>/).
- 임시 그림(placeholder)은 Codex 그림이 오기 전에 엔진을 만들려고 쓰는 단순한 그라데이션과 도형이다(글자 없음).
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다(tests/test_source_layout.py가 막는다).
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
ENDING = ROOT / "ministry_fighter" / "data" / "2026" / "ending"
OPENING_JSON = ROOT / "ministry_fighter" / "data" / "2026" / "opening" / "opening.json"
TABLE = Path(__file__).resolve().parent / "ministry_fighter_art" / "ending_art.json"

SIZE = (1344, 756)
QUALITY = 75                                             # 2026-11-18 용량 줄이기: 90 → 75(사용자가 비교 그림을 보고 정함, 엔딩 합계 6.98 → 3.82MB)
COMMON = ("dusk", "night", "comfort", "spring")          # comfort: 엔딩 '내민 손'(2026-11-27)


def _roll_call() -> tuple:
    """오프닝 출전 순서 스무 식별자(주장 그림의 차례)."""
    with open(OPENING_JSON, encoding="utf-8") as handle:
        return tuple(json.load(handle)["roll_call"])


ROLL_CALL = _roll_call()
NAMES = COMMON + tuple(f"captain_{ident}" for ident in ROLL_CALL) + ("teaser",)    # 끝은 크레딧 중간 2027 예고(계획 2026-11-19)


def _crop_to_wide(image: Image.Image) -> Image.Image:
    """16:9 가운데로 자른다(넘치는 쪽만)."""
    width, height = image.size
    if width * SIZE[1] > height * SIZE[0]:
        keep = round(height * SIZE[0] / SIZE[1])
        left = (width - keep) // 2
        return image.crop((left, 0, left + keep, height))
    keep = round(width * SIZE[1] / SIZE[0])
    top = (height - keep) // 2
    return image.crop((0, top, width, top + keep))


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


def prepare(source: Path, out: Path, name: str) -> Path:
    """Codex 원본 → out/<name>.webp(16:9 가운데 자르기 → SIZE로 LANCZOS → WebP 품질 QUALITY). TABLE에 원본 해시를 적는다."""
    if name not in NAMES:
        raise ValueError(f"모르는 그림 이름: {name}")
    with Image.open(source) as opened:
        image = _crop_to_wide(opened.convert("RGB"))
    picture = image.resize(SIZE, Image.Resampling.LANCZOS)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{name}.webp"
    picture.save(target, "WEBP", quality=QUALITY, method=6)
    table = _read_table()
    table[name] = {"source": _digest(Path(source))}
    _write_table(table)
    return target


def _tint(name: str) -> tuple:
    """이름마다 다른 임시 그림 색(이름의 SHA-256 앞 세 바이트를 밝게)."""
    head = hashlib.sha256(name.encode("utf-8")).digest()[:3]
    return tuple(96 + value * 159 // 255 for value in head)


def placeholder(out: Path, name: str) -> Path:
    """name의 임시 그림(SIZE): 이름 색에서 어두운 색으로 내려가는 그라데이션, 가운데 원, 아래 25%의 어두운 띠 자리."""
    width, height = SIZE
    top = _tint(name)
    bottom = tuple(value // 3 for value in top)
    image = Image.new("RGB", SIZE)
    draw = ImageDraw.Draw(image)
    for row in range(height):
        share = row / (height - 1)
        draw.line(((0, row), (width, row)), fill=tuple(round(a + (b - a) * share) for a, b in zip(top, bottom)))
    draw.ellipse((width * 3 // 8, height // 6, width * 5 // 8, height // 6 + width // 4), fill=bottom,
                 outline=(240, 240, 248), width=6)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{name}.webp"
    image.save(target, "WEBP", quality=QUALITY, method=6)
    return target


def contact(folder: Path, out: Path) -> Path:
    """주장 그림 스물을 출전 순서대로 5×4 한 장으로 모은다(승인용). 칸 밑에 식별자."""
    tile_w, tile_h, label = 448, 252, 22
    sheet = Image.new("RGB", (tile_w * 5, (tile_h + label) * 4), (20, 20, 28))
    draw = ImageDraw.Draw(sheet)
    for index, ident in enumerate(ROLL_CALL):
        with Image.open(Path(folder) / f"captain_{ident}.webp") as opened:
            picture = opened.convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        x, y = index % 5 * tile_w, index // 5 * (tile_h + label)
        sheet.paste(picture, (x, y))
        draw.text((x + 6, y + tile_h + 4), ident, fill=(255, 220, 80))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", nargs="?", help="Codex 원본 PNG.")
    parser.add_argument("--name", choices=NAMES, help="그림 이름(게임 자료 <이름>.webp).")
    parser.add_argument("--placeholder", action="store_true", help="임시 그림 스물넷을 만든다.")
    parser.add_argument("--contact", metavar="PNG", help="주장 그림 스물의 모아 보기를 쓴다.")
    parser.add_argument("--out", default=str(ENDING), help="쓸 폴더(기본: 연도판 ending 폴더).")
    args = parser.parse_args(argv)
    if args.placeholder:
        for name in NAMES:
            print(f"썼습니다: {placeholder(Path(args.out), name)}")
        return 0
    if args.contact:
        print(f"썼습니다: {contact(Path(args.out), Path(args.contact))}")
        return 0
    if not (args.source and args.name):
        parser.print_help()
        return 2
    try:
        target = prepare(Path(args.source), Path(args.out), args.name)
    except (OSError, ValueError) as error:
        print(f"그림을 만들지 못했습니다({args.name}): {error}")
        return 2
    print(f"썼습니다: {target} ({target.stat().st_size // 1024}KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
