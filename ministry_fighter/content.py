"""연도판 자료 읽기와 검사. Qt를 쓰지 않는다.

    data/<연도>/edition.json                 판 연도·제목·명단(정식 이름, 약칭, 계보)·결승 주장 후보
    data/<연도>/characters/<id>.json         수치·동작·타격 범위·커맨드·기술 이름
    data/<연도>/sprites/<id>.png·.json       구운 그림 시트와 목록(tools/dev_ministry_fighter_bake.py가 만든다)
    data/<연도>/sprites/effects.png·.json    효과 시트
    data/<연도>/arenas/<id>/arena.json·*.png 무대(층 그림 320×126, tools/dev_ministry_fighter_arena.py가 만든다)

새 연도판은 이 자료만 바꿔서 낸다(설계 6절). 자료가 맞지 않으면 문제를 모두 모아 ContentError로 알린다.

단위: 타격 범위·몸 상자는 발 기준 도트 [x1, y1, x2, y2](오른쪽을 볼 때, y는 위로). 속도는 1/16 도트/틱.
막는 법(guard): any 서서·앉아서, low 앉아서만, high 서서만, none 막을 수 없음(잡기).
올려치기(콤보 설계 2026-11-20): 동작·커맨드 이름 launch. 타격의 launch는 맞으면 띄우는 올라가는 속도(1/16 도트/틱)이고
올려치기 동작에만 쓴다. 동작의 frames는 그 그림의 몇 번째 장을 차례로 쓸지다(없으면 모든 장을 차례로).
"""
from dataclasses import dataclass, field, replace
import json
from pathlib import Path

from app_paths import resource_root

from ministry_fighter.inputs import BUTTONS
from ministry_fighter.view_math import STAGE_W, VIEW_H

POSTURES = ("stand", "crouch", "jump")
NORMALS = tuple(f"{posture}_{button}" for posture in POSTURES for button in BUTTONS)       # 기본기 12개
CROUCH_NORMALS = tuple(f"crouch_{button}" for button in BUTTONS)
REQUIRED_COMMON = (
    "idle", "walk_f", "walk_b", "run", "backstep", "jump", "crouch", "block_stand", "block_crouch", *NORMALS,
    "throw", "throw_toss", "hit_high", "hit_low", "fall", "getup", "exhausted", "win",
)
# 상태가 장을 고르는 동작(틱 목록이 없다)의 장 수. 자세 두 벌이 같은 장 수를 쓰고 fighter.py가 이 표로 장을 고른다.
# 고유 동작(특수기·필살기)의 그림 이름은 캐릭터 자료가 정한다(동작이 가리키는 그림이 시트에 있는지만 본다).
STATE_FRAMES = {
    "idle": 16, "walk_f": 8, "walk_b": 8, "crouch": 8, "win": 8, "jump": 5, "fall": 5, "getup": 4, "exhausted": 8,
    "block_stand": 3, "block_crouch": 3, "hit_high": 3, "hit_low": 3,
}
LAUNCH = "launch"                        # 올려치기: 동작 이름이자 커맨드 이름(→↓→ + 강, 강 판만. 22명 필수, 콤보 설계 7절)
REQUIRED_MOVES = NORMALS + ("throw", "throw_toss", "intro", LAUNCH)
_PNG = b"\x89PNG\r\n\x1a\n"
REQUIRED_EFFECTS = ("hit_star", "block_puff", "dust")
MOTIONS = ("super", "charge_up", "qcf", "qcb")
GUARDS = ("any", "low", "high", "none")
STANCES = ("equipped", "bare")
VERSIONS = ("light", "heavy", "ex")        # 커맨드에 붙는 판(약·강·강화판). 강화판은 기력을 쓴다
MIN_AIR_TICKS = 6                        # 점프 그림을 세 구간으로 나눠 보인다
MAX_ARENA_LAYERS, MAX_ARENA_FRAMES = 6, 4  # 무대 층 수, 층마다 번갈아 보이는 장 수(무대 설계 7절)
MAX_WADE_DEPTH = 12                      # 발이 잠기는 깊이(도트)의 상한
MENU_ANIMATIONS = ("idle", "win", "exhausted", "run", "stand_main_heavy")   # 메뉴·오프닝·엔딩 층이 그리는 동작(sprites_hd/menu)
PORTRAITS = "portraits"                  # sprites_hd/menu의 얼굴 모음(동작 이름 = 캐릭터 id, 서 있기 첫 장 하나씩)


class ContentError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Sheet:
    path: Path
    cell: tuple
    origin: tuple
    columns: int
    animations: dict                     # 이름 → (칸 번호, ...)
    face: tuple | None = None            # 얼굴 기준점(서 있기 첫 장의 기준 x + 2, 눈 윗줄). 캐릭터 시트에만 있다
    dot_scale: int = 1                   # 그림 몇 화소가 대전 도트 1칸인지(도트 시트 1, sprites_hd의 새 시트는 2 이상)


@dataclass(frozen=True)
class Hit:
    active: tuple                        # (첫 틱, 마지막 틱)
    box: tuple
    damage: int
    chip: int
    guard: str
    hitstun: int
    blockstun: int
    push: int                            # 밀려나는 거리(도트)
    knockdown: bool
    launch: int = 0                      # 맞으면 띄우는 올라가는 속도(1/16 도트/틱). 0이면 띄우지 않는다


@dataclass(frozen=True)
class Projectile:
    at: int                              # 나가는 틱
    effect: str
    x: int                               # 나오는 자리(발 기준 도트)
    y: int
    speed: int
    box: tuple                           # 탄 가운데 기준
    hits: int
    gap: int                             # 여러 번 맞는 탄의 타격 간격(틱)
    damage: int
    chip: int
    guard: str
    hitstun: int
    blockstun: int
    push: int
    knockdown: bool                      # 마지막 타격이 넘어뜨린다
    life: int
    rise: int = 0                        # 포물선: 처음 올라가는 속도(1/16 도트/틱). 0이면 곧게 난다
    drop: int = 0                        # 포물선: 틱마다 줄어드는 올라가는 속도. 땅(높이 0 아래)에 닿으면 사라진다


@dataclass(frozen=True)
class Counter:
    """받아넘기기: 창 안에 상대 타격이 닿으면 공격자를 잡기처럼 붙들고 되받아친다(설계 4절)."""
    window: tuple                        # (첫 틱, 마지막 틱) 받는 창
    damage: int                          # 받은 순간 공격자가 입는 피해
    toss: str                            # 받은 뒤 이어 가는 동작(되받아치기 그림)
    hold: int                            # 공격자를 붙드는 틱(0이면 fighter.HELD_TICKS)


