"""「정부대전」 첫판 이야기 그림 정리(개발 도구, 4판 대회·첫판 이야기 설계 2026-11-26 6.5·7절).

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_prologue_art.py <원본 PNG> --name climate [--cut 2]
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_prologue_art.py --contact <모아 보기 PNG>
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_prologue_art.py --placeholder          (임시 그림 마흔, 저장소 자료 폴더에 바로 돌리면 1컷 그림을 덮는다: --out을 준다)

- Codex로 그린 첫판 이야기 그림 마흔(주장마다 1컷·2컷, 요청서 틀 ministry_fighter_art/prologue_prompt.md)을 게임 자료
  `ministry_fighter/data/2026/prologue/prologue_<식별자>.webp`(1컷)·`prologue_<식별자>_2.webp`(2컷, 설계 6.7)로 바꾼다.
- 엔딩 그림 도구(dev_ministry_fighter_ending_art)와 같은 방식이다: 16:9 가운데로 잘라 SIZE(1344×756)로 LANCZOS 줄이고 WebP
  품질 QUALITY(75)로 저장한다. 자르기·해시·크기·품질은 그 도구의 것을 그대로 쓴다.
- 원본 SHA-256 앞 16자는 TABLE(prologue_art.json)에 그림 열쇠(`<식별자>`·`<식별자>_2`)로 적는다. 원본은 저장소에 넣지 않는다(메인 작업 폴더
  output/design/ministry-fighter-prologue/<식별자>/).
- 임시 그림(placeholder)은 Codex 그림이 오기 전에 엔진을 만들려고 쓰는 밤색 그라데이션과 도형이다(글자 없음).
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다(tests/test_source_layout.py가 막는다).
"""
import argparse
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # `python tools/...` 직접 실행에서 `tools`를 찾게 한다.

from tools.dev_ministry_fighter_ending_art import QUALITY, ROLL_CALL, SIZE, _crop_to_wide, _digest, _tint  # noqa: E402

CUTS = (1, 2)                                            # 1컷·2컷(설계 6.7, ministry_fighter.prologue.CUTS와 같다)


def _key(ident: str, cut: int) -> str:
    """그림 열쇠(ministry_fighter.prologue.picture_key와 같다): 1컷은 식별자, 2컷은 `<식별자>_2`."""
    if ident not in ROLL_CALL or cut not in CUTS:
        raise ValueError(f"모르는 주장·컷: {ident} {cut}")
    return ident if cut == 1 else f"{ident}_{cut}"

PROLOGUE = ROOT / "ministry_fighter" / "data" / "2026" / "prologue"
TABLE = Path(__file__).resolve().parent / "ministry_fighter_art" / "prologue_art.json"


def _read_table() -> dict:
    if not TABLE.is_file():
        return {}
    with open(TABLE, encoding="utf-8") as handle:
        return json.load(handle)


def _write_table(table: dict) -> None:
    with open(TABLE, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(table, ensure_ascii=False, indent=1, sort_keys=True) + "\n")


def prepare(source: Path, out: Path, ident: str, cut: int = 1) -> Path:
    """Codex 원본 → out/prologue_<열쇠>.webp(16:9 가운데 자르기 → SIZE로 LANCZOS → WebP 품질 QUALITY). TABLE에 원본 해시."""
    key = _key(ident, cut)
    with Image.open(source) as opened:
        image = _crop_to_wide(opened.convert("RGB"))
    picture = image.resize(SIZE, Image.Resampling.LANCZOS)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"prologue_{key}.webp"
    picture.save(target, "WEBP", quality=QUALITY, method=6)
    table = _read_table()
    table[key] = {"source": _digest(Path(source))}
    _write_table(table)
    return target


def placeholder(out: Path, ident: str, cut: int = 1) -> Path:
    """임시 그림(SIZE): 밤하늘처럼 어두운 그라데이션, 오른쪽 위 불 켜진 창 하나, 왼쪽 아래 주장 자리 원(2컷은 색이 다르다)."""
    key = _key(ident, cut)
    width, height = SIZE
    tint = _tint(f"prologue_{key}")
    top, bottom = tuple(value // 4 for value in tint), tuple(value // 9 for value in tint)
    image = Image.new("RGB", SIZE)
    draw = ImageDraw.Draw(image)
    for row in range(height):
        share = row / (height - 1)
        draw.line(((0, row), (width, row)), fill=tuple(round(a + (b - a) * share) for a, b in zip(top, bottom)))
    draw.rectangle((width * 3 // 4, height // 8, width * 3 // 4 + 90, height // 8 + 70), fill=(250, 214, 120))
    draw.ellipse((width // 8, height // 4, width // 8 + width // 4, height // 4 + width // 4), fill=tint,
                 outline=(240, 240, 248), width=6)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"prologue_{key}.webp"
    image.save(target, "WEBP", quality=QUALITY, method=6)
    return target


def contact(folder: Path, out: Path, cut: int = 1) -> Path:
    """첫판 이야기 cut컷 그림 스물을 출전 순서대로 5×4 한 장으로 모은다(승인용). 칸 밑에 식별자."""
    tile_w, tile_h, label = 448, 252, 22
    sheet = Image.new("RGB", (tile_w * 5, (tile_h + label) * 4), (20, 20, 28))
    draw = ImageDraw.Draw(sheet)
    for index, ident in enumerate(ROLL_CALL):
        with Image.open(Path(folder) / f"prologue_{_key(ident, cut)}.webp") as opened:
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
    parser.add_argument("--name", choices=ROLL_CALL, help="주장 식별자(게임 자료 prologue_<식별자>.webp).")
    parser.add_argument("--cut", type=int, choices=CUTS, default=1, help="1컷(기본) 또는 2컷(설계 6.7).")
    parser.add_argument("--placeholder", action="store_true", help="임시 그림 마흔(두 컷)을 만든다.")
    parser.add_argument("--contact", metavar="PNG", help="그림 스물의 모아 보기를 쓴다.")
    parser.add_argument("--out", default=str(PROLOGUE), help="쓸 폴더(기본: 연도판 prologue 폴더).")
    args = parser.parse_args(argv)
    if args.placeholder:
        for ident in ROLL_CALL:
            for cut in CUTS:
                print(f"썼습니다: {placeholder(Path(args.out), ident, cut)}")
        return 0
    if args.contact:
        print(f"썼습니다: {contact(Path(args.out), Path(args.contact), args.cut)}")
        return 0
    if not (args.source and args.name):
        parser.print_help()
        return 2
    try:
        target = prepare(Path(args.source), Path(args.out), args.name, args.cut)
    except (OSError, ValueError) as error:
        print(f"그림을 만들지 못했습니다({args.name}): {error}")
        return 2
    print(f"썼습니다: {target} ({target.stat().st_size // 1024}KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
