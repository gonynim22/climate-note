"""Codex가 그린 128 새 그림 시트를 옛 도트의 몸통 자리에 맞춰 게임 시트(sprites_hd)로 굽고, 판정과 대 본다.

옛 도트(sprites/)는 판정 상자에 맞춰 그렸고, 공격하면 몸이 앞으로 나가고 맞으면 뒤로 밀린다. Codex 시험판은
모든 자세의 몸통을 칸의 기준점에 두고(대기만 승인 그림 자리) 같은 자세를 여러 장에 다시 쓴다. 그래서 장마다 새
그림의 몸통이 옛 도트의 몸통 자리에 오도록 칸 안에서 가로로만 옮긴다. 키·발 줄·판정·장 수는 바꾸지 않는다.

몸통은 '얼굴(가장 큰 피부색 덩어리) 가운데 줄부터 얼굴 아래 얼굴 키 두 배까지'의 몸통 색 화소 열 중앙값이다.
몸통 색은 그 시트의 대기 자세에서 뽑는다(torso.py). 옛 도트와 새 그림은 색이 달라 시트마다 따로 뽑는다.
기후부만 손으로 적은 겉옷 색 규칙(TORSO, Codex 시험판 build_pilot.py의 torso_center와 같은 색 범위)을 쓴다.
"""
from collections.abc import Callable
from dataclasses import dataclass
import json
import math
from pathlib import Path

import numpy as np
from PySide6.QtGui import QImage

from ministry_fighter import content
from ministry_fighter.match import WALL
from ministry_fighter.view_math import STAGE_W, SUB, VIEW_W, camera_x
from tools.ministry_fighter_art import torso
from tools.ministry_fighter_art.torso import MIN_PIXELS, OPAQUE

ROOT = Path(__file__).resolve().parents[2]
SPRITES = ROOT / "ministry_fighter" / "data" / "2026" / "sprites"
FINE = ROOT / "ministry_fighter" / "data" / "2026" / "sprites_hd"
REACH_SLACK = 3                          # 그림 앞끝이 판정 상자 앞끝과 이 칸 넘게 다르면 대조표에 따로 적는다
WORSE_SLACK = 1                          # 그중 옛 도트보다 이 칸 넘게 더 벗어난 타격만 다시 그린다(옛 도트도 어긋난 것이 많다)
WALL_SLACK = 2                           # 옛 도트도 벽에 붙으면 봉 끝이 2칸까지 화면 밖으로 나갔다


def _climate_jacket(r, g, b):
    """기후부 청록 겉옷(build_pilot.py torso_center와 같은 색 범위)."""
    return (g > r * 1.3) & (g > b * .95) & (b > g * .65) & (r < 140) & (g > 45)


TORSO = {"climate": _climate_jacket}     # 손으로 적은 몸통 색 규칙(덮어쓰기). 없으면 대기 자세에서 뽑는다
face_box = torso.face_box


def rgba(image: QImage) -> np.ndarray:
    image = image.convertToFormat(QImage.Format_RGBA8888)
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :image.width() * 4].reshape(image.height(), image.width(), 4).copy()


def _image(pixels: np.ndarray) -> QImage:
    pixels = np.ascontiguousarray(pixels)
    h, w = pixels.shape[:2]
    return QImage(pixels.data, w, h, w * 4, QImage.Format_RGBA8888).copy()


