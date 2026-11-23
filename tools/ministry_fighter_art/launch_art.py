"""올려치기 전용 그림(설계 docs/superpowers/specs/2026-11-23-ministry-fighter-launch-art-design.md): Codex 준비물,
새 그림 시트에 다섯 장 넣기, 판정·몸 크기 재기, A·B 비교판, 동작 자료 바꾸기.

- 넣기(add_launch): 게임에 올라간 sprites_hd/<id>.png 끝에 다섯 칸을 더한다(기존 칸은 화소 그대로). Codex 그림
  (3×2 칸, 첫 칸은 대기)을 hd_pilot._sheet_poses로 잘라 대기 키에 맞추고 그 시트의 색으로만 바꾼 뒤, 더한 장만
  옛 도트 몸통 자리로 옮긴다(hd_align.shifts·aligned에 idle·launch 두 동작만 준다). 기후부도 같은 길이다.
- 도트 시트의 launch는 sheet.build가 빌린 장을 끝 칸에 베낀다(sheet.LAUNCH_FROM·LAUNCH_DRAWN·dot_launch_picks: 틱을
  바꾼 6명은 예전 틱에서 같은 때 보이던 장).
- 자료(retarget_data): launch의 anim을 launch로, frames를 지우고, 틱 나눔을 TICKS로(전체 30틱·판정 7~10틱 그대로).
"""
from dataclasses import dataclass, replace
import json
import math
from pathlib import Path
import re
import shutil

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ministry_fighter import content
from tools.ministry_fighter_art import hd_align, hd_pilot, sheet, torso
from tools.ministry_fighter_art.torso import OPAQUE

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "ministry_fighter" / "data" / "2026"
FINE, SPRITES, CHARACTERS = DATA / "sprites_hd", DATA / "sprites", DATA / "characters"
CANON = Path(__file__).resolve().parent / "reference"
TEMPLATE = Path(__file__).with_name("launch_request.md")
LAUNCH = sheet.LAUNCH_ANIM
TICKS = (5, 8, 5, 6, 6)                  # 판정 7~10틱이 늘 1번 장(5~12틱)에 든다
POSES = ("launch_0", "launch_1", "launch_2", "launch_3", "launch_4")
CANVAS, GROUND, FIT = (1536, 1024), 984, 940     # 준비물 판, 발 줄, 그림 키 한도
GUIDE_COLOR = (230, 30, 30)
BACKDROP = (169, 176, 186, 255)
FEET = "Both feet stay flat on the ground in every pose (no jump, no foot lifted)."
WOMAN = ("She is a woman: modest compact stance, feet at most shoulder width apart, no kicks, "
         "never bending forward at the waist.")
MAN = "Keep a dignified, compact stance."


@dataclass(frozen=True)
class Action:
    """요청서에 채울 캐릭터 문장(설계 '캐릭터별 모습' 표를 영어로, 손은 기준 그림을 보고)."""
    ready: str
    strike: str
    high: str
    hands: str
    effect: str = ""
    woman: bool = False
    feet: str = FEET


