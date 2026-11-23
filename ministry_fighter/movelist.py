"""기술표의 자료(2026-11-20 기술표 C안 설계). Qt를 쓰지 않는다(앱 창과 브라우저 체험판이 같이 쓴다).

- entries(character): 기술표 줄. 특수기(qcf·qcb·charge_up), 올려치기(launch), 초필살기(super)를 가진 것만 그 차례로 낸다.
  charge_up(솟구치는 기술)과 launch(올려치기)는 같은 →↓→ 묶음이다(콤보 설계 11절): 올려치기가 있으면 솟구치는 기술 줄은
  사람이 낼 수 있는 약 판을 보이고 단추 칸이 '약', 올려치기 줄은 '강'이다.
- 종류는 시범이 보이는 강 판의 자료로 가른다: 받는 자세 → 받아넘기기, 잡기 → 붙잡기, 탄 → 날리기, 앞으로 나감 → 돌진,
  그 밖 → 치기. 막는 법은 약·강 판의 타격 높이를 모은다.
"""
from dataclasses import dataclass

from ministry_fighter import labels
from ministry_fighter.content import LAUNCH, Character, Move
from ministry_fighter.hud import GLOW_OFF, GLOW_ON
from ministry_fighter.view_math import SUB

MOTIONS = ("qcf", "qcb", "charge_up", LAUNCH, "super")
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
    move: str                            # 시범할 동작(강 판. 올려치기가 있는 캐릭터의 솟구치는 기술은 약 판)
    is_super: bool
    buttons: str = labels.BUTTON_STRENGTHS   # 커맨드 뒤 단추 칸의 글(약·강, 약, 강, 단추)


def kind_of(move: Move) -> str:
    if move.counter is not None and not move.hits:      # 치면서 받는 동작(법 앞에 평등, 2026-11-22)은 치기·돌진이다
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
    if kind == "counter" or any(move.counter is not None for move in moves):   # 치면서 받는 돌진도 잡기·탄은 못 받는다
        return labels.TAG_COUNTER
    heights = set().union(*(_guards(move) for move in moves)) - {"any", "none"}
    if {"low", "high"} <= heights:
        return labels.TAG_MIXED
    if "low" in heights:
        return labels.TAG_LOW
    return labels.TAG_HIGH if "high" in heights else None


def _entry(character: Character, motion: str) -> Entry:
    versions = character.commands[motion]
    if motion == LAUNCH:                 # 강 판뿐이다. 종류는 '치기'로 두고(앞으로 나가도 돌진이 아니다) 딱지로 띄우기를 알린다
        return Entry(motion, character.command_names[motion], "hit", FAMILIES["hit"], (labels.TAG_LAUNCH,),
                     labels.LAUNCH_TEXT, "", versions["heavy"], False, labels.STRENGTHS["heavy"])
    split = motion == "charge_up" and LAUNCH in character.commands       # →↓→ + 강은 올려치기의 자리다
    shown = versions["light"] if split else versions["heavy"]
    heavy = character.moves[shown]
    kind = kind_of(heavy)
    guard = _guard_tag(kind, (character.moves[versions["light"]], heavy))
    is_super = motion == "super"
    buttons = labels.BUTTON_ANY if is_super else labels.STRENGTHS["light"] if split else labels.BUTTON_STRENGTHS
    tags = [guard] if guard is not None else []
    if is_super:
        tags.insert(0, labels.TAG_SUPER)
    elif heavy.invulnerable is not None and kind not in ("grab", "counter"):
        tags.append(labels.TAG_INVINCIBLE)
    arc = kind == "shot" and heavy.projectile.drop > 0
    text = "arc" if arc else "rush_counter" if kind == "rush" and heavy.counter is not None else kind
    return Entry(motion, character.command_names[motion], kind, FAMILIES[kind], tuple(tags),
                 labels.KIND_TEXT[text], labels.GUARD_TEXT.get(guard, ""), shown, is_super, buttons)


def entries(character: Character) -> tuple:
    return tuple(_entry(character, motion) for motion in MOTIONS if motion in character.commands)


# ── 시범 칸 시간표: [서 있기 LEAD] [강 판] [받은·잡은 뒤 동작] [서 있기 TAIL]을 되풀이한다 ──
LEAD_TICKS, TAIL_TICKS = 18, 30
IDLE_FRAME_TICKS = 5                     # 서 있기 장을 넘기는 틱(메뉴의 서 있기와 같다)
EFFECT_FRAME_TICKS = 4                   # 탄 장을 넘기는 틱(render.EFFECT_FRAME_TICKS와 같은 값, Qt를 피해 따로 둔다)


@dataclass(frozen=True)
class Shot:
    """시범 칸의 탄 한 장: 시작 발 자리에서 앞(+)·위(+)로 잰 도트."""
    effect: str
    frame: int
    x: int
    y: int


