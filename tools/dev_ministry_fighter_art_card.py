"""「정부대전」 캐릭터 일러스트 정리(개발 도구): Codex로 그린 캐릭터 그림을 선택 화면 오른쪽 판용 PNG로 바꾼다.

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_art_card.py <원본 PNG> --id climate --top 212 --bottom 1172
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_art_card.py <원본 PNG> --id climate      (잰 값 표에서 읽는다)

- 원본은 밝고 고른 바탕에 인물 하나가 있는 그림이다(선택 화면 설계 7절, 요청서 틀 ministry_fighter_art/select_art_prompt.md).
- 네 귀퉁이와 테두리를 따라 바탕과 이어진 칸(바탕 색과 채널마다 차이 THRESH 안)을 투명으로 한다. 인물 안의 밝은 칸
  (흰 운동화 등)은 윤곽에 막혀 바탕과 이어지지 않으므로 남는다. 발 근처 띠(발바닥에서 몸 높이 1/8 위부터)의 옅은 회색
  그림자는 바탕처럼 지나가 함께 지워진다(그림자가 두 발에 닿아 다리 사이 바탕을 가두지 않게).
- 열 명이 같은 배율이 되게 맞춘다(선택 화면 설계 5절, 사용자 결정 2026-11-15 '키 차이 살리기'): 사람이 원본을 보고 잰
  몸의 머리 꼭대기 줄(top, 모자·머리카락은 넣고 새싹 같은 머리 위 장식·들어 올린 장비는 뺀다)·발바닥 줄(bottom, 그 줄
  포함)로, 몸 높이(bottom + 1 − top)가 대전 도트 칸 수 × ART_PX_PER_DOT 화소가 되게 줄인다. 발바닥 아래는 버리고
  (발바닥 = 그림 아래 끝), 가로는 인물(장비까지)만 남긴다. 게임은 모든 일러스트를 한 배율로 그리고, 발바닥을 같은 줄에,
  그림 가운데를 오른쪽 판 가운데에 둔다(몸 가운데로 맞추면 넓게 뻗은 장비가 한쪽에서 크게 잘린다).
- 알파를 미리 곱해 LANCZOS로 줄이고(가장자리에 바탕색이 번지지 않는다) 256색 이하로 줄여 저장한다(한 장 400KB 목표).
- 잰 값은 원본 SHA-256 앞 16자와 함께 TABLE(ministry_fighter_art/select_art.json)에 적어 다시 만들 수 있게 한다.
- 대전 도트가 아직 없는 캐릭터(오프닝에 먼저 나오는 열 명, 오프닝 설계 6.1)는 `--dots N`으로 키를 주고 표에 함께 적는다.
  그 캐릭터의 도트가 생기면 표의 dots와 시트의 칸 수가 같아야 한다(다르면 표를 고쳐 다시 만든다).
- 결과는 ministry_fighter/data/2026/art/<id>.png다. 원본은 저장소에 넣지 않는다(출처와 해시는 작업 기록에 적는다).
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
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # `python tools/...` 직접 실행에서 `tools`·`ministry_fighter`를 찾게 한다.

from ministry_fighter.view_math import ART_PX_PER_DOT  # noqa: E402  (경로를 넣은 뒤 불러온다)

ART = ROOT / "ministry_fighter" / "data" / "2026" / "art"
TABLE = Path(__file__).resolve().parent / "ministry_fighter_art" / "select_art.json"
THRESH = 24                  # 바탕과 이어진 칸으로 볼 채널마다의 차이
GREY_SPREAD, GREY_LIGHT = 28, 100   # 발 근처 띠에서 바탕처럼 지나가는 그림자 회색(채널 차 이하, 밝기 이상)
FLOOR_SHARE = 8              # 발 근처 띠: 발바닥에서 몸 높이의 1/8 위부터


def _cut_out(image: Image.Image, floor: int | None = None) -> Image.Image:
    """테두리와 이어진 바탕을 투명으로 한 RGBA. 바탕은 테두리 색(중앙값)과 채널마다 THRESH 안인 칸이다.

    floor(줄 번호)를 주면 그 줄부터 아래의 옅은 회색(채널 차 GREY_SPREAD 이하, 밝기 GREY_LIGHT 이상) 칸도 바탕처럼
    지나간다: 발밑 그림자가 두 발에 닿아 다리 사이 바탕을 가두는 일을 막는다(그림자도 함께 지워진다). 어두운 윤곽은
    지나가지 않으므로 윤곽 안의 흰 운동화·회색 옷은 남는다."""
    pixels = np.asarray(image).astype(np.int16)
    tall, width = pixels.shape[:2]
    seeds = [(x, y) for x in range(0, width, 16) for y in (0, tall - 1)] + \
            [(x, y) for y in range(0, tall, 16) for x in (0, width - 1)]
    background = np.median(np.array([pixels[y, x] for x, y in seeds]), axis=0)
    passable = np.all(np.abs(pixels - background) <= THRESH, axis=2)
    if floor is not None:
        grey = (pixels.max(axis=2) - pixels.min(axis=2) <= GREY_SPREAD) & (pixels.mean(axis=2) >= GREY_LIGHT)
        passable[floor:] |= grey[floor:]
    mask = Image.fromarray(np.where(passable, 255, 0).astype(np.uint8), "L").copy()   # 배열과 메모리를 나누지 않게
    for seed in seeds:
        if mask.getpixel(seed) == 255:
            ImageDraw.floodfill(mask, seed, 128)
    alpha = np.where(np.asarray(mask) == 128, 0, 255).astype(np.uint8)
    return Image.fromarray(np.dstack([np.asarray(image), alpha]), "RGBA")


def make_card(source: Path, out: Path, ident: str, *, top: int, bottom: int, dots: int,
              px_per_dot: int = ART_PX_PER_DOT, colors: int = 256) -> Path:
    """source → out/<ident>.png(투명 바탕, 인물만, 몸 높이 dots × px_per_dot, 발바닥 = 아래 끝).
    원본이 없으면 FileNotFoundError, 잰 값이 틀리면 ValueError."""
    source, out = Path(source), Path(out)
    if not source.is_file():
        raise FileNotFoundError(f"{source.name}이 없습니다")
    if not (0 <= top < bottom) or dots <= 0 or px_per_dot <= 0:
        raise ValueError(f"잰 값이 맞지 않습니다(top {top}, bottom {bottom})")
    with Image.open(source) as opened:
        card = _cut_out(opened.convert("RGB"), floor=bottom - (bottom + 1 - top) // FLOOR_SHARE)
    box = card.getbbox()
    if box is None or not (box[1] <= bottom < card.height):
        raise ValueError("발바닥 줄이 인물 안에 있지 않습니다")
    card = card.crop((box[0], box[1], box[2], bottom + 1))                  # 발바닥 아래는 버린다
    scale = dots * px_per_dot / (bottom + 1 - top)
    size = (max(1, round(card.width * scale)), max(1, round(card.height * scale)))
    card = card.convert("RGBa").resize(size, Image.Resampling.LANCZOS).convert("RGBA")
    card = card.quantize(colors, method=Image.Quantize.FASTOCTREE)
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{ident}.png"
    card.save(target, optimize=True)
    return target


def _digest(path: Path) -> str:
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()[:16]


def _read_table(path: Path) -> dict:
    if not path.is_file():
        return {}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _write_table(path: Path, table: dict) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(table, ensure_ascii=False, indent=1, sort_keys=True) + "\n")


def _dots(ident: str, table: dict) -> int:
    """대전 도트 칸 수(키). 표에 dots가 있으면(대전 도트가 아직 없는 캐릭터, 오프닝 설계 6.1) 그 값."""
    if "dots" in table.get(ident, {}):
        return table[ident]["dots"]
    from tools.ministry_fighter_art import sheet
    return sheet.CHARACTERS[ident].dots


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", help="원본 캐릭터 그림(PNG).")
    parser.add_argument("--id", required=True, help="캐릭터 식별자(art/<id>.png).")
    parser.add_argument("--top", type=int, help="원본 속 몸의 머리 꼭대기 줄.")
    parser.add_argument("--bottom", type=int, help="원본 속 발바닥 줄(그 줄 포함).")
    parser.add_argument("--dots", type=int, help="대전 도트가 아직 없는 캐릭터의 키(칸 수, 33~40). 잰 값과 함께 표에 적는다.")
    parser.add_argument("--out", default=str(ART), help="쓸 폴더(기본: 연도판 art 폴더).")
    parser.add_argument("--table", default=str(TABLE), help="잰 값 표(기본: ministry_fighter_art/select_art.json).")
    args = parser.parse_args(argv)
    source, table_path = Path(args.source), Path(args.table)
    given = (args.top, args.bottom)
    if (args.top is None) != (args.bottom is None):
        print("잰 값은 --top과 --bottom을 함께 주세요(하나만 주면 표의 값으로 넘어가지 않는다)")
        return 2
    if args.dots is not None and args.top is None:
        print("--dots는 잰 값(--top --bottom)과 함께 주세요")
        return 2
    try:
        table = _read_table(table_path)
        if all(value is not None for value in given):
            measured = dict(zip(("top", "bottom"), given))
            if args.dots is not None:
                table[args.id] = {**table.get(args.id, {}), "dots": args.dots}
        elif args.id in table:
            if _digest(source) != table[args.id]["source"]:      # 다시 그린 원본에 옛 잰 값을 쓰면 배율이 소리 없이 어긋난다
                print(f"원본이 표와 다릅니다(다시 재 주세요: --top --bottom): {source.name}")
                return 2
            measured = {key: table[args.id][key] for key in ("top", "bottom")}
        else:
            print(f"잰 값이 없습니다(--top --bottom): {args.id}")
            return 2
        dots = _dots(args.id, table)
        target = make_card(source, Path(args.out), args.id, dots=dots, **measured)
        if all(value is not None for value in given):
            extra = {"dots": dots} if "dots" in table.get(args.id, {}) else {}
            table[args.id] = {"source": _digest(source), **measured, **extra}
            _write_table(table_path, table)
    except (OSError, ValueError, KeyError) as error:
        print(f"일러스트를 만들지 못했습니다({source.name}): {error}")
        return 2
    print(f"썼습니다: {target} ({target.stat().st_size // 1024}KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