ACTIONS = {
    "climate": Action(
        ready="knees bent low, pinwheel staff swung down and back beside the rear knee, both hands on the staff",
        strike="rising from the knees, she swings the pinwheel staff in a big arc from low behind to high in front",
        high="pinwheel staff held high above her head in front, arms stretched up, body upright",
        hands=("Both hands grip the wooden pinwheel staff like a bat, as in image 1: the upper hand closer to the "
               "pinwheel, the lower hand further down the shaft, fingers curled around the shaft and thumbs "
               "wrapping over it. Same staff length and pinwheel as image 2 (orange, yellow, green and blue blades, "
               "white centre)."),
        effect="Two or three short upward wind streaks in the jacket's teal, outlined, just above the pinwheel.",
        woman=True),
    # 1묶음(2026-11-23): 기준 그림·지금 새 그림을 보고 설계 표대로
    "defense": Action(
        ready="crouching low with knees bent, both fists tucked at her hips",
        strike="rising up from the crouch, she drives her front fist straight up in a rising uppercut, the other "
               "fist guarding at her chest",
        high="front fist stretched straight up above her head, body upright, other fist at her chest",
        hands="Both hands are tight fists with white wrist wraps; the punching fist shows its knuckles forward "
              "and the thumb folded over the fingers.",
        effect="Two short white upward impact lines, outlined, beside the rising fist.",
        woman=True),
    "budget": Action(
        ready="knees bent, the giant red pen held low and diagonal by her side with its tip pointing down, the "
              "calculator shield arm close to her chest",
        strike="rising, she sweeps the giant red pen from low to high in front of her like a big upward stroke",
        high="giant red pen held up high and diagonal above her head in front, calculator shield arm close to her "
             "chest",
        hands="Keep which hand holds the giant red pen and which forearm wears the calculator shield exactly as in "
              "image 2; the pen hand is a fist wrapped around the pen barrel.",
        effect="One short curved red ink stroke, outlined, trailing upward behind the pen tip.",
        woman=True),
    "finance": Action(
        ready="knees bent, the wooden abacus held low in both hands near his knees",
        strike="rising, he scoops the wooden abacus upward from low to high in front of him with both hands",
        high="abacus held high above his head in front with both hands, arms stretched up",
        hands="Both hands grip the two short ends of the abacus frame, fingers curled over the frame, thumbs on "
              "the outside.",
        effect="Two or three small gold coins, outlined, popping upward from the abacus."),
    "foreign": Action(
        ready="knees slightly bent, her open front hand lowered beside her hip with the palm up, the other hand "
              "resting at her waist",
        strike="rising, she sweeps her open palm upward in front of her in an elegant upward palm strike, as if "
               "offering a handshake upward",
        high="open palm stretched up above head height in front, fingers together, body upright and elegant",
        hands="The striking hand is open with the palm facing up and forward, four fingers together and the thumb "
              "apart on the upper side; the other hand rests at her waist.",
        effect="Two small gold sparkle stars, outlined, beside the palm, like image 1.",
        woman=True),
    "culture": Action(
        ready="weight on the rear leg, both fists up in a taekwondo guard, front knee chambering",
        strike="a taekwondo rising front kick: the front leg swings straight up, the foot reaching head height, "
               "fists in guard",
        high="kicking leg at its highest just above head height, fists in guard",
        hands="Both hands are fists in a guard, thumbs folded over the fingers.",
        effect="One short blue arc streak, outlined, following the kicking foot, like image 1.",
        feet="The standing foot stays flat on the ground in every pose (no jump); only poses 3 and 4 lift the "
             "kicking leg."),
    "science": Action(
        ready="knees bent, the silver antenna staff held low and diagonal, its round tip pointing down in front",
        strike="rising, she thrusts the silver antenna staff upward from low to high in front of her, the round "
               "tip leading",
        high="antenna staff thrust straight up above her head in front while her small white drone flies up just "
             "above the tip",
        hands="Keep the hand that holds the antenna staff as in image 2, a fist around the pole with the thumb "
              "wrapped over it; the other hand may join lower on the pole. Goggles stay on her forehead.",
        effect="Two short yellow signal arcs, outlined, above the antenna tip.",
        woman=True),
    "education": Action(
        ready="knees slightly bent, the wooden pointer held low by her side pointing down, the big red book tucked "
              "under her other arm",
        strike="rising, she swings the wooden pointer from low to high in front of her, the chalk-white tip leading",
        high="pointer raised high above her head in front, the book still tucked under her other arm",
        hands="The pointer hand is a fist around the pointer; the big red book stays closed under the other arm. "
              "Keep her brown-rimmed glasses.",
        effect="A small white chalk puff, outlined pixel cloud, at the pointer tip, like image 1.",
        woman=True),
    # 2묶음(2026-11-23): 기준 그림·지금 새 그림을 보고 설계 표대로
    "veterans": Action(
        ready="knees bent in a low calm stance, his front hand open and lowered beside his hip with the palm up, "
              "the other hand held upright in front of his chest",
        strike="rising, he drives his open front palm straight up in a calm upward palm strike, the heel of the "
               "palm leading, eyes still peacefully closed",
        high="open palm stretched straight up above his head in front, the other hand still upright before his "
             "chest, face calm with eyes closed",
        hands="The striking hand is open with the fingers together pointing up and the thumb tucked beside them; "
              "the other hand stays upright and open in front of the chest like image 1. Keep the white hair, "
              "white beard, closed eyes, white uniform and black belt.",
        effect="Two short white upward impact lines, outlined, beside the rising palm."),
    "labor": Action(
        ready="crouching low with knees bent, his front shoulder lowered and turned forward, both fists low near "
              "his knees",
        strike="rising, he drives his front shoulder and front forearm upward in a rising shoulder charge, the "
               "front fist ending just above head height, the hard hat tilted up",
        high="body upright, front forearm and fist raised above his head in front, the other fist at his chest",
        hands="Both hands are tight fists, thumbs folded over the fingers; keep the wristwatch on the same wrist "
              "as in image 2. Keep the yellow hard hat, the hi-vis vest with its reflective stripes and the "
              "lanyard badge.",
        effect="Two short white upward impact lines, outlined, beside the rising shoulder."),
    "unification": Action(
        ready="knees bent low with her back upright, both hands down in front at knee height, closed side by side "
              "as if gripping a wrestling belt",
        strike="rising from the knees, she heaves both arms together from low to high in front of her, as if "
               "lifting a wrestler up by the belt",
        high="both arms raised together above her head in front, hands still side by side, smiling",
        hands="Both hands are gripping fists side by side, knuckles forward, thumbs wrapped over the fingers; "
              "there is no belt or cloth in her hands. Keep the curly dark hair, the pink quilted vest and the "
              "white sash knotted at her waist.",
        effect="Two short white upward impact lines, outlined, above her fists.",
        woman=True),
    "land": Action(
        ready="knees bent, the silver pole held low and diagonal so the round blue sign is near the ground in "
              "front of his feet",
        strike="rising, he scoops the round blue sign on its pole upward from low to high in front of him, the "
               "sign leading",
        high="round blue sign raised high above his head in front, pole held diagonal",
        hands="Keep the hand that holds the pole as in image 2, a fist around the pole with the thumb wrapped "
              "over it; the other hand joins lower on the pole. The round blue sign keeps its white arrow. Keep "
              "the sunglasses.",
        effect="Two short white upward motion streaks, outlined, just behind the round sign."),
    "industry": Action(
        ready="knees bent, the big silver wrench held low and diagonal behind his front knee, its jaw pointing "
              "down",
        strike="rising, he swings the big silver wrench in an arc from low behind to high in front of him, the "
               "jaw leading",
        high="big silver wrench raised high above his head in front, arm stretched up",
        hands="Keep the hand that holds the wrench as in image 2, a fist around the wrench handle with the thumb "
              "wrapped over it; the other hand is a loose fist near his chest.",
        effect="Two small yellow sparkle stars, outlined, beside the wrench jaw, like image 1."),
    "interior": Action(
        ready="knees bent, the white and red megaphone held low by his side with its bell pointing down",
        strike="rising, he swings the megaphone from low to high in front of him, the bell leading upward",
        high="megaphone raised high above his head in front with its bell pointing up, the other hand open and "
             "stretched forward at chest height",
        hands="Keep the hand that holds the megaphone handle as in image 2, a fist around the handle; the other "
              "hand is open, fingers together, thumb on the upper side, like image 1.",
        effect="Two or three short curved sound arcs, outlined, spreading upward from the megaphone bell, like "
               "image 1."),
    "family": Action(
        ready="its flame body sinks a little lower, both flame arms swept down and back beside the flame tail",
        strike="rising, it whirls its front flame arm from low to high in front of it, the flame hand leading "
               "upward",
        high="front flame arm stretched straight up above its head in front, the other flame arm out to the side",
        hands="Keep its flame hands, big friendly eyes, the blue and red striped scarf and the lanyard badge "
              "exactly as in image 2; it is a cheerful flame spirit, not a person.",
        effect="Two short blue and red flame streaks, outlined, trailing upward from the rising flame hand.",
        feet="Its flame tail touches the same ground line in every pose, exactly like image 2 (no jump, no "
             "floating higher)."),
    # 3묶음(2026-11-23): 기준 그림·지금 새 그림을 보고 설계 표대로(긴 장비는 국토부 다시 그리기의 '상자 안' 문장을 미리 넣음)
    "sme": Action(
        ready="knees slightly bent, the open silver laptop held low in her front hand beside her front knee, the "
              "other fist at her chest",
        strike="rising, she scoops the open laptop upward from low to high in front of her in one quick upward "
               "swing, the laptop leading, grinning with gritted teeth",
        high="open laptop raised just above her head in front, front arm stretched up, the other fist at her chest",
        hands="Keep the hand that holds the laptop as in image 2, gripping the edge of the laptop base with the "
              "thumb on top; the other hand is a fist with the thumb folded over the fingers. Keep the pencil in "
              "her high bun, the denim jacket, the black joggers and the red high-tops; no rocket flames at her "
              "sneakers in this move.",
        effect="Two short white upward motion streaks, outlined, beside the rising laptop.",
        woman=True),
    "ocean": Action(
        ready="knees bent, the wooden oar taken down from his shoulders and held low and diagonal in both hands, "
              "its blade near the ground in front of his feet",
        strike="rising, he scoops the wooden oar upward from low to high in front of him with both hands, the "
               "blade leading, laughing heartily",
        high="oar held almost upright close in front of his chest, so the blade rises just above and slightly in "
             "front of his head, inside the red rectangle of image 4",
        hands="Both hands are fists around the oar shaft, thumbs wrapped over it, the upper hand nearer the blade; "
              "the rope net with orange floats hangs from his lower hand like image 3. Keep the navy knit cap, the "
              "cloth eyepatch on the same eye as image 2, the white beard, the cream fisherman sweater and the "
              "green waterproof trousers.",
        effect="Three or four small blue and white water drops, outlined, flying upward off the oar blade."),
    "justice": Action(
        ready="knees slightly bent, the golden scales lowered beside his knee in the hand that holds them in image "
              "2, the red law book tucked against his side under the other arm",
        strike="rising, he swings the golden scales from low to high in front of him in an upward arc, the scale "
               "pans leading, his eyes sharp and piercing",
        high="golden scales raised just above his head in front, arm stretched up, the red law book still tucked "
             "at his side",
        hands="Keep the hand that holds the golden scales as in image 2, a fist around the top ring of the scales "
              "with the thumb over it; the red law book stays closed, tucked under the other arm. Keep the single "
              "white streak in his slicked-back black hair, no glasses, the black suit, white shirt and gold tie.",
        effect="Two small gold sparkle stars, outlined, beside the scale pans."),
    "agriculture": Action(
        ready="knees slightly bent, the shovel held low and diagonal in front of her with its blade near the "
              "ground, the white rice sack still on her shoulder",
        strike="rising, she scoops the shovel blade upward from low to high in front of her, as if tossing a "
               "shovelful of earth up, laughing",
        high="shovel raised just above her head in front with the blade up, the white rice sack still on her "
             "shoulder",
        hands="Keep the hand that holds the shovel as in image 2, a fist around the wooden handle with the thumb "
              "wrapped over it; the white rice sack stays on her shoulder as in image 2. Keep the straw hat with "
              "its pink ribbon, the brown braid, the cream blouse with arm covers, the purple flower-print work "
              "trousers and the green boots.",
        effect="Three or four small brown clods of earth, outlined, flying upward off the shovel blade.",
        woman=True),
    "welfare": Action(
        ready="knees slightly bent, her front hand lowered beside her hip with two fingers pointing down, the "
              "other hand raised before her chest like image 2, winking",
        strike="rising, she jabs her two pressure-point fingers straight up from low to high in front of her in a "
               "quick upward finger jab, winking playfully",
        high="front arm stretched up with the two fingers pointing straight up just above her head in front, the "
             "other hand still before her chest",
        hands="The jabbing hand has the index and middle fingers extended together, the ring and little fingers "
              "curled and the thumb folded over them; the other hand is like image 2. Keep the silver-white curly "
              "perm, the lavender quilted vest, the white turtleneck and the grey trousers.",
        effect="Two short white zigzag lightning streaks, outlined, beside the jabbing fingers.",
        woman=True),
    "boss_finance": Action(
        ready="knees bent, the giant gold abacus tilted down and held low and diagonal in front of him in the hand "
              "that holds it in image 2, its lower end near the ground in front",
        strike="rising, he scoops the giant gold abacus upward from low to high in front of him, its upper end "
               "leading, with a gentle narrow-eyed smile",
        high="giant gold abacus held diagonal and tilted forward, his hands at waist height, so its upper end "
             "reaches just above head height in front, inside the red rectangle of image 4",
        hands="Keep the hand that holds the abacus frame as in image 2, a fist around the side bar with the thumb "
              "over it; the other hand may join lower on the frame. Keep the bald head with the white side hair "
              "sweeping up, the white moustache, the gold coin-scale armour vest, the abacus-frame shoulder guards "
              "and the long navy sash.",
        effect="Three or four small gold coins, outlined, popping upward from the abacus."),
    "boss_budget": Action(
        ready="knees slightly bent, the giant red pen spear lowered and held diagonal in the hand that holds it in "
              "image 2, its tip pointing down near the ground in front, the calculator shield on her other forearm "
              "close to her chest",
        strike="rising, she sweeps the giant red pen spear upward from low to high in front of her like one big "
               "upward check stroke, the tip leading, calm red eyes",
        high="giant red pen spear held diagonal and tilted forward, her hand at shoulder height, so its tip reaches "
             "just above head height in front, inside the red rectangle of image 4; the calculator shield stays on "
             "her other forearm",
        hands="Keep which hand holds the giant red pen spear and which forearm wears the calculator shield exactly "
              "as in image 2; the pen hand is a fist wrapped around the pen barrel with the thumb over it. Keep the "
              "curly bob, the red-trimmed charcoal long coat with its high collar, the silver shoulder and arm "
              "armour and the red check-mark ribbons. Keep the aura exactly as the crisp pixel dots of images 2 "
              "and 3, no glow.",
        effect="One short curved red ink stroke, outlined, trailing upward behind the pen tip.",
        woman=True),
}