@dataclass(frozen=True)
class DemoFrame:
    """시범 칸의 한 틱 모습."""
    anim: str
    frame: int
    x: int                               # 시작 자리에서 앞으로 나간 도트
    glow: bool                           # 받는 창 빛(대전과 같은 4틱 켬·2틱 끔)
    caught: bool                         # 받은 뒤 동작('회수!')
    note: str                            # 시범 칸 오른쪽 위 작은 글(받아넘기기만)
    shots: tuple


def _after(character: Character, move: Move) -> Move | None:
    """받은·잡은 뒤 이어 가는 동작(받아넘기기는 counter.toss, 붙잡기는 move.toss). 없으면 None."""
    name = move.counter.toss if move.counter is not None else move.toss if move.throw else None
    return character.moves.get(name) if name is not None else None


def demo_length(character: Character, entry: Entry) -> int:
    move = character.moves[entry.move]
    after = _after(character, move)
    return LEAD_TICKS + move.total + (after.total if after is not None else 0) + TAIL_TICKS


def _advance(move: Move, tick: int) -> int:
    """fighter.py와 같은 틱 규칙(move_tick 1부터, total 앞까지)으로 tick까지 앞으로 간 거리(1/16 도트)."""
    return sum(speed for step in range(1, min(tick, move.total - 1) + 1)
               for first, last, speed in move.advance if first <= step <= last)


def reach(character: Character, entry: Entry) -> tuple:
    """시범 한 바퀴 동안 시작 자리에서 가장 뒤·가장 앞으로 간 도트(뒤로 물러나는 기술은 음수). 시범 시작 자리를 정한다."""
    move = character.moves[entry.move]
    after = _after(character, move)
    places = [_advance(move, tick) for tick in range(move.total + 1)]
    if after is not None:
        places += [places[-1] + _advance(after, tick) for tick in range(after.total + 1)]
    return min(places) // SUB, max(places) // SUB


def _shots(edition, move: Move, tick: int) -> tuple:
    """강 판 시작부터 tick째 틱의 탄(나오는 틱부터, 수명이 다하거나 포물선이 땅 아래로 가면 없다)."""
    shot = move.projectile
    if shot is None or tick < shot.at:
        return ()
    age = tick - shot.at
    height = shot.y * SUB + (age * shot.rise - shot.drop * age * (age - 1) // 2 if shot.drop else 0)
    if age >= shot.life or height < 0:
        return ()
    frames = len(edition.effects.animations[shot.effect])
    x = _advance(move, shot.at) + shot.x * SUB + age * shot.speed
    return (Shot(shot.effect, age // EFFECT_FRAME_TICKS % frames, x // SUB, height // SUB),)


def _key_tick(move: Move) -> int:
    """멈춘 시범(애니메이션 효과 끔)의 틱: 첫 타격 활성 시작, 탄은 나오는 틱, 받아넘기기는 받는 창 첫 틱."""
    if move.counter is not None:
        return move.counter.window[0]
    if move.hits:
        return move.hits[0].active[0]
    return move.projectile.at if move.projectile is not None else 0


def demo(edition, character: Character, entry: Entry, clock: int, motion: bool = True) -> DemoFrame:
    move = character.moves[entry.move]
    counter = move.counter is not None
    # 받기만 하는 기술만 '받는 자세'·'닿으면 되받아침'·'회수!'를 쓴다. 치면서 받는 돌진(법 앞에 평등)은 빛만 보이고
    # 저울 뒤 넘기는 동작을 붙잡기처럼 잇는다(앞으로 나간 그림이 오른쪽 위 글과 겹쳤다, 2026-11-22)
    stance_only = counter and not move.hits
    stance = labels.DEMO_STANCE if stance_only else ""
    if not motion:
        key = _key_tick(move)
        return DemoFrame(move.anim, move.frame_at(key), _advance(move, key) // SUB, counter, False, stance,
                         _shots(edition, move, key))
    clock %= demo_length(character, entry)
    idle = len(character.sheet.animations["idle"])
    if clock < LEAD_TICKS:
        return DemoFrame("idle", clock // IDLE_FRAME_TICKS % idle, 0, False, False, "", ())
    tick = clock - LEAD_TICKS
    shots = _shots(edition, move, tick)
    if tick < move.total:
        glow = counter and move.counter.window[0] <= tick <= move.counter.window[1] and \
            (tick - move.counter.window[0]) % (GLOW_ON + GLOW_OFF) < GLOW_ON
        return DemoFrame(move.anim, move.frame_at(tick), _advance(move, tick) // SUB, glow, False, stance, shots)
    moved = _advance(move, move.total)
    after = _after(character, move)
    tick -= move.total
    if after is not None and tick < after.total:
        return DemoFrame(after.anim, after.frame_at(tick), (moved + _advance(after, tick)) // SUB, False, stance_only,
                         labels.DEMO_CAUGHT if stance_only else "", shots)
    if after is not None:
        moved += _advance(after, after.total)
        tick -= after.total
    return DemoFrame("idle", tick // IDLE_FRAME_TICKS % idle, moved // SUB, False, False, "", shots)
