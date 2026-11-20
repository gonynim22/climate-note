"""「정부대전」 128 동작 시험판 도구: 캐릭터 준비물(brief)·조립(build)·검사(check). Qt 없이 numpy·Pillow만 쓴다.

폴더 하나가 캐릭터 하나다: brief.json·idle.png(이 도구) → poses.json·generated/(Codex) → poses/·<id>.png·<id>.json·
animations.json·pose-index.json·review.png(build) → check.md(check).

Codex는 그림만 그린다. 이 도구가 캐릭터마다 준비물 폴더를 만들고(목표 키의 대기 자세, 옛 도트 동작 띠, 판정
목표, 요청서), Codex가 그린 묶음을 잘라 크기·색·몸통 자리를 맞춰 게임 시트 모양으로 조립하고, 판정 목표와 대 본다.
조립한 시트는 hd_align.bake가 옛 도트 몸통 자리로 다시 맞춰 sprites_hd로 굽는다.

키: 128 대기 모음은 장비까지 128화소로 맞춘 그림이라 게임 크기가 아니다. 옛 도트 대기 자세와 실루엣이 가장
잘 겹치는 키를 골라(fit_height) 같은 원본에서 다시 줄인다(derive_idle). 모든 캐릭터가 새 그림 3화소 = 도트 1칸.
"""
from dataclasses import dataclass
import json
import math
from pathlib import Path
import shutil

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from tools.ministry_fighter_art import torso
from tools.ministry_fighter_art.torso import OPAQUE

ROOT = Path(__file__).resolve().parents[2]
MAIN = ROOT.parents[2] if ROOT.parent.name == "worktrees" else ROOT     # 작업 폴더면 메인 작업 폴더
REDRAW = MAIN / "output" / "design" / "ministry-fighter-sprite-redraw"
ROSTER = REDRAW / "roster-idle-128px" / "manifest.json"
EXAMPLE = REDRAW / "climate-motion-128-v1"
CANON = ROOT / "tools" / "ministry_fighter_art" / "reference"
TEMPLATE = Path(__file__).with_name("hd_request.md")
PYTHON = MAIN / ".venv" / "Scripts" / "python.exe"
TOOL = ROOT / "tools" / "dev_ministry_fighter_pilot.py"
MODEL = "gpt-6.2-sol"

DOT_SCALE = 3                            # 새 그림 3화소 = 도트 1칸
PAD_X = 32                               # 새 칸: 옛 칸 ×3에 좌우로 더하는 화소
PAD_TOP = 48                             # 위로 더하는 화소(머리카락·높이 든 소품)
COLORS = 48
SLACK_PX = 6                             # 판정·한계 오차(도트 2칸)
STRIP_ZOOM = 4                           # 옛 도트 동작 띠 배율
FIT_HEIGHTS = range(80, 181)

LABELS = {
    "idle": "대기", "walk_f": "앞으로 걷기", "walk_b": "뒤로 걷기", "run": "달리기", "backstep": "뒤로 빠지기",
    "jump": "점프", "crouch": "앉기", "block_stand": "서서 막기", "block_crouch": "앉아 막기",
    "stand_main_light": "서서 주 약공격", "stand_main_heavy": "서서 주 강공격",
    "stand_sub_light": "서서 보조 약공격", "stand_sub_heavy": "서서 보조 강공격",
    "crouch_main_light": "앉아 주 약공격", "crouch_main_heavy": "앉아 주 강공격",
    "crouch_sub_light": "앉아 보조 약공격", "crouch_sub_heavy": "앉아 보조 강공격",
    "jump_main_light": "공중 주 약공격", "jump_main_heavy": "공중 주 강공격",
    "jump_sub_light": "공중 보조 약공격", "jump_sub_heavy": "공중 보조 강공격",
    "throw": "잡기(손 뻗기·붙잡기)", "throw_toss": "던지기", "hit_high": "위를 맞음", "hit_low": "아래를 맞음",
    "fall": "넘어짐", "getup": "일어남", "exhausted": "지침(기력 바닥)", "win": "이김", "intro": "등장 인사",
}


