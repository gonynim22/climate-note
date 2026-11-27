"""오프닝 자료(오프닝 설계 6.4). Qt·시계를 쓰지 않는다.

data/<연도>/opening/opening.json과 그림 열넷을 읽는다. 문제가 하나라도 있으면 ContentError를 내고, 창은 오프닝 없이
제목으로 간다(게임은 그대로 열린다).

- 출전 순서(roll_call)는 스무 명이다. 명단에 있는 캐릭터는 이름·약칭·대표색·일러스트를 캐릭터 자료에서 읽고, 아직 명단에
  없는 캐릭터는 extra(정식 이름·약칭·대표색)와 art/<id>.png를 쓴다. extra에 명단 캐릭터가 있으면 값이 같아야 한다.
- faces는 장면 2의 얼굴 조각: 일러스트 안의 정사각형 (x, y, 폭, 높이) 화소.
- pair는 맞대결 장면의 두 캐릭터(대전 도트가 있어야 하므로 명단 안), arenas는 장면이 쓰는 무대(clash·boss·menu).
"""
from dataclasses import dataclass
from pathlib import Path

from ministry_fighter.content import ContentError, Edition, _is_color, _read, image_file, image_size

PICTURES = ("logo_title", "logo_year", "hall", "eyes_climate", "eyes_defense", "clash", "bosses", "burst", "speed",
            "wind", "spirit", "versus", "ink", "sparkle", "group",
            "title_backdrop", "title_band")       # 제목 화면 사선 바탕·얼굴 띠(제목 명단 띠 설계 2026-11-27, 오프닝 끝에도 쓴다)
TEXT_KEYS = ("dawn_1", "dawn_2", "festival", "boss", "press")
ARENA_KEYS = ("clash", "boss", "menu")
SCENE_COUNT = 6
ROLL_SIZE = 20
# 마지막 장면(제목)의 '아무 키나 누르세요'(2026-11-20 사용자 '너무 짧아, 안 눌렀는데 메뉴로 넘어간다'): 장면 시작에서
# PROMPT_FROM틱부터 PROMPT_BLINK틱씩 켜고 끄며 키를 기다리고, 누르면 LEAVE_TICKS 동안 로고가 제목 자리로 간 뒤 끝난다
PROMPT_FROM, PROMPT_BLINK, LEAVE_TICKS = 150, 30, 60


def prompt_loop(opening) -> tuple:
    """'아무 키나 누르세요'를 기다리며 되풀이하는 구간(전체 틱, 끝은 빼고): 켬·끔 한 번씩."""
    start = opening.scenes[-1] + PROMPT_FROM
    return start, start + 2 * PROMPT_BLINK


def leave_start(opening) -> int:
    """키를 누른 뒤 로고가 제목 자리로 가기 시작하는 틱(그 뒤 LEAVE_TICKS에 오프닝이 끝난다)."""
    return opening.length - LEAVE_TICKS


@dataclass(frozen=True)
class RollEntry:
    id: str
    name: str
    short_name: str
    accent: str
    art: Path
    art_size: tuple


@dataclass(frozen=True)
class Opening:
    length: int                          # 틱(60틱 = 1초)
    scenes: tuple                        # 여섯 장면의 시작 틱
    texts: dict                          # 글 키 → 글
    roll_call: tuple                     # RollEntry 스무 개(정부조직법 순서)
    faces: dict                          # 식별자 → (x, y, 폭, 높이) 일러스트 안 화소
    pair: tuple                          # 맞대결 두 캐릭터
    arenas: dict                         # clash·boss·menu → 무대 식별자
    pictures: dict                       # 그림 이름 → Path
    sizes: dict                          # 그림 이름 → (폭, 높이)


