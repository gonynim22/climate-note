"""첫판 이야기 자료(4판 대회·첫판 이야기 설계 2026-11-26 6.5절). Qt·시계를 쓰지 않는다.

data/<연도>/prologue/prologue.json과 그림 마흔(주장마다 1컷 prologue_<식별자>.webp·2컷 prologue_<식별자>_2.webp, 두 컷 설계
6.7 2026-11-27)을 읽는다. 문제가 하나라도 있으면 ContentError를
내고, 창은 첫판 이야기 없이 대진 소개로 간다(게임은 그대로 열린다).

- captains는 오프닝 출전 순서 스무 명 모두의 {scene(그림 설명, 개발용), lines(LINES줄)}이다. 말하는 사람은 늘 주장이라
  따로 적지 않는다.
- 엔딩 자료와 따로 읽는다(설계 4.4절): 엔딩 자료가 없거나 깨져도 첫판 이야기는 나오고, 그 반대도 같다.
- 그림은 엔딩과 같은 PICTURE_SIZE(배율 6 화면)이고 크기는 WebP 머리만 읽는다(풀지 않는다). 전체 LIMIT_BYTES 이하.
- 이름·대표색(names)은 오프닝 출전 순서에서 온다(엔딩과 같다).
- 시간표(FADE_IN·LINE_TICKS·FADE_OUT·LENGTH, line_start·skip_to)도 여기 둔다: 흐름(flow)이 쓰는데, 장면 모듈(prologue_scenes)은
  screens를 거쳐 flow를 import하므로 flow가 장면 모듈을 부르면 import가 돈다. 장면 모듈은 이것을 그대로 내보낸다.
"""
from dataclasses import dataclass
from pathlib import Path

from ministry_fighter.content import ContentError, _read
from ministry_fighter.content import webp_size as image_size   # WebP 머리의 (폭, 높이), 풀지 않는다
from ministry_fighter.ending import PICTURE_SIZE

LINES = 3                                    # 주장마다 대사 줄 수(설계 6.5절, 늘리려면 설계를 고친다)
CUTS = 2                                     # 주장마다 그림 수(1컷·2컷, 설계 6.7절)
LIMIT_BYTES = 6 * 1024 * 1024                # 첫판 이야기 그림 전체 상한(설계 6.5절 5MB → 6.7절 두 컷 6MB)
PREFIX = "prologue:"                         # 그리기(render)가 푸는 그림 이름의 머리
FADE_IN = 30                                 # 그림이 검은 화면에서 떠오르는 틱(0.5초, 화면 흐름 60틱/초)
LINE_TICKS = 210                             # 대사 한 줄이 머무는 틱(3.5초)
FADE_OUT = 30                                # 끝에 어두워지는 틱(0.5초)
LENGTH = FADE_IN + LINES * LINE_TICKS + FADE_OUT  # 690틱(11.5초)
CUT_AT = FADE_IN + LINE_TICKS                # 2컷이 떠오르기 시작하는 틱 = 둘째 대사 시작 line_start(1)(설계 6.7)
CUT_FADE = 12                                # 1컷 위로 2컷이 떠오르는 틱(0.2초, 움직임 끄기면 끊어서 바뀐다)


@dataclass(frozen=True)
class Prologue:
    lines: dict                              # 식별자 → 대사 LINES줄(tuple)
    names: dict                              # 식별자 → (약칭, 대표색)
    pictures: dict                           # 그림 열쇠(picture_key: `<식별자>`·`<식별자>_2`) → 그림 Path


def line_start(index: int) -> int:
    """index번째(0부터) 대사가 나오기 시작하는 틱(index가 LINES면 마지막 줄이 끝나는 틱)."""
    return FADE_IN + index * LINE_TICKS


def skip_to(clock: int) -> int:
    """확인 키로 건너뛸 틱: 지금 줄의 다음 줄 시작, 마지막 줄이면 LENGTH(이야기 끝)."""
    index = max(0, (clock - FADE_IN) // LINE_TICKS)
    return LENGTH if index + 1 >= LINES else line_start(index + 1)


def picture_key(captain: str, cut: int) -> str:
    """그림 열쇠: 1컷은 식별자 그대로, 2컷은 `<식별자>_2`(파일 prologue_<열쇠>.webp, 원본 해시 표의 열쇠도 같다)."""
    return captain if cut == 1 else f"{captain}_{cut}"


def picture_name(captain: str, cut: int = 1) -> str:
    """그 주장의 cut번째 첫판 이야기 그림 이름(render._picture_path가 pictures에서 열쇠로 찾는다)."""
    return PREFIX + picture_key(captain, cut)


def _lines(captains: dict, names: dict, problems: list) -> dict:
    found = {}
    for ident in captains:
        if ident not in names:
            problems.append(f"prologue.json: 출전 순서에 없는 주장입니다({ident})")
    for ident in names:
        item = captains.get(ident)
        if not isinstance(item, dict):
            problems.append(f"prologue.json: {ident}의 첫판 이야기가 없습니다")
            continue
        text = item.get("lines")
        if not (isinstance(text, list) and len(text) == LINES
                and all(isinstance(line, str) and line.strip() for line in text)):
            problems.append(f"prologue.json: {ident}의 대사는 비지 않은 {LINES}줄이어야 합니다")
            continue
        found[ident] = tuple(text)
    return found


def _pictures(base: Path, names: dict, problems: list) -> dict:
    found, total = {}, 0
    for key in (picture_key(ident, cut) for ident in names for cut in range(1, CUTS + 1)):
        path = base / f"prologue_{key}.webp"
        size = image_size(path) if path.is_file() else None
        if size is None:
            problems.append(f"prologue/{path.name}이 없거나 읽지 못했습니다")
        elif size != PICTURE_SIZE:
            problems.append(f"prologue/{path.name}은 {PICTURE_SIZE[0]}×{PICTURE_SIZE[1]}이어야 합니다({size[0]}×{size[1]})")
        else:
            found[key] = path
            total += path.stat().st_size
    if total > LIMIT_BYTES:
        problems.append(f"첫판 이야기 그림이 모두 {total}바이트입니다({LIMIT_BYTES}바이트 이하여야 합니다)")
    return found


def load_prologue(folder: Path, roll_call: tuple, year: int = 2026) -> Prologue:
    """folder는 data 폴더, roll_call은 오프닝 출전 순서(opening.RollEntry). 문제가 하나라도 있으면 ContentError."""
    base = Path(folder) / str(year) / "prologue"
    problems: list[str] = []
    raw = _read(base / "prologue.json", problems)
    if raw is None:
        raise ContentError(problems)
    if not (isinstance(raw, dict) and isinstance(raw.get("captains"), dict)):
        raise ContentError(["prologue.json: 형식이 맞지 않습니다"])
    if not roll_call:
        raise ContentError(["첫판 이야기: 오프닝 출전 순서가 있어야 합니다"])
    names = {entry.id: (entry.short_name, entry.accent) for entry in roll_call}
    lines = _lines(raw["captains"], names, problems)
    pictures = _pictures(base, names, problems)
    if problems:
        raise ContentError(problems)
    return Prologue(lines, names, pictures)
