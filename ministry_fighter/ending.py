"""엔딩 자료(엔딩 설계 2026-11-16 5·6절). Qt·시계를 쓰지 않는다.

data/<연도>/ending/ending.json과 그림 스물넷(공통 넷·주장 스물)·예고 그림(WebP)을 읽는다. 문제가 하나라도 있으면 ContentError를 내고, 창은 엔딩 없이
우승 화면으로 간다(게임은 그대로 열린다).

- lines는 장면 ①②③④⑥의 글 띠(④ 내민 손은 2026-11-27): 말하는 사람(출전 순서의 식별자, 이야기 글이면 null)과 글.
- captains는 출전 순서 스무 명 모두의 주장 장면: 협업 상대(스무 부처가 한 번씩 나온다)와 두 줄.
- 이름·대표색(names)은 오프닝 출전 순서에서 온다(명단 밖 여섯도 짝으로 나온다).
- 그림은 공통 넷(COMMON)과 captain_<식별자> 스물이고 모두 PICTURE_SIZE다. 크기는 WebP 머리만 읽는다(풀지 않는다).
- teaser(있어도 없어도 된다)는 크레딧 장면 안에 TEASER_TICKS 동안 끼어드는 다음 해 예고(계획 2026-11-19): 크레딧 장면
  시작 뒤 at틱에 끼어들고, 그동안 크레딧 시계가 멈춘다. 그림은 TEASER.webp다. card는 예고 끝 검은 화면 가운데의 한두 줄
  (마블식 '돌아온다', 2026-11-19 사용자).
"""
from dataclasses import dataclass
from pathlib import Path

from ministry_fighter.content import ContentError, Edition, _read
from ministry_fighter.content import webp_size as image_size   # WebP 머리의 (폭, 높이), 풀지 않는다

SCENE_KEYS = ("wake", "dusk", "night", "comfort", "captain", "spring", "credits")   # comfort: '내민 손'(2026-11-27)
LINE_KEYS = ("wake", "dusk", "night", "comfort", "spring")   # 글 띠가 있는 장면(주장 장면은 captains, 크레딧은 credits)
COMMON = ("dusk", "night", "comfort", "spring")
PICTURE_SIZE = (1344, 756)                               # 배율 6 화면(엔딩 설계 6.2)
LIMIT_BYTES = 8 * 1024 * 1024                            # 엔딩 그림 전체 상한
MIN_CREDITS = 4
TEASER_TICKS = 1290                                      # 크레딧 중간 예고 21.5초(계획 2026-11-19 20.5초 + 손질 다섯 2026-11-25 깨짐 1초)
CARD_LINES = 2                                           # 예고 끝 문구의 줄 수 상한
TEASER = "teaser"                                        # 예고 그림 이름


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
class Teaser:
    at: int                              # 크레딧 장면 시작 뒤 끼어드는 틱
    who: str                             # 말하는 사람 자리의 글('???')
    text: str
    card: tuple = ()                     # 예고 끝 검은 화면 가운데 줄(1~CARD_LINES줄)


@dataclass(frozen=True)
class Ending:
    length: int                          # 틱(60틱 = 1초)
    scenes: tuple                        # 일곱 장면(SCENE_KEYS)의 시작 틱
    lines: dict                          # LINE_KEYS → Line 튜플
    captains: dict                       # 식별자 → Captain(출전 순서 스무 명)
    credits: tuple                       # (역할, 이름) 튜플들
    farewell: tuple                      # 마지막 인사 두 줄
    names: dict                          # 식별자 → (약칭, 대표색)(출전 순서 스무 명)
    pictures: dict                       # 그림 이름(COMMON·captain_<식별자>·예고면 TEASER) → Path
    teaser: Teaser | None = None         # 크레딧 중간 예고(없으면 크레딧 그대로)

    def credit_ticks(self) -> int:
        """예고를 뺀 크레딧 장면 길이(틱)."""
        return self.length - self.scenes[-1] - (TEASER_TICKS if self.teaser is not None else 0)

    def teaser_span(self) -> tuple | None:
        """엔딩 시계로 (예고 첫 틱, 크레딧이 다시 굴러가는 틱). 예고가 없으면 None."""
        if self.teaser is None:
            return None
        start = self.scenes[-1] + self.teaser.at
        return start, start + TEASER_TICKS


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


def _teaser(raw: dict, length: int, scenes: tuple, problems: list) -> Teaser | None:
    """크레딧 중간 예고: 키가 없으면 None. at은 크레딧 장면 안(1 이상, 예고를 뺀 크레딧 길이 미만), card는 글 1~CARD_LINES줄."""
    if "teaser" not in raw:
        return None
    item = raw["teaser"]
    if not (isinstance(item, dict) and _is_tick(item.get("at")) and _text(item.get("who")) and _text(item.get("text"))):
        problems.append("ending.json: 예고(teaser)에는 at(크레딧 장면 안의 틱)·who·text가 있어야 합니다")
        return None
    card = item.get("card")
    if not (isinstance(card, list) and 1 <= len(card) <= CARD_LINES and all(_text(line) for line in card)):
        problems.append(f"ending.json: 예고 끝 문구(teaser.card)는 글 1~{CARD_LINES}줄이어야 합니다")
        return None
    if not scenes:
        return None
    room = length - scenes[-1] - TEASER_TICKS
    if room <= 0:
        problems.append(f"ending.json: 크레딧 장면이 예고({TEASER_TICKS}틱)보다 길어야 합니다(지금 {length - scenes[-1]}틱)")
        return None
    if not 0 < item["at"] < room:
        problems.append(f"ending.json: 예고 시작(at)은 1 이상, 예고를 뺀 크레딧 길이({room}틱) 미만이어야 합니다")
        return None
    return Teaser(item["at"], item["who"], item["text"], tuple(card))


def _pictures(base: Path, names: dict, problems: list, teaser: bool = False) -> dict:
    found = {}
    for name in (*COMMON, *(f"captain_{ident}" for ident in names), *((TEASER,) if teaser else ())):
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
    teaser = _teaser(raw, length, scenes, problems)
    pictures = _pictures(base, names, problems, teaser="teaser" in raw)
    if problems:
        raise ContentError(problems)
    return Ending(length, scenes, lines, captains, credits, tuple(farewell), names, pictures, teaser)