@dataclass(frozen=True)
class Move:
    name: str
    anim: str
    ticks: tuple                         # 장마다 보이는 틱
    hits: tuple = ()
    advance: tuple = ()                  # ((첫 틱, 마지막 틱, 속도), ...)
    invulnerable: tuple | None = None
    cost: int = 0
    freeze: int = 0                      # 시작할 때 화면이 멈추는 틱(필살기)
    throw: bool = False
    projectile: Projectile | None = None
    cancel: int = 0                      # 닿은 뒤 특수기·필살기로 이어 넣기를 받는 틱(0이면 못 잇는다)
    spark: str | None = None             # 시작할 때 몸에 붙는 효과(강화판)
    toss: str = "throw_toss"             # 잡기가 들어간 뒤 이어 가는 동작(붙잡기 특수기는 제 동작)
    hold: int = 0                        # 잡힌 상대를 붙드는 틱(0이면 fighter.HELD_TICKS)
    counter: Counter | None = None       # 받는 자세(받아넘기기)
    frames: tuple | None = None          # 그림의 몇 번째 장을 차례로 쓸지(없으면 0, 1, 2 …)
    swing: bool = False                  # 넘기기 동작: 붙든 상대를 머리 위로 휘돌려 앞에 메친다(외교부 반갑게 악수, 2026-11-27)

    @property
    def total(self) -> int:
        return sum(self.ticks)

    def frame_at(self, tick: int) -> int:
        """tick번째 틱에 보일 장. 끝난 뒤에는 마지막 장."""
        passed = 0
        for index, length in enumerate(self.ticks):
            passed += length
            if tick < passed:
                break
        else:
            index = len(self.ticks) - 1
        return index if self.frames is None else self.frames[index]


@dataclass(frozen=True)
class Stats:
    health: int
    walk_forward: int
    walk_back: int
    prejump: int
    air_ticks: int
    jump_height: int
    jump_speed: int
    width: int
    throw_range: int
    run_speed: int                       # 달리기(1/16 도트/틱)
    backstep_ticks: int                  # 뒤로 빠지기 전체 틱
    backstep_speed: int                  # 뒤로 빠지는 속도(1/16 도트/틱)
    hurt_stand: tuple
    hurt_crouch: tuple
    hurt_air: tuple


@dataclass(frozen=True)
class Character:
    id: str
    name: str
    short_name: str
    lineage: tuple
    stance: str
    stats: Stats
    moves: dict
    commands: dict                       # 커맨드 → {단추: 동작 이름}
    command_names: dict                  # 커맨드 → 기술표에 보일 기술 이름
    sheet: Sheet
    gear: str = ""                       # 무기·특기(팀 짜기 소개 판, 설계 5절 표). 명단에 없으면 빈 글
    art: Path | None = None              # 선택 화면 오른쪽 판 일러스트(art/<id>.png). 없으면 서 있는 도트를 그린다
    accent: str = ""                     # 선택 화면 오른쪽 판의 대표색(#rrggbb, 캐릭터 자료 accent, 꼭 있어야 한다)
    art_size: tuple | None = None        # 일러스트 PNG의 (폭, 높이). 일러스트가 없으면 None
    tag: str = ""                        # 진화 보스의 딱지(`진화`, 화면에서 `약칭 · 딱지`). 명단 캐릭터는 빈 글
    sheet_hd: Sheet | None = None        # 새 그림 시트(sprites_hd/<id>, 2026-11-18 시험 교체). 없으면 None
    sheet_menu: Sheet | None = None      # 메뉴·오프닝·엔딩용 작은 새 그림 시트(sprites_hd/menu/<id>, MENU_ANIMATIONS만). 없으면 None
    face_box: tuple | None = None        # 일러스트 속 얼굴 자리(왼쪽, 위, 변 화소, face_boxes.json). 초필살기 컷인이 쓴다. 없으면 None


@dataclass(frozen=True)
class ArenaLayer:
    frames: tuple                        # 층 그림 Path들(번갈아 보인다)
    speed: int                           # 화면이 따라가는 몫의 천분율(0~1000, 1000이면 바닥처럼 발과 함께)
    every: int = 0                       # 장을 바꾸고 흐르는 틱 수
    drift: int = 0                       # every 틱마다 왼쪽으로 흐르는 도트 수


@dataclass(frozen=True)
class Wade:
    """발목까지 잠기는 물 무대: 수면 = GROUND_Y − depth. 수면 아래 몸 그림을 water(알파 alpha)로 덮고 수면에 ripple 물결선."""
    depth: int
    water: str
    alpha: int
    ripple: str


@dataclass(frozen=True)
class Arena:
    id: str
    name: str
    layers: tuple                        # ArenaLayer, 뒤에서 앞으로
    wade: Wade | None = None


@dataclass(frozen=True)
class Rival:
    """맞수 한 쌍(손질 다섯 설계 6.1절): 그 겨루기에서 처음 마주 서면 first가 먼저, second가 받아친다(연출뿐)."""
    first: str
    second: str
    lines: dict                          # 캐릭터 식별자 → 한마디(한 줄, RIVAL_LINE_MAX자 안)


@dataclass(frozen=True)
class Edition:
    year: int
    title: str
    characters: dict
    effects: Sheet
    arenas: dict = field(default_factory=dict)   # 무대 식별자 → Arena(무대 설계 7절). 없으면 임시 배경
    regular_arenas: tuple = ()           # 대회 세 명 팀 회전(새 대회 1~4회전)의 무대
    final_arena: str | None = None       # 보스전 무대(arenas.final, 진화 보스 설계 5절. 없으면 regular에서)
    menu_arena: str | None = None        # 메뉴 화면 무대(없으면 임시 배경)
    bosses: dict = field(default_factory=dict)       # 진화 보스 식별자 → Character(차례 = 세 명 팀 회전 뒤 보스 회전, 명단 밖)
    boss_lines: dict = field(default_factory=dict)   # 진화 보스 식별자 → 진화 장면의 한마디
    boss_bases: dict = field(default_factory=dict)   # 진화 보스 식별자 → 바탕 캐릭터(진화 장면의 보통 모습)
    portraits: Sheet | None = None       # 얼굴 칸용 새 그림 모음(sprites_hd/menu/portraits, 2026-11-18). 없으면 None(옛 도트)
    rivals: tuple = ()                   # 맞수(Rival) 쌍들(손질 다섯 2026-11-25). 없으면 맞수 연출 없음
    boss_replies: dict = field(default_factory=dict)  # 진화 보스 식별자 → {캐릭터 → 받아치기}(보스 말풍선 2026-11-27, 없으면 빠짐)

    @property
    def fighters(self) -> dict:
        """싸울 수 있는 모든 캐릭터: 명단과 보스(그림책·겨루기가 찾는다)."""
        return {**self.characters, **self.bosses}


def data_folder() -> Path:
    return resource_root() / "ministry_fighter" / "data"


def font_file() -> Path:
    """게임 글꼴 Neo둥근모(SIL OFL 1.1, 같은 폴더의 LICENSE.txt·NOTICE.txt)."""
    return resource_root() / "ministry_fighter" / "fonts" / "neodgm.ttf"


