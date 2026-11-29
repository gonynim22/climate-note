"""특수기 그림 다시 그리기(2026-11-27): ↓↘→·↓↙← 두 기술이 거의 같아 보이던 캐릭터의 한 기술을 새로 그린다.

- 넣기(replace_special): 게임에 올라간 sprites_hd/<id>.png의 그 동작 칸에 Codex 그림(4×2 칸, 첫 칸은 대기, 남는
  칸은 대기 다시)을 같은 칸 번호로 덮어쓴다(다른 칸은 화소 그대로). 장 수·칸 번호·자료(틱·판정)는 바꾸지 않으므로
  도트 시트와 캐릭터 자료는 그대로다. 자르기·크기·색은 올려치기 그림과 같은 길(hd_pilot._sheet_poses)이고, 덮어쓴
  장만 옛 도트 몸통 자리로 옮긴다(hd_align.shifts·aligned에 idle·그 동작 두 줄만 준다).
- 재기(measure): 그 동작을 쓰는 약·강·강화판 기술의 타마다 판정 장 앞끝, 벽, 장마다 얼굴 폭·키.
- 개발 도구라 배포에 넣지 않는다(tests/test_source_layout.py).
"""
from dataclasses import dataclass, replace
import json
from pathlib import Path
import shutil

import numpy as np
from PIL import Image, ImageDraw

from ministry_fighter import content
from tools.ministry_fighter_art import hd_align, hd_pilot, launch_art, sheet
from tools.ministry_fighter_art.torso import OPAQUE

ROOT = launch_art.ROOT
FINE, SPRITES, CHARACTERS = launch_art.FINE, launch_art.SPRITES, launch_art.CHARACTERS
CANON = launch_art.CANON
TEMPLATE = Path(__file__).with_name("special_request.md")
COLUMNS, ROWS = 4, 2                     # Codex 판: 첫 칸 대기, 다음 칸부터 장 차례, 남는 칸은 대기 다시
STRIP = "special.png"
GUIDE_COLOR = launch_art.GUIDE_COLOR
BACKDROP = launch_art.BACKDROP
MAN = launch_art.MAN
WOMAN = ("She is a woman: modest compact stance, feet at most shoulder width apart even when stepping, no kicks, "
         "never bending forward at the waist.")


@dataclass(frozen=True)
class Redraw:
    """다시 그릴 기술 하나(요청서에 채울 영어 문장, 사용자 승인 동작안 2026-11-27)."""
    anim: str                            # 덮어쓸 동작(그림) 이름
    title: str                           # 기술 이름(요청서에 쓰는 영어 풀이)
    summary: str
    poses: tuple                         # 장마다 (자세 id, 문장). 장 수 = 그 동작의 칸 수
    hands: str
    effect: str
    guide: str
    feet: str
    woman: bool = False
    character: str = ""                  # 시트의 캐릭터(비우면 키와 같다. 한 캐릭터의 두 번째 일은 키를 따로: foreign_toss)


