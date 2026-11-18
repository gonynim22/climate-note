"""메뉴·오프닝·엔딩 층이 그리는 작은 새 그림 시트(sprites_hd/menu)를 대전용 새 그림 시트(sprites_hd)에서 만든다.

대전 시트는 한 장을 풀면 40~70MB라 메뉴(선택 화면 얼굴 칸 스무 개, 대진 화면 여섯 명)에서 그대로 쓰면 메모리와 첫 그림
시간이 크게 는다(2026-11-18 측정: 한 장 풀기 25~35ms, 스무 명이면 0.6초). 그래서 메뉴가 쓰는 장만 따로 모은다.

- `<id>.png`·`.json`: content.MENU_ANIMATIONS 동작의 장만, 그 장들을 모두 담는 가장 작은 칸으로 잘라 모은다.
- `portraits.png`·`.json`: 캐릭터마다 서 있기 첫 장의 얼굴 둘레 하나(동작 이름 = 캐릭터 id). 기준점이 얼굴 가운데라
  얼굴 칸은 기준점을 칸 가운데에 두면 된다(선택 화면은 얼굴 칸 스무 개를 이 한 장에서 꺼낸다). 새 그림은 옛 도트보다
  머리가 작아(3.5등신) 옛 도트 얼굴 기준점을 빌리면 칸마다 얼굴이 치우쳐, 새 그림에서 얼굴을 직접 잰다(face_center).
- 메뉴 시트 칸 가장자리는 기준점에서 dot_scale의 배수만큼 떨어지게 잡는다(도트 격자를 그대로 둔다). 화소는 대전 시트와
  같다(시험이 장마다 대 본다). 대전 시트를 다시 구우면 이것도 다시 만든다: tools/dev_ministry_fighter_hd.py --menu.
"""
import json
import math
from pathlib import Path

import numpy as np

from ministry_fighter.content import MENU_ANIMATIONS
from tools.ministry_fighter_art.hd_align import FINE, save_sheet

MENU = FINE / "menu"
PORTRAITS = "portraits"
COLUMNS = 16                             # 메뉴 시트 한 줄의 장 수(대전 시트와 같다)
PORTRAIT_COLUMNS = 8


def read_sheet(folder: Path, name: str) -> tuple[np.ndarray, dict]:
    """<name>.png(RGBA 배열, 알파 0 화소는 색 0)과 목록."""
    from PIL import Image                 # 개발 도구라 Pillow를 쓴다(게임은 QImage로 읽는다)

    with Image.open(Path(folder) / f"{name}.png") as opened:
        pixels = np.array(opened.convert("RGBA"))
    pixels[pixels[:, :, 3] == 0] = 0
    with open(Path(folder) / f"{name}.json", encoding="utf-8") as handle:
        return pixels, json.load(handle)