def _read(path: Path, problems: list[str]):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        problems.append(f"{path.name}: 읽지 못했습니다")
        return None


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _box(value) -> bool:
    return (isinstance(value, list) and len(value) == 4 and all(_is_int(item) for item in value)
            and value[0] < value[2] and value[1] < value[3])


def _window(value, total: int) -> bool:
    return (isinstance(value, list) and len(value) == 2 and all(_is_int(item) for item in value)
            and 0 <= value[0] <= value[1] < total)


def _amounts(raw: dict, names: tuple, where: str, problems: list[str], required: tuple = ()) -> bool:
    """names는 없어도 되는 값(없으면 0), required는 꼭 있어야 하는 값. 모두 0 이상의 정수여야 한다."""
    bad = [name for name in names if not _is_int(raw.get(name, 0)) or raw.get(name, 0) < 0]
    bad += [name for name in required if not _is_int(raw.get(name)) or raw[name] < 0]
    if bad:
        problems.append(f"{where}: 0 이상의 정수여야 합니다({', '.join(bad)})")
    return not bad


def image_file(path: Path) -> Path:
    """자료 그림의 실제 파일. 저장소에는 PNG로 두고, EXE에는 묶음 도구(tools/ministry_fighter_pack.py)가 같은 이름의 무손실
    WebP(.webp)로 바꿔 넣는다(화소는 같다). 그래서 PNG가 없고 같은 이름 .webp가 있으면 그것을 돌려준다. 둘 다 없으면
    받은 경로 그대로다(없는 파일로 다루게)."""
    if path.suffix == ".png" and not path.is_file():
        packed = path.with_suffix(".webp")
        if packed.is_file():
            return packed
    return path