class PilotError(ValueError):
    """조립을 멈추는 문제(어느 묶음 몇째 칸·어느 자세인지 말한다)."""


# ── 칸 크기 ──
def geometry(old_cell: tuple[int, int], old_origin: tuple[int, int]) -> tuple[tuple[int, int], tuple[int, int]]:
    """옛 칸·기준점에서 새 칸·기준점: 옛 칸 ×3에 좌우 PAD_X, 위 PAD_TOP."""
    (w, h), (ox, oy) = old_cell, old_origin
    return ((w * DOT_SCALE + 2 * PAD_X, h * DOT_SCALE + PAD_TOP),
            (ox * DOT_SCALE + PAD_X, oy * DOT_SCALE + PAD_TOP))


# ── 대기 자세 ──
def roster_entry(character: str, roster: Path = ROSTER) -> dict:
    """128 대기 모음 manifest의 그 캐릭터 줄. source는 Path로."""
    with open(roster, encoding="utf-8") as handle:
        rows = json.load(handle)["characters"]
    for row in rows:
        if row["id"] == character:
            return {**row, "source": Path(row["source"])}
    raise KeyError(f"{character}: 128 대기 모음에 없습니다")


def _solid_crop(source: Path, bbox, threshold: int) -> np.ndarray:
    with Image.open(source) as image:
        px = np.asarray(image.convert("RGBA").crop(tuple(bbox))).copy()
    solid = px[:, :, 3] >= threshold
    px[:, :, 3] = np.where(solid, 255, 0)
    px[~solid] = 0
    return px


def quantize(px: np.ndarray, colors: int = COLORS) -> np.ndarray:
    """불투명 화소만으로 색 colors개 목록(MAXCOVERAGE)을 만들어 디더 없이 바꾼다. 투명은 (0,0,0,0)."""
    opaque = px[:, :, 3] >= OPAQUE
    if not opaque.any():
        return np.zeros_like(px)
    strip = Image.fromarray(np.ascontiguousarray(px[opaque][:, :3]).reshape(1, -1, 3), "RGB")
    palette = strip.quantize(colors=colors, method=Image.Quantize.MAXCOVERAGE)
    mapped = Image.fromarray(np.ascontiguousarray(px[:, :, :3]), "RGB").quantize(
        palette=palette, dither=Image.Dither.NONE).convert("RGB")
    out = np.dstack([np.asarray(mapped), np.where(opaque, 255, 0)]).astype(np.uint8)
    out[~opaque] = 0
    return out


def derive_idle(source: Path, bbox, threshold: int, height: int) -> Image.Image:
    """대기 원본을 bbox로 잘라 알파 ≥ threshold만 남기고 비율 유지 최근접으로 키 height, 48색, 이진 투명도."""
    px = _solid_crop(source, bbox, threshold)
    width = max(1, round(px.shape[1] * height / px.shape[0]))
    small = np.asarray(Image.fromarray(px, "RGBA").resize((width, height), Image.Resampling.NEAREST))
    return Image.fromarray(quantize(small), "RGBA")


def _torso_frac(image: np.ndarray) -> float:
    """몸통 x를 그림 너비의 몫으로(모르면 가운데)."""
    x = torso.torso_x(image, torso.sample_colors(image))
    return 0.5 if x is None else (x + 0.5) / image.shape[1]


def _iou(a: np.ndarray, b: np.ndarray, dx: int) -> float:
    """발 줄(맨 아래)을 맞추고 b를 a보다 dx만큼 오른쪽에 놓았을 때 두 실루엣이 겹친 몫."""
    height = max(a.shape[0], b.shape[0])
    left = min(0, dx)
    width = max(a.shape[1], dx + b.shape[1]) - left
    canvas_a = np.zeros((height, width), bool)
    canvas_b = np.zeros((height, width), bool)
    canvas_a[height - a.shape[0]:, -left:-left + a.shape[1]] = a
    canvas_b[height - b.shape[0]:, dx - left:dx - left + b.shape[1]] = b
    union = (canvas_a | canvas_b).sum()
    return float((canvas_a & canvas_b).sum() / union) if union else 0.0