def cell_pixels(pixels: np.ndarray, manifest: dict, index: int) -> np.ndarray:
    """시트 배열에서 칸 번호 index의 칸(목록의 cell·columns로 자른다)."""
    (w, h), columns = manifest["cell"], manifest["columns"]
    x, y = (index % columns) * w, (index // columns) * h
    return pixels[y:y + h, x:x + w]


def _override_x(cell: np.ndarray, rule) -> float | None:
    """손으로 적은 색 규칙의 몸통 x. 얼굴이 있으면 얼굴 가운데 줄부터 얼굴 키 두 배 아래까지만 본다."""
    r, g, b, a = (cell[:, :, i].astype(np.int16) for i in range(4))
    mask = (a >= OPAQUE) & rule(r, g, b)
    box = torso.largest_skin_box(cell)          # 기후부는 승인 시트가 맞춰진 옛 얼굴 규칙 그대로
    if box:
        _x0, y0, _x1, y1 = box
        mask[:(y0 + y1 + 1) // 2] = False
        mask[y1 + (y1 - y0) * 2:] = False
    xs = np.nonzero(mask)[1]
    return float(np.median(xs)) if xs.size >= MIN_PIXELS else None


def torso_rule(character: str, idle: np.ndarray | None) -> Callable[[np.ndarray], float | None]:
    """칸 하나의 몸통 x를 재는 함수. TORSO에 있으면 그 색 규칙, 없으면 idle(그 시트의 대기 첫 장)에서 뽑은 색."""
    if character in TORSO:
        rule = TORSO[character]
        return lambda cell: _override_x(cell, rule)
    if idle is None:
        raise ValueError(f"{character}: 몸통 색을 뽑을 대기 자세가 없습니다(idle 장을 준다)")
    colors = torso.sample_colors(idle)
    return lambda cell: torso.torso_x(cell, colors)


def torso_x(cell: np.ndarray, character: str, idle: np.ndarray | None = None) -> float | None:
    """칸 안 몸통 화소 열의 중앙값(칸 x). 규칙은 torso_rule."""
    return torso_rule(character, idle)(cell)


def _idle_cell(pixels: np.ndarray, manifest: dict) -> np.ndarray | None:
    cells = manifest["animations"].get("idle")
    return cell_pixels(pixels, manifest, cells[0]) if cells else None


def _nearest(value: float) -> int:
    """가장 가까운 정수, 딱 .5는 0 쪽으로. 맞춘 뒤 남는 차이가 ±0.5 안이라 다시 맞춰도 옮기지 않는다."""
    return int(math.copysign(math.ceil(abs(value) - 0.5), value))


def shifts(old: QImage, old_manifest: dict, new: QImage, new_manifest: dict, character: str,
           dot_scale: int) -> dict[str, list[int]]:
    """동작마다 장별로, 새 그림 몸통이 옛 도트 몸통 자리에 오도록 옮길 새 그림 화소(+는 오른쪽 = 앞).

    같은 그림이 이어지는 장(멈춘 자세)은 한 양으로 옮긴다(그 장들 차이의 가운데값). 옛 도트는 발을 딛은 채 몸만
    젖히지만 새 그림은 같은 그림을 다시 쓰므로, 장마다 옮기면 발이 미끄러진다. 떨어져 다시 쓰인 그림은 따로 본다.
    """
    if set(old_manifest["animations"]) != set(new_manifest["animations"]):
        raise ValueError("새 그림과 옛 도트의 동작이 다릅니다")
    old_px, new_px = rgba(old), rgba(new)
    old_x, new_x = old_manifest["origin"][0], new_manifest["origin"][0]
    old_rule = torso_rule(character, _idle_cell(old_px, old_manifest))
    new_rule = torso_rule(character, _idle_cell(new_px, new_manifest))
    moves = {}
    for anim, cells in old_manifest["animations"].items():
        fine = new_manifest["animations"][anim]
        if len(fine) != len(cells):
            raise ValueError(f"{anim}: 새 그림 {len(fine)}장, 옛 도트 {len(cells)}장")
        arts = [cell_pixels(new_px, new_manifest, b) for b in fine]
        gaps = []
        for a, art in zip(cells, arts):
            dot = old_rule(cell_pixels(old_px, old_manifest, a))
            body = new_rule(art)
            gaps.append(None if dot is None or body is None else dot_scale * (dot - old_x) - (body - new_x))
        row, start = [], 0
        for index in range(1, len(arts) + 1):
            if index < len(arts) and np.array_equal(arts[index], arts[start]):
                continue
            known = [gap for gap in gaps[start:index] if gap is not None]
            row += [_nearest(float(np.median(known))) if known else 0] * (index - start)
            start = index
        moves[anim] = row
    return moves


def aligned(image: QImage, manifest: dict, moves: dict[str, list[int]]) -> QImage:
    """칸마다 그림을 moves만큼 가로로 옮긴 새 시트. 칸 밖으로 나가거나 한 칸을 두 양으로 옮기면 ValueError."""
    pixels = rgba(image)
    out = pixels.copy()
    width = manifest["cell"][0]
    by_cell, names = {}, {}
    for anim, cells in manifest["animations"].items():
        for index, (cell, dx) in enumerate(zip(cells, moves.get(anim, [0] * len(cells)))):
            if by_cell.setdefault(cell, dx) != dx:
                raise ValueError(f"{anim} {index}장: 같은 칸({cell})을 다른 양으로 옮기려 합니다")
            names.setdefault(cell, f"{anim} {index}장")
    for cell, dx in by_cell.items():
        if not dx:
            continue
        source = cell_pixels(pixels, manifest, cell)
        filled = np.flatnonzero(source[:, :, 3].any(axis=0))
        if filled.size and (filled[0] + dx < 0 or filled[-1] + dx >= width):
            raise ValueError(f"{names[cell]}: {dx:+d}화소 옮기면 그림이 칸 밖으로 나갑니다")
        moved = np.zeros_like(source)
        if dx > 0:
            moved[:, dx:] = source[:, :width - dx]
        else:
            moved[:, :width + dx] = source[:, -dx:]
        cell_pixels(out, manifest, cell)[:] = moved
    return _image(out)


def fine_manifest(source: dict, dot_scale: int) -> dict:
    """게임이 읽는 sprites_hd 목록: 시험판 목록에서 칸·기준점·열·동작만 두고 dot_scale을 적는다."""
    return {"cell": list(source["cell"]), "origin": list(source["origin"]), "columns": source["columns"],
            "dot_scale": dot_scale, "animations": {name: list(cells) for name, cells in source["animations"].items()}}


def _load(folder: Path, name: str) -> tuple[QImage, dict]:
    image = QImage(str(folder / f"{name}.png"))
    if image.isNull():
        raise OSError(f"그림을 읽지 못했습니다: {folder / (name + '.png')}")
    with open(folder / f"{name}.json", encoding="utf-8") as handle:
        return image, json.load(handle)


@dataclass(frozen=True)
class Baked:
    moves: dict
    dot_scale: int

    @property
    def moved(self) -> int:
        return sum(1 for row in self.moves.values() for dx in row if dx)

    @property
    def largest(self) -> float:
        return max((abs(dx) for row in self.moves.values() for dx in row), default=0) / self.dot_scale


def save_sheet(pixels: np.ndarray, path: Path) -> str:
    """시트를 PNG로 쓴다. 색(RGBA)이 256개 이하면 색 목록(인덱스) PNG, 넘으면 RGBA. 화소는 같다.

    보이지 않는 화소(알파 0)는 색을 0으로 지운다(어차피 안 보이고, 색 수를 늘리지 않는다). "indexed"/"rgba".
    """
    from PIL import Image                 # 개발 도구라 Pillow를 쓴다(게임은 QImage로 읽는다)

    pixels = np.ascontiguousarray(pixels, np.uint8).copy()
    pixels[pixels[:, :, 3] == 0] = 0
    flat = pixels.reshape(-1, 4)
    colors, index = np.unique(flat, axis=0, return_inverse=True)
    if len(colors) > 256:
        Image.fromarray(pixels, "RGBA").save(path, optimize=True)
        return "rgba"
    image = Image.fromarray(index.reshape(pixels.shape[:2]).astype(np.uint8), "P")
    image.putpalette(colors[:, :3].flatten().tolist())
    image.save(path, transparency=bytes(colors[:, 3].tolist()), optimize=True)
    return "indexed"


def bake(source: Path, character: str, out: Path, dot_scale: int, sprites: Path = SPRITES) -> Baked:
    """source/<캐릭터>.png·.json(Codex 시험판)을 sprites/의 옛 도트 몸통에 맞춰 out/<캐릭터>.png·.json으로 쓴다."""
    new, new_manifest = _load(Path(source), character)
    old, old_manifest = _load(Path(sprites), character)
    moves = shifts(old, old_manifest, new, new_manifest, character, dot_scale)
    image = aligned(new, new_manifest, moves)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    save_sheet(rgba(image), out / f"{character}.png")
    with open(out / f"{character}.json", "w", encoding="utf-8", newline="\n") as handle:
        json.dump(fine_manifest(new_manifest, dot_scale), handle, ensure_ascii=False, indent=1)
        handle.write("\n")
    return Baked(moves, dot_scale)


def pilot_poses(source: Path) -> dict | None:
    """시험판 animations.json의 동작별 자세 이름(없으면 None). 대조표에서 Codex에 다시 그려 달랄 자세를 가리킨다."""
    path = Path(source) / "animations.json"
    if not path.is_file():
        return None
    with open(path, encoding="utf-8") as handle:
        return {item["id"]: list(item["poses"]) for item in json.load(handle)["animations"]}


def fine_sheet(folder: Path, name: str) -> content.Sheet:
    """구운 폴더의 <name>.png·.json을 게임 자료와 같은 Sheet로 읽는다(대조표가 --out 시트를 재게)."""
    folder = Path(folder)
    with open(folder / f"{name}.json", encoding="utf-8") as handle:
        manifest = json.load(handle)
    return content.Sheet(path=folder / f"{name}.png", cell=tuple(manifest["cell"]), origin=tuple(manifest["origin"]),
                         columns=manifest["columns"],
                         animations={anim: tuple(cells) for anim, cells in manifest["animations"].items()},
                         dot_scale=manifest.get("dot_scale", 1))


def _sheet_cell(pixels: np.ndarray, sheet, anim: str, frame: int) -> np.ndarray:
    return cell_pixels(pixels, {"cell": sheet.cell, "columns": sheet.columns}, sheet.animations[anim][frame])


def _sheet_pixels(sheet) -> np.ndarray:
    image = QImage(str(sheet.path))
    if image.isNull():
        raise OSError(f"그림을 읽지 못했습니다: {sheet.path}")
    return rgba(image)


def front(pixels: np.ndarray, sheet, anim: str, frame: int, bottom: int, top: int) -> float | None:
    """판정 상자 높이 띠(발 줄에서 bottom~top칸) 안에서 그림의 앞 가장자리(기준점에서 앞쪽 도트).

    상자 끝은 가장자리 좌표이므로 마지막 화소의 오른쪽 끝(+1화소)으로 잰다. 기준 y는 발이 닿는 줄이라
    높이 0~1칸은 그 바로 위 dot_scale줄이다.
    """
    scale, (x, feet) = sheet.dot_scale, sheet.origin
    band = _sheet_cell(pixels, sheet, anim, frame)[max(0, feet - top * scale):feet - bottom * scale]
    cols = np.flatnonzero((band[:, :, 3] >= OPAQUE).any(axis=0))
    return round((int(cols[-1]) + 1 - x) / scale, 1) if cols.size else None


def overflow(pixels: np.ndarray, sheet, anim: str, frame: int, screen: int, facing: int) -> float:
    """화면 x screen(도트)에 서서 facing을 볼 때 그림이 화면(0~VIEW_W 가장자리) 밖으로 나가는 칸.

    왼쪽을 보면 render.HdAtlas·Atlas처럼 칸을 좌우로 뒤집는다(기준 x는 cell_w − 1 − x, 화소 c는 ox − c에 온다).
    """
    cols = np.flatnonzero((_sheet_cell(pixels, sheet, anim, frame)[:, :, 3] >= OPAQUE).any(axis=0))
    if not cols.size:
        return 0.0
    scale, x = sheet.dot_scale, sheet.origin[0]
    if facing > 0:
        low, high = (int(cols[0]) - x) / scale, (int(cols[-1]) + 1 - x) / scale
    else:
        low, high = (x - int(cols[-1])) / scale, (x - int(cols[0]) + 1) / scale
    return round(max(0.0, -(screen + low), screen + high - VIEW_W), 1)


def _check_poses(sheet, poses: dict | None) -> None:
    if poses is None:
        return
    for anim, cells in sheet.animations.items():
        if len(poses.get(anim, ())) != len(cells):
            raise ValueError(f"자세 이름 목록(animations.json)이 시트와 다릅니다: {anim}")


def reach(character, poses: dict | None = None) -> list[dict]:
    """기술의 타마다 첫 타격 장에서 판정 상자 앞끝과 옛 도트·새 그림의 앞끝(기준점에서 앞쪽 도트)."""
    dot, fine = character.sheet, character.sheet_hd
    _check_poses(fine, poses)
    dot_px, fine_px = _sheet_pixels(dot), _sheet_pixels(fine)
    rows = []
    for name, move in character.moves.items():
        for number, hit in enumerate(move.hits, 1):
            frame = move.frame_at(hit.active[0])
            _left, bottom, right, top = hit.box
            row = {"move": name, "anim": move.anim, "hit": number, "frame": frame, "box": right,
                   "dot": front(dot_px, dot, move.anim, frame, bottom, top),
                   "fine": front(fine_px, fine, move.anim, frame, bottom, top)}
            if poses:
                row["pose"] = poses[move.anim][frame]
            rows.append(row)
    return rows


def walls(character, poses: dict | None = None) -> list[dict]:
    """벽에 붙어 설 때 새 그림이 화면 밖으로 옛 도트보다(또 WALL_SLACK보다) 더 나가는 장, 많이 나가는 순."""
    dot, fine = character.sheet, character.sheet_hd
    _check_poses(fine, poses)
    dot_px, fine_px = _sheet_pixels(dot), _sheet_pixels(fine)
    rows = []
    for x, other, facing, side in ((WALL, WALL + 70, 1, "왼쪽 벽"), (STAGE_W - WALL, STAGE_W - WALL - 70, -1, "오른쪽 벽")):
        screen = x - camera_x(x * SUB, other * SUB)
        for anim, cells in fine.animations.items():
            for frame in range(len(cells)):
                was = overflow(dot_px, dot, anim, frame, screen, facing)
                now = overflow(fine_px, fine, anim, frame, screen, facing)
                if now > max(WALL_SLACK, was):
                    row = {"anim": anim, "frame": frame, "side": side, "dot": was, "fine": now}
                    if poses:
                        row["pose"] = poses[anim][frame]
                    rows.append(row)
    rows.sort(key=lambda row: -row["fine"])
    return rows


def worse_hits(rows: list[dict]) -> list[dict]:
    """reach 줄 가운데 새 그림이 상자 앞끝과 REACH_SLACK칸 넘게 다르고, 옛 도트보다 WORSE_SLACK칸 넘게 더 벗어난 것.

    띠 안에 새 그림이 없으면(None) 나빠진 것으로 본다. 옛 도트를 모르면 상자와의 차이만 본다.
    """
    worse = []
    for row in rows:
        if row["fine"] is None:
            worse.append(row)
            continue
        gap = abs(row["fine"] - row["box"])
        was = abs(row["dot"] - row["box"]) if row["dot"] is not None else 0.0
        if gap > REACH_SLACK and gap > was + WORSE_SLACK:
            worse.append(row)
    return worse


def _posed(edges: list[dict]) -> list[dict]:
    """벽 표에서 대기(idle) 자세가 아닌 장(대기는 승인 그림이라 다시 그리지 않는다). 자세 이름이 없으면 모두."""
    return [row for row in edges if row.get("pose") != "idle"]


def unknown_rows(character) -> list[dict]:
    """몸통을 못 재 옮기지 않은 장(옛 도트나 새 그림 쪽). 대조표·요약표가 센다(최종 검토 I1)."""
    dot, fine = character.sheet, character.sheet_hd
    dot_px, fine_px = _sheet_pixels(dot), _sheet_pixels(fine)
    manifests = [{"cell": sheet.cell, "columns": sheet.columns, "animations": sheet.animations} for sheet in (dot, fine)]
    rules = [torso_rule(character.id, _idle_cell(px, manifest)) for px, manifest in zip((dot_px, fine_px), manifests)]
    rows = []
    for anim in dot.animations:
        for frame in range(len(dot.animations[anim])):
            for which, px, manifest, rule in zip(("옛 도트", "새 그림"), (dot_px, fine_px), manifests, rules):
                if rule(cell_pixels(px, manifest, manifest["animations"][anim][frame])) is None:
                    rows.append({"anim": anim, "frame": frame, "which": which})
    return rows


CHECK_FACE = (255, 0, 0)                 # 몸통 확인 그림: 얼굴 상자
CHECK_TORSO = (255, 0, 255)              # 몸통 색으로 잡힌 화소
CHECK_LINE = (0, 200, 0)                 # 몸통 x


def _check_panel(cell: np.ndarray, character: str, zoom: int) -> np.ndarray:
    idle = cell.copy()
    rule = torso_rule(character, idle)
    x = rule(idle)
    if character in TORSO:
        r, g, b, a = (idle[:, :, i].astype(np.int16) for i in range(4))
        mask, box = (a >= OPAQUE) & TORSO[character](r, g, b), torso.largest_skin_box(idle)
    else:
        colors = torso.sample_colors(idle)
        keys = (idle[:, :, 0].astype(np.int32) << 16) | (idle[:, :, 1].astype(np.int32) << 8) | idle[:, :, 2]
        wanted = (colors[:, 0].astype(np.int32) << 16) | (colors[:, 1].astype(np.int32) << 8) | colors[:, 2]
        mask, box = (idle[:, :, 3] >= OPAQUE) & np.isin(keys, wanted), torso.face_box(idle)
    panel = idle.copy()
    panel[mask] = CHECK_TORSO + (255,)
    big = np.kron(np.concatenate([idle, panel], axis=1), np.ones((zoom, zoom, 1), np.uint8))
    w = idle.shape[1] * zoom
    if box:
        x0, y0, x1, y1 = (v * zoom for v in box)
        for left in (0, w):
            big[y0, left + x0:left + x1, :3] = CHECK_FACE
            big[y1 - 1, left + x0:left + x1, :3] = CHECK_FACE
            big[y0:y1, left + x0, :3] = CHECK_FACE
            big[y0:y1, left + x1 - 1, :3] = CHECK_FACE
    if x is not None:
        column = int((x + 0.5) * zoom)
        big[:, w + column, :3] = CHECK_LINE
        big[:, w + column, 3] = 255
    return big


def torso_check(character, zoom: int = 2) -> np.ndarray:
    """몸통 확인 그림(RGBA): 옛 도트(×3·zoom)와 새 그림(×zoom) 대기 장을 각각 원본·표시본으로 나란히 둔다.
    빨간 상자 = 얼굴, 자홍 = 몸통 색으로 잡힌 화소, 초록 세로선 = 몸통 x(최종 검토 I2)."""
    panels = []
    for sheet, scale in ((character.sheet, zoom * character.sheet_hd.dot_scale), (character.sheet_hd, zoom)):
        px = _sheet_pixels(sheet)
        manifest = {"cell": sheet.cell, "columns": sheet.columns}
        panels.append(_check_panel(cell_pixels(px, manifest, sheet.animations["idle"][0]), character.id, scale))
    height = max(panel.shape[0] for panel in panels)
    padded = [np.pad(p, ((height - p.shape[0], 0), (0, 8), (0, 0))) for p in panels]
    board = np.concatenate(padded, axis=1)
    background = np.array([169, 176, 186, 255], np.uint8)
    board[board[:, :, 3] == 0] = background
    return board


def summary_row(character, baked: Baked | None, poses: dict | None = None) -> dict:
    """한꺼번에 굽기 요약표 한 줄: 옮긴 장·가장 크게(칸)·판정 REACH_SLACK칸 넘게 다른 타격 수·그중 옛 도트보다
    나빠진 수·벽 장 수·그중 대기가 아닌 장 수."""
    hits = reach(character, poses)
    edges = walls(character, poses)
    far = [row for row in hits if row["fine"] is None or abs(row["fine"] - row["box"]) > REACH_SLACK]
    return {"name": character.short_name, "id": character.id,
            "moved": baked.moved if baked else None, "largest": baked.largest if baked else None,
            "far": len(far), "worse": len(worse_hits(hits)), "walls": len(edges), "walls_posed": len(_posed(edges)),
            "unknown": len(unknown_rows(character))}


def report(character, poses: dict | None = None) -> str:
    """판정 대조표와 벽 표(마크다운)."""
    scale = character.sheet_hd.dot_scale
    hits = reach(character, poses)
    edges = walls(character, poses)
    far = [row for row in hits if row["fine"] is None or abs(row["fine"] - row["box"]) > REACH_SLACK]
    pose = (lambda row: f" {row['pose']} |") if poses else (lambda row: "")
    head = " 자세 |" if poses else ""
    lines = [f"# {character.short_name} 128 판정 대조표", "",
             f"잰 시트: `{character.sheet_hd.path}`", "",
             f"기준점에서 앞쪽으로 잰 도트(새 그림 {scale}화소 = 1칸). 첫 타격 장, 판정 상자 높이 띠 안의 그림 앞 "
             "가장자리다.", "",
             f"| 기술 | 타 | 장 |{head} 상자 앞끝 | 옛 도트 | 새 그림 | 새−상자 |",
             "|---|---|---|" + ("---|" if poses else "") + "---|---|---|---|"]
    for row in hits:
        gap = "" if row["fine"] is None else f"{row['fine'] - row['box']:+.1f}"
        lines.append(f"| {row['move']} | {row['hit']} | {row['frame']} |{pose(row)} {row['box']} | {row['dot']} | "
                     f"{row['fine']} | {gap} |")
    lines += ["", f"## 판정 상자 앞끝과 {REACH_SLACK}칸 넘게 다른 타격: {len(far)}개", ""]
    lines += [f"- {row['move']} {row['hit']}타 ({row['anim']} {row['frame']}장{', ' + row['pose'] if poses else ''}): "
              f"상자 {row['box']}, 옛 도트 {row['dot']}, 새 그림 {row['fine']}" for row in far]
    worse = worse_hits(hits)
    lines += ["", f"## 옛 도트보다 {WORSE_SLACK}칸 넘게 나빠진 타격: {len(worse)}개", "",
              "위 목록 가운데 새 그림이 옛 도트보다 상자에서 더 벗어난 것(다시 그릴 대상).", ""]
    lines += [f"- {row['move']} {row['hit']}타 ({row['anim']} {row['frame']}장{', ' + row['pose'] if poses else ''}): "
              f"상자 {row['box']}, 옛 도트 {row['dot']}, 새 그림 {row['fine']}" for row in worse]
    unknown = unknown_rows(character)
    lines += ["", f"## 몸통을 못 잰 장(옮기지 않음): {len(unknown)}개", ""]
    lines += [f"- {row['anim']} {row['frame']}장: {row['which']}" for row in unknown]
    lines += ["", f"## 벽에서 화면 밖으로 옛 도트보다(또 {WALL_SLACK}칸보다) 더 나가는 장: {len(edges)}개", "",
              f"대기(idle) 자세가 아닌 장: {len(_posed(edges))}개(대기는 승인 그림이라 다시 그리지 않는다)", "",
              f"| 동작 | 장 |{head} 벽 | 옛 도트 | 새 그림 |", "|---|---|" + ("---|" if poses else "") + "---|---|---|"]
    lines += [f"| {row['anim']} | {row['frame']} |{pose(row)} {row['side']} | {row['dot']} | {row['fine']} |"
              for row in edges]
    return "\n".join(lines) + "\n"