def webp_size(path: Path) -> tuple | None:
    """WebP 머리의 (폭, 높이). WebP가 아니거나 읽지 못하면 None(그림을 풀지 않는다)."""
    try:
        with open(path, "rb") as handle:
            head = handle.read(30)
    except OSError:
        return None
    if len(head) < 30 or head[:4] != b"RIFF" or head[8:12] != b"WEBP":
        return None
    kind = head[12:16]
    if kind == b"VP8 ":
        return int.from_bytes(head[26:28], "little") & 0x3FFF, int.from_bytes(head[28:30], "little") & 0x3FFF
    if kind == b"VP8L":
        bits = int.from_bytes(head[21:25], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if kind == b"VP8X":
        return int.from_bytes(head[24:27], "little") + 1, int.from_bytes(head[27:30], "little") + 1
    return None


def image_size(path: Path) -> tuple | None:
    """자료 그림(PNG 또는 묶음의 WebP) 머리의 (폭, 높이). 읽지 못하면 None(그림을 풀지 않는다)."""
    return _png_size(path) or webp_size(path)


def _png_size(path: Path) -> tuple | None:
    """PNG 머리(IHDR)의 (폭, 높이). PNG가 아니거나 읽지 못하면 None(그림을 풀지 않는다)."""
    try:
        with open(path, "rb") as handle:
            head = handle.read(24)
    except OSError:
        return None
    if len(head) < 24 or head[:len(_PNG)] != _PNG or head[12:16] != b"IHDR":
        return None
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def _is_color(value) -> bool:
    return (isinstance(value, str) and len(value) == 7 and value[0] == "#"
            and all(letter in "0123456789abcdefABCDEF" for letter in value[1:]))


def _is_name(value) -> bool:
    """무대 식별자·그림 파일 이름: 영문 소문자·숫자·밑줄(파일 이름은 .png까지)."""
    return (isinstance(value, str) and value != "" and not value.startswith(".")
            and all(letter in "abcdefghijklmnopqrstuvwxyz0123456789_." for letter in value))


def _wade(raw, where: str, problems: list[str]) -> Wade | None:
    if raw is None:
        return None
    ok = (isinstance(raw, dict) and _is_int(raw.get("depth")) and 1 <= raw["depth"] <= MAX_WADE_DEPTH
          and _is_color(raw.get("water")) and _is_color(raw.get("ripple"))
          and _is_int(raw.get("alpha")) and 0 <= raw["alpha"] <= 255)
    if not ok:
        problems.append(f"{where}: 물(wade)이 맞지 않습니다")
        return None
    return Wade(raw["depth"], raw["water"], raw["alpha"], raw["ripple"])


def _arena_layer(raw, folder: Path, where: str, problems: list[str]) -> ArenaLayer | None:
    frames = raw.get("frames") if isinstance(raw, dict) else None
    if not (isinstance(frames, list) and 1 <= len(frames) <= MAX_ARENA_FRAMES
            and all(_is_name(name) and name.endswith(".png") for name in frames)):
        problems.append(f"{where}: 층 그림(frames)이 맞지 않습니다")
        return None
    speed, every, drift = raw.get("speed"), raw.get("every", 0), raw.get("drift", 0)
    if not (_is_int(speed) and 0 <= speed <= 1000):
        problems.append(f"{where}: 층 속도(speed)는 0~1000 정수여야 합니다")
        return None
    if not (_is_int(every) and every >= 0 and _is_int(drift) and drift >= 0):
        problems.append(f"{where}: every·drift는 0 이상의 정수여야 합니다")
        return None
    if (len(frames) > 1 or drift) and every < 1:
        problems.append(f"{where}: 장이 둘 이상이거나 흐르는 층은 every가 1 이상이어야 합니다")
        return None
    paths = []
    for name in frames:
        path = image_file(folder / name)
        size = image_size(path) if path.is_file() else None
        if not path.is_file():
            problems.append(f"{where}: {name}이 없습니다")
        elif size is None:
            problems.append(f"{where}: {name}을 읽지 못했습니다")
        elif size != (STAGE_W, VIEW_H):
            problems.append(f"{where}: {name}은 {STAGE_W}×{VIEW_H}이어야 합니다({size[0]}×{size[1]})")
        else:
            paths.append(path)
    if len(paths) != len(frames):
        return None
    return ArenaLayer(tuple(paths), speed, every, drift)


def _arena(base: Path, ident: str, problems: list[str]) -> Arena | None:
    folder, where = base / "arenas" / ident, f"arenas/{ident}/arena.json"
    if not (folder / "arena.json").is_file():
        problems.append(f"{where}: 무대 자료가 없습니다({ident})")
        return None
    raw = _read(folder / "arena.json", problems)
    layers = raw.get("layers") if isinstance(raw, dict) else None
    if not (isinstance(raw, dict) and isinstance(raw.get("name"), str) and raw["name"]
            and isinstance(layers, list) and 1 <= len(layers) <= MAX_ARENA_LAYERS):
        problems.append(f"{where}: 이름(name)과 층 목록(layers, 1~{MAX_ARENA_LAYERS}개)이 맞지 않습니다")
        return None
    built = [_arena_layer(layer, folder, f"{where} {index}번 층", problems) for index, layer in enumerate(layers)]
    wade = _wade(raw.get("wade"), where, problems)
    if any(layer is None for layer in built) or ("wade" in raw and wade is None):
        return None
    return Arena(ident, raw["name"], tuple(built), wade)


def _arenas(base: Path, raw, problems: list[str]) -> tuple:
    """edition.json의 arenas → (식별자 → Arena, regular, final, menu). 없으면 모두 비어 있다(임시 배경)."""
    if raw is None:
        return {}, (), None, None
    regular = raw.get("regular") if isinstance(raw, dict) else None
    final, menu = (raw.get("final"), raw.get("menu")) if isinstance(raw, dict) else (None, None)
    if not (isinstance(regular, list) and regular and all(_is_name(ident) for ident in regular)):
        problems.append("edition.json: 무대 목록(arenas.regular)이 맞지 않습니다(1개 이상)")
        return {}, (), None, None
    if len(set(regular)) != len(regular):
        problems.append("edition.json: 무대 목록(arenas.regular)에 같은 무대가 겹칩니다")
        return {}, (), None, None
    if any(value is not None and not _is_name(value) for value in (final, menu)):
        problems.append("edition.json: 결승·메뉴 무대(arenas.final·menu)가 맞지 않습니다")
        return {}, (), None, None
    arenas = {}
    for ident in dict.fromkeys([*regular, *(value for value in (final, menu) if value is not None)]):
        arena = _arena(base, ident, problems)
        if arena is not None:
            arenas[ident] = arena
    if menu is not None and menu in arenas and arenas[menu].wade is not None:
        problems.append(f"edition.json: 메뉴 무대(arenas.menu)는 물 무대(wade)일 수 없습니다({menu})")
    return arenas, tuple(regular), final, menu


def _sheet(folder: Path, name: str, required: tuple, problems: list[str], *, face: bool = False,
           min_scale: int = 1, image_optional: bool = False) -> Sheet | None:
    """face면 얼굴 기준점(목록의 face: 칸 안의 정수 둘)이 있어야 한다(캐릭터 시트, 몸 다양화 설계 5.1).
    dot_scale(그림 몇 화소가 도트 1칸)은 없으면 1이고 min_scale 이상의 정수여야 한다. image_optional이면 그림 파일이
    없어도 문제로 적지 않는다(옛 도트 시트: 없어도 되는지는 _character와 load_edition이 본다)."""
    listing, image = folder / f"{name}.json", image_file(folder / f"{name}.png")
    raw = _read(listing, problems)
    if not image.is_file():
        if not image_optional:
            problems.append(f"{name}.png: 그림 시트가 없습니다")
    elif image_size(image) is None:
        problems.append(f"{name}.png: 그림 시트를 읽지 못했습니다")
    if not isinstance(raw, dict):
        return None
    cell, origin, columns, animations = raw.get("cell"), raw.get("origin"), raw.get("columns"), raw.get("animations")
    ok = (isinstance(cell, list) and len(cell) == 2 and all(_is_int(v) and v > 0 for v in cell)
          and isinstance(origin, list) and len(origin) == 2 and all(_is_int(v) for v in origin)
          and _is_int(columns) and columns > 0 and isinstance(animations, dict)
          and all(isinstance(cells, list) and cells and all(_is_int(c) and c >= 0 for c in cells)
                  for cells in animations.values()))
    if not ok:
        problems.append(f"{listing.name}: 목록 형식이 맞지 않습니다")
        return None
    scale = raw.get("dot_scale", 1)
    if not (_is_int(scale) and scale >= min_scale):
        problems.append(f"{listing.name}: dot_scale은 {min_scale} 이상의 정수여야 합니다")
        return None
    missing = [item for item in required if item not in animations]
    if missing:
        problems.append(f"{listing.name}: 동작 그림이 없습니다({', '.join(missing)})")
    for item, frames in STATE_FRAMES.items():
        if item in required and item in animations and len(animations[item]) != frames:
            problems.append(f"{listing.name}: {item}은 {frames}장이어야 합니다({len(animations[item])}장)")
    point = raw.get("face")
    if face and not (isinstance(point, list) and len(point) == 2 and all(_is_int(v) for v in point)
                     and 0 <= point[0] < cell[0] and 0 <= point[1] < cell[1]):
        problems.append(f"{listing.name}: 얼굴 기준점(face)이 맞지 않습니다")
        point = None
    return Sheet(image, tuple(cell), tuple(origin), columns, {key: tuple(cells) for key, cells in animations.items()},
                 tuple(point) if face and point is not None else None, scale)


def _fine_sheet(folder: Path, identity: str, sheet: Sheet | None, problems: list[str]) -> Sheet | None:
    """sprites_hd/<id>의 새 그림 시트(2026-11-18 시험 교체). 없으면 None. dot_scale은 2 이상, 동작 이름과 동작마다
    장 수가 도트 시트와 같아야 한다(대전 엔진이 고르는 장 번호를 그대로 쓴다)."""
    if not (folder / "sprites_hd" / f"{identity}.json").is_file():
        return None
    local: list[str] = []
    hd = _sheet(folder / "sprites_hd", identity, REQUIRED_COMMON + ("intro",), local, min_scale=2)
    if hd is not None and sheet is not None:
        differ = sorted(name for name in set(sheet.animations) | set(hd.animations)
                        if len(sheet.animations.get(name, ())) != len(hd.animations.get(name, ())))
        if differ:
            local.append(f"{identity}.json: 동작·장 수가 도트 시트와 다릅니다({', '.join(differ)})")
    problems.extend(f"{identity}: sprites_hd/{problem}" for problem in local)
    return hd


def _menu_sheet(folder: Path, identity: str, sheet: Sheet | None, problems: list[str]) -> Sheet | None:
    """sprites_hd/menu/<id>의 메뉴용 작은 새 그림 시트(2026-11-18). 없으면 None. MENU_ANIMATIONS 동작이 모두 있고
    동작마다 장 수가 도트 시트와 같아야 한다(메뉴 화면이 도트 시트의 장 수로 장을 고른다)."""
    menu = folder / "sprites_hd" / "menu"
    if not (menu / f"{identity}.json").is_file():
        return None
    local: list[str] = []
    found = _sheet(menu, identity, MENU_ANIMATIONS, local, min_scale=2)
    if found is not None and sheet is not None:
        differ = [name for name in MENU_ANIMATIONS
                  if len(sheet.animations.get(name, ())) != len(found.animations.get(name, ()))]
        if differ:
            local.append(f"{identity}.json: 장 수가 도트 시트와 다릅니다({', '.join(differ)})")
    problems.extend(f"{identity}: sprites_hd/menu/{problem}" for problem in local)
    return found


def _portraits(base: Path, fighters: dict, problems: list[str]) -> Sheet | None:
    """sprites_hd/menu/portraits의 얼굴 모음(2026-11-18). 없으면 None. 메뉴 시트가 있는 캐릭터는 모두 한 장씩 있어야 한다."""
    menu = base / "sprites_hd" / "menu"
    if not (menu / f"{PORTRAITS}.json").is_file():
        return None
    local: list[str] = []
    wanted = tuple(ident for ident, character in fighters.items() if character.sheet_menu is not None)
    found = _sheet(menu, PORTRAITS, wanted, local, min_scale=2)
    if found is not None:
        single = [ident for ident, cells in found.animations.items() if len(cells) != 1]
        if single:
            local.append(f"{PORTRAITS}.json: 캐릭터마다 한 장이어야 합니다({', '.join(single)})")
    problems.extend(f"sprites_hd/menu/{problem}" for problem in local)
    return found


def _hit(raw, total: int, where: str, problems: list[str]) -> Hit | None:
    if not isinstance(raw, dict):
        problems.append(f"{where}: 타격 형식이 맞지 않습니다")
        return None
    good = _amounts(raw, ("chip", "hitstun", "blockstun", "push", "launch"), where, problems, required=("damage",))
    if not _window(raw.get("active"), total):
        problems.append(f"{where}: 타격 틱(active)이 동작 길이 밖입니다")
        good = False
    if not _box(raw.get("box")):
        problems.append(f"{where}: 타격 범위(box)가 맞지 않습니다")
        good = False
    if raw.get("guard") not in GUARDS:
        problems.append(f"{where}: 막는 법(guard)을 알 수 없습니다({raw.get('guard')})")
        good = False
    if not good:
        return None
    return Hit(tuple(raw["active"]), tuple(raw["box"]), raw["damage"], raw.get("chip", 0), raw["guard"],
               raw.get("hitstun", 0), raw.get("blockstun", 0), raw.get("push", 0), bool(raw.get("knockdown", False)),
               raw.get("launch", 0))


def _projectile(raw, total: int, effects: Sheet | None, where: str, problems: list[str]) -> Projectile | None:
    if not isinstance(raw, dict):
        problems.append(f"{where}: 탄 형식이 맞지 않습니다")
        return None
    good = _amounts(raw, ("gap", "chip", "hitstun", "blockstun", "push", "rise", "drop"), where, problems,
                    required=("at", "speed", "hits", "damage", "life"))
    if good and not (raw["at"] < total and raw["speed"] > 0 and raw["hits"] > 0 and raw["life"] > 0):
        problems.append(f"{where}: 탄의 틱·속도·횟수·수명이 맞지 않습니다")
        good = False
    if good and raw.get("rise", 0) > 0 and not raw.get("drop", 0):
        problems.append(f"{where}: 포물선 탄은 drop이 있어야 합니다")
        good = False
    if not _is_int(raw.get("x")) or not _is_int(raw.get("y")) or not _box(raw.get("box")):
        problems.append(f"{where}: 탄의 자리·범위가 맞지 않습니다")
        good = False
    if raw.get("guard") not in GUARDS:
        problems.append(f"{where}: 막는 법(guard)을 알 수 없습니다({raw.get('guard')})")
        good = False
    if effects is not None and raw.get("effect") not in effects.animations:
        problems.append(f"{where}: 효과 그림이 없습니다({raw.get('effect')})")
        good = False
    if not good:
        return None
    return Projectile(raw["at"], raw["effect"], raw["x"], raw["y"], raw["speed"], tuple(raw["box"]), raw["hits"],
                      raw.get("gap", 0), raw["damage"], raw.get("chip", 0), raw["guard"], raw.get("hitstun", 0),
                      raw.get("blockstun", 0), raw.get("push", 0), bool(raw.get("knockdown", False)), raw["life"],
                      raw.get("rise", 0), raw.get("drop", 0))


def _counter(raw, total: int, where: str, problems: list[str]) -> Counter | None:
    if not isinstance(raw, dict):
        problems.append(f"{where}: 받는 자세(counter) 형식이 맞지 않습니다")
        return None
    good = _amounts(raw, ("hold",), where, problems, required=("damage",))
    if not _window(raw.get("window"), total):
        problems.append(f"{where}: 받는 창(window)이 동작 길이 밖입니다")
        good = False
    if not (isinstance(raw.get("toss"), str) and raw["toss"]):
        problems.append(f"{where}: 되받아치는 동작(toss)이 맞지 않습니다")
        good = False
    if not good:
        return None
    return Counter(tuple(raw["window"]), raw["damage"], raw["toss"], raw.get("hold", 0))


def _move(name: str, raw, sheet: Sheet | None, effects: Sheet | None, problems: list[str]) -> Move | None:
    where = f"동작 {name}"
    if not isinstance(raw, dict) or not isinstance(raw.get("anim"), str):
        problems.append(f"{where}: 형식이 맞지 않습니다")
        return None
    ticks = raw.get("ticks")
    if not (isinstance(ticks, list) and ticks and all(_is_int(tick) and tick > 0 for tick in ticks)):
        problems.append(f"{where}: 장마다의 틱(ticks)이 맞지 않습니다")
        return None
    total = sum(ticks)
    before = len(problems)
    frames = raw.get("frames")
    if frames is not None and not (isinstance(frames, list) and len(frames) == len(ticks)
                                   and all(_is_int(cell) and cell >= 0 for cell in frames)):
        problems.append(f"{where}: 장 고르기(frames)는 틱 {len(ticks)}개와 같은 수의 장 번호여야 합니다")
        frames = None
    if sheet is not None:
        cells = sheet.animations.get(raw["anim"])
        if cells is None:
            problems.append(f"{where}: 그림 {raw['anim']}이 시트에 없습니다")
        elif frames is not None:
            if max(frames) >= len(cells):
                problems.append(f"{where}: 장 고르기(frames)가 그림 {len(cells)}장을 벗어납니다")
        elif len(cells) != len(ticks):
            problems.append(f"{where}: 틱 {len(ticks)}개와 그림 {len(cells)}장이 맞지 않습니다")
    raw_hits = raw.get("hits", [])
    if not isinstance(raw_hits, list):
        problems.append(f"{where}: 타격 목록(hits)이 맞지 않습니다")
        raw_hits = []
    hits = tuple(_hit(item, total, where, problems) for item in raw_hits)
    advance = raw.get("advance", [])
    if not (isinstance(advance, list) and all(
            isinstance(item, list) and len(item) == 3 and _window(item[:2], total) and _is_int(item[2])
            and item[0] >= 1 for item in advance)):          # 엔진은 동작 틱 1부터 민다(첫 틱 0은 쓰이지 않는다)
        problems.append(f"{where}: 전진(advance)이 맞지 않습니다")
    invulnerable = raw.get("invulnerable")
    if invulnerable is not None and not _window(invulnerable, total):
        problems.append(f"{where}: 무적 틱(invulnerable)이 동작 길이 밖입니다")
    if not _amounts(raw, ("cost", "freeze", "cancel"), where, problems) or raw.get("cost", 0) > 100:
        problems.append(f"{where}: 기력(cost)은 0~100입니다")
    spark = raw.get("spark")
    if spark is not None and (not isinstance(spark, str) or (effects is not None and spark not in effects.animations)):
        problems.append(f"{where}: 효과 그림이 없습니다({spark})")
    projectile = None
    if raw.get("projectile") is not None:
        projectile = _projectile(raw["projectile"], total, effects, where, problems)
    toss = raw.get("toss", "throw_toss")
    if ("toss" in raw or "hold" in raw) and not raw.get("throw"):
        problems.append(f"{where}: toss·hold는 잡기 동작에만 씁니다")
    elif not (isinstance(toss, str) and toss):
        problems.append(f"{where}: 넘기는 동작(toss)이 맞지 않습니다")
    if raw.get("throw") and not raw_hits:                 # 잡는 상자가 없으면 잡지 못하고 컴퓨터가 닿는 거리를 재지 못한다
        problems.append(f"{where}: 잡기 동작에는 잡는 타격(hits)이 있어야 합니다")
    _amounts(raw, ("hold",), where, problems)
    if not isinstance(raw.get("swing", False), bool):
        problems.append(f"{where}: 휘돌림(swing)은 참·거짓입니다")
    counter = None
    if raw.get("counter") is not None:
        counter = _counter(raw["counter"], total, where, problems)
        if raw.get("projectile") is not None or raw.get("throw"):     # 치는 것은 된다(법 앞에 평등 치면서 받기, 2026-11-22)
            problems.append(f"{where}: 받는 동작은 탄을 쏘거나 잡지 않습니다")
        if (counter is not None and invulnerable is not None and _window(invulnerable, total)
                and invulnerable[0] <= counter.window[1] and counter.window[0] <= invulnerable[1]):
            problems.append(f"{where}: 받는 창(window)에 무적 틱(invulnerable)이 겹칩니다")   # 무적이면 몸 상자가 없다
    if len(problems) > before:
        return None
    return Move(name, raw["anim"], tuple(ticks), hits, tuple(tuple(item) for item in advance),
                None if invulnerable is None else tuple(invulnerable), raw.get("cost", 0), raw.get("freeze", 0),
                bool(raw.get("throw", False)), projectile, raw.get("cancel", 0), spark, toss=toss,
                hold=raw.get("hold", 0), counter=counter, frames=None if frames is None else tuple(frames),
                swing=raw.get("swing", False) is True)


def _stats(raw, problems: list[str]) -> Stats | None:
    numbers = ("health", "walk_forward", "walk_back", "prejump", "air_ticks", "jump_height", "jump_speed", "width",
               "throw_range", "run_speed", "backstep_ticks", "backstep_speed")
    boxes = ("hurt_stand", "hurt_crouch", "hurt_air")
    if not (isinstance(raw, dict) and all(_is_int(raw.get(name)) and raw[name] > 0 for name in numbers)
            and all(_box(raw.get(name)) for name in boxes)):
        problems.append("수치(stats)가 맞지 않습니다")
        return None
    if raw["air_ticks"] < MIN_AIR_TICKS:
        problems.append(f"수치(stats): air_ticks는 {MIN_AIR_TICKS} 이상이어야 합니다")
        return None
    return Stats(*(raw[name] for name in numbers), *(tuple(raw[name]) for name in boxes))


FACE_BOXES = "face_boxes.json"           # 연도판 폴더의 얼굴 자리 표({캐릭터: [왼쪽, 위, 변]}, 얼굴 칸 굽기와 같은 표)


def _face_box(folder: Path, identity: str, art_size: tuple | None) -> tuple | None:
    """일러스트 속 얼굴 자리(초필살기 컷인, 2026-11-18). 꾸밈이라 표가 없거나 틀리면 시작을 막지 않고 None이다(띠와
    글자만 그린다)."""
    if art_size is None:
        return None
    try:
        with open(folder / FACE_BOXES, encoding="utf-8") as handle:
            table = json.load(handle)
    except (OSError, ValueError):            # 표가 없거나 깨졌다: 컷인에 얼굴만 빠진다
        return None
    box = table.get(identity) if isinstance(table, dict) else None
    if not (isinstance(box, list) and len(box) == 3 and all(_is_int(value) for value in box)):
        return None
    left, top, side = box                    # 얼굴 칸처럼 일러스트 밖(머리 위 여백)까지 잡은 자리도 있다: 가운데만 쓴다
    if side <= 0 or not (0 <= left + side / 2 <= art_size[0] and 0 <= top + side / 2 <= art_size[1]):
        return None
    return left, top, side


def _character(folder: Path, entry: dict, effects: Sheet | None, problems: list[str]) -> Character | None:
    identity = entry["id"]
    before = len(problems)
    raw = _read(folder / "characters" / f"{identity}.json", problems)
    sheet = _sheet(folder / "sprites", identity, REQUIRED_COMMON + ("intro",), problems, face=True, image_optional=True)
    sheet_hd = _fine_sheet(folder, identity, sheet, problems)
    sheet_menu = _menu_sheet(folder, identity, sheet, problems)
    if sheet is not None and not sheet.path.is_file() and not (
            sheet_hd is not None and sheet_menu is not None
            and image_file(folder / "faces" / f"{identity}.png").is_file()):
        # 옛 도트 그림은 EXE에 넣지 않는다(묶음 도구). 새 그림이 대전·메뉴·얼굴 칸을 다 맡지 못하면 있어야 한다.
        problems.append(f"{identity}.png: 그림 시트가 없습니다")
    if not isinstance(raw, dict):
        if raw is not None:
            problems.append(f"{identity}.json: 형식이 맞지 않습니다")
        return None
    local: list[str] = []
    if raw.get("id") != identity:
        local.append(f"파일의 id가 명단의 {identity}와 다릅니다")
    if raw.get("stance") not in STANCES:
        local.append(f"자세 벌(stance)을 알 수 없습니다({raw.get('stance')})")
    stats = _stats(raw.get("stats"), local)
    moves = {}
    raw_moves = raw.get("moves") if isinstance(raw.get("moves"), dict) else {}
    for name, item in raw_moves.items():
        move = _move(name, item, sheet, effects, local)
        if move is not None:
            moves[name] = move
    missing = [name for name in REQUIRED_MOVES if name not in raw_moves]
    if missing:
        local.append(f"필수 동작이 없습니다({', '.join(missing)})")
    for name, move in moves.items():
        if move.throw and move.toss not in raw_moves:
            local.append(f"동작 {name}: 넘기는 동작 {move.toss}가 없습니다")
        if move.counter is not None and move.counter.toss not in raw_moves:
            local.append(f"동작 {name}: 되받아치는 동작 {move.counter.toss}가 없습니다")
    for name, move in moves.items():                     # 올려치기(콤보 설계 4.2절)
        lifts = [hit for hit in move.hits if hit.launch > 0]
        if name != LAUNCH and lifts:
            local.append(f"동작 {name}: launch는 올려치기 동작에만 씁니다")
        elif name == LAUNCH and (not lifts or any(hit.knockdown for hit in lifts)):
            local.append(f"동작 {LAUNCH}: 띄우는 타격(launch)이 있어야 하고 넘어뜨리는 타격이면 안 됩니다")
    commands = raw.get("commands") if isinstance(raw.get("commands"), dict) else {}
    if "super" not in commands or len([motion for motion in commands if motion != LAUNCH]) != 4:
        local.append("커맨드는 필살기 하나와 특수기 셋이어야 합니다")
    if LAUNCH not in commands:
        local.append(f"커맨드 {LAUNCH}(올려치기)가 없습니다")
    for motion, buttons in commands.items():
        if motion == LAUNCH:                             # 강 판 하나뿐이고 올려치기 동작을 가리킨다
            if buttons != {"heavy": LAUNCH} or LAUNCH not in raw_moves:
                local.append(f"커맨드 {LAUNCH}: 강 판 하나가 올려치기 동작({LAUNCH})을 가리켜야 합니다")
            continue
        if (motion not in MOTIONS or not isinstance(buttons, dict) or set(buttons) - set(VERSIONS)
                or not {"light", "heavy"} <= set(buttons)):
            local.append(f"커맨드 {motion}: 형식이 맞지 않습니다(약·강 판이 있어야 합니다)")
            continue
        for button, target in buttons.items():
            if not isinstance(target, str) or target not in raw_moves:
                local.append(f"커맨드 {motion}: 없는 동작을 가리킵니다({target})")
            elif button == "ex" and not (isinstance(raw_moves[target], dict) and raw_moves[target].get("cost")):
                local.append(f"커맨드 {motion}: 강화판(ex)은 기력(cost)을 쓰는 동작이어야 합니다({target})")
        pair = [moves.get(buttons[version]) if isinstance(buttons[version], str) else None
                for version in ("light", "heavy")]
        if all(move is not None for move in pair) and (pair[0].counter is None) != (pair[1].counter is None):
            # 컴퓨터는 약 판으로 받아넘기기 커맨드를 가르고 강 판의 받는 창으로 뛰어든 상대를 받는다
            local.append(f"커맨드 {motion}: 받아넘기기 커맨드는 약·강 판이 모두 받는 자세여야 합니다")
    names = raw.get("names") if isinstance(raw.get("names"), dict) else {}
    unnamed = [motion for motion in commands if not (isinstance(names.get(motion), str) and names[motion])]
    if unnamed:
        local.append(f"기술 이름(names)이 없습니다({', '.join(unnamed)})")
    if not _is_color(raw.get("accent")):
        local.append("대표색(accent)이 없거나 색이 아닙니다")
    problems.extend(f"{identity}: {problem}" for problem in local)
    art = image_file(folder / "art" / f"{identity}.png")
    art_size = image_size(art) if art.exists() else None
    if art.exists() and art_size is None:
        problems.append(f"{identity}: art/{identity}.png: 일러스트를 읽지 못했습니다(PNG가 아닙니다)")
    if len(problems) > before or stats is None or sheet is None:
        return None
    return Character(identity, entry["name"], entry["short_name"], tuple(entry.get("lineage", ())), raw["stance"],
                     stats, moves, {motion: dict(buttons) for motion, buttons in commands.items()},
                     {motion: names[motion] for motion in commands}, sheet, entry.get("gear", ""),
                     art if art.exists() else None, accent=raw["accent"], art_size=art_size, sheet_hd=sheet_hd,
                     sheet_menu=sheet_menu, face_box=_face_box(folder, identity, art_size))


def load_edition(folder: Path, year: int = 2026) -> Edition:
    """folder는 data 폴더다. 문제가 하나라도 있으면 ContentError."""
    base = Path(folder) / str(year)
    problems: list[str] = []
    raw = _read(base / "edition.json", problems)
    if raw is None:
        raise ContentError(problems)
    roster = raw.get("characters") if isinstance(raw, dict) else None
    if not (isinstance(raw, dict) and raw.get("year") == year and isinstance(raw.get("title"), str)
            and isinstance(roster, list) and roster):
        raise ContentError(["edition.json: 연도·제목·명단이 맞지 않습니다"])
    effects = _sheet(base / "sprites", "effects", REQUIRED_EFFECTS, problems)
    arenas, regular_arenas, final_arena, menu_arena = _arenas(base, raw.get("arenas"), problems)
    characters, seen = {}, set()
    for entry in roster:
        valid = (isinstance(entry, dict) and all(isinstance(entry.get(key), str) and entry[key]
                                                 for key in ("id", "name", "short_name"))
                 and isinstance(entry.get("lineage", []), list)
                 and ("gear" not in entry or (isinstance(entry["gear"], str) and entry["gear"])))
        if not valid or entry["id"] in seen:
            problems.append("edition.json: 명단 항목이 맞지 않거나 id가 겹칩니다")
            continue
        seen.add(entry["id"])
        character = _character(base, entry, effects, problems)
        if character is not None:
            characters[entry["id"]] = character
    bosses, boss_lines, boss_bases, boss_replies = _bosses(base, raw.get("bosses", []), seen, effects, problems)
    rivals = _rivals(raw.get("rivals", []), seen, problems)
    portraits = _portraits(base, {**characters, **bosses}, problems)
    for ident, character in {**characters, **bosses}.items():
        if not character.sheet.path.is_file() and (portraits is None or ident not in portraits.animations):
            problems.append(f"{ident}.png: 그림 시트가 없습니다(얼굴 모음에도 없습니다)")
    if problems or effects is None:
        raise ContentError(problems or ["effects.json: 읽지 못했습니다"])
    return Edition(year, raw["title"], characters, effects, arenas, regular_arenas, final_arena, menu_arena,
                   bosses, boss_lines, boss_bases, portraits, rivals, boss_replies)


RIVAL_LINE_MAX = 14                                  # 맞수 한마디 글자 수 상한(말풍선 한 줄, 손질 다섯 6.1)


def _rivals(raw, roster: set, problems: list[str]) -> tuple:
    """edition.json의 rivals: [{"pair": [먼저, 받아침], "lines": {식별자: 한마디}}]. 두 식별자는 명단에 있고(보스 아님)
    서로 다르며, 같은 짝(순서 무관)은 한 번, 두 한마디는 비지 않은 RIVAL_LINE_MAX자 안의 글."""
    if not isinstance(raw, list):
        problems.append("edition.json: 맞수 목록(rivals)이 맞지 않습니다")
        return ()
    found, pairs = [], set()
    for entry in raw:
        pair = entry.get("pair") if isinstance(entry, dict) else None
        lines = entry.get("lines") if isinstance(entry, dict) else None
        if not (isinstance(pair, list) and len(pair) == 2 and all(isinstance(ident, str) for ident in pair)
                and isinstance(lines, dict)):
            problems.append(f"edition.json: 맞수(rivals) 항목이 맞지 않습니다({entry!r:.40})")
            continue
        first, second = pair
        missing = [ident for ident in pair if ident not in roster]
        if missing:
            problems.append(f"edition.json: 맞수 {first}·{second}에 명단 밖 캐릭터가 있습니다({', '.join(missing)})")
            continue
        if first == second or frozenset(pair) in pairs:
            problems.append(f"edition.json: 맞수(rivals) 짝이 같은 캐릭터이거나 겹칩니다({first}·{second})")
            continue
        bad = [ident for ident in pair if not (isinstance(lines.get(ident), str) and lines[ident].strip()
                                                and len(lines[ident]) <= RIVAL_LINE_MAX)]
        if bad:
            problems.append(f"edition.json: 맞수 {first}·{second}의 한마디가 없거나 {RIVAL_LINE_MAX}자를 넘습니다"
                            f"({', '.join(bad)})")
            continue
        pairs.add(frozenset(pair))
        found.append(Rival(first, second, {first: lines[first], second: lines[second]}))
    return tuple(found)


def split_line(line: str) -> tuple:
    """말풍선 줄 나누기(보스 말풍선 설계 5.3): RIVAL_LINE_MAX자 안이면 한 줄, 넘으면 '. ' 뒤에서 둘로, 그렇게 나눈 줄이
    비었거나 RIVAL_LINE_MAX자를 넘으면 가운데에 가장 가까운 띄어쓰기에서 둘로(나눈 자리의 띄어쓰기는 버린다).
    띄어쓰기가 없으면 한 줄. 자료 검사(_bosses)가 보스 대사를 두 줄 RIVAL_LINE_MAX자 안으로 묶는다."""
    if len(line) <= RIVAL_LINE_MAX:
        return (line,)
    cut = line.find(". ")
    if cut >= 0:
        parts = line[:cut + 1], line[cut + 2:]
        if all(part.strip() and len(part) <= RIVAL_LINE_MAX for part in parts):
            return parts
    spaces = [at for at, letter in enumerate(line) if letter == " " and line[:at].strip() and line[at + 1:].strip()]
    if not spaces:                                   # 띄어쓰기가 없거나 끝에만 있으면 한 줄(빈 줄을 만들지 않는다)
        return (line.strip(),)
    cut = min(spaces, key=lambda at: (abs(at - len(line) / 2), at))
    return line[:cut], line[cut + 1:]


BOSS_KEYS = ("id", "base", "name", "short_name", "tag", "line")
MAX_BOSSES = 2                                       # 중간 보스·최종 보스(진화 보스 설계 5절, 세 명 팀 회전 뒤)


def _bosses(base: Path, raw, roster: set, effects: Sheet | None, problems: list[str]) -> tuple:
    """edition.json의 bosses(진화 보스 설계 6.1): 명단과 겹치지 않는 id, 명단에 있는 base, 비지 않은 글 칸. 캐릭터 자료는
    명단과 같은 검사를 거친다. replies(있으면)는 명단 모두의 받아치기(보스 말풍선 설계 6절). (보스 사전, 한마디 사전,
    바탕 캐릭터 사전, 받아치기 사전)."""
    bosses, lines, bases, replies = {}, {}, {}, {}
    if not isinstance(raw, list):
        problems.append("edition.json: 진화 보스 목록(bosses)이 맞지 않습니다")
        return bosses, lines, bases, replies
    if len(raw) > MAX_BOSSES:                       # 항목마다의 문제도 함께 알리도록 멈추지 않는다
        problems.append(f"edition.json: 진화 보스는 둘까지입니다(중간·최종 보스, 지금 {len(raw)})")
    for entry in raw:
        ident = entry.get("id") if isinstance(entry, dict) else None
        if not (isinstance(entry, dict) and all(isinstance(entry.get(key), str) and entry[key] for key in BOSS_KEYS)):
            problems.append(f"edition.json: 진화 보스 항목이 맞지 않습니다({ident})")
            continue
        if ident in roster or ident in bosses:
            problems.append(f"edition.json: 진화 보스 id가 명단·다른 보스와 겹칩니다({ident})")
            continue
        if entry["base"] not in roster:
            problems.append(f"edition.json: 진화 보스 {ident}의 바탕 캐릭터가 명단에 없습니다({entry['base']})")
            continue
        character = _character(base, entry, effects, problems)
        if character is not None and character.art is None:       # 진화 장면이 보스·바탕 일러스트를 그린다
            problems.append(f"art/{ident}.png: 진화 보스 일러스트가 없습니다")
        if not image_file(base / "art" / f"{entry['base']}.png").is_file():
            problems.append(f"art/{entry['base']}.png: 진화 보스 {ident}의 바탕 캐릭터 일러스트가 없습니다")
        rows = split_line(entry["line"])
        if not all(row.strip() and len(row) <= RIVAL_LINE_MAX for row in rows):
            problems.append(f"edition.json: 진화 보스 {ident}의 한마디는 말풍선 두 줄({RIVAL_LINE_MAX}자씩) 안이어야 합니다")
        if character is not None:
            bosses[ident] = replace(character, tag=entry["tag"])
            lines[ident] = entry["line"]
            bases[ident] = entry["base"]
            if "replies" in entry:
                found = _replies(ident, entry["replies"], roster, problems)
                if found is not None:
                    replies[ident] = found
    return bosses, lines, bases, replies


def _replies(ident: str, raw, roster: set, problems: list[str]) -> dict | None:
    """진화 보스 하나의 replies: 명단 모두(빠지거나 남는 식별자 없음)의 비지 않은 RIVAL_LINE_MAX자 안 한 줄. 틀리면 None."""
    if not isinstance(raw, dict):
        problems.append(f"edition.json: 진화 보스 {ident}의 받아치기(replies)가 맞지 않습니다")
        return None
    missing, extra = sorted(roster - set(raw)), sorted(set(raw) - roster)
    bad = sorted(who for who, line in raw.items() if who in roster
                 and not (isinstance(line, str) and line.strip() and len(line) <= RIVAL_LINE_MAX))
    if missing or extra or bad:
        parts = [f"빠짐 {', '.join(missing)}" if missing else "", f"명단 밖 {', '.join(extra)}" if extra else "",
                 f"비었거나 {RIVAL_LINE_MAX}자를 넘음 {', '.join(bad)}" if bad else ""]
        problems.append(f"edition.json: 진화 보스 {ident}의 받아치기가 맞지 않습니다({'; '.join(x for x in parts if x)})")
        return None
    return dict(raw)