def fit_height(old_idle: np.ndarray, source: Path, bbox, threshold: int,
               heights: range = FIT_HEIGHTS) -> tuple[int, float]:
    """옛 대기 실루엣(×3)과 가장 잘 겹치는 새 대기 키와 그 겹친 몫. 발 줄과 몸통 x를 맞춰 잰다."""
    solid = old_idle[:, :, 3] >= OPAQUE
    ys, xs = np.nonzero(solid)
    crop = old_idle[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    old = np.kron(crop[:, :, 3] >= OPAQUE, np.ones((DOT_SCALE, DOT_SCALE), bool))
    old_torso = _torso_frac(crop) * old.shape[1]
    alpha = Image.fromarray(np.where(_solid_crop(source, bbox, threshold)[:, :, 3] > 0, 255, 0).astype(np.uint8))
    frac = _torso_frac(np.asarray(derive_idle(source, bbox, threshold, 128)))
    best = (heights[0], -1.0)
    for height in heights:
        width = max(1, round(alpha.width * height / alpha.height))
        new = np.asarray(alpha.resize((width, height), Image.Resampling.NEAREST)) > 0
        score = _iou(old, new, round(old_torso - frac * width))
        if score > best[1]:
            best = (height, score)
    return best


def idle_cell(sheet) -> np.ndarray:
    """content.Sheet의 대기 첫 장(RGBA 배열)."""
    return sheet_cells(sheet)[sheet.animations["idle"][0]]


def sheet_cells(sheet) -> dict[int, np.ndarray]:
    """content.Sheet의 칸 번호 → RGBA 배열(동작에 쓰인 칸만)."""
    with Image.open(sheet.path) as image:
        px = np.asarray(image.convert("RGBA"))
    (w, h), columns = sheet.cell, sheet.columns
    used = {index for cells in sheet.animations.values() for index in cells}
    return {i: px[(i // columns) * h:(i // columns + 1) * h, (i % columns) * w:(i % columns + 1) * w] for i in used}


# ── 준비물 ──
def _frames(character, anim: str, cells: list, pixels: dict, measure) -> list[dict]:
    moves = [move for move in character.moves.values() if move.anim == anim]
    slots = len(cells)
    active, starts = set(), {}
    for move in moves:
        for number, hit in enumerate(move.hits, 1):
            starts.setdefault(move.frame_at(hit.active[0]), number)
            active.update(move.frame_at(t) for t in range(hit.active[0], hit.active[1] + 1))
        if move.projectile is not None:
            active.add(move.frame_at(move.projectile.at))
    active = {frame for frame in active if frame < slots}
    ticks = list(moves[0].ticks) if moves and len(moves[0].ticks) == slots else [None] * slots
    ox = character.sheet.origin[0]
    frames = []
    for index, cell in enumerate(cells):
        art = pixels[cell]
        x = measure(art)
        anchor = ox if x is None else x
        filled = np.flatnonzero((art[:, :, 3] >= OPAQUE).any(axis=0))
        if not active:
            phase = "loop"
        elif index in active:
            phase = "active"
        else:
            phase = "startup" if index < min(active) else "recovery"
        frames.append({
            "ticks": ticks[index], "phase": phase, "hit": starts.get(index) if index in active else None,
            "old_torso_dx": None if x is None else round(x - ox, 1),
            "front_limit_px": int(round(float(filled[-1] + 1 - anchor) * DOT_SCALE + SLACK_PX)) if filled.size else None,
            "back_limit_px": int(round(float(anchor - filled[0]) * DOT_SCALE + SLACK_PX)) if filled.size else None})
    return frames


def _hits(character, anims: dict) -> list[dict]:
    rows = []
    for key, move in character.moves.items():
        for number, hit in enumerate(move.hits, 1):
            frame = move.frame_at(hit.active[0])
            dx = anims[move.anim]["frames"][frame]["old_torso_dx"]
            _left, bottom, right, top = hit.box
            rows.append({"move": key, "anim": move.anim, "hit": number, "frame": frame,
                         "band_px": [bottom * DOT_SCALE, top * DOT_SCALE],
                         "front_px": (right - (dx or 0)) * DOT_SCALE})
    return rows


def _strip(character, anim: str, cells: list, pixels: dict, measure) -> Image.Image:
    """옛 도트 장을 STRIP_ZOOM배로 나란히: 파란 십자 = 발 기준점, 초록 = 몸통, 빨강 = 그 장에 켜진 타격 상자."""
    (w, h), (ox, oy), z = character.sheet.cell, character.sheet.origin, STRIP_ZOOM
    strip = Image.new("RGBA", (w * z * len(cells), h * z), (169, 176, 186, 255))
    draw = ImageDraw.Draw(strip)
    font = ImageFont.load_default()
    moves = [move for move in character.moves.values() if move.anim == anim]
    for index, cell in enumerate(cells):
        x0 = index * w * z
        art = Image.fromarray(np.ascontiguousarray(pixels[cell]), "RGBA").resize((w * z, h * z), Image.Resampling.NEAREST)
        strip.alpha_composite(art, (x0, 0))
        cx, cy = x0 + ox * z, oy * z
        draw.line((cx - 6, cy, cx + 6, cy), fill=(30, 60, 220, 255))
        draw.line((cx, cy - 6, cx, cy + 6), fill=(30, 60, 220, 255))
        x = measure(pixels[cell])
        if x is not None:
            draw.line((x0 + (x + 0.5) * z, 0, x0 + (x + 0.5) * z, h * z), fill=(0, 200, 0, 255))
        for move in moves[:1]:
            for hit in move.hits:
                if any(move.frame_at(t) == index for t in range(hit.active[0], hit.active[1] + 1)):
                    left, bottom, right, top = hit.box
                    draw.rectangle((cx + left * z, cy - top * z, cx + right * z, cy - bottom * z),
                                   outline=(230, 30, 30, 255))
        draw.text((x0 + 3, 2), str(index), font=font, fill=(0, 0, 0, 255))
    return strip


def _moves_table(character) -> str:
    rows = []
    for command, name in character.command_names.items():
        anims = sorted({character.moves[move].anim for move in character.commands.get(command, {}).values()
                        if move in character.moves})
        rows.append(f"| {name} | {command} | {', '.join(f'`{a}`' for a in anims)} |")
    return "\n".join(rows)


def _anims_table(character, anims: dict) -> str:
    names = {}
    for command, name in character.command_names.items():
        for move in character.commands.get(command, {}).values():
            if move in character.moves:
                names.setdefault(character.moves[move].anim, name)
    return "\n".join(f"| `{anim}` | {spec['slots']} | {LABELS.get(anim) or names.get(anim) or anim} |"
                     for anim, spec in anims.items())


def _request(character, data: dict, out: Path) -> str:
    text = TEMPLATE.read_text(encoding="utf-8")
    values = {"id": character.id, "name": character.name, "short_name": character.short_name,
              "stance": character.stance, "gear": character.gear or "(없음)", "model": MODEL,
              "target_height": str(data["target_height"]), "anim_count": str(len(data["anims"])),
              "slot_count": str(sum(spec["slots"] for spec in data["anims"].values())),
              "moves_table": _moves_table(character), "anims_table": _anims_table(character, data["anims"]),
              "python": f"{PYTHON} -B -X utf8", "tool": str(TOOL), "folder": str(out), "example": str(EXAMPLE)}
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def brief(character: str, out: Path, *, roster: Path = ROSTER, edition=None) -> dict:
    """캐릭터 준비물 폴더를 만든다: brief.json·idle.png·old/<동작>.png·refs/·REQUEST.md. brief 내용을 돌려준다."""
    if edition is None:
        from ministry_fighter import content
        edition = content.load_edition(content.data_folder())
    fighter = edition.fighters[character]
    out = Path(out)
    (out / "old").mkdir(parents=True, exist_ok=True)
    (out / "refs").mkdir(exist_ok=True)
    pixels = sheet_cells(fighter.sheet)
    old_idle = pixels[fighter.sheet.animations["idle"][0]]
    measure = torso.torso_rule(character, old_idle)       # 굽기(hd_align)와 같은 몸통 규칙
    entry = roster_entry(character, roster)
    source, bbox, threshold = entry["source"], entry["source_bbox"], entry["source_alpha_threshold"]
    height, iou = fit_height(old_idle, source, bbox, threshold)
    idle = derive_idle(source, bbox, threshold, height)
    idle.save(out / "idle.png")
    cell, origin = geometry(fighter.sheet.cell, fighter.sheet.origin)
    ys = np.flatnonzero((old_idle[:, :, 3] >= OPAQUE).any(axis=1))
    anims = {anim: {"slots": len(cells), "cells": list(cells),
                    "frames": _frames(fighter, anim, list(cells), pixels, measure)}
             for anim, cells in fighter.sheet.animations.items()}
    data = {"character": character, "short_name": fighter.short_name, "stance": fighter.stance,
            "dot_scale": DOT_SCALE, "cell": list(cell), "origin": list(origin), "columns": fighter.sheet.columns,
            "target_height": height,
            "fit": {"height": height, "iou": round(iou, 3), "plain_height": int(ys[-1] + 1 - ys[0]) * DOT_SCALE},
            "anims": anims, "hits": _hits(fighter, anims)}
    with open(out / "brief.json", "w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=1)
        handle.write("\n")
    for anim, cells in fighter.sheet.animations.items():
        _strip(fighter, anim, list(cells), pixels, measure).save(out / "old" / f"{anim}.png")
    characters = Path(roster).parent / "characters" / character
    for name in ("idle-128.png", "idle-4x.png"):
        if (characters / name).is_file():
            shutil.copyfile(characters / name, out / "refs" / name)
    if (CANON / f"{character}.png").is_file():
        shutil.copyfile(CANON / f"{character}.png", out / "refs" / f"{character}.png")
    (out / "REQUEST.md").write_text(_request(fighter, data, out), encoding="utf-8", newline="\n")
    return data


# ── 조립 ──
@dataclass(frozen=True)
class Built:
    poses: int                           # 쓴 고유 자세(대기 포함)
    sheets: int                          # 읽은 그림 묶음
    slots: int                           # 채운 장


@dataclass(frozen=True)
class Miss:
    kind: str                            # reach(타격 앞끝) · front(앞 한계) · back(뒤 한계)
    pose: str
    anim: str
    frame: int
    measured: float                      # 몸통(기준점 x)에서 잰 화소
    target: str


def _read_json(path: Path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _write_json(path: Path, data) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=1)
        handle.write("\n")


def gap_cuts(projection: np.ndarray, parts: int) -> list[int]:
    """칸 경계: 이름뿐인 경계 ±1/4칸 안에서 가장 넓은 투명 틈의 가운데(기후부 build_pilot.py와 같다)."""
    length = len(projection)
    cuts = [0]
    for part in range(1, parts):
        nominal = length * part / parts
        lo, hi = round(nominal - length / parts * .25), round(nominal + length / parts * .25)
        gaps, start = [], None
        for x in range(lo, hi + 1):
            if x < hi and projection[x] == 0:
                if start is None:
                    start = x
            elif start is not None:
                gaps.append((x - start, -abs((x + start) / 2 - nominal), round((x + start) / 2)))
                start = None
        cuts.append(max(gaps)[2] if gaps else round(nominal))
    return cuts + [length]


def _palette(idle: np.ndarray) -> Image.Image:
    colors = list(dict.fromkeys(map(tuple, idle[idle[:, :, 3] >= OPAQUE][:, :3].tolist())))
    palette = Image.new("P", (1, 1))
    palette.putpalette([v for color in colors for v in color] + list(colors[0]) * (256 - len(colors)))
    return palette


def _fit(art: np.ndarray, scale: float, palette: Image.Image) -> np.ndarray:
    """그림 상자로 자른 art를 scale배 최근접으로 줄이고 이진 투명도, 대기 색으로 바꾼다."""
    height, width = art.shape[:2]
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    small = np.asarray(Image.fromarray(np.ascontiguousarray(art), "RGBA").resize(size, Image.Resampling.NEAREST))
    solid = small[:, :, 3] >= OPAQUE
    rgb = Image.fromarray(np.ascontiguousarray(small[:, :, :3]), "RGB").quantize(
        palette=palette, dither=Image.Dither.NONE).convert("RGB")
    out = np.dstack([np.asarray(rgb), np.where(solid, 255, 0)]).astype(np.uint8)
    out[~solid] = 0
    return out


def _box(art: np.ndarray) -> tuple[int, int, int, int] | None:
    ys, xs = np.nonzero(art[:, :, 3] >= OPAQUE)
    return (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1) if xs.size else None


def _place(art: np.ndarray, cell, origin, measure, where: str) -> tuple[np.ndarray, float, bool]:
    """칸 크기 판에 몸통이 기준점 x, 그림 맨 아래가 기준점 y 바로 위에 오게 놓는다. 몸통을 모르면 그림 가운데.
    (판, 놓은 기준 x, 몸통을 찾았는가)."""
    x = measure(art)
    anchor = art.shape[1] / 2 if x is None else x
    left, top = origin[0] - round(anchor), origin[1] - art.shape[0]
    width, height = cell
    if left < 2 or top < 2 or left + art.shape[1] > width - 2 or top + art.shape[0] > height - 2:
        raise PilotError(f"{where}: 칸({width}×{height}) 밖으로 나갑니다(놓은 자리 {left},{top}, 크기 "
                         f"{art.shape[1]}×{art.shape[0]}). 덜 뻗게 다시 그린다")
    canvas = np.zeros((height, width, 4), np.uint8)
    canvas[top:top + art.shape[0], left:left + art.shape[1]] = art
    return canvas, anchor, x is not None


def _cut(raw: np.ndarray, columns: int, rows: int) -> list[tuple[int, int, int, int]]:
    occupied = raw[:, :, 3] >= OPAQUE
    ycuts = gap_cuts(occupied.sum(axis=1), rows)
    boxes = []
    for row in range(rows):
        xcuts = gap_cuts(occupied[ycuts[row]:ycuts[row + 1]].sum(axis=0), columns)
        boxes += [(xcuts[col], ycuts[row], xcuts[col + 1], ycuts[row + 1]) for col in range(columns)]
    return boxes


def _sheet_poses(folder: Path, sheet: dict, data: dict, palette, measure) -> dict:
    """묶음 하나의 자세 id → (칸 판, 기록). 기준 칸 키로 배율을 정한다."""
    name = sheet["file"]
    with Image.open(folder / "generated" / name) as image:
        raw = np.asarray(image.convert("RGBA"))
    columns, rows, ref = sheet["columns"], sheet["rows"], sheet.get("reference_cell", 0)
    boxes = _cut(raw, columns, rows)
    order = [index for index in range(columns * rows) if index != ref]
    if len(sheet["poses"]) > len(order):
        raise PilotError(f"{name}: 자세 {len(sheet['poses'])}개가 칸 {len(order)}개보다 많습니다")
    used = [(ref, "기준 대기")] + [(order[i], pose["id"]) for i, pose in enumerate(sheet["poses"])]
    arts = {}
    for index, pose in used:
        x0, y0, x1, y1 = boxes[index]
        cell = raw[y0:y1, x0:x1]
        box = _box(cell)
        if box is None:
            raise PilotError(f"{name} {index}번째 칸({pose}): 비어 있습니다")
        if box[0] == 0 or box[1] == 0 or box[2] == cell.shape[1] or box[3] == cell.shape[0]:
            raise PilotError(f"{name} {index}번째 칸({pose}): 그림이 칸 경계에 닿습니다(옆 자세와 붙었거나 "
                             "잘렸다). 이 묶음을 칸 사이를 넓혀 다시 그린다")
        arts[pose] = (cell[box[1]:box[3], box[0]:box[2]], [x0 + box[0], y0 + box[1], x0 + box[2], y0 + box[3]])
    reference = arts.pop("기준 대기")[0]
    scale = data["target_height"] / reference.shape[0]
    out = {}
    for pose, (art, source_box) in arts.items():
        fitted = _fit(art, scale, palette)
        canvas, anchor, known = _place(fitted, data["cell"], data["origin"], measure, f"{name} {pose}")
        out[pose] = (canvas, {"id": pose, "sheet": name, "source_box": source_box, "scale": round(scale, 4),
                              "torso_x": anchor, "torso_known": known, "size": [fitted.shape[1], fitted.shape[0]]})
    return out


def _review(poses: dict, cell, path: Path) -> None:
    columns = 8
    tile_w, tile_h = cell[0] + 8, cell[1] + 22
    rows = math.ceil(len(poses) / columns)
    board = Image.new("RGBA", (columns * tile_w, rows * tile_h), (236, 238, 242, 255))
    draw = ImageDraw.Draw(board)
    font = ImageFont.load_default()
    for index, (pose, canvas) in enumerate(poses.items()):
        x, y = (index % columns) * tile_w, (index // columns) * tile_h
        draw.rectangle((x + 2, y + 18, x + 2 + cell[0], y + 18 + cell[1]), fill=(169, 176, 186, 255))
        board.alpha_composite(Image.fromarray(canvas, "RGBA"), (x + 2, y + 18))
        draw.text((x + 4, y + 3), f"{index:02} {pose}", font=font, fill=(32, 40, 59, 255))
    board.save(path)


def build(folder: Path) -> Built:
    """Codex 그림 묶음을 잘라 크기·색·몸통 자리를 맞춰 시트로 조립한다. 막히면 PilotError."""
    folder = Path(folder)
    data = _read_json(folder / "brief.json")
    sequences = _read_json(folder / "poses.json")["sequences"]
    sheets = _read_json(folder / "generated" / "manifest.json")["sheets"]
    for anim, spec in data["anims"].items():
        if anim not in sequences or len(sequences[anim]) != spec["slots"]:
            got = len(sequences.get(anim, ()))
            raise PilotError(f"poses.json: {anim}은 {spec['slots']}장이어야 합니다(지금 {got}장)")
    extra = sorted(set(sequences) - set(data["anims"]))
    if extra:
        raise PilotError(f"poses.json: 게임에 없는 동작 {', '.join(extra)}")
    with Image.open(folder / "idle.png") as image:
        idle = np.asarray(image.convert("RGBA"))
    palette, measure = _palette(idle), torso.fine_torso_rule(data["character"], idle)   # 굽기와 같은 몸통 규칙
    canvas, anchor, known = _place(idle, data["cell"], data["origin"], measure, "idle.png")
    poses = {"idle": canvas}
    records = {"idle": {"id": "idle", "sheet": "idle.png", "torso_x": anchor, "torso_known": known,
                        "size": [idle.shape[1], idle.shape[0]]}}
    for sheet in sheets:
        for pose, (canvas, record) in _sheet_poses(folder, sheet, data, palette, measure).items():
            poses[pose], records[pose] = canvas, record                         # 뒤 묶음이 이긴다
    missing = sorted({pose for seq in sequences.values() for pose in seq} - set(poses))
    if missing:
        raise PilotError(f"어느 묶음에도 없는 자세: {', '.join(missing)}")
    (folder / "poses").mkdir(exist_ok=True)
    used = {pose: poses[pose] for pose in dict.fromkeys(p for seq in sequences.values() for p in seq)}
    for pose, canvas in used.items():
        Image.fromarray(canvas, "RGBA").save(folder / "poses" / f"{pose}.png")
    width, height = data["cell"]
    columns = data["columns"]
    last = max(cell for spec in data["anims"].values() for cell in spec["cells"])
    atlas = np.zeros((math.ceil((last + 1) / columns) * height, columns * width, 4), np.uint8)
    for anim, spec in data["anims"].items():
        for cell, pose in zip(spec["cells"], sequences[anim]):
            x, y = (cell % columns) * width, (cell // columns) * height
            atlas[y:y + height, x:x + width] = poses[pose]
    name = data["character"]
    Image.fromarray(atlas, "RGBA").save(folder / f"{name}.png")
    _write_json(folder / f"{name}.json", {"cell": data["cell"], "origin": data["origin"], "columns": columns,
                                          "animations": {a: spec["cells"] for a, spec in data["anims"].items()}})
    _write_json(folder / "animations.json",
                {"animations": [{"id": anim, "poses": sequences[anim]} for anim in data["anims"]]})
    _write_json(folder / "pose-index.json", [records[pose] for pose in used])
    _review(used, data["cell"], folder / "review.png")
    return Built(poses=len(used), sheets=len(sheets), slots=sum(spec["slots"] for spec in data["anims"].values()))


# ── 검사 ──
def _front_in_band(canvas: np.ndarray, origin, band) -> float | None:
    lo, hi = band
    rows = canvas[max(0, origin[1] - hi):origin[1] - lo]
    cols = np.flatnonzero((rows[:, :, 3] >= OPAQUE).any(axis=0))
    return float(cols[-1] + 1 - origin[0]) if cols.size else None


def check(folder: Path) -> list[Miss]:
    """조립한 자세를 brief의 판정 목표·앞뒤 한계와 대 보고 check.md를 쓴다. 대기(idle)는 한계에서 뺀다."""
    folder = Path(folder)
    data = _read_json(folder / "brief.json")
    sequences = _read_json(folder / "poses.json")["sequences"]
    origin = data["origin"]
    canvases = {}

    def canvas(pose: str) -> np.ndarray:
        if pose not in canvases:
            with Image.open(folder / "poses" / f"{pose}.png") as image:
                canvases[pose] = np.asarray(image.convert("RGBA"))
        return canvases[pose]

    misses = []
    for row in data["hits"]:
        pose = sequences[row["anim"]][row["frame"]]
        front = _front_in_band(canvas(pose), origin, row["band_px"])
        if front is None or abs(front - row["front_px"]) > SLACK_PX:
            misses.append(Miss("reach", pose, row["anim"], row["frame"], -1.0 if front is None else front,
                               f"{row['front_px']:g}±{SLACK_PX} (높이 {row['band_px'][0]}~{row['band_px'][1]})"))
    worst = {}
    for anim, spec in data["anims"].items():
        for frame, (pose, limits) in enumerate(zip(sequences[anim], spec["frames"])):
            if pose == "idle":
                continue
            cols = np.flatnonzero((canvas(pose)[:, :, 3] >= OPAQUE).any(axis=0))
            if not cols.size:
                continue
            for kind, value, limit in (("front", float(cols[-1] + 1 - origin[0]), limits["front_limit_px"]),
                                       ("back", float(origin[0] - cols[0]), limits["back_limit_px"])):
                if limit is not None and value > limit:
                    over = value - limit
                    if over > worst.get((kind, pose), (0, None))[0]:
                        worst[(kind, pose)] = (over, Miss(kind, pose, anim, frame, value, f"≤{limit}"))
    misses += [miss for _over, miss in worst.values()]
    lines = [f"# {data.get('short_name', data['character'])} 검사", "", f"어긋남 {len(misses)}", "",
             "몸통(기준점 x)에서 앞(+)·뒤로 잰 화소. reach는 타격 장의 높이 띠 안 앞끝, front·back은 장마다 앞·뒤 한계.",
             "", "| 종류 | 자세 | 동작 | 장 | 잰 값 | 목표 |", "|---|---|---|---|---|---|"]
    lines += [f"| {m.kind} | {m.pose} | {m.anim} | {m.frame} | {m.measured:g} | {m.target} |" for m in misses]
    (folder / "check.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return misses
