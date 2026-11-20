"""기술표의 자료(2026-11-20 기술표 C안 설계). Qt를 쓰지 않는다(앱 창과 브라우저 체험판이 같이 쓴다).

- entries(character): 기술표 줄. 특수기(qcf·qcb·charge_up)와 초필살기(super)를 가진 것만 그 차례로 낸다.
- 종류는 시범이 보이는 강 판의 자료로 가른다: 받는 자세 → 받아넘기기, 잡기 → 붙잡기, 탄 → 날리기, 앞으로 나감 → 돌진,
  그 밖 → 치기. 막는 법은 약·강 판의 타격 높이를 모은다.
"""
from dataclasses import dataclass

from ministry_fighter import labels
from ministry_fighter.content import Character, Move

MOTIONS = ("qcf", "qcb", "charge_up", "super")
FAMILIES = {"shot": "attack", "rush": "attack", "hit": "attack", "grab": "grab", "counter": "counter"}


@dataclass(frozen=True)
class Entry:
    """기술표 한 줄."""
    motion: str                          # qcf·qcb·charge_up·super
    title: str                           # 기술 이름(command_names)
    kind: str                            # shot·rush·hit·grab·counter(아이콘 이름도 같다)
    family: str                          # attack·grab·counter(딱지 색)
    tags: tuple                          # 딱지 글(초필살기는 '기력 가득'이 맨 앞)
    text: str                            # 종류 설명 한 줄
    guard_text: str                      # 막는 법 설명 한 줄(없으면 빈 글)
    move: str                            # 시범할 동작(강 판)
    is_super: bool


def kind_of(move: Move) -> str:
    if move.counter is not None:
        return "counter"
    if move.throw:
        return "grab"
    if move.projectile is not None:
        return "shot"
    return "rush" if move.advance else "hit"


def _guards(move: Move) -> set:
    return {move.projectile.guard} if move.projectile is not None else {hit.guard for hit in move.hits}


def _guard_tag(kind: str, moves: tuple) -> str | None:
    if kind == "grab":
        return labels.TAG_GRAB
    if kind == "counter":
        return labels.TAG_COUNTER
    heights = set().union(*(_guards(move) for move in moves)) - {"any", "none"}
    if {"low", "high"} <= heights:
        return labels.TAG_MIXED
    if "low" in heights:
        return labels.TAG_LOW
    return labels.TAG_HIGH if "high" in heights else None


def _entry(character: Character, motion: str) -> Entry:
    versions = character.commands[motion]
    heavy = character.moves[versions["heavy"]]
    kind = kind_of(heavy)
    guard = _guard_tag(kind, (character.moves[versions["light"]], heavy))
    is_super = motion == "super"
    tags = [guard] if guard is not None else []
    if is_super:
        tags.insert(0, labels.TAG_SUPER)
    elif heavy.invulnerable is not None and kind not in ("grab", "counter"):
        tags.append(labels.TAG_INVINCIBLE)
    arc = kind == "shot" and heavy.projectile.drop > 0
    return Entry(motion, character.command_names[motion], kind, FAMILIES[kind], tuple(tags),
                 labels.KIND_TEXT["arc" if arc else kind], labels.GUARD_TEXT.get(guard, ""), versions["heavy"],
                 is_super)


def entries(character: Character) -> tuple:
    return tuple(_entry(character, motion) for motion in MOTIONS if motion in character.commands)
