"""엔딩 자료(엔딩 설계 2026-11-16 5·6절). Qt·시계를 쓰지 않는다.

data/<연도>/ending/ending.json과 그림 스물셋(WebP)을 읽는다. 문제가 하나라도 있으면 ContentError를 내고, 창은 엔딩 없이
우승 화면으로 간다(게임은 그대로 열린다).

- lines는 장면 ①②③⑤의 글 띠: 말하는 사람(출전 순서의 식별자, 이야기 글이면 null)과 글.
- captains는 출전 순서 스무 명 모두의 주장 장면: 협업 상대(스무 부처가 한 번씩 나온다)와 두 줄.
- 이름·대표색(names)은 오프닝 출전 순서에서 온다(명단 밖 여섯도 짝으로 나온다).
- 그림은 공통 셋(COMMON)과 captain_<식별자> 스물이고 모두 PICTURE_SIZE다. 크기는 WebP 머리만 읽는다(풀지 않는다).
"""
from dataclasses import dataclass
from pathlib import Path

from ministry_fighter.content import ContentError, Edition, _read

SCENE_KEYS = ("wake", "dusk", "night", "captain", "spring", "credits")
LINE_KEYS = ("wake", "dusk", "night", "spring")          # 글 띠가 있는 장면(주장 장면은 captains, 크레딧은 credits)
COMMON = ("dusk", "night", "spring")
PICTURE_SIZE = (1344, 756)                               # 배율 6 화면(엔딩 설계 6.2)
LIMIT_BYTES = 8 * 1024 * 1024                            # 엔딩 그림 전체 상한
MIN_CREDITS = 4


@dataclass(frozen=True)
class Line:
    who: str | None                      # 말하는 사람 식별자(이야기 글이면 None)
    text: str


@dataclass(frozen=True)
class Captain:
    id: str
    partner: str                         # 협업 상대 식별자(출전 순서 안)
    lines: tuple                         # 두 줄(다짐, 장면)


@dataclass(frozen=True)
class Ending:
    length: int                          # 틱(60틱 = 1초)
    scenes: tuple                        # 여섯 장면(SCENE_KEYS)의 시작 틱
    lines: dict                          # LINE_KEYS → Line 튜플
    captains: dict                       # 식별자 → Captain(출전 순서 스무 명)
    credits: tuple                       # (역할, 이름) 튜플들
    farewell: tuple                      # 마지막 인사 두 줄
    names: dict                          # 식별자 → (약칭, 대표색)(출전 순서 스무 명)
    pictures: dict                       # 그림 이름(COMMON·captain_<식별자>) → Path


def image_size(path: Path) -> tuple | None:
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