def cell(pixels: np.ndarray, manifest: dict, index: int) -> np.ndarray:
    (w, h), columns = manifest["cell"], manifest["columns"]
    x, y = (index % columns) * w, (index // columns) * h
    return pixels[y:y + h, x:x + w]


def _ink(cells: list) -> tuple | None:
    """장들 가운데 보이는 화소를 모두 담는 상자(x0, y0, x1, y1, 끝은 빼고). 모두 비었으면 None."""
    seen = np.zeros(cells[0].shape[:2], bool)
    for one in cells:
        seen |= one[:, :, 3] > 0
    ys, xs = np.nonzero(seen)
    if not len(xs):
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def _grid(box: tuple, origin: tuple, scale: int) -> tuple:
    """상자를 기준점에서 scale의 배수만큼 떨어진 가장자리로 넓힌다: 기준점에서 잰 (왼, 위, 오른, 아래)."""
    x0, y0, x1, y1 = box
    ox, oy = origin
    return (-math.ceil((ox - x0) / scale) * scale, -math.ceil((oy - y0) / scale) * scale,
            math.ceil((x1 - ox) / scale) * scale, math.ceil((y1 - oy) / scale) * scale)


def _cut(one: np.ndarray, origin: tuple, edges: tuple) -> np.ndarray:
    """장에서 기준점 기준 edges(왼, 위, 오른, 아래) 구역을 잘라 낸다. 칸 밖은 투명으로 채운다."""
    left, top, right, bottom = edges
    out = np.zeros((bottom - top, right - left, 4), np.uint8)
    x0, y0 = origin[0] + left, origin[1] + top
    sx0, sy0 = max(0, x0), max(0, y0)
    sx1, sy1 = min(one.shape[1], x0 + out.shape[1]), min(one.shape[0], y0 + out.shape[0])
    if sx1 > sx0 and sy1 > sy0:
        out[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] = one[sy0:sy1, sx0:sx1]
    return out


def _pack(cut: list, columns: int) -> np.ndarray:
    h, w = cut[0].shape[:2]
    rows = math.ceil(len(cut) / columns)
    sheet = np.zeros((rows * h, min(columns, len(cut)) * w, 4), np.uint8)
    for index, one in enumerate(cut):
        x, y = (index % columns) * w, (index // columns) * h
        sheet[y:y + h, x:x + w] = one
    return sheet


def menu_sheet(pixels: np.ndarray, manifest: dict) -> tuple[np.ndarray, dict]:
    """대전 시트에서 MENU_ANIMATIONS 장만 모은 (시트 배열, 목록)."""
    missing = [anim for anim in MENU_ANIMATIONS if anim not in manifest["animations"]]
    if missing:
        raise ValueError(f"대전 시트에 메뉴 동작이 없습니다({', '.join(missing)})")
    cells = [cell(pixels, manifest, index) for anim in MENU_ANIMATIONS for index in manifest["animations"][anim]]
    origin, scale = tuple(manifest["origin"]), manifest.get("dot_scale", 1)
    box = _ink(cells) or (origin[0], origin[1], origin[0] + 1, origin[1] + 1)
    edges = _grid(box, origin, scale)
    animations, start = {}, 0
    for anim in MENU_ANIMATIONS:
        count = len(manifest["animations"][anim])
        animations[anim] = list(range(start, start + count))
        start += count
    listing = {"cell": [edges[2] - edges[0], edges[3] - edges[1]], "origin": [-edges[0], -edges[1]],
               "columns": COLUMNS, "dot_scale": scale, "animations": animations}
    return _pack([_cut(one, origin, edges) for one in cells], COLUMNS), listing


PORTRAIT_REACH = 16                      # 얼굴 가운데에서 얼굴 모음 칸 가장자리까지(도트). 얼굴 칸(18·21칸)보다 넉넉히
NO_FACE_ROW = 0.3                        # 피부색 얼굴이 없는 그림(성평등부 정령): 실루엣 위에서 이 몫 줄을 얼굴 가운데로
FACE_NUDGE = {                           # 얼굴 상자 가운데에서 옮길 화소(새 그림, 가로·세로). 눈으로 보고 정한다(2026-11-18)
    "family": (0, 12),                   # 정령은 피부색 얼굴이 없어 위쪽 줄로 잡으면 불꽃 머리만 보인다: 눈으로 내린다
    "ocean": (0, 6),                     # 털모자·수염이 커서 피부색 덩어리(이마~코) 가운데가 얼굴 위쪽에 잡힌다
}


def face_center(one: np.ndarray, ident: str) -> tuple:
    """서 있기 첫 장에서 얼굴 가운데(새 그림 화소). 피부색 얼굴 덩어리(torso.face_box, 기후부는 덮어쓰기 규칙)의
    가운데에 FACE_NUDGE를 더한다. 얼굴이 없으면 실루엣 위쪽 NO_FACE_ROW 줄, 그 줄의 칠한 칸 가운데."""
    from tools.ministry_fighter_art import torso

    box = torso.FACE_RULES.get(ident, torso.face_box)(one)
    if box is not None:
        x, y = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
    else:
        rows = np.flatnonzero((one[:, :, 3] > 0).any(axis=1))
        y = int(rows[0] + NO_FACE_ROW * (rows[-1] + 1 - rows[0]))
        columns = np.flatnonzero(one[y, :, 3] > 0)
        x = int(columns[0] + columns[-1]) // 2
    nudge = FACE_NUDGE.get(ident, (0, 0))
    return x + nudge[0], y + nudge[1]


def portraits(sheets: dict) -> tuple[np.ndarray, dict]:
    """캐릭터 → (대전 시트 배열, 목록)에서 서 있기 첫 장의 얼굴 둘레를 모은 (얼굴 모음 배열, 목록). 칸마다 얼굴
    가운데가 기준점(origin)에 오고, 기준점에서 가장자리까지 PORTRAIT_REACH도트다. dot_scale은 같아야 한다."""
    scales = {manifest.get("dot_scale", 1) for _, manifest in sheets.values()}
    if len(scales) != 1:
        raise ValueError(f"캐릭터마다 dot_scale이 다릅니다({sorted(scales)})")
    scale = scales.pop()
    reach = PORTRAIT_REACH * scale
    edges = (-reach, -reach, reach, reach)
    order = sorted(sheets)
    cut = []
    for ident in order:
        pixels, manifest = sheets[ident]
        one = cell(pixels, manifest, manifest["animations"]["idle"][0])
        cut.append(_cut(one, face_center(one, ident), edges))
    listing = {"cell": [2 * reach, 2 * reach], "origin": [reach, reach], "columns": PORTRAIT_COLUMNS,
               "dot_scale": scale, "animations": {ident: [index] for index, ident in enumerate(order)}}
    return _pack(cut, PORTRAIT_COLUMNS), listing


def _write(pixels: np.ndarray, listing: dict, out: Path, name: str) -> str:
    out.mkdir(parents=True, exist_ok=True)
    kind = save_sheet(pixels, out / f"{name}.png")
    with open(out / f"{name}.json", "w", encoding="utf-8", newline="\n") as handle:
        json.dump(listing, handle, ensure_ascii=False, indent=1)
        handle.write("\n")
    return kind


def build(fine: Path = FINE, out: Path = MENU) -> list[str]:
    """fine 폴더의 대전 시트 모두에서 out/<id>와 out/portraits를 쓴다. 쓴 줄 설명을 돌려준다."""
    fine, out = Path(fine), Path(out)
    sheets = {path.stem: read_sheet(fine, path.stem) for path in sorted(fine.glob("*.json"))}
    if not sheets:
        raise FileNotFoundError(f"{fine}: 대전 새 그림 시트가 없습니다")
    lines = []
    for ident, (pixels, manifest) in sheets.items():
        sheet, listing = menu_sheet(pixels, manifest)
        kind = _write(sheet, listing, out, ident)
        lines.append(f"{ident}: 칸 {listing['cell'][0]}×{listing['cell'][1]}, 시트 {sheet.shape[1]}×{sheet.shape[0]} ({kind})")
    sheet, listing = portraits(sheets)
    kind = _write(sheet, listing, out, PORTRAITS)
    lines.append(f"{PORTRAITS}: {len(sheets)}명, 칸 {listing['cell'][0]}×{listing['cell'][1]}, "
                 f"시트 {sheet.shape[1]}×{sheet.shape[0]} ({kind})")
    return lines


def stale(fine: Path = FINE, out: Path = MENU) -> list[str]:
    """out의 메뉴 시트가 fine의 대전 시트와 다른 곳(없으면 빈 목록): 목록이 다르거나 장마다 화소가 다르다."""
    fine, out = Path(fine), Path(out)
    sheets = {path.stem: read_sheet(fine, path.stem) for path in sorted(fine.glob("*.json"))}
    wanted = {ident: menu_sheet(*pair) for ident, pair in sheets.items()}
    wanted[PORTRAITS] = portraits(sheets)
    problems = []
    for name, (pixels, listing) in wanted.items():
        if not (out / f"{name}.json").is_file():
            problems.append(f"{name}: 메뉴 시트가 없습니다")
            continue
        have, have_listing = read_sheet(out, name)
        if have_listing != listing:
            problems.append(f"{name}: 목록이 다릅니다")
        elif have.shape != pixels.shape or not np.array_equal(have, pixels):
            problems.append(f"{name}: 화소가 다릅니다")
    extra = sorted(path.stem for path in out.glob("*.json") if path.stem not in wanted)
    problems += [f"{name}: 대전 시트가 없는 메뉴 시트입니다" for name in extra]
    return problems