@dataclass(frozen=True)
class Added:
    cells: tuple                         # 새 그림 시트의 launch 칸 번호
    scale: float                         # Codex 그림 → 게임 크기 배율
    moves: tuple                         # 장마다 옛 도트 몸통 자리로 옮긴 화소(+ = 앞)


@dataclass(frozen=True)
class Measured:
    faces: tuple                         # 장마다 얼굴 폭 ÷ 걷기 얼굴 폭 중앙값(못 찾으면 None)
    reach: dict                          # hd_align.reach의 launch 줄(box·dot·fine 등)
    worse: bool                          # 판정 상자에서 옛 도트보다 더 벗어났나(hd_align.worse_hits)
    walls: int                           # 벽에서 옛 도트보다 더 나가는 launch 장 수
    heights: tuple = ()                  # 장마다 그림 키 ÷ 대기 키(마지막 장은 서기 직전이라 1 가까이)


# ── 넣기 ──
def _write_listing(listing: dict, path: Path) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(listing, handle, ensure_ascii=False, indent=1)
        handle.write("\n")


def _two(manifest: dict, launch: list) -> dict:
    """shifts에 줄 목록: idle(몸통 색 기준)과 launch만."""
    return {"cell": manifest["cell"], "origin": manifest["origin"], "columns": manifest["columns"],
            "animations": {"idle": list(manifest["animations"]["idle"]), LAUNCH: list(launch)}}