def _is_tick(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _text(value) -> bool:
    return isinstance(value, str) and value != ""


def _scenes(raw: dict, problems: list) -> tuple:
    length, scenes = raw.get("length"), raw.get("scenes")
    if not (_is_tick(length) and length > 0):
        problems.append("opening.json: 길이(length)는 1 이상의 정수여야 합니다")
        return 0, ()
    if not (isinstance(scenes, list) and len(scenes) == SCENE_COUNT and all(_is_tick(tick) for tick in scenes)
            and scenes[0] == 0 and all(a < b for a, b in zip(scenes, scenes[1:])) and scenes[-1] < length):
        problems.append(f"opening.json: 장면 시작 틱(scenes)은 0부터 늘어나는 {SCENE_COUNT}개여야 합니다")
        return length, ()
    return length, tuple(scenes)


def _pictures(base: Path, raw, problems: list) -> tuple:
    if not (isinstance(raw, dict) and set(raw) == set(PICTURES)):
        missing = sorted(set(PICTURES) - set(raw)) if isinstance(raw, dict) else list(PICTURES)
        problems.append(f"opening.json: 그림 목록(pictures)이 맞지 않습니다({', '.join(missing)})")
        return {}, {}
    paths, sizes = {}, {}
    for name in PICTURES:
        file = raw[name]
        path = image_file(base / file) if isinstance(file, str) else None
        if path is None or not file.endswith(".png") or "/" in file or "\\" in file or file.startswith("."):
            problems.append(f"opening.json: {name} 그림 파일 이름이 맞지 않습니다")
        elif not path.is_file():
            problems.append(f"opening/{file}이 없습니다({name})")
        elif image_size(path) is None:
            problems.append(f"opening/{file}을 읽지 못했습니다({name})")
        else:
            paths[name], sizes[name] = path, image_size(path)
    return paths, sizes


def _roll_call(base: Path, raw: dict, edition: Edition, problems: list) -> tuple:
    order, extra = raw.get("roll_call"), raw.get("extra", {})
    if not (isinstance(order, list) and len(order) == ROLL_SIZE and all(_text(ident) for ident in order)
            and len(set(order)) == ROLL_SIZE):
        problems.append(f"opening.json: 출전 순서(roll_call)는 겹치지 않는 {ROLL_SIZE}명이어야 합니다")
        return ()
    if not isinstance(extra, dict):
        problems.append("opening.json: extra가 맞지 않습니다")
        return ()
    for ident in sorted(set(extra) - set(order)):
        problems.append(f"opening.json: extra의 {ident}는 출전 순서에 없습니다")
    entries = []
    for ident in order:
        given = extra.get(ident)
        if given is not None and not (isinstance(given, dict) and _text(given.get("name"))
                                      and _text(given.get("short_name")) and _is_color(given.get("accent"))):
            problems.append(f"opening.json: {ident}의 extra(정식 이름·약칭·대표색)가 맞지 않습니다")
            continue
        character = edition.characters.get(ident)
        if character is not None:
            values = (character.name, character.short_name, character.accent)
            if given is not None and (given["name"], given["short_name"], given["accent"]) != values:
                problems.append(f"opening.json: {ident}의 extra가 캐릭터 자료와 다릅니다")
            if character.art is None or character.art_size is None:
                problems.append(f"{ident}: art/{ident}.png이 없습니다")
                continue
            entries.append(RollEntry(ident, *values, character.art, character.art_size))
            continue
        if given is None:
            problems.append(f"opening.json: 명단에 없는 {ident}의 extra가 없습니다")
            continue
        art = image_file(base.parent / "art" / f"{ident}.png")
        size = image_size(art) if art.is_file() else None
        if size is None:
            problems.append(f"{ident}: art/{ident}.png이 없거나 읽지 못했습니다")
            continue
        entries.append(RollEntry(ident, given["name"], given["short_name"], given["accent"], art, size))
    return tuple(entries)


def _faces(raw, entries: tuple, problems: list) -> dict:
    if not isinstance(raw, dict):
        problems.append("opening.json: 얼굴 조각 상자(faces)가 맞지 않습니다")
        return {}
    faces = {}
    for entry in entries:
        box = raw.get(entry.id)
        if not (isinstance(box, list) and len(box) == 4 and all(_is_tick(value) for value in box)
                and box[2] == box[3] > 0 and box[0] + box[2] <= entry.art_size[0]
                and box[1] + box[3] <= entry.art_size[1]):
            problems.append(f"opening.json: {entry.id}의 얼굴 조각 상자(faces)는 일러스트 안의 정사각형이어야 합니다")
            continue
        faces[entry.id] = tuple(box)
    return faces


def load_opening(folder: Path, edition: Edition, year: int = 2026) -> Opening:
    """folder는 data 폴더다. 문제가 하나라도 있으면 ContentError."""
    base = Path(folder) / str(year) / "opening"
    problems: list[str] = []
    raw = _read(base / "opening.json", problems)
    if raw is None:
        raise ContentError(problems)
    if not isinstance(raw, dict):
        raise ContentError(["opening.json: 형식이 맞지 않습니다"])
    try:
        return _opening(base, raw, edition, problems)
    except (TypeError, AttributeError) as error:      # 칸의 형이 틀린 자료(목록 자리에 사전 등): 읽지 못한 자료와 같다
        raise ContentError([f"opening.json: 칸의 형식이 맞지 않습니다({type(error).__name__})"]) from error


def _opening(base: Path, raw: dict, edition: Edition, problems: list) -> Opening:
    length, scenes = _scenes(raw, problems)
    texts = raw.get("texts")
    if not (isinstance(texts, dict) and all(_text(texts.get(key)) for key in TEXT_KEYS)):
        problems.append(f"opening.json: 글(texts)에 {', '.join(TEXT_KEYS)}가 모두 있어야 합니다")
        texts = {}
    pictures, sizes = _pictures(base, raw.get("pictures"), problems)
    entries = _roll_call(base, raw, edition, problems)
    faces = _faces(raw.get("faces"), entries, problems)
    if scenes and entries and scenes[3] - scenes[2] < len(entries):     # 장면 3(출전 선수)은 한 사람에 한 틱 이상
        problems.append(f"opening.json: 장면 3(출전 선수)은 {len(entries)}틱 이상이어야 합니다({scenes[3] - scenes[2]})")
    pair = raw.get("pair")
    if not (isinstance(pair, list) and len(pair) == 2 and pair[0] != pair[1]
            and all(ident in edition.characters for ident in pair)):
        problems.append("opening.json: 맞대결 짝(pair)은 명단의 서로 다른 두 캐릭터여야 합니다")
        pair = []
    arenas = raw.get("arenas")
    if not (isinstance(arenas, dict) and all(arenas.get(key) in edition.arenas for key in ARENA_KEYS)):
        problems.append(f"opening.json: 무대(arenas)의 {', '.join(ARENA_KEYS)}가 연도판 무대에 있어야 합니다")
        arenas = {}
    if problems:
        raise ContentError(problems)
    return Opening(length, scenes, {key: texts[key] for key in TEXT_KEYS}, entries, faces, tuple(pair),
                   {key: arenas[key] for key in ARENA_KEYS}, pictures, sizes)