REDRAWS = {
    "culture": Redraw(
        anim="special_back_kick",
        title="spinning back kick",
        summary=("a taekwondo spinning back kick. He turns his back to the opponent, looks over his shoulder and "
                 "thrusts the heel of his rear leg straight out at the opponent. It must look clearly different from "
                 "his forward front kicks: in the kick pose his back and shoulder blades face the viewer side and the "
                 "kicking leg comes out of the turn, heel first."),
        poses=(
            ("bk_plant", "weight shifting onto the front foot, both fists up in a taekwondo guard, hips starting to "
                         "turn away, head still facing right"),
            ("bk_turn", "body turned away so his BACK is toward the right (the opponent), seen three-quarter from "
                        "behind, head turned to look over his right shoulder at the right, fists in guard"),
            ("bk_chamber", "still turned away and looking over his shoulder, the rear knee pulled up tight in front "
                           "of his chest, foot cocked, standing leg slightly bent"),
            ("bk_kick", "the kicking leg thrust straight out to the RIGHT at waist to chest height, heel leading and "
                        "the sole flat toward the opponent, torso leaning back to the left to balance, back still "
                        "partly toward the viewer, looking along the leg over his shoulder"),
            ("bk_recover", "kicking knee pulled back in, turning back to face right, fists returning to guard"),
            ("bk_settle", "almost back to the idle of image 2, one moment before standing still"),
        ),
        hands="Both hands are fists in a guard, thumbs folded over the fingers.",
        effect=("The only effect allowed is in pose bk_kick: one short blue arc streak, outlined, following the heel, "
                "using colors already in image 2."),
        guide="the area the heel must reach in pose bk_kick (the long red rectangle).",
        feet=("The standing foot stays flat on the ground in every pose (no jump); only poses bk_chamber, bk_kick "
              "and bk_recover lift the kicking leg."),
    ),
    "interior": Redraw(
        anim="special_evacuate",
        title="orderly evacuation",
        summary=("he steps back, drops to one knee and, pointing the way out with his raised free hand, shouts "
                 "evacuation directions through the megaphone aimed low at the floor in front of him. It must look "
                 "clearly different from his standing announcement: he is LOW on one knee with one arm raised high."),
        poses=(
            ("ev_step", "stepping back one pace, weight on the rear foot, megaphone at chest height, the free hand "
                        "starting to rise"),
            ("ev_kneel", "dropping onto one knee (front foot flat, rear knee on the ground), the free arm raised high "
                         "above his head pointing back over his shoulder (the way out), megaphone lowering"),
            ("ev_shout", "kneeling on one knee, megaphone held at his mouth and tilted steeply down so its bell "
                         "points at the floor just in front of him, mouth open shouting, free arm raised high "
                         "pointing back"),
            ("ev_hold", "same kneeling shout as the previous pose, the raised hand now waving with the palm open"),
            ("ev_rise", "rising from the knee, free arm coming down, megaphone back at chest height"),
            ("ev_settle", "almost back to the idle of image 2, one moment before standing still"),
            ("ev_last", "back to the idle of image 2"),
        ),
        hands=("Keep the hand that holds the megaphone handle as in image 2, a fist around the handle; the free hand "
               "is open, fingers together, thumb on the upper side, like image 1."),
        effect="No effects at all (the game draws the sound wave itself).",
        guide="the small red box near the floor is where the megaphone bell aims in poses ev_shout and ev_hold.",
        feet="Never jump. Both feet stay on the ground; in poses ev_kneel to ev_hold one knee rests on the ground.",
    ),
    "foreign": Redraw(
        anim="special_palm",
        title="mutual respect (two-handed palm push)",
        summary=("she pushes the opponent away with BOTH open palms together, twice: a short push, then a step and "
                 "a long push. It must look clearly different from her one-handed handshake: both hands always move "
                 "together side by side."),
        poses=(
            ("pp_gather", "upright modest stance, both hands drawn back in front of her chest, palms facing right, "
                          "fingers pointing up"),
            ("pp_push1", "both palms pushed forward together at chest height, arms half extended, a small step"),
            ("pp_recoil", "both hands drawn back a little toward the chest again, weight moving forward"),
            ("pp_push2", "one modest step forward, both arms fully extended at chest height, both palms flat toward "
                         "the right side by side, fingers up, body upright and elegant"),
            ("pp_hold", "arms beginning to lower, still in front of her"),
            ("pp_settle", "almost back to the idle of image 2, one moment before standing still"),
        ),
        hands=("Both hands open with the palms facing right (toward the opponent), four fingers together pointing "
               "up, thumbs apart on the upper inner side, the two hands side by side at the same height."),
        effect="No effects at all.",
        guide="the two red rectangles are where her palms must reach in poses pp_push1 (smaller) and pp_push2 (longer).",
        feet="Never jump. Both feet stay flat on the ground; steps are small, feet at most shoulder width apart.",
        woman=True,
    ),
    # 잡기가 진짜 붙잡아 던지게(2026-11-27): 반갑게 악수가 잡은 뒤 이어 가는 넘기기. 상대는 게임이 그린다
    "foreign_toss": Redraw(
        character="foreign",
        anim="special_handshake_toss",
        title="friendly handshake throw (spin and slam)",
        summary=("after catching the opponent's hand in a handshake she keeps hold of it, pulls, swings the clasped "
                 "hand in a big circle over her head and slams it down in front of her. The opponent is NOT drawn "
                 "(the game draws the opponent being carried): draw only her, with her throwing hand clearly "
                 "gripping an invisible hand."),
        poses=(
            ("ht_grip", "her right hand reaching forward at chest height in a firm handshake grip, smiling, upright"),
            ("ht_pull", "pulling the clasped hand back toward her shoulder while turning her body a little, "
                        "the other hand coming to the same wrist"),
            ("ht_swing", "both hands together raised high above her head, swinging the clasped hand over her head in "
                         "a big circle, body upright"),
            ("ht_slam", "both hands brought down in front of her to hip height as if slamming someone to the floor "
                        "in front of her, upper body upright, knees slightly bent"),
            ("ht_settle", "standing upright again, smoothing her jacket with both hands, calm smile"),
        ),
        hands=("The throwing hand is closed in a handshake grip around an invisible hand (fingers curled, thumb over "
               "the top); in ht_pull, ht_swing and ht_slam her other hand holds the same wrist."),
        effect="No effects at all.",
        guide="there is no red outline: this move has no hit box.",
        feet="Never jump. Both feet stay flat on the ground; she pivots on her feet, feet at most shoulder width apart.",
        woman=True,
    ),
}