def _dot_launch(manifest: dict, character: str) -> list:
    if LAUNCH in manifest["animations"]:
        return list(manifest["animations"][LAUNCH])
    borrowed = sheet.LAUNCH_FROM[character][0]
    return [manifest["animations"][borrowed][pick] for pick in sheet.dot_launch_picks(character)]


def add_launch(character: str, strip: Path, *, source: Path = FINE, out: Path = FINE,
               sprites: Path = SPRITES) -> Added:
    """source/<id> 새 그림 시트에 strip(Codex 3×2 그림)의 다섯 장을 launch로 더해 out/<id>에 쓴다.
    칸 밖·칸 경계는 hd_pilot.PilotError(덜 뻗게 다시 그린다)."""
    strip = Path(strip)
    if strip.parent.name != "generated":
        raise ValueError(f"{strip}: Codex 그림은 <후보 폴더>/generated/ 안에 있어야 합니다")
    image, manifest = hd_align._load(Path(source), character)
    px = hd_align.rgba(image)
    solid = px[:, :, 3] >= OPAQUE
    if len(np.unique(px[solid][:, :3], axis=0)) > 256:
        raise ValueError(f"{character}: 시트 색이 256개를 넘어 색 목록으로 맞출 수 없습니다")
    idle = hd_align.cell_pixels(px, manifest, manifest["animations"]["idle"][0])
    box = hd_pilot._box(idle)
    data = {"target_height": box[3] - box[1], "cell": manifest["cell"], "origin": manifest["origin"]}
    spec = {"file": strip.name, "columns": 3, "rows": 2, "reference_cell": 0, "poses": [{"id": p} for p in POSES]}
    poses = hd_pilot._sheet_poses(strip.parent.parent, spec, data, hd_pilot._palette(px),
                                  hd_align.fine_torso_rule(character, idle))
    animations = {name: list(cells) for name, cells in manifest["animations"].items()}
    last = max(cell for cells in animations.values() for cell in cells)
    cells = animations.get(LAUNCH) or list(range(last + 1, last + 1 + len(POSES)))
    animations[LAUNCH] = cells
    (width, height), columns = manifest["cell"], manifest["columns"]
    rows = math.ceil((max(last, *cells) + 1) / columns)
    atlas = np.zeros((max(rows * height, px.shape[0]), columns * width, 4), np.uint8)
    atlas[:px.shape[0], :px.shape[1]] = px
    for cell, pose in zip(cells, POSES):
        x, y = (cell % columns) * width, (cell // columns) * height
        atlas[y:y + height, x:x + width] = poses[pose][0]
    listing = {"cell": list(manifest["cell"]), "origin": list(manifest["origin"]), "columns": columns,
               "dot_scale": manifest.get("dot_scale", hd_pilot.DOT_SCALE), "animations": animations}
    placed = hd_align._image(atlas)
    dot_image, dot_manifest = hd_align._load(Path(sprites), character)
    row = hd_align.shifts(dot_image, _two(dot_manifest, _dot_launch(dot_manifest, character)), placed,
                          _two(listing, cells), character, listing["dot_scale"])[LAUNCH]
    final = hd_align.aligned(placed, listing, {LAUNCH: row})
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    hd_align.save_sheet(hd_align.rgba(final), out / f"{character}.png")
    _write_listing(listing, out / f"{character}.json")
    return Added(tuple(cells), poses[POSES[0]][1]["scale"], tuple(row))


# ── 재기 ──
def _face_width(cell: np.ndarray, character: str) -> int | None:
    face = torso.FACE_RULES.get(character, torso.face_box)(cell)
    return None if face is None else face[2] - face[0]


def _solid_height(cell: np.ndarray) -> int:
    rows = np.flatnonzero((cell[:, :, 3] >= OPAQUE).any(axis=1))
    return int(rows[-1] + 1 - rows[0]) if rows.size else 0


def measure(character: str, fine: Path, *, edition=None) -> Measured:
    """fine/<id> 새 그림 시트의 launch 다섯 장을 잰다(자료가 아직 빌린 장을 가리켜도 전용 그림을 쓰는 것처럼)."""
    if edition is None:
        edition = content.load_edition(content.data_folder())
    fighter = edition.fighters[character]
    dot = fighter.sheet
    if LAUNCH not in dot.animations:            # 도트 시트를 아직 굽지 않았으면 구울 장(sheet.dot_launch_picks)과 견준다
        borrowed = sheet.LAUNCH_FROM[character][0]
        dot = replace(dot, animations={**dot.animations, LAUNCH: tuple(
            dot.animations[borrowed][pick] for pick in sheet.dot_launch_picks(character))})
    move = replace(fighter.moves[content.LAUNCH], anim=LAUNCH, frames=None, ticks=TICKS)
    fine_sheet = hd_align.fine_sheet(Path(fine), character)
    probe = replace(fighter, sheet=dot, sheet_hd=fine_sheet, moves={**fighter.moves, content.LAUNCH: move})
    rows = [row for row in hd_align.reach(probe) if row["move"] == content.LAUNCH]
    walls = sum(1 for row in hd_align.walls(probe) if row["anim"] == LAUNCH)
    cells = hd_pilot.sheet_cells(fine_sheet)
    walk = [w for w in (_face_width(cells[c], character) for c in fine_sheet.animations["walk_f"]) if w]
    middle = float(np.median(walk)) if walk else None
    idle = _solid_height(cells[fine_sheet.animations["idle"][0]])
    faces, heights = [], []
    for cell in fine_sheet.animations[LAUNCH]:
        width = _face_width(cells[cell], character)
        faces.append(None if width is None or middle is None else round(width / middle, 3))
        heights.append(round(_solid_height(cells[cell]) / idle, 3))
    return Measured(tuple(faces), rows[0], bool(hd_align.worse_hits(rows)), walls, tuple(heights))


# ── 자료 ──
_LAUNCH_LINE = re.compile(r'("launch": \{)"anim": "[a-z_]+", "frames": \[[0-9, ]+\], "ticks": \[[0-9, ]+\],')


def retarget_data(path: Path) -> None:
    """characters/<id>.json의 launch 한 줄만 전용 그림으로 바꾼다(다른 줄의 글자는 그대로)."""
    with open(path, encoding="utf-8", newline="") as handle:
        text = handle.read()
    new, count = _LAUNCH_LINE.subn(r'\1"anim": "launch", "ticks": [' + ", ".join(map(str, TICKS)) + "],", text)
    if count != 1:
        raise ValueError(f"{path}: 바꿀 launch 줄이 {count}개입니다(빌린 그림을 가리키는 줄이 하나여야 한다)")
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(new)


def uses_own_art(path: Path) -> bool:
    return json.loads(Path(path).read_text(encoding="utf-8"))["moves"][content.LAUNCH]["anim"] == LAUNCH


def current_label(character: str, data: Path = CHARACTERS) -> str:
    """비교판 '지금' 칸의 이름: 자료가 전용 그림을 쓰면 '지금(전용 그림)', 빌린 장을 쓰면 '지금(빌린 장)'."""
    return "지금(전용 그림)" if uses_own_art(Path(data) / f"{character}.json") else "지금(빌린 장)"


def steps_left(characters: list[str]) -> list[str]:
    """--adopt 뒤 손으로 남은 단계(sheet.LAUNCH_DRAWN에 없는 캐릭터만, 없으면 빈 목록). 그 단계 전에는 도트 시트에
    launch가 없어 연도판을 읽으면 ContentError('동작·장 수가 도트 시트와 다릅니다')다."""
    missing = ", ".join(character for character in characters if character not in sheet.LAUNCH_DRAWN)
    if not missing:
        return []
    return [f"남은 단계({missing}): 끝낼 때까지 연도판을 읽을 수 없다(도트 시트에 launch 없음)",
            f"  1. tools/ministry_fighter_art/sheet.py의 LAUNCH_DRAWN에 {missing} 더하기",
            "  2. 도트 시트 다시 굽기: tools/dev_ministry_fighter_bake.py",
            "  3. 메뉴 시트 검사: tools/dev_ministry_fighter_hd.py --menu --check"]


# ── 준비물 ──
def _crop(cell: np.ndarray) -> tuple[np.ndarray, int, int]:
    ys, xs = np.nonzero(cell[:, :, 3])
    return cell[ys.min():ys.max() + 1, xs.min():xs.max() + 1], int(xs.min()), int(ys.min())


def _board_image(cell: np.ndarray, k: int) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """칸을 그림 상자로 잘라 k배로 키워 준비물 판 가운데·발 줄에 놓는다. (판, (자른 x0, y0, 놓은 x, y))."""
    art, x0, y0 = _crop(cell)
    big = Image.fromarray(np.ascontiguousarray(art), "RGBA").resize((art.shape[1] * k, art.shape[0] * k),
                                                                    Image.Resampling.NEAREST)
    board = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
    left, top = (CANVAS[0] - big.width) // 2, GROUND - big.height
    board.alpha_composite(big, (left, top))
    return board, (x0, y0, left, top)


def request(character: str, k: int) -> str:
    action = ACTIONS[character]
    values = {"K": str(k), "READY": action.ready, "STRIKE": action.strike.rstrip(".") + ".",
              "EFFECT": action.effect, "HIGH": action.high, "FEET": action.feet, "HANDS": action.hands,
              "DECORUM": WOMAN if action.woman else MAN}
    text = TEMPLATE.read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace("{" + key + "}", value)
    return text.replace("  ", " ")


def prepare(character: str, folder: Path, *, edition=None) -> Path:
    """Codex 후보 폴더 하나: canon·idle·walk·guide 그림, codex_prompt.md, 빈 generated/."""
    if edition is None:
        edition = content.load_edition(content.data_folder())
    folder = Path(folder)
    (folder / "generated").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(CANON / f"{character}.png", folder / "canon.png")
    image, manifest = hd_align._load(FINE, character)
    px = hd_align.rgba(image)
    idle = hd_align.cell_pixels(px, manifest, manifest["animations"]["idle"][0])
    walk = hd_align.cell_pixels(px, manifest, manifest["animations"]["walk_f"][0])
    box = hd_pilot._box(idle)
    k = min(6, FIT // (box[3] - box[1]))
    idle_board, (x0, y0, left, top) = _board_image(idle, k)
    idle_board.save(folder / "idle.png")
    _board_image(walk, k)[0].save(folder / "walk.png")
    hit = edition.fighters[character].moves[content.LAUNCH].hits[0].box
    (ox, oy), scale = manifest["origin"], manifest.get("dot_scale", hd_pilot.DOT_SCALE)
    hit_left, bottom, hit_right, hit_top = hit

    def to_board(x: float, y: float) -> tuple[float, float]:
        return left + (x - x0) * k, top + (y - y0) * k

    a = to_board(ox + hit_left * scale, oy - hit_top * scale)
    b = to_board(ox + hit_right * scale, oy - bottom * scale)
    ImageDraw.Draw(idle_board).rectangle((*a, *b), outline=GUIDE_COLOR + (255,), width=k)
    idle_board.save(folder / "guide.png")
    (folder / "codex_prompt.md").write_text(request(character, k), encoding="utf-8", newline="\n")
    return folder


# ── 비교판 ──
def _font(size: int, bold: bool = False):
    try:
        return ImageFont.truetype(f"C:/Windows/Fonts/{'malgunbd' if bold else 'malgun'}.ttf", size)
    except OSError:
        return ImageFont.load_default()


def _launch_cells(folder: Path, character: str) -> tuple[list[np.ndarray], dict]:
    with open(Path(folder) / f"{character}.json", encoding="utf-8") as handle:
        manifest = json.load(handle)
    with Image.open(Path(folder) / f"{character}.png") as image:
        px = np.asarray(image.convert("RGBA"))
    cells = _dot_launch(manifest, character)
    return [hd_align.cell_pixels(px, manifest, cell) for cell in cells], manifest


def _numbers(measured: Measured | None, note: str) -> list[str]:
    lines = [note] if note else []
    if measured is not None:
        faces = [f for f in measured.faces if f is not None]
        reach = measured.reach
        dot = "?" if reach["dot"] is None else f"{reach['dot']:.1f}"
        fine = "없음" if reach["fine"] is None else f"{reach['fine']:.1f}"
        lines += [f"얼굴 {min(faces):.2f}~{max(faces):.2f}" if faces else "얼굴 못 찾음",
                  f"끝 장 키 {measured.heights[-1]:.2f}" if measured.heights else "",
                  f"앞끝 {fine}칸(상자 {reach['box']}, 빌린 장 {dot})",
                  "헛침!" if measured.worse else "헛침 없음", f"벽 {measured.walls}"]
    return lines


def board(rows: list, path: Path) -> None:
    """캐릭터마다 한 덩어리: 칸(제목, 시트 폴더, 잰 값, 메모)마다 launch 다섯 장(없으면 빌린 장)을 한 줄로.
    둘째 장(판정 장)에 판정 상자를 빨갛게 그린다."""
    label_w, gap, text_h = 230, 6, 26
    blocks = []
    for character, columns in rows:
        hit = json.loads((CHARACTERS / f"{character}.json").read_text(encoding="utf-8"))["moves"][content.LAUNCH]
        lines = []
        for title, folder, measured, note in columns:
            frames, manifest = _launch_cells(folder, character) if folder is not None else ([], None)
            lines.append((title, frames, manifest, _numbers(measured, note)))
        cells = [f for _t, frames, _m, _n in lines for f in frames]
        if cells:
            union = np.zeros(cells[0].shape[:2], bool)
            for cell in cells:
                union |= cell[:, :, 3] > 0
            xs, ys = np.flatnonzero(union.any(axis=0)), np.flatnonzero(union.any(axis=1))
            crop = (max(0, xs[0] - 8), max(0, ys[0] - 8), xs[-1] + 9, ys[-1] + 9)
        else:
            crop = (0, 0, 120, 120)
        blocks.append((character, lines, crop, hit["hits"][0]["box"]))
    tile_w = max(c[2] - c[0] for _ch, _l, c, _b in blocks)
    tile_h = max(c[3] - c[1] for _ch, _l, c, _b in blocks)
    width = label_w + 5 * (tile_w + gap)
    height = sum(text_h + len(lines) * (tile_h + gap) for _ch, lines, _c, _b in blocks)
    image = Image.new("RGBA", (width, height), (236, 238, 242, 255))
    draw = ImageDraw.Draw(image)
    y = 0
    for character, lines, (cx0, cy0, cx1, cy1), hit_box in blocks:
        draw.text((6, y + 2), f"{sheet.CHARACTERS[character].label} ({character})", font=_font(18, True),
                  fill=(32, 40, 59, 255))
        y += text_h
        for title, frames, manifest, numbers in lines:
            draw.text((6, y + 4), title, font=_font(17, True), fill=(32, 40, 59, 255))
            for row, line in enumerate(numbers):
                draw.text((6, y + 28 + row * 20), line, font=_font(14),
                          fill=(190, 30, 30, 255) if line in ("헛침!",) else (32, 40, 59, 255))
            for index, frame in enumerate(frames):
                x = label_w + index * (tile_w + gap)
                draw.rectangle((x, y, x + tile_w - 1, y + tile_h - 1), fill=BACKDROP)
                image.alpha_composite(Image.fromarray(np.ascontiguousarray(frame[cy0:cy1, cx0:cx1]), "RGBA"), (x, y))
                if index == 1 and manifest is not None:
                    (ox, oy), s = manifest["origin"], manifest.get("dot_scale", 1)
                    left, bottom, right, top = hit_box
                    draw.rectangle((x + ox + left * s - cx0, y + oy - top * s - cy0,
                                    x + ox + right * s - cx0, y + oy - bottom * s - cy0), outline=GUIDE_COLOR + (255,),
                                   width=2)
            y += tile_h + gap
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    image.save(path)
