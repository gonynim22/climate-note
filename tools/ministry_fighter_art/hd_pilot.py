"""「정부대전」 128 동작 시험판 도구: 캐릭터 준비물(brief)·조립(build)·검사(check). Qt 없이 numpy·Pillow만 쓴다.

Codex는 그림만 그린다. 이 도구가 캐릭터마다 준비물 폴더를 만들고(목표 키의 대기 자세, 옛 도트 동작 띠, 판정
목표, 요청서), Codex가 그린 묶음을 잘라 크기·색·몸통 자리를 맞춰 게임 시트 모양으로 조립하고, 판정 목표와 대 본다.
조립한 시트는 hd_align.bake가 옛 도트 몸통 자리로 다시 맞춰 sprites_hd로 굽는다.

키: 128 대기 모음은 장비까지 128화소로 맞춘 그림이라 게임 크기가 아니다. 옛 도트 대기 자세와 실루엣이 가장
잘 겹치는 키를 골라(fit_height) 같은 원본에서 다시 줄인다(derive_idle). 모든 캐릭터가 새 그림 3화소 = 도트 1칸.
"""
import json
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
def _frames(character, anim: str, cells: list, pixels: dict, colors: np.ndarray) -> list[dict]:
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
        x = torso.torso_x(art, colors)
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


def _strip(character, anim: str, cells: list, pixels: dict, colors: np.ndarray) -> Image.Image:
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
        x = torso.torso_x(pixels[cell], colors)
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
    colors = torso.sample_colors(old_idle)
    entry = roster_entry(character, roster)
    source, bbox, threshold = entry["source"], entry["source_bbox"], entry["source_alpha_threshold"]
    height, iou = fit_height(old_idle, source, bbox, threshold)
    idle = derive_idle(source, bbox, threshold, height)
    idle.save(out / "idle.png")
    cell, origin = geometry(fighter.sheet.cell, fighter.sheet.origin)
    ys = np.flatnonzero((old_idle[:, :, 3] >= OPAQUE).any(axis=1))
    anims = {anim: {"slots": len(cells), "cells": list(cells),
                    "frames": _frames(fighter, anim, list(cells), pixels, colors)}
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
        _strip(fighter, anim, list(cells), pixels, colors).save(out / "old" / f"{anim}.png")
    characters = Path(roster).parent / "characters" / character
    for name in ("idle-128.png", "idle-4x.png"):
        if (characters / name).is_file():
            shutil.copyfile(characters / name, out / "refs" / name)
    if (CANON / f"{character}.png").is_file():
        shutil.copyfile(CANON / f"{character}.png", out / "refs" / f"{character}.png")
    (out / "REQUEST.md").write_text(_request(fighter, data, out), encoding="utf-8", newline="\n")
    return data