def _is_tick(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _text(value) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _scenes(raw: dict, problems: list) -> tuple:
    length, scenes = raw.get("length"), raw.get("scenes")
    if not (_is_tick(length) and length > 0):
        problems.append("ending.json: 길이(length)는 1 이상의 정수여야 합니다")
        return 0, ()
    if not (isinstance(scenes, list) and len(scenes) == len(SCENE_KEYS) and all(_is_tick(tick) for tick in scenes)
            and scenes[0] == 0 and all(a < b for a, b in zip(scenes, scenes[1:])) and scenes[-1] < length):
        problems.append(f"ending.json: 장면 시작 틱(scenes)은 0부터 늘어나는 {len(SCENE_KEYS)}개여야 합니다")
        return length, ()
    return length, tuple(scenes)


def _lines(raw, names: dict, problems: list) -> dict:
    if not isinstance(raw, dict) or set(raw) != set(LINE_KEYS):
        problems.append(f"ending.json: 글(lines)에 {', '.join(LINE_KEYS)}가 있어야 합니다")
        return {}
    found = {}
    for key in LINE_KEYS:
        items = raw[key]
        if not (isinstance(items, list) and items):
            problems.append(f"ending.json: {key}의 글이 없습니다")
            continue
        lines = []
        for index, item in enumerate(items):
            who = item.get("who") if isinstance(item, dict) else None
            if not (isinstance(item, dict) and _text(item.get("text"))):
                problems.append(f"ending.json: {key} {index + 1}번째 글이 비었습니다")
            elif who is not None and who not in names:
                problems.append(f"ending.json: {key} {index + 1}번째 글의 말하는 사람({who})이 출전 순서에 없습니다")
            else:
                lines.append(Line(who, item["text"]))
        found[key] = tuple(lines)
    return found


def _captains(raw, names: dict, problems: list) -> dict:
    if not (isinstance(raw, dict) and set(raw) == set(names)):
        missing = sorted(set(names) - set(raw)) if isinstance(raw, dict) else sorted(names)
        problems.append(f"ending.json: 주장(captains)은 출전 순서 스무 명이어야 합니다({', '.join(missing)})")
        return {}
    found, partners = {}, []
    for ident in names:
        item = raw[ident]
        partner = item.get("partner") if isinstance(item, dict) else None
        lines = item.get("lines") if isinstance(item, dict) else None
        if partner not in names or partner == ident:
            problems.append(f"ending.json: {ident}의 협업 상대는 출전 순서의 다른 부처여야 합니다")
            continue
        if not (isinstance(lines, list) and len(lines) == 2 and all(_text(line) for line in lines)):
            problems.append(f"ending.json: {ident}의 주장 장면 글은 두 줄이어야 합니다")
            continue
        partners.append(partner)
        found[ident] = Captain(ident, partner, tuple(lines))
    if len(set(partners)) != len(partners):
        problems.append("ending.json: 협업 상대가 겹칩니다(스무 부처가 한 번씩 나와야 합니다)")
    return found


def _credits(raw, problems: list) -> tuple:
    if not (isinstance(raw, list) and len(raw) >= MIN_CREDITS
            and all(isinstance(item, list) and len(item) == 2 and all(_text(part) for part in item) for item in raw)):
        problems.append(f"ending.json: 크레딧(credits)은 {MIN_CREDITS}줄 이상의 (역할, 이름)이어야 합니다")
        return ()
    return tuple(tuple(item) for item in raw)


def _pictures(base: Path, names: dict, problems: list) -> dict:
    found = {}
    for name in (*COMMON, *(f"captain_{ident}" for ident in names)):
        path = base / f"{name}.webp"
        size = image_size(path) if path.is_file() else None
        if size is None:
            problems.append(f"ending/{name}.webp이 없거나 읽지 못했습니다")
        elif size != PICTURE_SIZE:
            problems.append(f"ending/{name}.webp은 {PICTURE_SIZE[0]}×{PICTURE_SIZE[1]}이어야 합니다({size[0]}×{size[1]})")
        else:
            found[name] = path
    return found


def load_ending(folder: Path, edition: Edition, roll_call: tuple, year: int = 2026) -> Ending:
    """folder는 data 폴더, roll_call은 오프닝 출전 순서(opening.RollEntry). 문제가 하나라도 있으면 ContentError."""
    base = Path(folder) / str(year) / "ending"
    problems: list[str] = []
    raw = _read(base / "ending.json", problems)
    if raw is None:
        raise ContentError(problems)
    if not isinstance(raw, dict):
        raise ContentError(["ending.json: 형식이 맞지 않습니다"])
    if edition is None or not roll_call:
        raise ContentError(["엔딩: 연도판과 오프닝 출전 순서가 있어야 합니다"])
    if edition.final_arena is None or len(edition.bosses) != 2:      # 장면 ①은 보스전 무대에 보스 둘이 쓰러져 있다
        raise ContentError(["엔딩: 장면 ①에 연도판의 보스전 무대(arenas.final)와 진화 보스 둘이 있어야 합니다"])
    names = {entry.id: (entry.short_name, entry.accent) for entry in roll_call}
    length, scenes = _scenes(raw, problems)
    lines = _lines(raw.get("lines"), names, problems)
    captains = _captains(raw.get("captains"), names, problems)
    credits = _credits(raw.get("credits"), problems)
    farewell = raw.get("farewell")
    if not (isinstance(farewell, list) and len(farewell) == 2 and all(_text(line) for line in farewell)):
        problems.append("ending.json: 마지막 인사(farewell)는 두 줄이어야 합니다")
        farewell = []
    pictures = _pictures(base, names, problems)
    if problems:
        raise ContentError(problems)
    return Ending(length, scenes, lines, captains, credits, tuple(farewell), names, pictures)