def who(key: str) -> str:
    """다시 그릴 일(키)의 시트 캐릭터."""
    return REDRAWS[key].character or key


@dataclass(frozen=True)
class Replaced:
    cells: tuple                         # 덮어쓴 칸 번호(그 동작의 칸 그대로)
    scale: float                         # Codex 그림 → 게임 크기 배율
    moves: tuple                         # 장마다 옛 도트 몸통 자리로 옮긴 화소(+ = 앞)


@dataclass(frozen=True)
class Measured:
    faces: tuple                         # 장마다 얼굴 폭 ÷ 걷기 얼굴 폭 중앙값(못 찾으면 None)
    reach: tuple                         # hd_align.reach에서 그 동작을 쓰는 줄 모두(약·강·강화판, 타마다)
    worse: tuple                         # 그 가운데 옛 도트보다 상자에서 더 벗어난 줄(hd_align.worse_hits)
    walls: int                           # 벽에서 옛 도트보다 더 나가는 장 수
    heights: tuple                       # 장마다 그림 키 ÷ 대기 키


def _pose_ids(key: str) -> tuple:
    return tuple(pose for pose, _text in REDRAWS[key].poses)


def _check_count(key: str, manifest: dict) -> list:
    redraw, character = REDRAWS[key], key
    cells = list(manifest["animations"][redraw.anim])
    if len(cells) != len(redraw.poses):
        raise ValueError(f"{character} {redraw.anim}: 시트 {len(cells)}장, 동작안 {len(redraw.poses)}장")
    if len(redraw.poses) + 1 > COLUMNS * ROWS:
        raise ValueError(f"{character}: 장 {len(redraw.poses)}개가 Codex 판 {COLUMNS * ROWS - 1}칸보다 많습니다")
    others = {cell for name, used in manifest["animations"].items() if name != redraw.anim for cell in used}
    if others & set(cells):
        raise ValueError(f"{character} {redraw.anim}: 다른 동작과 같이 쓰는 칸이 있습니다 {sorted(others & set(cells))}")
    return cells


# ── 넣기 ──
def replace_special(character: str, strip: Path, *, source: Path = FINE, out: Path = FINE,
                    sprites: Path = SPRITES) -> Replaced:
    """source/<id> 새 그림 시트의 그 동작 칸을 strip(Codex 4×2 그림)으로 덮어써 out/<id>에 쓴다.
    칸 밖·칸 경계는 hd_pilot.PilotError(덜 뻗게 다시 그린다)."""
    strip = Path(strip)
    if strip.parent.name != "generated":
        raise ValueError(f"{strip}: Codex 그림은 <후보 폴더>/generated/ 안에 있어야 합니다")
    key, character = character, who(character)
    redraw = REDRAWS[key]
    image, manifest = hd_align._load(Path(source), character)
    cells = _check_count(key, manifest)
    px = hd_align.rgba(image)
    solid = px[:, :, 3] >= OPAQUE
    if len(np.unique(px[solid][:, :3], axis=0)) > 256:
        raise ValueError(f"{character}: 시트 색이 256개를 넘어 색 목록으로 맞출 수 없습니다")
    idle = hd_align.cell_pixels(px, manifest, manifest["animations"]["idle"][0])
    box = hd_pilot._box(idle)
    data = {"target_height": box[3] - box[1], "cell": manifest["cell"], "origin": manifest["origin"]}
    ids = _pose_ids(key)
    spec = {"file": strip.name, "columns": COLUMNS, "rows": ROWS, "reference_cell": 0,
            "poses": [{"id": pose} for pose in ids]}
    poses = hd_pilot._sheet_poses(strip.parent.parent, spec, data, hd_pilot._palette(px),
                                  hd_align.fine_torso_rule(character, idle))
    atlas = px.copy()
    (width, height), columns = manifest["cell"], manifest["columns"]
    for cell, pose in zip(cells, ids):
        x, y = (cell % columns) * width, (cell // columns) * height
        atlas[y:y + height, x:x + width] = poses[pose][0]
    placed = hd_align._image(atlas)
    dot_image, dot_manifest = hd_align._load(Path(sprites), character)
    row = hd_align.shifts(dot_image, _two(dot_manifest, redraw.anim), placed, _two(manifest, redraw.anim),
                          character, manifest.get("dot_scale", hd_pilot.DOT_SCALE))[redraw.anim]
    final = hd_align.aligned(placed, manifest, {redraw.anim: row})
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    hd_align.save_sheet(hd_align.rgba(final), out / f"{character}.png")
    if out.resolve() != Path(source).resolve():
        shutil.copyfile(Path(source) / f"{character}.json", out / f"{character}.json")   # 목록은 그대로
    return Replaced(tuple(cells), poses[ids[0]][1]["scale"], tuple(row))


def _two(manifest: dict, anim: str) -> dict:
    """shifts에 줄 목록: idle(몸통 색 기준)과 그 동작만."""
    return {"cell": manifest["cell"], "origin": manifest["origin"], "columns": manifest["columns"],
            "animations": {"idle": list(manifest["animations"]["idle"]), anim: list(manifest["animations"][anim])}}


# ── 재기 ──
def measure(character: str, fine: Path, *, edition=None) -> Measured:
    """fine/<id> 새 그림 시트의 그 동작을 잰다."""
    if edition is None:
        edition = content.load_edition(content.data_folder())
    anim, character = REDRAWS[character].anim, who(character)
    fighter = edition.fighters[character]
    fine_sheet = hd_align.fine_sheet(Path(fine), character)
    probe = replace(fighter, sheet_hd=fine_sheet)
    rows = tuple(row for row in hd_align.reach(probe) if row["anim"] == anim)
    walls = sum(1 for row in hd_align.walls(probe) if row["anim"] == anim)
    cells = hd_pilot.sheet_cells(fine_sheet)
    walk = [w for w in (launch_art._face_width(cells[c], character) for c in fine_sheet.animations["walk_f"]) if w]
    middle = float(np.median(walk)) if walk else None
    idle = launch_art._solid_height(cells[fine_sheet.animations["idle"][0]])
    faces, heights = [], []
    for cell in fine_sheet.animations[anim]:
        width = launch_art._face_width(cells[cell], character)
        faces.append(None if width is None or middle is None else round(width / middle, 3))
        heights.append(round(launch_art._solid_height(cells[cell]) / idle, 3))
    return Measured(tuple(faces), rows, tuple(hd_align.worse_hits(list(rows))), walls, tuple(heights))


# ── 준비물 ──
def _heavy(key: str, edition) -> content.Move:
    """그 동작을 쓰는 기술: 강 판이 있으면 강 판, 없으면(넘기기 동작) 그 하나."""
    anim = REDRAWS[key].anim
    moves = [(name, move) for name, move in edition.fighters[who(key)].moves.items() if move.anim == anim]
    return next((move for name, move in moves if name.endswith("_heavy")), moves[0][1])


def request(character: str, k: int) -> str:
    redraw = REDRAWS[character]
    lines = [f"{index}. {pose}: {text}." for index, (pose, text) in enumerate(redraw.poses, 2)]
    lines += [f"{index}. idle_again: exactly the idle of image 2 again." for index in
              range(len(redraw.poses) + 2, COLUMNS * ROWS + 1)]
    values = {"K": str(k), "GUIDE": redraw.guide, "TITLE": redraw.title, "SUMMARY": redraw.summary,
              "POSES": "\n".join(lines), "FEET": redraw.feet, "HANDS": redraw.hands,
              "DECORUM": WOMAN if redraw.woman else MAN, "EFFECT": redraw.effect}
    text = TEMPLATE.read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace("{" + key + "}", value)
    return text.replace("  ", " ")


def prepare(character: str, folder: Path, *, edition=None) -> Path:
    """Codex 후보 폴더 하나: canon·idle·walk·guide 그림, codex_prompt.md, 빈 generated/."""
    if edition is None:
        edition = content.load_edition(content.data_folder())
    folder, key, character = Path(folder), character, who(character)
    (folder / "generated").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(CANON / f"{character}.png", folder / "canon.png")
    image, manifest = hd_align._load(FINE, character)
    px = hd_align.rgba(image)
    idle = hd_align.cell_pixels(px, manifest, manifest["animations"]["idle"][0])
    walk = hd_align.cell_pixels(px, manifest, manifest["animations"]["walk_f"][0])
    box = hd_pilot._box(idle)
    k = min(6, launch_art.FIT // (box[3] - box[1]))
    idle_board, (x0, y0, left, top) = launch_art._board_image(idle, k)
    idle_board.save(folder / "idle.png")
    launch_art._board_image(walk, k)[0].save(folder / "walk.png")
    (ox, oy), scale = manifest["origin"], manifest.get("dot_scale", hd_pilot.DOT_SCALE)

    def to_board(x: float, y: float) -> tuple[float, float]:
        return left + (x - x0) * k, top + (y - y0) * k

    def rectangle(dots: tuple) -> None:
        hit_left, bottom, hit_right, hit_top = dots
        a = to_board(ox + hit_left * scale, oy - hit_top * scale)
        b = to_board(ox + hit_right * scale, oy - bottom * scale)
        ImageDraw.Draw(idle_board).rectangle((*a, *b), outline=GUIDE_COLOR + (255,), width=k)

    move = _heavy(key, edition)
    for hit in move.hits:
        rectangle(hit.box)
    if move.projectile is not None:
        p = move.projectile
        rectangle((p.x + p.box[0], p.y + p.box[1], p.x + p.box[2], p.y + p.box[3]))
    idle_board.save(folder / "guide.png")
    (folder / "codex_prompt.md").write_text(request(key, k), encoding="utf-8", newline="\n")
    return folder


# ── 비교판 ──
def _cells(folder: Path, key: str) -> tuple[list[np.ndarray], dict]:
    character = who(key)
    with open(Path(folder) / f"{character}.json", encoding="utf-8") as handle:
        manifest = json.load(handle)
    with Image.open(Path(folder) / f"{character}.png") as image:
        px = np.asarray(image.convert("RGBA"))
    return [hd_align.cell_pixels(px, manifest, cell) for cell in manifest["animations"][REDRAWS[key].anim]], \
        manifest


def _numbers(measured: Measured | None, note: str) -> list[str]:
    lines = [note] if note else []
    if measured is not None:
        faces = [f for f in measured.faces if f is not None]
        heavy = [row for row in measured.reach if row["move"].endswith("_heavy")]
        lines += [f"얼굴 {min(faces):.2f}~{max(faces):.2f}" if faces else "얼굴 못 찾음",
                  f"끝 장 키 {measured.heights[-1]:.2f}"]
        for row in heavy:
            fine = "없음" if row["fine"] is None else f"{row['fine']:.1f}"
            dot = "?" if row["dot"] is None else f"{row['dot']:.1f}"
            lines.append(f"강 {row['hit']}타 앞끝 {fine}(상자 {row['box']}, 도트 {dot})")
        lines += [f"헛침! {len(measured.worse)}줄" if measured.worse else "헛침 없음", f"벽 {measured.walls}"]
    return lines


def board(rows: list, path: Path, *, edition=None) -> None:
    """캐릭터마다 한 덩어리: 칸(제목, 시트 폴더, 잰 값, 메모)마다 그 동작의 장을 한 줄로. 강 판의 타격 장에 판정
    상자를 빨갛게 그린다."""
    if edition is None:
        edition = content.load_edition(content.data_folder())
    label_w, gap, text_h = 260, 6, 26
    blocks = []
    for character, columns in rows:
        move = _heavy(character, edition)
        marks = {move.frame_at(hit.active[0]): hit.box for hit in move.hits}
        lines = []
        for title, folder, measured, note in columns:
            frames, manifest = _cells(folder, character) if folder is not None else ([], None)
            lines.append((title, frames, manifest, _numbers(measured, note)))
        cells = [f for _t, frames, _m, _n in lines for f in frames]
        union = np.zeros(cells[0].shape[:2], bool) if cells else None
        for cell in cells:
            union |= cell[:, :, 3] > 0
        if union is not None and union.any():
            xs, ys = np.flatnonzero(union.any(axis=0)), np.flatnonzero(union.any(axis=1))
            crop = (max(0, xs[0] - 8), max(0, ys[0] - 8), xs[-1] + 9, ys[-1] + 9)
        else:
            crop = (0, 0, 120, 120)
        blocks.append((character, lines, crop, marks))
    count = max(len(REDRAWS[character].poses) for character, _columns in rows)
    tile_w = max(c[2] - c[0] for _ch, _l, c, _m in blocks)
    tile_h = max(c[3] - c[1] for _ch, _l, c, _m in blocks)
    width = label_w + count * (tile_w + gap)
    height = sum(text_h + len(lines) * (tile_h + gap) for _ch, lines, _c, _m in blocks)
    image = Image.new("RGBA", (width, height), (236, 238, 242, 255))
    draw = ImageDraw.Draw(image)
    y = 0
    for character, lines, (cx0, cy0, cx1, cy1), marks in blocks:
        draw.text((6, y + 2), f"{sheet.CHARACTERS[who(character)].label} ({character}) {REDRAWS[character].anim}",
                  font=launch_art._font(18, True), fill=(32, 40, 59, 255))
        y += text_h
        for title, frames, manifest, numbers in lines:
            draw.text((6, y + 4), title, font=launch_art._font(17, True), fill=(32, 40, 59, 255))
            for row, line in enumerate(numbers):
                draw.text((6, y + 28 + row * 20), line, font=launch_art._font(14),
                          fill=(190, 30, 30, 255) if line.startswith("헛침!") else (32, 40, 59, 255))
            for index, frame in enumerate(frames):
                x = label_w + index * (tile_w + gap)
                draw.rectangle((x, y, x + tile_w - 1, y + tile_h - 1), fill=BACKDROP)
                image.alpha_composite(Image.fromarray(np.ascontiguousarray(frame[cy0:cy1, cx0:cx1]), "RGBA"), (x, y))
                if index in marks and manifest is not None:
                    (ox, oy), s = manifest["origin"], manifest.get("dot_scale", 1)
                    left, bottom, right, top = marks[index]
                    draw.rectangle((x + ox + left * s - cx0, y + oy - top * s - cy0,
                                    x + ox + right * s - cx0, y + oy - bottom * s - cy0),
                                   outline=GUIDE_COLOR + (255,), width=2)
            y += tile_h + gap
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    image.save(path)

